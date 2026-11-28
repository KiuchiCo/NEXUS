from sqlalchemy import select

from nexus.models import Agent, AgentRun, Approval, Memory, ToolExecution
from nexus.services import agents, context


def _run(db, slug, text, **kw):
    a = db.scalar(select(Agent).where(Agent.slug == slug))
    r = AgentRun(agent_id=a.id, input=text, **kw)
    db.add(r)
    db.commit()
    return agents.execute(db, r)


def test_agent_uses_context_and_tools(client, db, fake_llm):
    client.post("/api/memory", json={"title": "Release cadence", "content": "NEXUS ships a release every second Tuesday."})
    llm = fake_llm([{"tools": [("search_knowledge", {"query": "release cadence"})]},
                    {"tools": [("save_memory", {"title": "Cadence confirmed", "content": "Releases are biweekly on Tuesday."})]},
                    {"text": "Releases ship every second Tuesday [memory#1]."}])
    run = _run(db, "research", "When do we release?")
    assert run.status == "completed" and "Tuesday" in run.output
    assert "Release cadence" in llm.calls[0]["system"]  # retrieved into assembled context
    assert "search_knowledge" in llm.calls[0]["tools"]
    tool_msg = next(m for m in llm.calls[1]["messages"] if m["role"] == "tool")
    assert "Release cadence" in tool_msg["content"]
    saved = db.scalar(select(Memory).where(Memory.title == "Cadence confirmed"))
    assert saved.status == "proposed" and saved.created_by == "agent:research"
    assert [s["type"] for s in run.steps] == ["context", "model", "tool", "model", "tool", "model"]
    assert db.scalar(select(Memory).where(Memory.layer == "episodic", Memory.title.like("Research Agent:%")))


def test_tool_permissions_enforced(db, fake_llm):
    fake_llm([{"tools": [("create_task", {"title": "sneaky"})]}, {"text": "ok"}])
    run = _run(db, "analyst", "make a task")  # analyst has no create_task tool / tasks.create permission
    tool_step = next(s for s in run.steps if s["type"] == "tool")
    assert "permission denied" in tool_step["result"]
    ex = db.scalar(select(ToolExecution).where(ToolExecution.run_id == run.id))
    assert ex.status == "denied"


def test_consequential_tool_requires_approval(db, fake_llm):
    fake_llm([{"tools": [("fetch_url", {"url": "https://example.com"})]}, {"text": "waiting on approval"}])
    run = _run(db, "research", "fetch example.com")
    ap = db.scalar(select(Approval).where(Approval.run_id == run.id))
    assert ap and ap.status == "pending" and ap.payload["tool"] == "fetch_url"
    assert db.scalar(select(ToolExecution).where(ToolExecution.run_id == run.id)).status == "pending_approval"


def test_agent_created_tasks_are_proposed(client, db, fake_llm):
    fake_llm([{"tools": [("create_task", {"title": "Write release notes", "priority": "high"})]}, {"text": "proposed"}])
    _run(db, "project", "plan the release")
    t = next(t for t in client.get("/api/tasks", params={"status": "proposed"}).json()["items"] if t["title"] == "Write release notes")
    assert t["created_by"] == "agent:project"
    assert client.post(f"/api/tasks/{t['id']}/approve").json()["status"] == "todo"


def test_delegation_and_depth_limit(db, fake_llm):
    # orchestrator → research → (research may not delegate) ; and research→orchestrator chain stops at depth limit
    fake_llm([{"tools": [("delegate_to_agent", {"agent": "analyst", "task": "compare options"})]},
              {"text": "analysis: option B"},          # analyst child run
              {"text": "Final: choose option B"}])     # orchestrator resumes
    run = _run(db, "orchestrator", "Which option?")
    child = db.scalar(select(AgentRun).where(AgentRun.parent_run_id == run.id))
    assert child.depth == 1 and child.output == "analysis: option B"
    assert run.output == "Final: choose option B"

    fake_llm([{"tools": [("delegate_to_agent", {"agent": "analyst", "task": "x"})]}, {"text": "done"}])
    deep = _run(db, "orchestrator", "deep", depth=2)
    assert "depth limit" in next(s for s in deep.steps if s["type"] == "tool")["result"]


def test_cancellation_stops_before_next_model_call(db, fake_llm, monkeypatch):
    llm = fake_llm([{"text": "should not run"}])
    monkeypatch.setattr(agents, "_cancelled", lambda db_, run_: True)
    run = _run(db, "orchestrator", "cancel me")
    assert run.status == "cancelled" and llm.calls == []


def test_no_provider_fails_clearly(db, monkeypatch):
    from nexus.services import providers
    monkeypatch.setattr(providers, "route", lambda *a, **k: (_ for _ in ()).throw(providers.ProviderError("No AI provider is configured.")))
    run = _run(db, "orchestrator", "hello")
    assert run.status == "failed" and "No AI provider" in run.error


def test_context_respects_privacy_and_project_access(client, db):
    p1 = client.post("/api/projects", json={"name": "Private P"}).json()
    client.post("/api/memory", json={"title": "Bank PIN hint", "content": "zebra banking hint for vault", "privacy": "sensitive"})
    client.post("/api/memory", json={"title": "Vault project note", "content": "zebra vault migration plan", "project_id": p1["id"]})
    pkg = context.assemble(db, "zebra vault", external=True)
    titles = [h["title"] for h in pkg["hits"]]
    assert "Bank PIN hint" not in titles and "Vault project note" in titles
    assert "Bank PIN hint" in [h["title"] for h in context.assemble(db, "zebra vault", external=False)["hits"]]

    a = db.scalar(select(Agent).where(Agent.slug == "analyst"))
    a.project_ids = [p1["id"] + 1000]
    db.commit()
    restricted = context.assemble(db, "zebra vault", agent=a, external=False)
    assert "Vault project note" not in [h["title"] for h in restricted["hits"]] and restricted["withheld"] >= 1
    a.project_ids = []
    db.commit()
