# Optional structured inference providers

Ollama remains the default. The headless runner accepts a provider alias in an experiment's model field or per-agent assignments. Operators control the mapping through the GENESIS_PROVIDERS environment variable. Keep secrets outside experiment files, source control and logs.

## Local example

An operator with a trusted OpenAI-compatible loopback server can supply this JSON object as the value of GENESIS_PROVIDERS.

```json
{
  "local-study": {
    "kind": "openai",
    "endpoint": "http://127.0.0.1:8080/v1/chat/completions",
    "model": "local-instruct"
  }
}
```

Select `"model": "provider:local-study"` in an experiment. The local process must support JSON schema response formatting with a nested union and the completion token limit. A loopback endpoint is trusted to keep inference local. Check its own routing policy before using it. Unknown aliases fail closed. Inside Docker, loopback points to the container.

## Explicit authorization for external inference

External inference is disabled by default. It may incur charges and disclose agent data, including memories, plans, local interactions and the available action schema. Only enable it after explicit user approval for the selected service and budget. No external provider is required for normal operation.

The operator must configure all of the following.

- Set GENESIS_ALLOW_EXTERNAL to exactly `1` in the authorized runner's environment.
- Supply the full HTTPS endpoint and model name for the approved service. Kind `openai` uses Chat Completions, including compatible servers. Kind `anthropic` uses Messages. The endpoint must include the final API route. URL credentials, query strings, fragments and redirects are disabled.
- Set the alias's `key_env` to a separate variable name beginning with `GENESIS_KEY_`, followed by uppercase letters, digits or underscores. Supply the corresponding secret only through that variable. The provider receives the credential in an HTTP header. No tools are offered to the model.
- Enter current positive integer `input_micros_per_million` and `output_micros_per_million` rates in millionths of a US dollar per million tokens. For example, a hypothetical USD 2.50 per million tokens corresponds to 2500000. Choose conservative rates that cover applicable tiers.
- Set the experiment's `max_cost_micros` to the authorized run budget in millionths of a US dollar.

## Evidence and estimates

The adapter reserves the estimated price of 65,536 input and 192 output tokens before a billable request. It caps the serialized request size at 63,488 bytes, leaving headroom for transport-specific framing. A successful response with complete counts is charged at its reported usage, rounded up to a whole microdollar. Missing usage, transport failures after dispatch and invalid responses consume the whole reservation. Authorization and size failures before dispatch consume zero. Requests are attempted once. These are local accounting estimates. Provider tokenization, hidden overhead, special pricing and interrupted runs may affect actual charges. Apply provider-side limits independently.

The adapter supplies a strict JSON schema with an outer decision object and nullable optional fields. It validates the received action against the agent's original available variants, then hands the normalized JSON to the engine for independent world validation. Response recording stores the normalized action. An unsupported schema or incompatible endpoint fails without falling back to unconstrained text. Transport tests use mocked HTTP responses. No live provider compatibility or price is asserted.

The dashboard only starts native Ollama trials. The headless CLI also requires the explicit `--allow-external` flag for each external run or resume. This applies separately to each fork. The flag alone cannot configure a service.

PostgreSQL reserves funds before dispatch. If execution stops before settlement the full reservation remains charged to the run. An interruption after settlement but before a checkpoint can also leave spending beyond the committed event totals. The run ledger includes this spending. A fork has its own budget, initialized with committed spending through the copied checkpoint. Each new run or fork requires separate approval for its possible spend. Exhausting the remaining reservation capacity records a zero-attempt error and stops the run. If aliases are present the token gate requires room for 65,728 tokens before each turn, including mixed local turns.
