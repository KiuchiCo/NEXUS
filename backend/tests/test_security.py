import pytest
from fastapi import HTTPException

from nexus import security


def test_password_hash_roundtrip():
    h = security.hash_password("correct horse")
    assert security.verify_password("correct horse", h)
    assert not security.verify_password("wrong", h)
    assert not security.verify_password("x", "garbage")


def test_password_change_voids_old_tokens(client):
    from fastapi.testclient import TestClient
    from nexus.main import app
    c = TestClient(app)
    old = c.post("/api/auth/login", json={"username": "tester", "password": "password-123"}).json()["token"]
    h = {"Authorization": f"Bearer {old}"}
    body, sig = old.rsplit(".", 1)
    assert c.get("/api/auth/me", headers={"Authorization": f"Bearer {body}.{'0' * len(sig)}"}).status_code == 401
    new = c.post("/api/auth/password", json={"current": "password-123", "new": "password-456"}, headers=h).json()["token"]
    assert c.get("/api/auth/me", headers=h).status_code == 401  # old session is dead
    assert c.get("/api/auth/me", headers={"Authorization": f"Bearer {new}"}).status_code == 200
    c.post("/api/auth/password", json={"current": "password-456", "new": "password-123"}, headers={"Authorization": f"Bearer {new}"})
    client.headers["Authorization"] = "Bearer " + c.post("/api/auth/login", json={"username": "tester", "password": "password-123"}).json()["token"]


def test_websocket_needs_token_in_first_message(client):
    import pytest as _pytest
    from starlette.websockets import WebSocketDisconnect
    with _pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/ws") as ws:
            ws.send_json({"token": "forged.token"})
            ws.receive_json()


def test_credentials_encrypted_at_rest():
    enc = security.encrypt("sk-ant-secretvalue123456")
    assert "secretvalue" not in enc
    assert security.decrypt(enc) == "sk-ant-secretvalue123456"
    assert security.mask("sk-ant-secretvalue123456").endswith("3456")


@pytest.mark.parametrize("secret", [
    "sk-ant-api03-ABCDEFGHIJKLMNOPQRSTUV", "ghp_abcdefghijklmnopqrstuvwxyz0123", "AKIAABCDEFGHIJKLMNOP",
    "xoxb-1234567890-abcdefghij",
])
def test_redact_known_secret_formats(secret):
    out = security.redact(f"my key is {secret} ok")
    assert secret not in out and "[REDACTED]" in out


def test_redact_key_value_pairs():
    assert security.redact("password: hunter2") == "password: [REDACTED]"
    assert security.redact("api_key=abc123") == "api_key=[REDACTED]"
    assert security.redact("nothing secret here") == "nothing secret here"


def test_rate_limit():
    for _ in range(3):
        security.rate_limit("test-bucket", 3)
    with pytest.raises(HTTPException) as e:
        security.rate_limit("test-bucket", 3)
    assert e.value.status_code == 429


def test_websocket_streams_events_after_valid_token(client):
    token = client.headers["Authorization"].removeprefix("Bearer ")
    with client.websocket_connect("/api/ws") as ws:
        ws.send_json({"token": token})
        client.post("/api/memory", json={"title": "Live event check", "content": "Pushed over the websocket."})
        msg = ws.receive_json()
        assert msg["channel"] == "activity" and msg["type"].startswith("memory.")
