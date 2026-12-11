from concurrent.futures import ThreadPoolExecutor
from threading import Event, current_thread

from sqlalchemy import select
from sqlalchemy.orm import Session

from nexus.models import Agent, AgentRun, ModelAttempt
from nexus.services import agents


def test_stop_between_reservation_commit_and_provider_dispatch(client, db, fake_llm, monkeypatch):
    fake = fake_llm([{"text": "QA provider result"}])
    agent = db.scalar(select(Agent).where(Agent.slug == "research"))
    run = AgentRun(agent_id=agent.id, input="QA dispatch boundary probe")
    db.add(run)
    db.commit()
    run_id = run.id
    reserved, release = Event(), Event()
    original_commit = Session.commit

    def pause_after_reservation(session):
        reservation = current_thread().name.startswith("qa-reservation") and any(
            isinstance(row, ModelAttempt) and row.run_id == run_id and row.status == "started"
            for row in session.identity_map.values()
        )
        result = original_commit(session)
        if reservation and not reserved.is_set():
            reserved.set()
            assert release.wait(10)
        return result

    monkeypatch.setattr(Session, "commit", pause_after_reservation)
    try:
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="qa-reservation") as executor:
            finished = executor.submit(agents._execute_background, run_id)
            try:
                assert reserved.wait(10)
                assert fake.calls == []
                stopped = client.post("/api/system/emergency-stop")
                assert stopped.status_code == 200 and stopped.json()["stopped"] is True
                db.refresh(run)
                assert run.status == "cancelled"
                assert fake.calls == []
            finally:
                release.set()
                finished.result(timeout=10)
        db.refresh(run)
        attempt = db.scalar(select(ModelAttempt).where(ModelAttempt.run_id == run_id))
        assert run.output is None
        assert attempt.status == "unknown"
        assert fake.calls == [], "provider first invoked after emergency stop returned"
    finally:
        assert client.post("/api/system/resume-execution").json() == {"stopped": False}
