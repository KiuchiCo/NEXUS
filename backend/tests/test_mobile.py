"""Cross-device and mobile-access safety: sign-out everywhere, sign-in auditing, edit conflicts, Web Push."""
import time
from datetime import datetime, timedelta

from nexus.services import push


def test_sign_out_everywhere_revokes_other_sessions(client):
    old = client.headers["Authorization"]
    new = client.post("/api/auth/sign-out-everywhere").json()["token"]
    assert client.get("/api/auth/me").status_code == 401  # the old token (e.g. a lost phone) stopped working
    client.headers["Authorization"] = f"Bearer {new}"
    assert client.get("/api/auth/me").status_code == 200
    assert old != client.headers["Authorization"]


def test_sign_ins_are_audited_without_secrets(client):
    client.post("/api/auth/login", json={"username": "tester", "password": "wrong-password"}, headers={"User-Agent": "iPhone Safari"})
    events = client.get("/api/activity", params={"type": "security.login"}).json()["items"]
    failed = next(e for e in events if e["type"] == "security.login_failed")
    assert "iPhone Safari" in failed["summary"] and "wrong-password" not in failed["summary"]


def test_edits_from_two_devices_do_not_overwrite_each_other(client):
    t = client.post("/api/tasks", json={"title": "Shared task"}).json()
    seen = t["updated_at"]
    time.sleep(0.01)
    assert client.patch(f"/api/tasks/{t['id']}", json={"title": "Edited on laptop", "expected_updated_at": seen}).status_code == 200
    stale = client.patch(f"/api/tasks/{t['id']}", json={"title": "Edited on phone", "expected_updated_at": seen})
    assert stale.status_code == 409 and "changed elsewhere" in stale.json()["detail"]
    assert client.get(f"/api/tasks/{t['id']}").json()["title"] == "Edited on laptop"
    for path, body in (("/api/memory", {"title": "m", "content": "conflict check memory"}), ("/api/projects", {"name": "conflict proj"}),
                       ("/api/decisions", {"title": "d", "decision": "x"})):
        rec = client.post(path, json=body).json()
        old = (datetime.fromisoformat(rec["updated_at"]) - timedelta(minutes=5)).isoformat()
        assert client.patch(f"{path}/{rec['id']}", json={"expected_updated_at": old}).status_code == 409
        assert client.patch(f"{path}/{rec['id']}", json={"expected_updated_at": rec["updated_at"]}).status_code == 200


def test_push_subscribe_deliver_and_prune(client, monkeypatch):
    sent = []

    class Gone(push.WebPushException):
        def __init__(self):
            super().__init__("gone")
            self.response = type("R", (), {"status_code": 410})()

    def fake_webpush(sub, payload, **kw):
        if sub["endpoint"].endswith("/dead"):
            raise Gone()
        sent.append((sub["endpoint"], payload, kw["vapid_claims"]["sub"]))
    monkeypatch.setattr(push, "webpush", fake_webpush)

    assert client.post("/api/push/subscribe", json={"endpoint": "http://insecure", "keys": {}}).status_code == 400
    keys = {"p256dh": "BPk", "auth": "a1"}
    client.post("/api/push/subscribe", json={"endpoint": "https://web.push.apple.com/live", "keys": keys}, headers={"User-Agent": "iPhone"})
    client.post("/api/push/subscribe", json={"endpoint": "https://web.push.apple.com/dead", "keys": keys})
    assert len(client.get("/api/push/key").json()["public_key"]) > 60
    assert "push_vapid" not in client.get("/api/settings").json()  # the private key never leaves the server

    assert client.post("/api/push/test").json()["sent"] == 1
    devices = client.get("/api/push/devices").json()
    assert len(devices) == 1 and devices[0]["device"] == "iPhone"  # the device that answered 410 was removed
    assert '"url": "/"' in sent[0][1] and sent[0][2].startswith("mailto:")


def test_in_app_notifications_are_pushed(client, db, monkeypatch):
    sent = []
    monkeypatch.setattr(push, "send", lambda _db, title, body="", link=None: sent.append((title, link)) or 1)
    monkeypatch.setattr(push, "threading", type("T", (), {"Thread": lambda target, **k: type("X", (), {"start": lambda self: target()})()}))
    from nexus.models import Notification
    db.add(Notification(title="Task overdue", body="Ship it", link="/tasks/7"))
    db.commit()
    assert sent == [("Task overdue", "/tasks/7")]
    assert push.url_for("/tasks/7") == "/tasks?open=7" and push.url_for("/memorys/3") == "/memory?open=3" and push.url_for(None) == "/"
