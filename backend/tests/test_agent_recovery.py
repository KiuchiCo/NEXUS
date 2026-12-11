"""Deterministic recovery tests against the isolated PostgreSQL test database."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event, current_thread, local

import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from nexus.db import SessionLocal
from nexus.models import ActivityEvent, Agent, AgentRun, ModelAttempt, Provider, Setting
from nexus.services import agents, providers, settings_svc


def test_recovery_distinguishes_legacy_rows_and_fences_descendants(client, db, monkeypatch):
    agent = db.scalar(select(Agent).where(Agent.slug == "research"))
    now = agents._db_now(db)
    grace = timedelta(seconds=agents.LEGACY_RUN_GRACE_SECONDS)
    recent = AgentRun(agent_id=agent.id, input="Recently started under old code", status="running",
                      started_at=now - grace + timedelta(seconds=1))
    legacy = AgentRun(agent_id=agent.id, input="Abandoned legacy run", status="running", created_at=now - grace)
    expired = AgentRun(agent_id=agent.id, input="Expired root run", status="running", lease_owner="root",
                       started_at=now - timedelta(seconds=60), lease_expires_at=now)
    db.add_all([recent, legacy, expired])
    db.flush()
    child = AgentRun(agent_id=agent.id, input="Queued delegation", parent_run_id=expired.id, depth=1)
    db.add(child)
    db.flush()
    leaf = AgentRun(agent_id=agent.id, input="Active delegation", parent_run_id=child.id, depth=2,
                    status="running", lease_owner="leaf", started_at=now, lease_expires_at=now + grace)
    db.add(leaf)
    db.flush()
    attempt = ModelAttempt(run_id=leaf.id, call_index=1, provider_name="test", model="test",
                           config_fingerprint="child-check", estimated_cost_usd=0.25)
    db.add(attempt)
    db.commit()
    run_ids = [run.id for run in (recent, legacy, expired, child, leaf)]
    submitted = []
    monkeypatch.setattr(agents, "_dispatch_queued", submitted.append)
    try:
        agents.recover_stuck(db, now=now)
        agents.recover_stuck(db, now=now)
        for run in (recent, legacy, expired, child, leaf):
            db.refresh(run)
        assert recent.status == "running"
        assert legacy.status == "failed" and legacy.error.startswith("Worker lease missing")
        assert expired.status == "failed" and expired.lease_owner is None and expired.lease_expires_at is None
        assert child.status == leaf.status == "cancelled"
        assert leaf.lease_owner is None and leaf.lease_expires_at is None
        assert all(run_id not in submitted for run_id in run_ids)
        db.refresh(attempt)
        assert (attempt.status, attempt.failure_category, attempt.estimated_cost_usd) == (
            "unknown", "parent_run_interrupted", 0.25,
        )
        audit = db.scalars(select(ActivityEvent.id).where(ActivityEvent.entity_type == "agent_run",
                                                        ActivityEvent.entity_id == expired.id,
                                                        ActivityEvent.type == "agent.run_failed")).all()
        assert len(audit) == 1
    finally:
        db.execute(delete(AgentRun).where(AgentRun.id.in_(run_ids)))
        db.commit()


def test_late_provider_error_after_user_cancellation_preserves_reservation(client, db, fake_llm, monkeypatch):
    fake_llm([])
    provider = db.scalar(select(Provider).where(Provider.name == "fake"))
    agent = Agent(name="Recovery test agent", slug="recovery-test-cancellation", provider_id=provider.id,
                  model=provider.default_model)
    db.add(agent)
    db.flush()
    run = AgentRun(agent_id=agent.id, input="Cancel while the provider is in flight")
    db.add(run)
    db.commit()
    calls = []

    def cancel_then_error(*args, before_request, **kwargs):
        with before_request():
            calls.append(1)
        with SessionLocal() as other:
            started = other.scalar(select(ModelAttempt).where(ModelAttempt.run_id == run.id))
            assert started.status == "started"
            started.estimated_cost_usd = 0.125
            other.commit()
            agents.cancel(other, other.get(AgentRun, run.id))
        raise providers.ProviderError("Late provider failure")

    monkeypatch.setattr(providers, "chat", cancel_then_error)
    try:
        result = agents.execute(db, run)
        attempt = db.scalar(select(ModelAttempt).where(ModelAttempt.run_id == run.id))
        assert calls == [1]
        assert result.status == "cancelled" and result.finished_at and result.output is None
        assert result.lease_owner is None and result.lease_expires_at is None
        assert result.tokens_in == result.tokens_out == result.cost_usd == 0
        assert (attempt.status, attempt.failure_category, attempt.estimated_cost_usd) == (
            "unknown", "agent_run_cancelled", 0.125,
        )
        assert [step["attempt_id"] for step in result.steps if step["type"] == "model_handoff"] == [attempt.id]
    finally:
        db.delete(agent)
        db.commit()


@pytest.mark.parametrize("pause_at", ["reservation", "transport"])
def test_emergency_stop_fences_first_provider_request(client, db, fake_llm, monkeypatch, pause_at):
    fake = fake_llm([{"text": "This response should never be generated"}])
    provider = db.scalar(select(Provider).where(Provider.name == "fake"))
    agent = Agent(name="Dispatch cutoff test", slug="recovery-test-dispatch", provider_id=provider.id,
                  model=provider.default_model)
    db.add(agent)
    db.flush()
    run = AgentRun(agent_id=agent.id, input="Stop before dispatch")
    db.add(run)
    db.commit()
    run_id = run.id
    paused, release = Event(), Event()
    original_commit = Session.commit

    def wait_for_stop():
        paused.set()
        assert release.wait(10)

    def pause_after_reservation(session):
        reservation = None
        if current_thread().name.startswith("test-dispatch") and not paused.is_set():
            reservation = next((row for row in session.identity_map.values()
                                if isinstance(row, ModelAttempt) and row.run_id == run_id and row.status == "started"), None)
        if reservation is not None:
            reservation.estimated_cost_usd = 0.125
        original_commit(session)
        if reservation is not None and pause_at == "reservation":
            wait_for_stop()

    def pause_inside_adapter(*args, **kwargs):
        wait_for_stop()
        return fake(*args, **kwargs)

    monkeypatch.setattr(Session, "commit", pause_after_reservation)
    if pause_at == "transport":
        monkeypatch.setitem(providers._ADAPTERS, "openai_compatible", pause_inside_adapter)
    try:
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="test-dispatch") as executor:
            worker = executor.submit(agents._execute_background, run_id)
            try:
                assert paused.wait(10)
                stopped = client.post("/api/system/emergency-stop")
                assert stopped.status_code == 200 and stopped.json()["stopped"] is True
                assert fake.calls == []
            finally:
                release.set()
                worker.result(timeout=10)
        db.refresh(run)
        attempt = db.scalar(select(ModelAttempt).where(ModelAttempt.run_id == run_id))
        audit = db.scalar(select(ActivityEvent).where(ActivityEvent.entity_type == "agent_run",
                                                      ActivityEvent.entity_id == run_id,
                                                      ActivityEvent.type == "agent.run_cancelled"))
        assert fake.calls == []
        assert run.status == "cancelled" and run.output is None
        assert run.lease_owner is None and run.lease_expires_at is None
        assert (attempt.status, attempt.failure_category, attempt.estimated_cost_usd) == (
            "unknown", "system_emergency_stop", 0.125,
        )
        assert not any(step["type"] == "model_handoff" for step in run.steps)
        assert audit.data["reason"] == "system_emergency_stop"
    finally:
        assert client.post("/api/system/resume-execution").json() == {"stopped": False}
        db.delete(agent)
        db.commit()


def test_agent_settings_snapshot_is_serialized_with_emergency_stop(client, monkeypatch):
    merged, release, stop_entered = Event(), Event(), Event()
    writer = local()
    previous = client.get("/api/settings").json()["agents"]["run_timeout_seconds"]
    original_get = settings_svc.get
    original_put = settings_svc.put

    def track_settings_write(db, key, value):
        writer.is_active = key == "agents"
        if writer.is_active and value.get("execution_stopped") is True:
            stop_entered.set()
        try:
            return original_put(db, key, value)
        finally:
            writer.is_active = False

    def pause_after_agent_settings_read(db, key):
        cfg = original_get(db, key)
        if key == "agents" and getattr(writer, "is_active", False):
            merged.set()
            assert release.wait(10)
        return cfg

    with monkeypatch.context() as patch:
        patch.setattr(settings_svc, "get", pause_after_agent_settings_read)
        patch.setattr(settings_svc, "put", track_settings_write)
        try:
            with ThreadPoolExecutor(max_workers=2) as executor:
                request = executor.submit(client.put, "/api/settings/agents", json={"run_timeout_seconds": previous})
                try:
                    assert merged.wait(10)
                    with SessionLocal() as observer:
                        assert observer.scalar(text("SELECT pg_try_advisory_xact_lock(:key)"),
                                               {"key": settings_svc.AGENT_EXECUTION_LOCK_KEY}) is False
                    stop = executor.submit(client.post, "/api/system/emergency-stop")
                    assert stop_entered.wait(10) and not stop.done()
                finally:
                    release.set()
                    assert request.result(timeout=10).status_code == 200
                assert stop.result(timeout=10).json()["stopped"] is True
                assert client.get("/api/system/status").json()["emergency_stop"] is True
        finally:
            assert client.post("/api/system/resume-execution").json() == {"stopped": False}


def test_agent_settings_write_preserves_stop_with_a_cached_snapshot(client, db):
    previous = client.get("/api/settings").json()["agents"]["run_timeout_seconds"]
    settings_svc.put(db, "agents", {"run_timeout_seconds": previous})
    db.commit()
    stale = db.get(Setting, "agents")
    assert stale.value["execution_stopped"] is False
    try:
        assert client.post("/api/system/emergency-stop").json()["stopped"] is True
        merged = settings_svc.put(db, "agents", {"run_timeout_seconds": previous})
        db.commit()
        assert merged["execution_stopped"] is True
        assert client.get("/api/system/status").json()["emergency_stop"] is True
    finally:
        assert client.post("/api/system/resume-execution").json() == {"stopped": False}


def test_recovery_supervisor_retries_after_failure_and_respects_shutdown(monkeypatch):
    monkeypatch.setattr(agents, "_recovery_error", False)
    monkeypatch.setattr(agents, "_recovery_tick", None)
    monkeypatch.setattr(agents, "RECOVERY_SECONDS", 0)
    observations = []

    async def supervise():
        loop = asyncio.get_running_loop()
        stop = asyncio.Event()

        def recover(db):
            observations.append((agents._recovery_error, agents._recovery_tick))
            if len(observations) == 1:
                raise RuntimeError("Temporary recovery failure")
            loop.call_soon_threadsafe(stop.set)

        monkeypatch.setattr(agents, "recover_stuck", recover)
        await asyncio.wait_for(agents.recovery_loop(stop), timeout=5)

    asyncio.run(supervise())
    assert observations == [(False, None), (True, None)]
    assert agents._recovery_tick is not None and agents._recovery_error is False


def test_authenticated_worker_health_reports_supervisor_and_expired_leases(client, db, monkeypatch):
    assert client.get("/api/system/status", headers={"Authorization": ""}).status_code == 401

    # Prevent the running app's supervisor from reconciling the fixture during this check.
    monkeypatch.setattr(agents, "_recovery_tick_once", lambda: None)
    now = agents._db_now(db)
    agent = db.scalar(select(Agent).where(Agent.slug == "research"))
    expired = AgentRun(agent_id=agent.id, input="Unreconciled lease", status="running", lease_owner="test",
                       started_at=now - timedelta(seconds=60), lease_expires_at=now)
    monkeypatch.setattr(agents, "_recovery_error", True)
    db.add(expired)
    db.commit()
    try:
        response = client.get("/api/system/status")
        assert response.status_code == 200
        workers = response.json()["agent_workers"]
        assert workers["recoverable"] >= 1
        assert workers["running"] > workers["live_leases"]
        assert workers["supervisor"]["state"] == "error"
        diagnostics = client.get("/api/system/diagnostics")
        check = next(item for item in diagnostics.json()["checks"] if item["key"] == "agents")
        assert check["status"] == "error" and "awaiting recovery" in check["detail"]
    finally:
        db.delete(expired)
        db.commit()
