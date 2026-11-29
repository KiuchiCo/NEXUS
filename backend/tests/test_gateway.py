"""The Claude gateway: token-authenticated recall and exchange recording, project matching, dedupe, redaction,
and the Claude Code hook's transcript parsing."""
import importlib.util
import json
from pathlib import Path

from nexus.services import gateway

HOOK = Path(__file__).resolve().parents[2] / "scripts" / "claude_nexus_hook.py"


def _token(client, scopes):
    return client.post("/api/tokens", json={"name": "Claude gateway test", "scopes": scopes}).json()["token"]


def test_gateway_needs_a_scoped_token(client):
    assert client.post("/api/gateway/recall", json={"query": "anything"}, headers={"Authorization": ""}).status_code == 401
    read_only = _token(client, ["memory:read"])
    r = client.post("/api/gateway/exchange", json={"session_id": "s", "user_message": "hi"},
                    headers={"Authorization": f"Bearer {read_only}"})
    assert r.status_code == 403 and "conversations:write" in r.json()["detail"]


def test_exchanges_become_a_searchable_project_session(client, db):
    pid = client.post("/api/projects", json={"name": "Gatewayproj Platform"}).json()["id"]
    tok = _token(client, ["memory:read", "conversations:write"])
    h = {"Authorization": f"Bearer {tok}"}
    body = {"source": "claude-code", "session_id": "abc-123", "cwd": "/Users/me/gatewayproj/backend",
            "user_message": "How do we rotate the sqlite backups? key=sk-ant-abcdefghijklmnopqrstuvwxyz0123",
            "assistant_message": "Use the nightly rotation job; it keeps seven daily snapshots of the zebrafish archive."}
    assert client.post("/api/gateway/exchange", json=body, headers=h).status_code == 202
    client.post("/api/gateway/exchange", json=body, headers=h)  # the same turn twice: stored once
    client.post("/api/gateway/exchange", json={**body, "user_message": "And restores?", "assistant_message": "Restore with the CLI."}, headers=h)
    gateway.wait()

    convs = [c for c in client.get("/api/ai/conversations").json() if c["title"].startswith("Claude Code ·")]
    c = next(x for x in convs if "rotate the sqlite" in x["title"])
    assert c["project_id"] == pid
    msgs = client.get(f"/api/ai/conversations/{c['id']}").json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert "sk-ant-abcdefghijk" not in msgs[0]["content"]  # secrets are redacted before storage

    hits = client.get("/api/search", params={"q": "zebrafish archive snapshots"}).json()["hits"]
    assert any(x["ref_type"] == "conversation" and x["ref_id"] == c["id"] for x in hits)

    # Recall in another session finds it; recall inside the same session does not echo the session back.
    other = client.post("/api/gateway/recall", json={"query": "zebrafish archive snapshots", "source": "claude-code",
                                                     "session_id": "other"}, headers=h).json()
    assert f"[conversation#{c['id']}]" in other["text"]
    same = client.post("/api/gateway/recall", json={"query": "zebrafish archive snapshots", "source": "claude-code",
                                                    "session_id": "abc-123"}, headers=h).json()
    assert f"[conversation#{c['id']}]" not in same["text"] and same["project_id"] == pid


def test_project_matching_by_folder(db):
    from nexus.models import Project
    p = Project(name="Folderish")
    db.add(p)
    db.commit()
    assert gateway.match_project(db, "/Users/me/Folderish/frontend/src") == p.id
    assert gateway.match_project(db, "/Users/me/elsewhere") is None
    assert gateway.match_project(db, None) is None


def test_hook_reads_the_last_exchange_only(tmp_path):
    spec = importlib.util.spec_from_file_location("hook", HOOK)
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    lines = [
        {"type": "user", "message": {"content": "first question"}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "first answer"}]}},
        {"type": "user", "message": {"content": [{"type": "text", "text": "<system-reminder>noise</system-reminder>Fix the login bug"}]}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "Looking."}, {"type": "tool_use", "name": "Read"}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "content": "file text"}]}},
        {"type": "assistant", "isSidechain": True, "message": {"content": [{"type": "text", "text": "subagent chatter"}]}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "Fixed: the token check was inverted."}]}},
    ]
    shell = [{"type": "user", "promptId": "p-9", "message": {"content": "<bash-input>git status</bash-input><bash-stdout>clean</bash-stdout>"}},
             {"type": "assistant", "message": {"content": [{"type": "text", "text": "Nothing to commit."}]}}]
    t = tmp_path / "t.jsonl"
    t.write_text("\n".join(json.dumps(x) for x in lines) + "\nnot json\n")
    assert hook.last_exchange(str(t))[:2] == ("Fix the login bug", "Looking.\n\nFixed: the token check was inverted.")
    # A shell command the user ran is its own turn, so later answers are not glued onto the previous prompt.
    t.write_text("\n".join(json.dumps(x) for x in lines + shell))
    assert hook.last_exchange(str(t)) == ("$ git status", "Nothing to commit.", "p-9")


def test_each_exchange_is_one_memory_updated_by_turn(client, db):
    from nexus.models import Memory, MemorySource, Message
    tok = _token(client, ["conversations:write"])
    h = {"Authorization": f"Bearer {tok}"}
    base = {"source": "claude-code", "session_id": "turns-1", "user_message": "Explain the importer retry policy"}
    client.post("/api/gateway/exchange", json={**base, "assistant_message": "Retries three times", "turn_id": "t1"}, headers=h)
    client.post("/api/gateway/exchange", json={**base, "assistant_message": "Retries three times with backoff.", "turn_id": "t1"}, headers=h)
    client.post("/api/gateway/exchange", json={**base, "user_message": "$ git status", "assistant_message": "Clean tree.", "turn_id": "t2"}, headers=h)
    gateway.wait()
    db.expire_all()
    src = db.query(MemorySource).filter(MemorySource.detail == "turn:t1").one()
    m = db.get(Memory, src.memory_id)
    assert m.layer == "episodic" and m.status == "active" and m.title == "Claude Code: Explain the importer retry policy"
    assert "Prompt:\nExplain the importer retry policy" in m.content and "Answer:\nRetries three times with backoff." in m.content
    msgs = db.query(Message).filter(Message.conversation_id == src.source_id).order_by(Message.id).all()
    assert [(x.role, x.turn_id) for x in msgs] == [("user", "t1"), ("assistant", "t1"), ("user", "t2"), ("assistant", "t2")]
    assert msgs[1].content == "Retries three times with backoff."  # the repeat updated the turn instead of adding one
