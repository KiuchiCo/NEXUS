"""Memory dedupe/extraction, bulk + linking, insights, access tokens + MCP scopes, Graphify bridge, workflow actions."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from nexus.models import Memory, MemorySource
from nexus.services import extraction, memory


def test_agent_duplicate_reinforces_instead_of_duplicating(db):
    data = {"title": "Deploy window", "content": "Production deploys happen on Thursdays after 14:00 UTC.", "confidence": 0.7}
    a = memory.create(db, dict(data), actor="agent:research", sources=[{"source_type": "agent", "detail": "run 1"}])
    db.commit()
    before = a.confidence
    b = memory.create(db, dict(data), actor="agent:memory", sources=[{"source_type": "agent", "detail": "run 2"}])
    db.commit()
    assert b.id == a.id and getattr(b, "deduplicated", False)
    assert b.confidence > before
    assert len(list(db.scalars(select(MemorySource).where(MemorySource.memory_id == a.id)))) == 2


def test_user_create_reports_possible_duplicates(client):
    body = {"title": "Coffee machine", "content": "The office coffee machine is on the third floor next to the library."}
    client.post("/api/memory", json=body)
    r = client.post("/api/memory", json=body).json()
    assert r["possible_duplicates"] and r["possible_duplicates"][0]["similarity"] > 0.9
    assert client.get("/api/memory/similar", params={"text": body["content"]}).json()


def test_extraction_parse_is_defensive():
    assert extraction.parse("no json here") == []
    assert extraction.parse("[{bad json") == []
    out = extraction.parse('Sure! [{"title":"x","content":"too short"},{"title":"Prefers tea","content":"The owner prefers green tea in the afternoon.","type":"preference","importance":9}]')
    assert len(out) == 1 and out[0]["type"] == "preference" and out[0]["importance"] == 5


def test_extraction_creates_reviewable_deduplicated_memories(db, fake_llm):
    payload = '[{"title": "Staging URL", "content": "The staging environment lives at staging.internal and resets nightly.", "type": "fact", "category": "technical"}]'
    fake_llm([{"text": payload}, {"text": payload}])
    first = extraction.extract(db, "chat transcript", source={"source_type": "conversation", "source_id": None, "detail": "test"})
    db.commit()
    assert first[0]["status"] == "proposed"
    second = extraction.extract(db, "chat transcript again", source={"source_type": "conversation", "detail": "test 2"})
    db.commit()
    assert second[0]["id"] == first[0]["id"] and second[0]["deduplicated"]
    assert db.get(Memory, first[0]["id"]).category == "technical"


def test_bulk_categorise_archive_and_categories(client):
    ids = [client.post("/api/memory", json={"title": f"Bulk {i}", "content": f"Bulk content number {i} about gardening"}).json()["id"] for i in range(3)]
    assert client.post("/api/memory/bulk", json={"ids": ids, "action": "categorise", "value": "Gardening"}).json()["updated"] == 3
    assert {m["category"] for m in client.get("/api/memory", params={"category": "gardening"}).json()["items"]} == {"gardening"}
    assert "gardening" in client.get("/api/memory/stats").json()["categories"]
    client.post("/api/memory/bulk", json={"ids": ids, "action": "archive"})
    assert client.get("/api/memory", params={"category": "gardening"}).json()["total"] == 0
    assert client.post("/api/memory/bulk", json={"ids": ids, "action": "explode"}).status_code == 422


def test_link_memory_to_decision_and_see_it_from_both_sides(client):
    m = client.post("/api/memory", json={"title": "Latency budget", "content": "Search must answer within 300ms."}).json()
    d = client.post("/api/decisions", json={"title": "Cache search results", "decision": "Add a 60s result cache"}).json()
    assert client.post("/api/graph/link-records", json={"source_type": "memory", "source_id": m["id"], "target_type": "decision",
                                                        "target_id": d["id"], "rel": "SUPPORTS"}).status_code == 200
    rel = client.get(f"/api/decisions/{d['id']}").json()["related"]
    assert any(r["rel"] == "SUPPORTS" and r["node"]["ref_id"] == m["id"] for r in rel)
    assert client.post("/api/graph/link-records", json={"source_type": "decision", "source_id": d["id"], "target_type": "task", "target_id": 999999}).status_code == 404


def test_insights_are_grounded(client):
    p = client.post("/api/projects", json={"name": "Stalled project"}).json()
    past = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    t = client.post("/api/tasks", json={"title": "Late thing", "due_date": past}).json()
    ins = client.get("/api/intelligence/insights").json()
    overdue = next(i for i in ins if "overdue" in i["title"])
    assert any(r["ref_type"] == "task" and r["ref_id"] == t["id"] for r in overdue["refs"])
    assert any(i["kind"] == "missing" and any(r["ref_id"] == p["id"] for r in i["refs"]) for i in ins)


def test_task_statuses_priorities_and_sort(client):
    a = client.post("/api/tasks", json={"title": "Low thing", "priority": "low", "status": "backlog"}).json()
    b = client.post("/api/tasks", json={"title": "Critical thing", "priority": "critical"}).json()
    assert a["status"] == "backlog"
    assert client.patch(f"/api/tasks/{a['id']}", json={"status": "cancelled"}).json()["status"] == "cancelled"
    items = client.get("/api/tasks", params={"sort": "priority", "limit": 200}).json()["items"]
    assert [t["id"] for t in items].index(b["id"]) < [t["id"] for t in items].index(a["id"])


def test_tokens_and_mcp_scope_enforcement(client, db):
    import nexus.mcp_server as srv
    from nexus.api.tokens import verify
    r = client.post("/api/tokens", json={"name": "ext", "scopes": ["memory:read"]}).json()
    assert r["token"].startswith("nxs_") and "connect_command" in r
    assert "token" not in client.get("/api/tokens").json()[0] or client.get("/api/tokens").json()[0].get("token") is None
    tok = verify(db, r["token"])
    assert tok and tok.scopes == ["memory:read"]
    srv._TOKEN.update(name=tok.name, raw=r["token"])
    client.post("/api/memory", json={"title": "MCP visible", "content": "Searchable from external agents via MCP."})
    assert isinstance(srv.search_memory("external agents MCP"), list)
    with pytest.raises(PermissionError):
        srv.create_task("should fail")
    assert client.post("/api/tokens", json={"name": "bad", "scopes": ["root"]}).status_code == 400
    client.delete(f"/api/tokens/{tok.id}")
    db.expire_all()
    assert verify(db, r["token"]) is None
    with pytest.raises(PermissionError, match="revoked"):  # a running MCP server loses access at once
        srv.search_memory("anything")
    tools = [t.name for t in asyncio.run(srv.server.list_tools())]
    assert {"search_memory", "create_memory", "project_context", "codebase_query"} <= set(tools)


def test_graphify_bridge(client):
    st = client.get("/api/system/graphify").json()
    assert {"available", "nodes", "edges", "stale", "changed_files", "git_hooks"} <= set(st)
    cb = client.get("/api/graph/codebase", params={"kinds": "file", "limit": 20}).json()
    if st["graph_exists"]:
        assert cb["nodes"] and all(n["kind"] == "file" for n in cb["nodes"])
        assert client.get("/api/graph/codebase/node", params={"id": cb["nodes"][0]["id"]}).status_code == 200
    assert client.get("/api/graph/codebase/node", params={"id": "does-not-exist"}).status_code == 404


def test_workflow_update_project_action(client):
    p = client.post("/api/projects", json={"name": "WF target", "status": "planning"}).json()
    wf = client.post("/api/workflows", json={"name": "Activate", "actions": [
        {"type": "update_project", "params": {"project_id": p["id"], "status": "active", "note": "Kicked off by {{summary}}"}}]}).json()
    run = client.post(f"/api/workflows/{wf['id']}/run").json()
    assert run["status"] == "completed"
    got = client.get(f"/api/projects/{p['id']}").json()
    assert got["status"] == "active" and "Kicked off" in got["notes"]


def test_dashboard_agent_activity(client):
    d = client.get("/api/system/dashboard").json()
    slugs = {a["slug"] for a in d["agents"]}
    assert {"orchestrator", "coding", "planning", "data", "integration"} <= slugs
    assert all(len(a["spark"]) == 12 for a in d["agents"])


def test_failing_workflow_action_is_recorded_and_keeps_earlier_actions(client):
    wf = client.post("/api/workflows", json={"name": "Half broken", "actions": [
        {"type": "create_task", "params": {"title": "Survives the failure"}},
        {"type": "run_agent", "params": {"agent": "no-such-agent", "prompt": "x"}}]}).json()
    run = client.post(f"/api/workflows/{wf['id']}/run").json()
    assert run["status"] == "failed" and "no-such-agent" in run["error"]
    assert client.get(f"/api/workflows/{wf['id']}").json()["runs"][0]["status"] == "failed"
    assert any(t["title"] == "Survives the failure" for t in client.get("/api/tasks", params={"limit": 200}).json()["items"])


def test_agent_events_cannot_loop_workflows(db):
    from nexus.models import Workflow, WorkflowRun
    from nexus.services import workflows
    wf = Workflow(name="loop", trigger={"type": "event", "event": "agent.run_completed"}, actions=[{"type": "notify", "params": {}}],
                  last_run_at=datetime.now(timezone.utc))
    db.add(wf)
    db.commit()
    workflows._event_worker({"type": "agent.run_completed", "actor": "agent:research", "summary": "done"})
    db.expire_all()
    assert not list(db.scalars(select(WorkflowRun).where(WorkflowRun.workflow_id == wf.id)))
    wf.enabled = False
    db.commit()


def test_settings_reject_wrong_types(client):
    assert client.put("/api/settings/retrieval", json={"limit": ""}).status_code == 400
    assert client.put("/api/settings/retrieval", json={"limit": 5.5}).status_code == 400
    assert client.put("/api/settings/retrieval", json={"min_similarity": 1}).status_code == 200
    client.put("/api/settings/retrieval", json={"min_similarity": 0.5})
    assert client.put("/api/settings/memory", json={"auto_extract": "yes"}).status_code == 400
    assert client.put("/api/settings/routing", json={"default_provider_id": None}).status_code == 200
    assert client.get("/api/search", params={"q": "anything"}).status_code == 200


def test_stop_during_model_call_wins(db, fake_llm, monkeypatch):
    from nexus.models import Agent, AgentRun
    from nexus.services import agents
    a = db.scalar(select(Agent).where(Agent.slug == "analyst"))
    run = AgentRun(agent_id=a.id, input="slow question")
    db.add(run)
    db.commit()

    def stop_then_answer(*_args, **_kwargs):  # the user presses Stop while the model is thinking
        db.query(AgentRun).filter(AgentRun.id == run.id).update({"status": "cancelled"})
        return {"text": "late answer", "tool_calls": [], "raw": None, "raw_kind": None, "usage": {"in": 1, "out": 1}}
    from nexus.services import providers
    monkeypatch.setitem(providers._ADAPTERS, "openai_compatible", stop_then_answer)
    out = agents.execute(db, run)
    assert out.status == "cancelled" and out.output is None


def test_extraction_uses_the_runs_own_provider(db, fake_llm, monkeypatch):
    from nexus.models import Agent
    from nexus.services import providers
    seen = {}
    real_route = providers.route
    def spy(db_, agent, text):
        seen["agent"] = agent
        return real_route(db_, agent, text)
    monkeypatch.setattr(providers, "route", spy)
    fake_llm([{"text": "[]"}])
    local_agent = db.scalar(select(Agent).where(Agent.slug == "data"))
    extraction.extract(db, "text", source={"source_type": "agent", "detail": "t"}, agent=local_agent)
    assert seen["agent"] is local_agent
