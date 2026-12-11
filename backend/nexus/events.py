"""Activity log + realtime bus. Sync services call `log()`; WebSocket clients and the
workflow engine receive every event after the caller's transaction commits."""
import asyncio
import json
import logging
from collections.abc import Callable

from sqlalchemy import event as sa_event
from sqlalchemy.orm import Session

from .models import ActivityEvent, Notification
from .security import action_secrets, redact, redact_action

logger = logging.getLogger("nexus")

_loop: asyncio.AbstractEventLoop | None = None
_clients: set[asyncio.Queue] = set()
subscribers: list[Callable[[dict], None]] = []


def bind_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _loop
    _loop = loop


def add_client() -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=200)
    _clients.add(q)
    return q


def remove_client(q: asyncio.Queue) -> None:
    _clients.discard(q)


def broadcast(payload: dict) -> None:
    """Thread-safe push to every connected WebSocket."""
    if not _loop or _loop.is_closed():  # shutting down: live updates are best-effort, the work itself must not fail
        return

    def push():
        for q in list(_clients):
            if not q.full():
                q.put_nowait(payload)
    try:
        _loop.call_soon_threadsafe(push)
    except RuntimeError:  # the loop closed between the check and the call
        pass


def _pending(db: Session) -> list:
    return db.info.setdefault("nexus_events", [])


def log(db: Session, type: str, summary: str, *, entity_type: str | None = None, entity_id: int | None = None,
        actor: str = "user", level: str = "info", data: dict | None = None, notify: str | None = None) -> ActivityEvent:
    secrets = action_secrets([summary, data or {}, notify])
    safe_summary = redact_action(summary, secrets)
    safe_data = redact_action(data or {}, secrets)
    safe_notify = redact_action(notify, secrets) if notify else None
    ev = ActivityEvent(type=type, summary=redact(safe_summary)[:2000], entity_type=entity_type, entity_id=entity_id,
                       actor=actor, level=level, data=json.loads(json.dumps(safe_data, default=str)))
    db.add(ev)
    if safe_notify and _wants(db, type):
        db.add(Notification(title=safe_notify, body=ev.summary, level=level,
                            link=f"/{entity_type}s/{entity_id}" if entity_type and entity_id else None))
    _pending(db).append({"type": type, "summary": ev.summary, "entity_type": entity_type,
                         "entity_id": entity_id, "actor": actor, "level": level, "data": ev.data,
                         "bulk_import": bool(db.info.get("nexus_bulk_import"))})  # imports never fan out into automations
    logger.info("%s %s", type, ev.summary[:200])
    return ev


_PREFS = {"approval.": "on_approval", "task.proposed": "on_approval", "task.due": "on_deadline", "memory.": "on_memory_review", "workflow.": "on_workflow", "integration.": "on_integration_error",
          "agent.": "on_failure"}


def _wants(db: Session, type: str) -> bool:
    from .services import settings_svc
    key = next((v for k, v in _PREFS.items() if type.startswith(k)), None)
    return not key or settings_svc.get(db, "notifications").get(key, True)


@sa_event.listens_for(Session, "after_commit")
def _flush_events(session: Session) -> None:
    events = session.info.pop("nexus_events", [])
    for e in events:
        broadcast({"channel": "activity", **e})
        for fn in subscribers:
            try:
                fn(e)
            except Exception:  # a broken subscriber must never break the request
                logger.exception("event subscriber failed")


@sa_event.listens_for(Session, "after_rollback")
def _drop_events(session: Session) -> None:
    session.info.pop("nexus_events", None)
