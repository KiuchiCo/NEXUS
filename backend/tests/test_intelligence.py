"""Intelligence hub, Action Centre, briefings, planner, task/decision intelligence, memory import, diagnostics.
Model calls use the scripted FakeLLM (mock, not a live provider)."""
import json
from datetime import datetime, timedelta, timezone

from nexus.services import providers


def iso(days: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def _project(client, name):
    return client.post("/api/projects", json={"name": name}).json()["id"]


def test_action_centre_ranks_dismisses_snoozes_and_restores(client):
    pid = _project(client, "Actions project")
    t = client.post("/api/tasks", json={"title": "Overdue thing", "due_date": iso(-2), "priority": "high", "project_id": pid}).json()
    items = client.get("/api/intelligence/actions", params={"project_id": pid}).json()
    key = f"task:overdue:{t['id']}"
    hit = next(a for a in items if a["key"] == key)
    assert hit["kind"] == "deadline" and hit["priority"] >= 80 and "Overdue by 2" in hit["reason"]
    assert client.post("/api/intelligence/actions/state", params={"key": key}, json={"state": "snoozed"}).status_code == 400
    client.post("/api/intelligence/actions/state", params={"key": key}, json={"state": "snoozed", "hours": 2})
    assert key not in {a["key"] for a in client.get("/api/intelligence/actions", params={"project_id": pid}).json()}
    client.post("/api/intelligence/actions/state", params={"key": key}, json={"state": "active"})
    assert key in {a["key"] for a in client.get("/api/intelligence/actions", params={"project_id": pid}).json()}
    client.post("/api/intelligence/actions/state", params={"key": key}, json={"state": "dismissed"})
    assert key not in {a["key"] for a in client.get("/api/intelligence/actions", params={"project_id": pid}).json()}


def test_dependencies_block_and_show_as_waiting(client):
    pid = _project(client, "Deps project")
    a = client.post("/api/tasks", json={"title": "Foundation", "project_id": pid}).json()
    later = client.post("/api/tasks", json={"title": "Roof", "project_id": pid, "depends_on": [a["id"]], "due_date": iso(30)}).json()
    b = client.post("/api/tasks", json={"title": "Walls", "project_id": pid, "depends_on": [a["id"]], "due_date": iso(2)}).json()
    listed = {t["id"]: t for t in client.get("/api/tasks", params={"project_id": pid}).json()["items"]}
    assert listed[b["id"]]["waiting_on"] == [a["id"]] and listed[a["id"]]["waiting_on"] == []
    acts = client.get("/api/intelligence/actions", params={"project_id": pid}).json()
    assert any(x["key"] == f"task:waiting:{b['id']}" and "Foundation" in x["reason"] and "Due" in x["reason"] for x in acts)
    assert not any(x["ref"] and x["ref"]["ref_id"] == later["id"] for x in acts)  # waiting, but not due soon: not an action
    assert sorted(x["id"] for x in client.get(f"/api/tasks/{a['id']}").json()["blocks"]) == sorted([b["id"], later["id"]])
    agent_id = client.get("/api/agents").json()[0]["id"]
    r = client.post(f"/api/tasks/{b['id']}/run", json={"agent_id": agent_id})
    assert r.status_code == 400 and "waiting on" in r.json()["detail"]
    client.post(f"/api/tasks/{a['id']}/verify", json={"outcome": "passed", "evidence": "Foundation deliverable reviewed against the dependency acceptance conditions."})
    assert all(t["waiting_on"] == [] for t in client.get("/api/tasks", params={"project_id": pid}).json()["items"])


def test_project_health_is_explained_by_signals(client):
    pid = _project(client, "Health project")
    assert client.get(f"/api/projects/{pid}").json()["health"]["status"] == "not_started"
    client.post("/api/tasks", json={"title": "On time", "project_id": pid, "due_date": iso(5)})
    assert client.get(f"/api/projects/{pid}").json()["health"]["status"] == "on_track"
    client.post("/api/tasks", json={"title": "Late", "project_id": pid, "due_date": iso(-1)})
    h = client.get(f"/api/projects/{pid}").json()["health"]
    assert h["status"] == "at_risk" and h["counts"]["overdue"] == 1
    assert next(s for s in h["signals"] if s["label"] == "Deadlines") == {"label": "Deadlines", "ok": False, "detail": "1 overdue task(s)"}
    for i in range(2):
        client.post("/api/tasks", json={"title": f"Late {i}", "project_id": pid, "due_date": iso(-1)})
    assert client.get(f"/api/projects/{pid}").json()["health"]["status"] == "off_track"
    assert any(p["health"] == "off_track" for p in client.get("/api/projects").json() if p["id"] == pid)


def test_briefing_is_grounded_saved_and_survives_a_provider_failure(client, fake_llm, monkeypatch):
    pid = _project(client, "Brief project")
    t = client.post("/api/tasks", json={"title": "Ship the brief", "project_id": pid}).json()
    client.post(f"/api/tasks/{t['id']}/verify", json={"outcome": "passed", "evidence": "Brief shipment requirements were reviewed and met."})
    fake = fake_llm([{"text": "## Summary\nShipped [task#%d]." % t["id"]}])
    b = client.post("/api/intelligence/briefings", json={"kind": "project", "project_id": pid, "save": True}).json()
    assert f"[task#{t['id']}] Ship the brief" in b["facts"] and "Shipped" in b["text"] and b["error"] is None
    assert f"[task#{t['id']}]" in fake.calls[0]["messages"][0]["content"]  # the model saw the facts it must cite
    doc = client.get(f"/api/documents/{b['document_id']}").json()
    assert doc["category"] == "briefing" and doc["project_id"] == pid and "Facts this was written from" in doc["text"]
    assert b["document_id"] in [x["id"] for x in client.get("/api/intelligence/briefings", params={"project_id": pid}).json()]

    def down(*a, **k):
        raise providers.ProviderError("model offline")
    monkeypatch.setitem(providers._ADAPTERS, "openai_compatible", down)
    b2 = client.post("/api/intelligence/briefings", json={"kind": "daily"}).json()
    assert b2["text"] == "" and "model offline" in b2["error"] and "## Needs attention" in b2["facts"]
    assert client.post("/api/intelligence/briefings", json={"kind": "project"}).status_code == 400


def test_resume_record_feeds_the_next_agents_context(client, fake_llm, db):
    from nexus.models import Agent
    from nexus.services import context
    pid = _project(client, "Resume project")
    fake_llm([{"text": "## Objective\nFinish the importer.\n## Next recommended steps\n- Write tests"}])
    r = client.post("/api/intelligence/briefings", json={"kind": "resume", "project_id": pid, "save": True}).json()
    assert r["title"].startswith("Resume work · Resume project")
    doc = client.get(f"/api/documents/{r['document_id']}").json()
    assert doc["category"] == "continuation"
    pkg = context.assemble(db, "continue the importer", agent=db.query(Agent).filter_by(slug="coding").one(), project_id=pid, external=False)
    assert pkg["project"]["last_session"]["document_id"] == r["document_id"]
    assert "Last continuation record" in context.render(pkg, 8000)
    cands = client.get("/api/intelligence/resume-candidates").json()
    assert pid in [p["id"] for p in cands["projects"]]


def test_planner_validates_and_applies_only_on_request(client, fake_llm):
    plan = {"objective": "Launch site", "summary": "Two phases.", "risks": ["Scope creep"], "outcomes": ["Live site"],
            "phases": [{"name": "Build", "milestone": "Site built", "tasks": [
                {"title": "Design pages", "priority": "high", "agent": "planning", "criteria": "Mockups approved"},
                {"title": "Write copy", "depends_on": ["Design pages"], "agent": "no-such-agent"},
                {"title": "Design pages", "description": "duplicate is dropped"}]},
                {"name": "Launch", "milestone": "Live", "tasks": [{"title": "Deploy", "depends_on": ["Write copy", "Imaginary"]}]}]}
    fake_llm([{"text": "Here you go:\n" + json.dumps(plan)}])
    before = client.get("/api/tasks", params={"limit": 200}).json()["total"]
    p = client.post("/api/intelligence/plan", json={"objective": "Launch the new site"}).json()
    assert [t["title"] for ph in p["phases"] for t in ph["tasks"]] == ["Design pages", "Write copy", "Deploy"]
    assert p["phases"][0]["tasks"][1]["agent"] is None and p["phases"][1]["tasks"][0]["depends_on"] == ["Write copy"]
    assert client.get("/api/tasks", params={"limit": 200}).json()["total"] == before  # drafting creates nothing
    out = client.post("/api/intelligence/plan/apply", json={"plan": p, "new_project": "Website"}).json()
    proj = client.get(f"/api/projects/{out['project_id']}").json()
    assert proj["name"] == "Website" and [m["title"] for m in proj["milestones"]] == ["Site built", "Live"]
    tasks = {t["title"]: t for t in proj["tasks"]}
    assert tasks["Deploy"]["depends_on"] == [tasks["Write copy"]["id"]] and tasks["Design pages"]["criteria"] == "Mockups approved"
    assert all(t["status"] == "todo" for t in tasks.values())
    fake_llm([{"text": json.dumps({"phases": [{"name": "More", "tasks": [{"title": "Design the pages"}, {"title": "Load test"}]}]})}])
    again = client.post("/api/intelligence/plan", json={"objective": "Finish the site", "project_id": out["project_id"]}).json()
    assert [t["title"] for ph in again["phases"] for t in ph["tasks"]] == ["Load test"] and "Design pages" in again["skipped"][0]
    fake_llm([{"text": "no json here"}])
    assert client.post("/api/intelligence/plan", json={"objective": "Something vague"}).status_code == 400


def test_task_breakdown_suggests_proposed_subtasks(client, fake_llm):
    t = client.post("/api/tasks", json={"title": "Build importer"}).json()
    fake_llm([{"text": json.dumps({"subtasks": [{"title": "Parse CSV"}, {"title": "Store rows", "depends_on": ["Parse CSV"]}],
                                   "criteria": "Rows imported"})}])
    subs = client.post(f"/api/tasks/{t['id']}/breakdown").json()
    assert [s["status"] for s in subs] == ["proposed", "proposed"] and all(s["parent_id"] == t["id"] for s in subs)
    assert subs[1]["depends_on"] == [subs[0]["id"]]
    assert client.get(f"/api/tasks/{t['id']}").json()["criteria"] == "Rows imported"


def test_decision_history_analysis_follow_up_and_review(client, fake_llm):
    pid = _project(client, "Decision project")
    d = client.post("/api/decisions", json={"title": "Use Postgres", "decision": "Postgres for everything", "project_id": pid,
                                            "review_at": iso(-1)}).json()
    assert d["status"] == "active"
    client.patch(f"/api/decisions/{d['id']}", json={"decision": "Postgres, plus Redis for queues", "note": "queue load"})
    after = client.get(f"/api/decisions/{d['id']}").json()
    assert after["history"][0]["previous"] == {"decision": "Postgres for everything"} and after["history"][0]["note"] == "queue load"
    assert any(a["key"] == f"decision:review:{d['id']}" for a in client.get("/api/intelligence/actions", params={"project_id": pid}).json())
    fake = fake_llm([{"text": "## Risks\nRedis adds ops work."}])
    a = client.post(f"/api/decisions/{d['id']}/analyse").json()
    assert "Redis" in a["analysis"] and "Postgres, plus Redis" in fake.calls[0]["messages"][0]["content"]
    t = client.post(f"/api/decisions/{d['id']}/follow-up", json={"title": "Size the Redis instance"}).json()
    assert t["project_id"] == pid
    rel = client.get(f"/api/decisions/{d['id']}").json()["related"]
    assert any(x["rel"] == "DERIVED_FROM" and x["node"]["ref_id"] == t["id"] for x in rel)


def test_memory_import_preview_flags_duplicates_and_keeps_sources(client):
    from nexus.services.memory import parse_import
    assert [i["title"] for i in parse_import("markdown", "# One\nfirst body\n## Two\nsecond body")] == ["One", "Two"]
    assert parse_import("csv", "Title,Note,Tags\nA,alpha note,x,\n")[0] == {"title": "A", "content": "alpha note", "category": "knowledge", "tags": ["x"]}
    assert len(parse_import("json", json.dumps({"memories": [{"title": "t", "text": "some text"}, "plain string memory"]}))) == 2
    client.post("/api/memory", json={"title": "Coffee", "content": "The owner drinks flat whites every morning."})
    data = json.dumps([{"title": "Coffee", "content": "The owner drinks flat whites every morning."},
                       {"title": "Desk", "content": "Standing desk, adjusted to 110 cm."}])
    prev = client.post("/api/memory/import/preview", json={"format": "json", "data": data}).json()
    assert prev["duplicates"] == 1 and prev["items"][0]["duplicate"]["title"] == "Coffee" and prev["items"][1]["duplicate"] is None
    assert client.post("/api/memory/import/preview", json={"format": "csv", "data": "a,b\n1,2"}).status_code == 400
    out = client.post("/api/memory/import", json={"items": [prev["items"][1]], "source": "notes-export.json"}).json()
    m = client.get(f"/api/memory/{out['ids'][0]}").json()
    assert m["status"] == "active" and m["sources"][0]["detail"] == "notes-export.json" and m["usage"] == {"runs": 0, "last_used": None}


def test_memory_split_verify_and_restore(client):
    m = client.post("/api/memory", json={"title": "Two facts", "content": "Uses vim. Prefers dark mode."}).json()
    parts = client.post(f"/api/memory/{m['id']}/split", json={"parts": [{"content": "Uses vim."}, {"content": "Prefers dark mode."}]}).json()
    assert len(parts) == 2 and client.get(f"/api/memory/{m['id']}").json()["status"] == "archived"
    assert any(s["detail"] == f"split from memory #{m['id']}" for s in client.get(f"/api/memory/{parts[0]['id']}").json()["sources"])
    assert client.patch(f"/api/memory/{parts[0]['id']}", json={"verified": True}).json()["verified"] is True
    assert client.patch(f"/api/memory/{m['id']}", json={"status": "active"}).json()["status"] == "active"


def test_expired_memories_are_archived_not_deleted(client, db):
    from nexus.services import workflows
    m = client.post("/api/memory", json={"title": "Temp", "content": "Working from Lisbon this week.", "expires_at": iso(-1)}).json()
    keep = client.post("/api/memory", json={"title": "Pinned temp", "content": "Pinned but expired note here.", "expires_at": iso(-1),
                                            "pinned": True}).json()
    workflows.archive_expired(db)
    assert client.get(f"/api/memory/{m['id']}").json()["status"] == "archived"
    assert client.get(f"/api/memory/{keep['id']}").json()["status"] == "active"


def test_workflow_draft_is_validated_and_disabled(client, fake_llm):
    fake_llm([{"text": json.dumps({"name": "Overdue nudge", "trigger": {"type": "event", "event": "task.updated"},
                                   "conditions": [{"field": "summary", "op": "contains", "value": "blocked"}, {"field": "x", "op": "bogus"},
                                                  {"field": "status", "op": "equals", "value": "blocked"}],
                                   "actions": [{"type": "notify", "params": {"title": "Blocked"}}, {"type": "delete_everything"}]})}])
    d = client.post("/api/workflows/draft", json={"request": "tell me when a task gets blocked"}).json()
    assert d["enabled"] is False and [a["type"] for a in d["actions"]] == ["notify"] and len(d["conditions"]) == 1
    assert any("delete_everything" in p for p in d["problems"]) and any("“status”" in p for p in d["problems"])
    bad = client.post("/api/workflows", json={"name": "x", "trigger": {"type": "event", "event": "task.updated"},
                                              "conditions": [{"field": "status", "op": "equals", "value": "blocked"}], "actions": [{"type": "notify"}]})
    assert bad.status_code == 400 and "not part of an event" in bad.json()["detail"]


def test_recommendations_can_be_dismissed(client):
    first = client.get("/api/intelligence/insights").json()
    assert all("key" in x for x in first)
    if first:
        client.post("/api/intelligence/actions/state", params={"key": first[0]["key"]}, json={"state": "dismissed"})
        assert first[0]["key"] not in {x["key"] for x in client.get("/api/intelligence/insights").json()}


def test_activity_feed_filters_by_project_and_date(client):
    pid = _project(client, "Feed project")
    client.post("/api/tasks", json={"title": "Feed task", "project_id": pid})
    other = client.post("/api/tasks", json={"title": "Unrelated task"}).json()
    items = client.get("/api/activity", params={"project_id": pid, "limit": 50}).json()["items"]
    summaries = [i["summary"] for i in items]
    assert any("Feed task" in s for s in summaries) and not any(other["title"] in s for s in summaries)
    assert client.get("/api/activity", params={"since": iso(1)}).json()["total"] == 0


def test_overview_and_diagnostics_report_real_state(client):
    o = client.get("/api/intelligence/overview").json()
    assert {"projects", "tasks", "agents", "workflows", "knowledge"} <= set(o) and o["tasks"]["overdue"] >= 1
    d = client.get("/api/system/diagnostics").json()
    checks = {c["key"]: c for c in d["checks"]}
    assert checks["database"]["status"] == "ok" and checks["embeddings"]["status"] == "ok"  # hash embeddings in tests
    assert sum(d["summary"].values()) == len(d["checks"])


def test_agent_retry_save_and_performance(client, db, fake_llm, monkeypatch):
    from nexus.models import Agent, AgentRun
    from nexus.services import agents
    fake_llm([{"text": "Findings: X beats Y."}])
    a = db.query(Agent).filter_by(slug="research").one()
    monkeypatch.setattr(agents._pool, "submit", lambda *a, **k: None)  # execute synchronously below
    run = agents.start(db, a, "Compare X and Y")
    agents.execute(db, db.get(AgentRun, run.id))
    db.refresh(run)
    assert run.status == "completed"
    attempt = client.get(f"/api/agents/runs/{run.id}").json()["attempts"][0]
    assert attempt["status"] == "completed" and attempt["verification_status"] == "unverified"
    assert attempt["model"] == run.model and attempt["tokens_in"] == 10 and attempt["tokens_out"] == 5
    saved = client.post(f"/api/agents/runs/{run.id}/save", json={"category": "research"}).json()
    doc = client.get(f"/api/documents/{saved['document_id']}").json()
    assert doc["category"] == "research" and "X beats Y" in doc["text"] and f"run #{run.id}" in doc["text"]
    unchanged = client.post(f"/api/agents/runs/{run.id}/retry", json={
        "revised_input": run.input, "failure_evidence": "No changed request was provided.",
    })
    assert unchanged.status_code == 400
    retried = client.post(f"/api/agents/runs/{run.id}/retry", json={
        "revised_input": "Compare X and Y and address gaps in the earlier comparison.",
        "failure_evidence": "The earlier response did not include sources or a comparison of the criteria.",
    })
    assert retried.status_code == 200
    new = retried.json()
    assert new["input"] != run.input and new["id"] != run.id and new["retry_of_run_id"] == run.id
    assert new["retry_evidence"].startswith("The earlier response")
    perf = client.get(f"/api/agents/{a.id}").json()["performance"]
    assert perf["retries"] >= 1 and perf["avg_seconds"] is not None
    # Leave no queued work for the recovery supervisor after the fake provider is removed.
    assert client.post(f"/api/agents/runs/{new['id']}/cancel").json()["status"] == "cancelled"
