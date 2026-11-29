"""The Claude gateway: Claude (Code, the desktop app, Cowork) thinks on the user's subscription, NEXUS is its memory.
Before an answer, `recall()` returns the relevant NEXUS context; after it, `record()` stores the exchange as a
searchable session linked to the right project, and local-model extraction proposes memories from it."""
import logging
import re
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..db import SessionLocal
from ..models import Agent, Conversation, Message, Project
from ..security import redact
from . import context, providers, records, settings_svc

log = logging.getLogger("nexus.gateway")
LABEL = {"claude-code": "Claude Code", "claude-desktop": "Claude", "claude": "Claude"}
MAX_CHARS = 20000  # per message; tool-heavy answers are long and the gist is at the start
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gateway")  # one worker keeps a session's turns in order
_last: Future | None = None


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def match_project(db: Session, cwd: str | None) -> int | None:
    """Map a working folder to a project by name, deepest folder first: ~/VANTIQ/backend → “VANTIQ”."""
    if not cwd:
        return None
    projects = [(p.id, _norm(p.name)) for p in db.scalars(select(Project).where(Project.status != "archived"))]
    for part in [_norm(x) for x in Path(cwd).parts[::-1][:4]]:
        for pid, name in projects:
            if len(part) >= 3 and len(name) >= 3 and (name == part or name.startswith(part) or part.startswith(name)):
                return pid
    return None


def _session(db: Session, source: str, session_id: str) -> Conversation | None:
    return db.scalar(select(Conversation).where(Conversation.external_id == f"{source}:{session_id}"[:200]))


def recall(db: Session, query: str, *, source: str = "claude", session_id: str | None = None, cwd: str | None = None,
           project_id: int | None = None, budget: int = 2500) -> dict:
    """Context for Claude, filtered as for any external provider (no sensitive records, only AI-cleared documents)."""
    conv = _session(db, source, session_id) if session_id else None
    pid = project_id or (conv.project_id if conv else None) or match_project(db, cwd)
    pkg = context.assemble(db, query, project_id=pid, external=True, conversation_id=conv.id if conv else None)
    found = pkg["hits"] or pkg["project"] or pkg["preferences"]
    return {"project_id": pid, "text": context.render(pkg, budget) if found else "",
            "refs": [f"[{h['ref_type']}#{h['ref_id']}] {h['title']}" for h in pkg["hits"]]}


def record(db: Session, *, source: str, session_id: str, user_text: str, assistant_text: str, title: str | None = None,
           cwd: str | None = None, project_id: int | None = None, actor: str = "external:claude") -> Conversation | None:
    """Append one exchange to the session's NEXUS conversation (created on first use). Repeats are ignored."""
    user_text, assistant_text = redact(user_text or "").strip()[:MAX_CHARS], redact(assistant_text or "").strip()[:MAX_CHARS]
    if not user_text and not assistant_text:
        return None
    c = _session(db, source, session_id)
    if c:
        last = db.scalar(select(Message).where(Message.conversation_id == c.id).order_by(Message.id.desc()).limit(1))
        if last and last.role == "assistant" and last.content == assistant_text:
            return c  # the same turn reported twice
    else:
        label = LABEL.get(source, "Claude")
        first = (title or user_text.split("\n", 1)[0] or "session").strip()
        c = Conversation(title=f"{label} · {first}"[:120], external_id=f"{source}:{session_id}"[:200], retain=True,
                         project_id=project_id or match_project(db, cwd))
        db.add(c)
        db.flush()
        events.log(db, "conversation.started", f"{label} session started: {first[:100]}", entity_type="conversation",
                   entity_id=c.id, actor=actor)
    for role, text_ in (("user", user_text), ("assistant", assistant_text)):
        if text_:
            db.add(Message(conversation_id=c.id, role=role, content=text_))
    c.updated_at = datetime.now(timezone.utc)
    db.flush()
    records.sync(db, c)
    return c


def _extract(db: Session, c: Conversation, user_text: str, assistant_text: str) -> None:
    """Propose memories from the exchange, but only with a local model: Claude's chats never go to another cloud."""
    if not settings_svc.get(db, "memory")["auto_extract"] or len(user_text) + len(assistant_text) < 400:
        return
    agent = db.scalar(select(Agent).where(Agent.slug == "memory"))
    try:
        p, _ = providers.route(db, agent, "extract memories")
    except providers.ProviderError:
        return
    if providers.is_external(p):
        return
    from . import extraction
    extraction.extract(db, f"User: {user_text[:6000]}\n\nClaude: {assistant_text[:6000]}",
                       source={"source_type": "conversation", "source_id": c.id, "detail": f"{c.title} (#{c.id})"},
                       project_id=c.project_id, agent=agent)


def record_later(**kw) -> None:
    """Queue an exchange so the caller (a hook) returns at once; indexing and extraction happen in the background."""
    global _last

    def work():
        with SessionLocal() as db:
            try:
                c = record(db, **kw)
                db.commit()
                if c:
                    _extract(db, c, kw.get("user_text", ""), kw.get("assistant_text", ""))
                    db.commit()
            except Exception:
                db.rollback()
                log.exception("gateway: could not record an exchange")
    try:
        _last = _pool.submit(work)
    except RuntimeError:  # shutting down
        log.info("gateway: skipped an exchange while shutting down")


def wait() -> None:
    """For tests: block until queued exchanges are stored."""
    if _last:
        _last.result(timeout=60)
