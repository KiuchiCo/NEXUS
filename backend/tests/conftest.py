"""Tests run against the real Postgres+pgvector `nexus_test` database (docker compose up -d db),
with deterministic hash embeddings and a scripted fake LLM so no model or key is needed."""
import os
from contextlib import nullcontext

os.environ.update(
    NEXUS_DATABASE_URL=os.environ.get("NEXUS_TEST_DATABASE_URL", "postgresql+psycopg://nexus:nexus@127.0.0.1:5433/nexus_test"),
    NEXUS_EMBEDDING_BACKEND="hash", NEXUS_SCHEDULER_ENABLED="false", NEXUS_OLLAMA_URL="http://127.0.0.1:9",
    NEXUS_SECRET_KEY="test-secret-key",
)

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from nexus.db import SessionLocal, engine  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def migrated():
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(cfg, "head")  # exercising the real migration is part of the test suite
    yield


@pytest.fixture(scope="session")
def client(migrated):
    from nexus.main import app
    with TestClient(app) as c:
        r = c.post("/api/auth/setup", json={"username": "tester", "password": "password-123"})
        c.headers["Authorization"] = f"Bearer {r.json()['token']}"
        c.put("/api/settings/memory", json={"auto_extract": False})  # extraction is tested explicitly
        yield c


@pytest.fixture
def db(migrated):
    with SessionLocal() as s:
        yield s


class FakeLLM:
    """Scripted provider: each call pops the next response; records what it was sent."""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def __call__(self, p, model, system, messages, tools, max_output_tokens=4096, *, retry_transport=True, before_request=None):
        with before_request() if before_request is not None else nullcontext():
            self.calls.append({"system": system, "messages": messages, "tools": [t["name"] for t in tools]})
        nxt = self.script.pop(0) if self.script else {"text": "done"}
        calls = [{"id": f"c{i}", "name": n, "args": a} for i, (n, a) in enumerate(nxt.get("tools", []))]
        return {"text": nxt.get("text", ""), "tool_calls": calls, "raw": None, "raw_kind": None, "usage": {"in": 10, "out": 5}}


@pytest.fixture
def fake_llm(monkeypatch, db):
    from nexus.models import Provider
    from nexus.services import providers
    if not db.query(Provider).filter_by(name="fake").first():
        db.add(Provider(name="fake", kind="openai_compatible", base_url="http://fake", default_model="fake-1",
                        is_local=True, is_default=True, status="connected"))
        db.commit()

    def install(script):
        fake = FakeLLM(script)
        monkeypatch.setitem(providers._ADAPTERS, "openai_compatible", fake)
        return fake
    return install
