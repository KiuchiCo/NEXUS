from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import pytest
from sqlalchemy import select

from nexus.db import SessionLocal
from nexus.models import Agent, AgentRun, ModelAttempt, Provider
from nexus.services import agents, providers


@pytest.mark.parametrize("kind", ["openai_compatible", "google", "anthropic"])
@pytest.mark.parametrize("end_at", ["before_header", "after_request"])
def test_worker_wire_boundary(client, db, monkeypatch, kind, end_at):
    at_header, request_arrived, release = Event(), Event(), Event()
    requests = []
    original_trace = providers._RequestFence.trace

    def trace(fence, name, info):
        if end_at == "before_header" and name == "http11.send_request_headers.started":
            at_header.set()
            assert release.wait(10)
        return original_trace(fence, name, info)

    class ProviderEndpoint(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            requests.append(self.path)
            request_arrived.set()
            assert release.wait(10)
            self.send_error(503, "QA upstream failure")

    monkeypatch.setattr(providers, "_key", lambda provider: "qa-synthetic-key")
    monkeypatch.setattr(providers._RequestFence, "trace", trace)
    monkeypatch.setattr(agents, "HEARTBEAT_SECONDS", 60)

    with ThreadingHTTPServer(("127.0.0.1", 0), ProviderEndpoint) as server:
        serving = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        serving.start()
        try:
            provider = Provider(name=f"qa-{kind}-{end_at}", kind=kind,
                                base_url=f"http://127.0.0.1:{server.server_port}",
                                enabled=True, is_local=True, default_model="qa-model")
            db.add(provider)
            db.flush()
            agent = Agent(name=f"QA {kind} {end_at}", slug=f"qa-{kind}-{end_at}", provider_id=provider.id, model="qa-model")
            db.add(agent)
            db.flush()
            run = AgentRun(agent_id=agent.id, input="QA admission probe", timeout_seconds=30)
            db.add(run)
            db.commit()
            provider_id, run_id = provider.id, run.id
            monkeypatch.setattr(providers, "route",
                                lambda session, *_: (session.get(Provider, provider_id), "qa-model"))
            with ThreadPoolExecutor(max_workers=1) as pool:
                worker = pool.submit(agents._execute_background, run_id)
                try:
                    if end_at == "before_header":
                        assert at_header.wait(10)
                        assert client.post("/api/system/emergency-stop").json()["stopped"] is True
                        expected_status, expected_reason, expected_count = "cancelled", "system_emergency_stop", 0
                    else:
                        assert request_arrived.wait(10)
                        db.refresh(run)
                        deadline = run.started_at + timedelta(seconds=run.timeout_seconds)
                        with SessionLocal() as supervisor:
                            assert not agents.heartbeat_once(supervisor, run_id, run.lease_owner, now=deadline)
                        expected_status, expected_reason, expected_count = "timed_out", "agent_run_timeout", 1
                finally:
                    release.set()
                    worker.result(timeout=10)
            db.refresh(run)
            attempts = db.scalars(select(ModelAttempt).where(ModelAttempt.run_id == run_id)).all()
            assert len(requests) == expected_count
            assert [step["attempt_id"] for step in run.steps if step["type"] == "model_handoff"] == (
                [attempts[0].id] if expected_count else []
            )
            assert (run.status, run.output, run.lease_owner) == (expected_status, None, None)
            assert [(attempt.status, attempt.failure_category) for attempt in attempts] == [("unknown", expected_reason)]
        finally:
            release.set()
            if end_at == "before_header":
                assert client.post("/api/system/resume-execution").json()["stopped"] is False
            server.shutdown()
            serving.join(timeout=5)
