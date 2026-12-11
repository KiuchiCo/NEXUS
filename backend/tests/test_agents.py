from threading import Event, Thread

from sqlalchemy import select

from nexus.models import Agent, AgentRun, Approval, Memory, Provider, ToolExecution
from nexus.services import agents, context, providers, settings_svc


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
    assert [s["type"] for s in run.steps if s["type"] not in ("usage", "model_handoff")] == [
        "context", "model", "tool", "model", "tool", "model",
    ]
    assert len({s["attempt_id"] for s in run.steps if s["type"] == "model_handoff"}) == len(llm.calls)
    assert len([s for s in run.steps if s["type"] == "usage"]) == 3
    assert db.scalar(select(Memory).where(Memory.layer == "episodic", Memory.title.like("E.D.I.T.H.:%")))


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


def test_custom_agent_requires_isolated_lifecycle_before_activation(client, db, fake_llm, monkeypatch):
    from nexus.models import Memory

    llm = fake_llm([{"text": "Mission: analyse plans. Limitation: cannot verify live data."}])
    monkeypatch.setattr(agents._pool, "submit", lambda fn, *args, **kwargs: fn(*args, **kwargs))
    client.post("/api/memory", json={"title": "Lifecycle private fact", "content": "smoke test must not see this"})
    made = client.post("/api/agents", json={"name": "Lifecycle Analyst", "role": "Analyst",
        "description": "Analyse plans", "instructions": "Use evidence and state limits.",
        "permissions": ["memory.read"], "memory_layers": ["semantic"]})
    assert made.status_code == 200
    agent = made.json()
    assert agent["lifecycle_state"] == "proposed" and agent["status"] == "paused"
    assert agent["tools"] == [] and agent["project_ids"] == []
    assert client.post(f"/api/agents/{agent['id']}/run", json={"input": "Run now"}).status_code == 400

    configured = client.patch(f"/api/agents/{agent['id']}", json={"reporting_format": "narrative"}).json()
    assert configured["lifecycle_state"] == "configured" and configured["version"] == 2
    assert client.post(f"/api/agents/{agent['id']}/lifecycle/validate").json()["lifecycle_state"] == "validated"
    before_episodes = db.query(Memory).filter(Memory.layer == "episodic").count()
    test_run = client.post(f"/api/agents/{agent['id']}/lifecycle/test").json()
    assert test_run["execution_mode"] == "test"
    finished = client.get(f"/api/agents/runs/{test_run['id']}").json()
    assert finished["status"] == "completed" and finished["execution_mode"] == "test"
    assert llm.calls[-1]["tools"] == []
    assert "smoke test must not see this" not in llm.calls[-1]["system"]
    assert db.query(Memory).filter(Memory.layer == "episodic").count() == before_episodes
    assert client.get(f"/api/agents/{agent['id']}").json()["lifecycle_state"] == "tested"
    assert client.post(f"/api/agents/{agent['id']}/lifecycle/approve").json()["lifecycle_state"] == "approved"
    activated = client.post(f"/api/agents/{agent['id']}/lifecycle/activate").json()
    assert activated["lifecycle_state"] == "active" and activated["status"] == "active"

    revised = client.patch(f"/api/agents/{agent['id']}", json={"instructions": "Use newer evidence and state limits."}).json()
    assert revised["lifecycle_state"] == "configured" and revised["status"] == "paused"
    assert revised["lifecycle_approved_version"] is None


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


def test_concurrent_calls_reserve_global_budget_before_provider_dispatch(db, fake_llm, monkeypatch):
    from nexus.db import SessionLocal
    fake_llm([])  # installs the dedicated test provider
    previous_routing = settings_svc.get(db, "routing")
    provider = db.scalar(select(Provider).where(Provider.name == "fake"))
    agent = db.scalar(select(Agent).where(Agent.slug == "research"))
    agent.provider_id = None
    agent.model = None
    db.commit()
    settings_svc.put(db, "routing", {
        "default_provider_id": provider.id,
        "easy_model": provider.default_model,
        "standard_model": provider.default_model,
        "complex_model": provider.default_model,
        "max_output_tokens": 10,
        "model_prices": {f"{provider.id}:{provider.default_model}": {
            "input_usd_per_million": 0, "output_usd_per_million": 1,
        }},
        "per_run_budget_usd": None, "per_task_budget_usd": None,
        "per_agent_daily_budget_usd": None, "global_daily_budget_usd": 0.000015,
        "global_monthly_budget_usd": None,
    })
    db.commit()

    entered_provider, release_provider = Event(), Event()
    calls = []

    def slow_provider(*args, **kwargs):
        calls.append(1)
        entered_provider.set()
        assert release_provider.wait(10), "test did not release the in-flight provider call"
        return {"text": "done", "tool_calls": [], "raw": None, "raw_kind": None,
                "usage": {"in": 0, "out": 5}}

    monkeypatch.setitem(providers._ADAPTERS, "openai_compatible", slow_provider)
    runs = [AgentRun(agent_id=agent.id, input=f"request {i}") for i in range(2)]
    db.add_all(runs)
    db.commit()
    ids = [run.id for run in runs]
    errors = []

    def first_run():
        try:
            with SessionLocal() as worker_db:
                agents.execute(worker_db, worker_db.get(AgentRun, ids[0]))
        except Exception as exc:
            errors.append(exc)

    worker = Thread(target=first_run)
    worker.start()
    try:
        assert entered_provider.wait(5), "first model request did not start"
        second = agents.execute(db, db.get(AgentRun, ids[1]))
        assert second.status == "failed" and "budget would be exceeded" in second.error
        assert len(calls) == 1  # the second run was rejected while call one held its reservation
    finally:
        release_provider.set()
        worker.join(10)
    assert not worker.is_alive() and not errors
    first = db.get(AgentRun, ids[0])
    db.refresh(first)
    assert first.status == "completed"
    settings_svc.put(db, "routing", previous_routing)
    db.commit()


def test_context_respects_privacy_and_project_access(client, db):
    p1 = client.post("/api/projects", json={"name": "Private P"}).json()
    client.post("/api/memory", json={"title": "Bank PIN hint", "content": "zebra banking hint for vault", "privacy": "sensitive"})
    client.post("/api/memory", json={"title": "Vault project note", "content": "zebra vault migration plan", "project_id": p1["id"]})
    pkg = context.assemble(db, "zebra vault", external=True)
    titles = [h["title"] for h in pkg["hits"]]
    assert "Bank PIN hint" not in titles and "Vault project note" in titles
    a = db.scalar(select(Agent).where(Agent.slug == "analyst"))
    assert "Bank PIN hint" not in [h["title"] for h in context.assemble(db, "zebra vault", agent=a, external=False)["hits"]]
    a.config = {**a.config, "privacy": {"sensitive_data": True}}
    db.commit()
    assert "Bank PIN hint" in [h["title"] for h in context.assemble(db, "zebra vault", agent=a, external=False)["hits"]]
    assert "Bank PIN hint" not in [h["title"] for h in context.assemble(db, "zebra vault", agent=a, external=True)["hits"]]
    from nexus.services import settings_svc
    settings_svc.put(db, "privacy", {"send_sensitive_to_external": True})
    db.commit()
    assert "Bank PIN hint" in [h["title"] for h in context.assemble(db, "zebra vault", agent=a, external=True)["hits"]]

    a.project_ids = [p1["id"] + 1000]
    db.commit()
    restricted = context.assemble(db, "zebra vault", agent=a, external=False)
    assert "Vault project note" not in [h["title"] for h in restricted["hits"]] and restricted["withheld"] >= 1
    a.project_ids = []
    db.commit()
