"""Session import: reconcile, preview, apply, link, provenance, no duplicates, secrets redacted."""
from nexus.security import redact


def _tok(client, scopes=("memory:read", "memory:write", "tasks:write")):
    return {"Authorization": f"Bearer {client.post('/api/tokens', json={'name': 'Import test', 'scopes': list(scopes)}).json()['token']}"}


def payload(**kw):
    return {"source": {"platform": "Claude Code", "session_id": "sess-123", "date": "2026-11-29"}, "project": "Import Proj", **kw}


ITEMS = [
    {"type": "memory", "title": "Owner prefers branch commits", "content": "Commits go on a new branch, never straight to main.",
     "memory_type": "preference", "category": "preferences", "tags": ["git"]},
    {"type": "decision", "title": "Use Tailscale for phone access", "decision": "Serve NEXUS privately over Tailscale HTTPS.",
     "rationale": "No public exposure.", "alternatives": ["Public hosting", "LAN HTTP"], "status": "active"},
    {"type": "task", "title": "Enable push on the iPhone", "description": "Turn on notifications from the Home Screen app.", "priority": "medium"},
    {"type": "document", "key": "session:sess-123:log", "title": "Session log", "text": "# Log\nUsed token nxs_NFOdZHnhxtrCsbgEKqrAaNclrXzNgWw0RwVbPp9q here."},
    {"type": "project", "name": "Import Proj", "description": "A project updated by import", "milestones": [{"title": "Mobile access", "done": True}]},
    {"type": "link", "from": "Use Tailscale for phone access", "to": "Session log", "rel": "REFERENCES"},
    {"type": "link", "from": "Enable push on the iPhone", "to": "Use Tailscale for phone access", "rel": "DERIVED_FROM"},
    {"type": "decision", "title": ""},  # invalid: skipped, not fatal
]


def test_import_previews_applies_links_and_never_duplicates(client, db):
    client.post("/api/projects", json={"name": "Import Proj"})
    h = _tok(client)
    before = client.get("/api/decisions").json()["total"]
    prev = client.post("/api/gateway/import", json=payload(items=ITEMS), headers=h).json()
    assert prev["dry_run"] and client.get("/api/decisions").json()["total"] == before  # preview writes nothing
    assert [s["action"] for s in prev["steps"]] == ["create", "create", "create", "create", "update", "link", "link", "skip"]

    out = client.post("/api/gateway/import", json=payload(items=ITEMS, dry_run=False), headers=h).json()
    ids = {s["title"]: s.get("id") for s in out["steps"]}
    d = client.get(f"/api/decisions/{ids['Use Tailscale for phone access']}").json()
    assert d["source"].startswith("Claude Code · session import · session sess-123") and d["alternatives"] == ["Public hosting", "LAN HTTP"]
    assert any(r["rel"] == "REFERENCES" and r["node"]["label"] == "Session log" for r in d["related"])
    doc = client.get(f"/api/documents/{ids['Session log']}").json()
    assert "nxs_NFOd" not in doc["text"] and "[REDACTED]" in doc["text"]  # secrets never stored
    mem = client.get(f"/api/memory/{ids['Owner prefers branch commits']}").json()
    assert mem["status"] == "proposed" and mem["sources"][0]["source_type"] == "import"  # reviewed like any agent write
    task = client.get(f"/api/tasks/{ids['Enable push on the iPhone']}").json()
    assert task["status"] == "proposed" and "session import" in task["context"]
    proj = [p for p in client.get("/api/projects").json() if p["name"] == "Import Proj"][0]
    assert proj["description"] == "A project updated by import" and proj["milestones"][0]["title"] == "Mobile access"

    # A second run of the same session reconciles instead of duplicating.
    again = client.post("/api/gateway/import", json=payload(items=ITEMS[:5], dry_run=False), headers=h).json()
    assert [s["action"] for s in again["steps"]] == ["reinforce", "exists", "update", "update", "update"]
    assert client.get("/api/decisions").json()["total"] == before + 1
    assert any(e["type"] == "import.completed" for e in client.get("/api/activity", params={"type": "import."}).json()["items"])


def test_import_needs_write_scopes(client):
    r = client.post("/api/gateway/import", json=payload(items=ITEMS[:1]), headers=_tok(client, ("memory:read",)))
    assert r.status_code == 403


def test_nexus_tokens_are_redacted():
    assert redact("use nxs_NFOdZHnhxtrCsbgEKqrAaNclrXzNgWw0RwVbPp9qvBY now") == "use [REDACTED] now"


def test_imports_do_not_trigger_automations(client, monkeypatch):
    from nexus.services import workflows
    seen = []
    monkeypatch.setattr(workflows, "trigger", lambda db, wf, ev: seen.append(ev["type"]))
    client.post("/api/workflows", json={"name": "Follow up every decision", "trigger": {"type": "event", "event": "decision.recorded"},
                                        "actions": [{"type": "notify", "params": {"title": "x"}}]})
    workflows._event_worker({"type": "decision.recorded", "actor": "agent:x", "bulk_import": True, "summary": "imported"})
    assert seen == []
    workflows._event_worker({"type": "decision.recorded", "actor": "user", "summary": "typed by the owner"})
    assert seen and set(seen) == {"decision.recorded"}  # live actions still trigger automations
