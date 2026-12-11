import asyncio
from types import SimpleNamespace

from nexus.api import voice
from nexus.models import Agent, Setting
from nexus.security import encrypt


def test_fish_audio_config_keeps_key_private_and_uses_agent_reference_id(monkeypatch):
    api_key = "fish-test-credential-do-not-log"
    setting = Setting(key=voice.KEY, value={
        "enabled": True,
        "auto_speak": False,
        "voices": voice.DEFAULTS["voices"],
        "api_key_enc": encrypt(api_key),
    })
    db = SimpleNamespace(
        get=lambda model, key: setting if model is Setting and key == voice.KEY else None,
        query=lambda _model: SimpleNamespace(filter=lambda *_args: SimpleNamespace(
            first=lambda: Agent(slug="orchestrator", status="active"))),
    )
    config = voice.get_config(db)
    assert config["has_key"] is True
    assert api_key not in str(config)
    assert "api_key" not in config

    class Client:
        def __init__(self, **_kwargs):
            self.request = None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, url, *, headers, json):
            self.request = (url, headers, json)
            captured.append(self.request)
            return SimpleNamespace(status_code=200, content=b"fake-mp3")

    captured = []
    monkeypatch.setattr(voice.httpx, "AsyncClient", Client)
    response = asyncio.run(voice.synthesize(voice.SynthesisIn(text="Hello, sir."), db, SimpleNamespace(id=99)))
    assert response.body == b"fake-mp3"
    assert response.headers["cache-control"] == "no-store"
    url, headers, body = captured[0]
    assert url == "https://api.fish.audio/v1/tts"
    assert headers["Authorization"] == f"Bearer {api_key}"
    assert headers["model"] == "s3-pro"
    assert body == {"text": "Hello, sir.", "reference_id": voice.DEFAULTS["voices"]["orchestrator"], "format": "mp3"}
