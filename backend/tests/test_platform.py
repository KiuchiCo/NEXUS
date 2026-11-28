import io
import time

from docx import Document as Docx
from fastapi.testclient import TestClient

from nexus.services import providers


def test_auth_required_and_setup_once(client):
    from nexus.main import app
    anon = TestClient(app)
    assert anon.get("/api/memory").status_code == 401
    assert anon.get("/api/memory", headers={"Authorization": "Bearer forged.token"}).status_code == 401
    assert anon.post("/api/auth/setup", json={"username": "x2", "password": "password-123"}).status_code == 409
    assert anon.post("/api/auth/login", json={"username": "tester", "password": "wrong-pass"}).status_code == 401
    assert anon.post("/api/auth/login", json={"username": "tester", "password": "password-123"}).status_code == 200


def test_document_upload_extract_index_link(client):
    buf = io.BytesIO()
    d = Docx()
    d.add_paragraph("Quarterly roadmap: migrate billing to Stripe and retire the legacy invoicing cron.")
    d.save(buf)
    p = client.post("/api/projects", json={"name": "Billing"}).json()
    r = client.post("/api/documents", files={"file": ("roadmap.docx", buf.getvalue())},
                    data={"category": "plans", "project_id": str(p["id"]), "tags": '["billing"]'})
    doc = r.json()
    assert r.status_code == 200 and doc["status"] == "ready"
    hits = client.get("/api/search", params={"q": "stripe billing migration", "types": "document"}).json()["hits"]
    assert hits[0]["ref_id"] == doc["id"]
    m = client.post("/api/memory", json={"title": "Stripe", "content": "Payments provider"}).json()
    assert client.post(f"/api/documents/{doc['id']}/link", json={"ref_type": "memory", "ref_id": m["id"]}).status_code == 200
    links = client.get(f"/api/documents/{doc['id']}").json()["links"]
    assert {"BELONGS_TO", "REFERENCES", "TAGGED_WITH"} <= {x["rel"] for x in links}


def test_document_rejections(client):
    assert client.post("/api/documents", files={"file": ("x.exe", b"MZ")}).status_code == 400


def test_summary_blocked_for_external_provider_without_consent(client, db, monkeypatch):
    from nexus.models import Provider
    doc = client.post("/api/documents", files={"file": ("n.txt", b"Confidential plan text")}).json()
    ext = Provider(name="ext", kind="anthropic", default_model="claude-opus-5-5", is_local=False, enabled=True)
    db.add(ext)
    db.commit()
    monkeypatch.setattr(providers, "route", lambda *a, **k: (ext, "claude-opus-5-5"))
    r = client.post(f"/api/documents/{doc['id']}/summarize")
    assert r.status_code == 403 and "not cleared" in r.json()["detail"]
    db.delete(ext)
    db.commit()


def test_provider_keys_never_returned(client):
    p = client.post("/api/providers", json={"name": "oa", "kind": "openai", "api_key": "sk-proj-SECRETSECRETSECRET1234",
                                            "default_model": "gpt-x"}).json()
    assert "SECRETSECRET" not in str(p) and p["api_key"].endswith("1234") and p["has_key"]
    assert p["status"] == "error"  # real verification against the provider fails with a fake key; never assumed connected
    client.delete(f"/api/providers/{p['id']}")


def test_integration_status_is_verified_not_assumed(client):
    i = client.post("/api/integrations", json={"kind": "github", "credentials": {}}).json()
    assert i["status"] == "error" and "Missing credential" in i["last_error"]
    f = client.post("/api/integrations", json={"kind": "files", "config": {"path": "/etc"}}).json()
    assert f["status"] == "error" and "allowed root" in f["last_error"]
    assert client.post(f"/api/integrations/{f['id']}/sync").status_code == 400


def test_mcp_servers_start_disabled(client):
    s = client.post("/api/mcp", json={"name": "local", "transport": "stdio", "command": "/nonexistent/server"}).json()
    assert s["enabled"] is False
    assert client.patch(f"/api/mcp/{s['id']}", json={"enabled": True}).status_code == 400
    tested = client.post(f"/api/mcp/{s['id']}/test").json()
    assert tested["status"] == "error"


def test_event_workflow_and_approval_gate(client):
    wf = client.post("/api/workflows", json={
        "name": "Follow up decisions", "trigger": {"type": "event", "event": "decision.recorded"},
        "conditions": [{"field": "summary", "op": "contains", "value": "vendor"}],
        "actions": [{"type": "create_task", "params": {"title": "Follow up: {{summary}}"}},
                    {"type": "notify", "params": {"title": "Done"}, "requires_approval": True}]}).json()
    client.post("/api/decisions", json={"title": "Pick vendor", "decision": "Use vendor Q"})
    for _ in range(50):
        runs = client.get(f"/api/workflows/{wf['id']}").json()["runs"]
        if runs and runs[0]["status"] != "running":
            break
        time.sleep(0.1)
    assert runs[0]["status"] == "waiting_approval"
    assert any(t["title"] == "Follow up: Decision: Pick vendor" for t in client.get("/api/tasks").json()["items"])
    ap = next(a for a in client.get("/api/approvals").json() if a["workflow_run_id"] == runs[0]["id"])
    client.post(f"/api/approvals/{ap['id']}/approve")
    assert client.get(f"/api/workflows/{wf['id']}").json()["runs"][0]["status"] == "completed"

    client.post("/api/decisions", json={"title": "Office plants", "decision": "More ferns"})
    time.sleep(0.5)
    assert client.get(f"/api/workflows/{wf['id']}").json()["runs"][0]["status"] == "skipped"


def test_workflow_validation(client):
    bad = {"name": "x", "trigger": {"type": "schedule"}, "actions": [{"type": "notify"}]}
    assert client.post("/api/workflows", json=bad).status_code == 400
    assert client.post("/api/workflows", json={**bad, "trigger": {"type": "manual"}, "actions": [{"type": "rm_rf"}]}).status_code == 400


def test_settings_dashboard_status_activity(client):
    assert client.put("/api/settings/retrieval", json={"limit": 5, "bogus": 1}).json()["limit"] == 5
    assert "bogus" not in client.get("/api/settings").json()["retrieval"]
    assert client.put("/api/settings/nope", json={}).status_code == 404
    dash = client.get("/api/system/dashboard").json()
    assert dash["counts"]["graph_nodes"] > 0 and "review" in dash
    st = client.get("/api/system/status").json()
    assert st["database"]["ok"] and st["database"]["pgvector"]
    acts = client.get("/api/activity", params={"type": "memory."}).json()
    assert acts["total"] > 0 and all(a["type"].startswith("memory.") for a in acts["items"])
