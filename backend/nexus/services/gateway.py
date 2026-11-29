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
from ..models import Agent, Conversation, Memory, MemorySource, Message, Project
from ..security import redact
from . import context, graph, memory, providers, records, settings_svc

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
           cwd: str | None = None, project_id: int | None = None, actor: str = "external:claude",
           turn_id: str | None = None) -> Conversation | None:
    """Store one exchange in the session's conversation (created on first use) and as one memory holding the prompt
    and the answer together. A turn reported again (same turn_id) updates both instead of duplicating them."""
    user_text, assistant_text = redact(user_text or "").strip()[:MAX_CHARS], redact(assistant_text or "").strip()[:MAX_CHARS]
    if not user_text and not assistant_text:
        return None
    c = _session(db, source, session_id)
    if not c:
        label = LABEL.get(source, "Claude")
        first = (title or user_text.split("\n", 1)[0] or "session").strip()
        c = Conversation(title=f"{label} · {first}"[:120], external_id=f"{source}:{session_id}"[:200], retain=True,
                         project_id=project_id or match_project(db, cwd))
        db.add(c)
        db.flush()
        events.log(db, "conversation.started", f"{label} session started: {first[:100]}", entity_type="conversation",
                   entity_id=c.id, actor=actor)
    turn = turn_id[:100] if turn_id else None
    msgs = list(db.scalars(select(Message).where(Message.conversation_id == c.id, Message.turn_id == turn))) if turn else []
    c.new_turn = not msgs  # transient: extraction runs once per turn
    if msgs:  # same turn again (e.g. the answer grew): update in place
        for m in msgs:
            new = user_text if m.role == "user" else assistant_text
            if new:
                m.content = new
        if assistant_text and not any(m.role == "assistant" for m in msgs):
            db.add(Message(conversation_id=c.id, role="assistant", content=assistant_text, turn_id=turn))
    else:
        if not turn:  # clients without turn ids: ignore an exact repeat of the last answer
            last = db.scalar(select(Message).where(Message.conversation_id == c.id).order_by(Message.id.desc()).limit(1))
            if last and last.role == "assistant" and last.content == assistant_text:
                return c
        for role, text_ in (("user", user_text), ("assistant", assistant_text)):
            if text_:
                db.add(Message(conversation_id=c.id, role=role, content=text_, turn_id=turn))
    c.updated_at = datetime.now(timezone.utc)
    db.flush()
    records.sync(db, c)
    c.exchange_memory = _exchange_memory(db, c, source, user_text, assistant_text, turn)  # transient, for extraction
    return c


def _exchange_memory(db: Session, c: Conversation, source: str, user_text: str, assistant_text: str,
                     turn: str | None) -> Memory | None:
    """The exchange as one memory: the prompt is the title, the content holds prompt and answer. It is a record of what
    was said (episodic layer), so it needs no approval; facts drawn from it still go through review."""
    if not settings_svc.get(db, "memory")["auto_episodic"]:
        return None
    key = f"turn:{turn}" if turn else None
    m = None
    if key:
        src = db.scalar(select(MemorySource).where(MemorySource.source_type == "conversation", MemorySource.source_id == c.id,
                                                   MemorySource.detail == key))
        m = db.get(Memory, src.memory_id) if src else None
    first = (user_text.split("\n", 1)[0] or "(no prompt)").strip()
    data = {"title": f"{LABEL.get(source, 'Claude')}: {first}"[:300],
            "content": f"Prompt:\n{user_text or '(not captured)'}\n\nAnswer:\n{assistant_text or '(no answer yet)'}"}
    if m:
        memory.update(db, m, data, actor="system")
        return m
    m = Memory(layer="episodic", type="conversation", category="conversations", importance=2, project_id=c.project_id,
               source=f"{c.title} (#{c.id})"[:300], created_by="system", tags=[source], **data)
    db.add(m)
    db.flush()
    db.add(MemorySource(memory_id=m.id, source_type="conversation", source_id=c.id, detail=key or "exchange"))
    records.sync(db, m)
    graph.link_refs(db, ("memory", m.id), ("conversation", c.id), "DERIVED_FROM")
    events.log(db, "memory.created", f"Exchange saved: {first[:100]}", entity_type="memory", entity_id=m.id, actor="system")
    return m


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
    found = extraction.extract(db, f"User: {user_text[:6000]}\n\nClaude: {assistant_text[:6000]}",
                               source={"source_type": "conversation", "source_id": c.id, "detail": f"{c.title} (#{c.id})"},
                               project_id=c.project_id, agent=agent)
    ex = getattr(c, "exchange_memory", None)
    for f in found if ex else []:
        if f["id"] != ex.id:
            graph.link_refs(db, ("memory", f["id"]), ("memory", ex.id), "DERIVED_FROM", created_by="agent:memory")


def record_later(**kw) -> None:
    """Queue an exchange so the caller (a hook) returns at once; indexing and extraction happen in the background."""
    global _last

    def work():
        with SessionLocal() as db:
            try:
                c = record(db, **kw)
                db.commit()
                if c and getattr(c, "new_turn", True):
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
