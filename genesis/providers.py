"""Opt-in structured completions. Only the operator supplies transport settings."""

import json
import math
import os
from time import monotonic
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field

from . import gateway
from .gateway import MAX_RESPONSE_BYTES, OPTIONS, GatewayError

MAX_INPUT = 65536
MAX_OUTPUT = OPTIONS["num_predict"]


class _Settings(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)
    kind: Literal["openai", "anthropic"]
    endpoint: str
    model: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,127}$")
    key_env: str | None = Field(default=None, pattern=r"^GENESIS_KEY_[A-Z0-9_]+$")
    input_micros_per_million: int = Field(default=0, ge=0)
    output_micros_per_million: int = Field(default=0, ge=0)

    def charge(self, inputs: int, outputs: int) -> int:
        total = (
            inputs * self.input_micros_per_million
            + outputs * self.output_micros_per_million
        )
        return (total + 999999) // 1000000


def _strict(schema: dict) -> dict:
    """Adapt the engine's flat action variants to strict object schemas."""
    actions = []
    for variant in schema["anyOf"]:
        fields = {}
        for name, field in variant["properties"].items():
            kind = field.get("type", "string")
            optional = name not in variant["required"]
            fields[name] = {"type": [kind, "null"] if optional else kind}
            if "enum" in field:
                fields[name]["enum"] = field["enum"] + ([None] if optional else [])
        actions.append(
            {
                "type": "object",
                "properties": fields,
                "required": list(fields),
                "additionalProperties": False,
            }
        )
    return {
        "type": "object",
        "properties": {"decision": {"anyOf": actions}},
        "required": ["decision"],
        "additionalProperties": False,
    }


def _matches(decision: dict, variant: dict) -> bool:
    fields = variant["properties"]
    if (
        decision.keys() - fields.keys()
        or not set(variant["required"]) <= decision.keys()
    ):
        return False
    for name, value in decision.items():
        field = fields[name]
        if value is None and name not in variant["required"]:
            continue
        if "enum" in field:
            if value not in field["enum"]:
                return False
        elif field["type"] == "boolean":
            if type(value) is not bool:
                return False
        elif (
            not isinstance(value, str)
            or not field["minLength"] <= len(value) <= field["maxLength"]
        ):
            return False
    return True


def _decode(data: dict, kind: str, schema: dict) -> tuple[str, int | None, int | None]:
    usage = data.get("usage") or {}
    if kind == "openai":
        (choice,) = data["choices"]
        message = choice["message"]
        if (
            choice["finish_reason"] != "stop"
            or message.get("tool_calls")
            or message.get("refusal")
        ):
            raise ValueError
        raw = message["content"]
        inputs, outputs = usage.get("prompt_tokens"), usage.get("completion_tokens")
    else:
        (block,) = data["content"]
        if block["type"] != "text" or data["stop_reason"] != "end_turn":
            raise ValueError
        raw = block["text"]
        inputs, outputs = usage.get("input_tokens"), usage.get("output_tokens")
    for count, limit in ((inputs, MAX_INPUT), (outputs, MAX_OUTPUT)):
        if count is not None and (type(count) is not int or not 0 <= count <= limit):
            raise ValueError
    wrapper = json.loads(raw)
    if not isinstance(wrapper, dict) or wrapper.keys() != {"decision"}:
        raise ValueError
    decision = wrapper["decision"]
    if not isinstance(decision, dict) or not any(
        _matches(decision, v) for v in schema["anyOf"]
    ):
        raise ValueError
    return (
        json.dumps({k: v for k, v in decision.items() if v is not None}),
        inputs,
        outputs,
    )


class Structured:
    def __init__(self, settings: _Settings, timeout: int):
        url = httpx.URL(settings.endpoint)
        if (
            not url.host
            or url.userinfo
            or url.query
            or url.fragment
            or url.scheme not in ("http", "https")
        ):
            raise ValueError
        self.external = url.host not in {"127.0.0.1", "::1", "localhost"}
        if self.external and (
            url.scheme != "https"
            or os.getenv("GENESIS_ALLOW_EXTERNAL") != "1"
            or not settings.key_env
            or not settings.input_micros_per_million
            or not settings.output_micros_per_million
        ):
            raise ValueError
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError
        self.settings = settings
        self.url = url
        self.timeout = timeout
        self.reserve_micros = settings.charge(MAX_INPUT, MAX_OUTPUT)
        self._headers()

    def _headers(self) -> dict:
        if self.external and os.getenv("GENESIS_ALLOW_EXTERNAL") != "1":
            raise ValueError
        name = self.settings.key_env
        key = os.environ[name] if name else None
        if name and (
            not key or not key.isascii() or not key.isprintable() or key.strip() != key
        ):
            raise ValueError
        if self.settings.kind == "anthropic":
            return {
                "anthropic-version": "2023-06-01",
                **({"x-api-key": key} if key else {}),
            }
        return {"Authorization": f"Bearer {key}"} if key else {}

    def _payload(self, context: dict, schema: dict) -> dict:
        messages = gateway.build_messages(context, schema)
        system = (
            messages[0]["content"]
            + " Wrap the action in the required decision object. Use null for unused optional fields."
        )
        common = {"model": self.settings.model, "stream": False}
        spec = _strict(schema)
        if self.settings.kind == "anthropic":
            return {
                **common,
                "messages": messages[1:],
                "system": system,
                "max_tokens": MAX_OUTPUT,
                "output_config": {"format": {"type": "json_schema", "schema": spec}},
            }
        return {
            **common,
            "messages": [{"role": "system", "content": system}, *messages[1:]],
            "max_completion_tokens": MAX_OUTPUT,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "action", "strict": True, "schema": spec},
            },
        }

    def decide(self, context: dict, schema: dict) -> tuple[str, dict]:
        start = monotonic()
        attempts = 0
        failure = "Invalid provider configuration or request"
        try:
            headers = self._headers()
            payload = self._payload(context, schema)
            if len(json.dumps(payload, ensure_ascii=False).encode()) > MAX_INPUT - 2048:
                raise ValueError
            with httpx.Client(
                timeout=self.timeout, trust_env=False, follow_redirects=False
            ) as client:
                attempts = 1
                failure = "Provider request failed"
                with client.stream(
                    "POST", self.url, headers=headers, json=payload
                ) as response:
                    if response.status_code != 200:
                        failure = f"Provider HTTP {response.status_code}"
                        raise ValueError
                    failure = "Invalid provider response"
                    body = bytearray()
                    for chunk in response.iter_bytes():
                        if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                            raise ValueError
                        body.extend(chunk)
            raw, inputs, outputs = _decode(json.loads(body), self.settings.kind, schema)
            # Never pass an echoed credential into agent memory or the audit log.
            credential = headers.get("x-api-key") or headers.get(
                "Authorization", ""
            ).removeprefix("Bearer ")
            if credential and any(
                credential in value
                for value in json.loads(raw).values()
                if isinstance(value, str)
            ):
                raise ValueError
            cost = (
                self.settings.charge(inputs, outputs)
                if inputs is not None and outputs is not None
                else self.reserve_micros
            )
            return raw, {
                "provider": self.settings.kind,
                "provider_model": self.settings.model,
                "input_tokens": inputs,
                "output_tokens": outputs,
                "latency_ms": round((monotonic() - start) * 1000),
                "attempts": attempts,
                "cost_micros": cost,
            }
        except (
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            RecursionError,
            httpx.HTTPError,
        ):
            pass
        error = GatewayError(failure, attempts, round((monotonic() - start) * 1000))
        error.cost_micros = self.reserve_micros if attempts else 0
        raise error


def configured(name: str, timeout: int) -> Structured:
    try:
        data = json.loads(os.environ["GENESIS_PROVIDERS"])
        return Structured(_Settings.model_validate(data[name]), timeout)
    except (ValueError, KeyError, TypeError, RecursionError, httpx.InvalidURL):
        pass
    raise ValueError(
        "Unavailable or invalid provider alias. Check operator configuration and authorization."
    )
