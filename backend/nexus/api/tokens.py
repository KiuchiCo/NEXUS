"""Scoped access tokens for external agents (used by the NEXUS MCP server)."""
import hashlib
import secrets
from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import ApiToken
from .common import get_or_404, router, row

r = router("tokens", "tokens")
SCOPES = {
    "memory:read": "Search and read memories", "memory:write": "Create and update memories (agent writes are queued for review)",
    "graph:read": "Search the knowledge graph and read relationships", "projects:read": "Read project context",
    "decisions:read": "Read the decision log", "tasks:read": "Read tasks", "tasks:write": "Create and update tasks",
    "documents:read": "Search and read documents", "code:read": "Query the Graphify codebase graph",
    "conversations:write": "Record Claude conversations into NEXUS (the Claude gateway)",
}


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def verify(db: Session, raw: str | None) -> ApiToken | None:
    if not raw:
        return None
    t = db.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(raw), ApiToken.revoked.is_(False)))
    if t:
        t.last_used_at = datetime.now(timezone.utc)
        db.commit()
    return t


class TokenIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    scopes: list[str] = Field(min_length=1)


@r.get("/scopes")
def scopes():
    return SCOPES


@r.get("")
def list_tokens(db: Session = Depends(get_db)):
    return [row(t, token_hash=None) for t in db.scalars(select(ApiToken).order_by(ApiToken.created_at.desc()))]


@r.post("")
def create(body: TokenIn, db: Session = Depends(get_db)):
    bad = [s for s in body.scopes if s not in SCOPES]
    if bad:
        raise HTTPException(400, f"Unknown scopes: {bad}")
    raw = "nxs_" + secrets.token_urlsafe(32)
    t = ApiToken(name=body.name, token_hash=hash_token(raw), prefix=raw[:10], scopes=sorted(set(body.scopes)))
    db.add(t)
    db.flush()
    events.log(db, "security.token_created", f"Access token created: {t.name} ({', '.join(t.scopes)})", actor="user")
    db.commit()
    import sys
    from ..config import ROOT
    cmd = (f"claude mcp add nexus --env NEXUS_MCP_TOKEN={raw} --env PYTHONPATH={ROOT / 'backend'} "
           f"-- {sys.executable} -m nexus.mcp_server")
    return {**row(t, token_hash=None), "token": raw, "connect_command": cmd}  # shown once


@r.delete("/{tid}")
def revoke(tid: int, db: Session = Depends(get_db)):
    t = get_or_404(db, ApiToken, tid)
    t.revoked = True
    events.log(db, "security.token_revoked", f"Access token revoked: {t.name}", actor="user")
    db.commit()
    return {"ok": True}
