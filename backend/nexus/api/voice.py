"""Fish Audio text-to-speech. Text and audio are processed transiently and never saved here."""
import httpx
from fastapi import Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Agent, Setting, User
from ..security import current_user, decrypt, encrypt, rate_limit
from .common import router

r = router("voice", "voice")
KEY = "jarvis_voice"
DEFAULTS = {
    "enabled": False,
    "auto_speak": False,
    "voices": {
        "orchestrator": "14129c3e320149449d6bada6862f7338",
        "analyst": "14129c3e320149449d6bada6862f7338",
        "research": "f6e34c10ebb942b0bd20f69ce502af6c",
        "planning": "52f96bd908cd4509b3c98fd8cee40d6d",
        "coding": "3af3aace1a9e4b728ace53d0ffb67992",
        "data": "80b49b8aebaa4ada87b19ff5ac94122b",
    },
}
MAX_TEXT = 5000


def _config(db: Session) -> tuple[dict, str | None]:
    row = db.get(Setting, KEY)
    stored = row.value if row else {}
    return ({**DEFAULTS, **{k: v for k, v in stored.items() if k in ("enabled", "auto_speak", "voices")}},
            decrypt(stored.get("api_key_enc")))


class VoiceConfigIn(BaseModel):
    enabled: bool
    auto_speak: bool = False
    api_key: str | None = None
    voices: dict[str, str] | None = None


class SynthesisIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    agent_slug: str = Field(default="orchestrator", min_length=1, max_length=80)


@r.get("/config")
def get_config(db: Session = Depends(get_db)):
    config, key = _config(db)
    return {**config, "has_key": bool(key)}


@r.put("/config")
def put_config(body: VoiceConfigIn, db: Session = Depends(get_db)):
    config, old_key = _config(db)
    voices = body.voices if body.voices is not None else config["voices"]
    valid_slugs = {"orchestrator", "analyst", "research", "planning", "coding", "data"}
    if set(voices) - valid_slugs or any(not isinstance(v, str) or len(v) > 128 for v in voices.values()):
        raise HTTPException(400, "Voice assignments contain an unsupported agent or model ID")
    key = body.api_key.strip() if body.api_key and body.api_key.strip() else old_key
    if body.enabled and not key:
        raise HTTPException(400, "Add a Fish Audio API key before enabling speech")
    saved = {"enabled": body.enabled, "auto_speak": body.auto_speak, "voices": voices,
             "api_key_enc": encrypt(key)}
    row = db.get(Setting, KEY)
    if row:
        row.value = saved
    else:
        db.add(Setting(key=KEY, value=saved))
    db.commit()
    return {"enabled": saved["enabled"], "auto_speak": saved["auto_speak"],
            "voices": saved["voices"], "has_key": bool(key)}


@r.post("/synthesize")
async def synthesize(body: SynthesisIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    rate_limit(f"fish_tts:{user.id}", limit=20, window_s=60)
    config, key = _config(db)
    if not config["enabled"] or not key:
        raise HTTPException(409, "Fish Audio speech is not enabled")
    text = body.text.strip()
    if not text:
        raise HTTPException(400, "Text is empty")
    agent = db.query(Agent).filter(Agent.slug == body.agent_slug).first()
    if not agent or agent.status != "active":
        raise HTTPException(404, "Agent is unavailable")
    reference_id = config["voices"].get(agent.slug)
    if not reference_id:
        raise HTTPException(409, "No Fish Audio voice is assigned to this agent")
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(45, connect=10)) as client:
            result = await client.post(
                "https://api.fish.audio/v1/tts",
                headers={"Authorization": f"Bearer {key}", "model": "s3-pro", "Content-Type": "application/json"},
                json={"text": text, "reference_id": reference_id, "format": "mp3"},
            )
    except httpx.TimeoutException:
        raise HTTPException(504, "Fish Audio did not respond in time")
    except httpx.HTTPError:
        raise HTTPException(502, "Fish Audio could not be reached")
    if result.status_code != 200:
        raise HTTPException(502, "Fish Audio could not synthesize this reply")
    return Response(result.content, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})
