"""Keep every integration test session out of research history."""

import os
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo


@pytest.fixture(scope="session", autouse=True)
def isolated_database():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        yield
        return
    name = "genesis_test_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
        try:
            os.environ["TEST_DATABASE_URL"] = make_conninfo(
                dsn, options=f"-c search_path={name}"
            )
            yield
        finally:
            os.environ["TEST_DATABASE_URL"] = dsn
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))


@pytest.fixture(autouse=True)
def isolated_inference_lock(tmp_path_factory, monkeypatch):
    """Mocked clients must never contend with genuine local simulation workers."""
    from genesis import coordination

    lockdir = tmp_path_factory.mktemp("mock-inference")
    monkeypatch.setattr(coordination, "gettempdir", lambda: str(lockdir))
