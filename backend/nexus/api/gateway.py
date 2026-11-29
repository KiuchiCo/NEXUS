"""Gateway endpoints for Claude Code hooks. Authenticated with a NEXUS access token (nxs_…), not a browser session."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ApiToken
from ..services import gateway
from .tokens import verify

r = APIRouter(prefix="/api/gateway", tags=["gateway"])
Source = Literal["claude-code", "claude-desktop", "claude"]


def token(scope: str):
    def check(request: Request, db: Session = Depends(get_db)) -> ApiToken:
        auth = request.headers.get("authorization", "")
        t = verify(db, auth.removeprefix("Bearer ").strip()) if auth.startswith("Bearer ") else None
        if not t:
            raise HTTPException(401, "A valid NEXUS access token is required")
        if scope not in t.scopes:
            raise HTTPException(403, f"This token lacks the '{scope}' scope")
        return t
    return check


class RecallIn(BaseModel):
    query: str = Field(min_length=1, max_length=8000)
    source: Source = "claude"
    session_id: str | None = Field(None, max_length=150)
    cwd: str | None = Field(None, max_length=1000)
    project_id: int | None = None
    budget: int = Field(2500, ge=500, le=12000)


@r.post("/recall")
def recall(body: RecallIn, db: Session = Depends(get_db), _t: ApiToken = Depends(token("memory:read"))):
    return gateway.recall(db, body.query, source=body.source, session_id=body.session_id, cwd=body.cwd,
                          project_id=body.project_id, budget=body.budget)


class ExchangeIn(BaseModel):
    source: Source = "claude"
    session_id: str = Field(min_length=1, max_length=150)
    user_message: str = Field("", max_length=400_000)
    assistant_message: str = Field("", max_length=400_000)
    title: str | None = Field(None, max_length=200)
    cwd: str | None = Field(None, max_length=1000)
    project_id: int | None = None
    turn_id: str | None = Field(None, max_length=100)  # the client's id for this prompt; a repeat updates the turn


@r.post("/exchange", status_code=202)
def exchange(body: ExchangeIn, t: ApiToken = Depends(token("conversations:write"))):
    """Queued: returns at once so Claude is never slowed down; storing, indexing and extraction run in the background."""
    gateway.record_later(source=body.source, session_id=body.session_id, user_text=body.user_message,
                         assistant_text=body.assistant_message, title=body.title, cwd=body.cwd, project_id=body.project_id,
                         actor=f"external:{t.name}", turn_id=body.turn_id)
    return {"queued": True}
