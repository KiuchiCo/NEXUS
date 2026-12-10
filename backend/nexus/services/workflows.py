"""Workflow engine: manual / scheduled / event triggers → conditions → ordered actions.
Actions marked requires_approval (and any consequential tool) pause the run until the user
approves. Events caused by workflows never trigger workflows (no loops)."""
import asyncio
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..db import SessionLocal
from ..models import Agent, Approval, Integration, Notification, Task, Tool, Workflow, WorkflowRun
from ..security import decrypt
from . import memory, records

log = logging.getLogger("nexus.workflows")
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="workflow")
ACTION_TYPES = ["create_task", "create_memory", "run_agent", "notify", "run_tool", "sync_integration", "update_project", "update_graphify"]
OPS = ["equals", "not_equals", "contains", "exists"]


# What an event or scheduled run carries; conditions can only test these (data.* for event details).
PAYLOAD_FIELDS = ("type", "summary", "entity_type", "entity_id", "actor", "level", "data", "at")


def _field(payload: dict, path: str):
    cur = payload
    for part in path.split("."):
        cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


def matches(conditions: list[dict], payload: dict) -> bool:
    for c in conditions:
        v, want, op = _field(payload, c.get("field", "")), c.get("value"), c.get("op", "equals")
        ok = {"equals": str(v) == str(want), "not_equals": str(v) != str(want),
              "contains": want is not None and str(want).lower() in str(v or "").lower(), "exists": v not in (None, "")}.get(op, False)
        if not ok:
            return False
    return True


def render(value, payload: dict):
    if isinstance(value, str):
        return re.sub(r"\{\{\s*([\w.]+)\s*\}\}", lambda m: str(_field(payload, m.group(1)) or ""), value)
    if isinstance(value, dict):
        return {k: render(v, payload) for k, v in value.items()}
    if isinstance(value, list):
        return [render(v, payload) for v in value]
    return value


def _needs_approval(db: Session, action: dict) -> bool:
    if action.get("requires_approval"):
        return True
    if action["type"] == "run_tool":
        t = db.scalar(select(Tool).where(Tool.name == action.get("params", {}).get("tool")))
        return bool(t and t.consequential)
    return False


def _do(db: Session, run: WorkflowRun, action: dict, payload: dict) -> str:
    p, actor = render(action.get("params", {}), payload), f"workflow:{run.workflow_id}"
    t = action["type"]
    if t == "create_task":
        task = Task(title=p.get("title", "Workflow task")[:300], description=p.get("description", ""),
                    priority=p.get("priority", "medium"), project_id=p.get("project_id") or None, created_by=actor)
        db.add(task)
        records.sync(db, task)
        events.log(db, "task.created", f"Task: {task.title}", entity_type="task", entity_id=task.id, actor=actor)
        return f"created task #{task.id}"
    if t == "create_memory":
        m = memory.create(db, {"title": p.get("title", "Workflow note"), "content": p.get("content", ""),
                               "type": p.get("type", "fact"), "layer": p.get("layer", "semantic"), "tags": p.get("tags", [])},
                          actor=actor, sources=[{"source_type": "event", "detail": f"workflow run #{run.id}"}])
        return f"created memory #{m.id}"
    if t == "notify":
        db.add(Notification(title=p.get("title", "Workflow"), body=p.get("body", ""), level="info"))
        return "notification sent"
    if t == "run_agent":
        from . import agents
        a = db.scalar(select(Agent).where(Agent.slug == p.get("agent")))
        if not a:
            raise ValueError(f"unknown agent '{p.get('agent')}'")
        r = agents.start(db, a, p.get("prompt", ""))
        return f"started agent run #{r.id}"
    if t == "run_tool":
        from . import tools
        tool = db.scalar(select(Tool).where(Tool.name == p.get("tool")))
        if not tool or not tool.enabled:
            raise ValueError(f"tool '{p.get('tool')}' unavailable")
        return str(tools.run_tool(tools.Ctx(db, None, None), tool, p.get("args", {})))[:1000]
    if t == "sync_integration":
        from . import integrations
        import json
        i = db.get(Integration, int(p.get("integration_id", 0)))
        if not i:
            raise ValueError("integration not found")
        return f"synced {integrations.sync(db, i, json.loads(decrypt(i.credentials_enc) or '{}'))} items"
    if t == "update_project":
        from ..models import Project
        proj = db.get(Project, int(p.get("project_id") or 0))
        if not proj:
            raise ValueError("project not found")
        if p.get("status"):
            proj.status = p["status"]
        if p.get("note"):
            proj.notes = f"{proj.notes}\n{p['note']}".strip()
        records.sync(db, proj)
        events.log(db, "project.updated", f"Project updated by workflow: {proj.name}", entity_type="project", entity_id=proj.id, actor=actor)
        return f"updated project #{proj.id}"
    if t == "update_graphify":
        from . import graphify
        out = graphify.update()
        events.log(db, "graphify.updated", f"Graphify synchronized — {out['after']['nodes']} entities and {out['after']['edges']} relationships", actor=actor)
        return f"graph has {out['after']['nodes']} nodes"
    raise ValueError(f"unknown action type '{t}'")


def advance(db: Session, run: WorkflowRun) -> WorkflowRun:
    """Execute actions from run.next_action until done, failed, or an approval gate."""
    wf = db.get(Workflow, run.workflow_id)
    while run.next_action < len(wf.actions):
        action = wf.actions[run.next_action]
        approved = any(e.get("approved_action") == run.next_action for e in run.log)
        if _needs_approval(db, action) and not approved:
            ap = Approval(kind="workflow_action", title=f"Workflow '{wf.name}': {action['type']}", requested_by=f"workflow:{wf.id}",
                          payload={"action": action, "index": run.next_action}, workflow_run_id=run.id)
            db.add(ap)
            db.flush()
            run.status = "waiting_approval"
            run.log = [*run.log, {"action": run.next_action, "status": "waiting_approval", "approval_id": ap.id}]
            events.log(db, "approval.requested", ap.title, entity_type="approval", entity_id=ap.id,
                       actor=f"workflow:{wf.id}", notify="Workflow needs approval")
            db.commit()
            return run
        try:
            msg = _do(db, run, action, run.trigger_payload)
            run.log = [*run.log, {"action": run.next_action, "type": action["type"], "status": "ok", "result": msg}]
            run.next_action += 1
            db.commit()  # a later failure must not undo actions that already ran
        except Exception as e:
            db.rollback()
            run = db.get(WorkflowRun, run.id)
            run.log = [*run.log, {"action": run.next_action, "type": action["type"], "status": "error", "error": str(e)[:500]}]
            run.status, run.error, run.finished_at = "failed", str(e)[:500], datetime.now(timezone.utc)
            events.log(db, "workflow.failed", f"Workflow '{wf.name}' failed: {e}", entity_type="workflow", entity_id=wf.id,
                       actor=f"workflow:{wf.id}", level="error", notify="Workflow failed")
            db.commit()
            return run
    run.status, run.finished_at = "completed", datetime.now(timezone.utc)
    events.log(db, "workflow.completed", f"Workflow '{wf.name}' completed", entity_type="workflow", entity_id=wf.id,
               actor=f"workflow:{wf.id}")
    db.commit()
    return run


def trigger(db: Session, wf: Workflow, payload: dict) -> WorkflowRun:
    run = WorkflowRun(workflow_id=wf.id, trigger_payload=payload)
    db.add(run)
    wf.last_run_at = datetime.now(timezone.utc)
    if not matches(wf.conditions, payload):
        run.status, run.finished_at = "skipped", datetime.now(timezone.utc)
        run.log = [{"status": "skipped", "reason": "conditions not met"}]
        db.commit()
        return run
    db.commit()  # the run must survive a rollback in advance()
    return advance(db, run)


def resume_after_approval(db: Session, ap: Approval) -> None:
    run = db.get(WorkflowRun, ap.workflow_run_id)
    if not run or run.status != "waiting_approval":
        return
    if ap.status == "approved":
        run.status = "running"
        run.log = [*run.log, {"approved_action": ap.payload["index"]}]
        advance(db, run)
    else:
        run.status, run.finished_at, run.error = "rejected", datetime.now(timezone.utc), "action rejected by user"
        db.commit()


# ---------- event + schedule triggers ----------

def _event_worker(ev: dict) -> None:
    if ev.get("bulk_import"):  # a bulk import is not a live action: re-running automations for each record would spam
        return
    with SessionLocal() as db:
        for wf in db.scalars(select(Workflow).where(Workflow.enabled)):
            pattern = (wf.trigger or {}).get("event", "")
            # Agent events can come from runs this workflow started; a cooldown breaks that loop.
            recent = wf.last_run_at and datetime.now(timezone.utc) - wf.last_run_at < timedelta(seconds=60)
            if ev.get("actor", "").startswith("agent:") and recent:
                continue
            if wf.trigger.get("type") == "event" and pattern and (
                    ev["type"] == pattern or (pattern.endswith("*") and ev["type"].startswith(pattern[:-1]))):
                try:
                    trigger(db, wf, ev)
                except Exception:
                    log.exception("workflow %s failed on event", wf.id)
                    db.rollback()


def on_event(ev: dict) -> None:
    if ev.get("actor", "").startswith("workflow:") or ev["type"].startswith(("workflow.", "approval.")):
        return
    _pool.submit(_event_worker, ev)


def notify_deadlines(db: Session) -> int:
    """One notification per open task that falls due within 24h (or is overdue)."""
    from ..models import Task
    soon = datetime.now(timezone.utc) + timedelta(hours=24)
    n = 0
    for t in db.scalars(select(Task).where(Task.status.in_(["todo", "in_progress", "blocked"]), Task.due_date.is_not(None), Task.due_date <= soon)):
        if any(h.get("event") == "due_notified" for h in t.history):
            continue
        t.history = [*t.history, {"at": datetime.now(timezone.utc).isoformat(), "by": "system", "event": "due_notified"}]
        overdue = t.due_date < datetime.now(timezone.utc)
        events.log(db, "task.due", f"{'Overdue' if overdue else 'Due soon'}: {t.title}", entity_type="task", entity_id=t.id,
                   actor="system", level="warn" if overdue else "info", notify="Task overdue" if overdue else "Task due within 24 hours")
        n += 1
    db.commit()
    return n


def archive_expired(db: Session) -> int:
    """Memory lifecycle: an active memory past its expiry date is archived (kept, restorable), never deleted. Pinned ones stay."""
    from ..models import Memory
    from . import memory
    n = 0
    for m in db.scalars(select(Memory).where(Memory.status == "active", Memory.pinned.is_(False), Memory.expires_at.is_not(None),
                                             Memory.expires_at < datetime.now(timezone.utc)).limit(200)):
        memory.update(db, m, {"status": "archived"}, actor="system")
        n += 1
    db.commit()
    return n


HEARTBEAT: dict = {"at": None, "error": None}  # read by system diagnostics


def run_due() -> int:
    n = 0
    with SessionLocal() as db:
        notify_deadlines(db)
        archive_expired(db)
        now = datetime.now(timezone.utc)
        for wf in db.scalars(select(Workflow).where(Workflow.enabled)):
            every = (wf.trigger or {}).get("every_minutes")
            if wf.trigger.get("type") == "schedule" and every and (
                    not wf.last_run_at or wf.last_run_at + timedelta(minutes=float(every)) <= now):
                trigger(db, wf, {"type": "schedule", "at": now.isoformat(), "summary": f"Scheduled run of {wf.name}"})
                n += 1
    return n


async def scheduler_loop() -> None:
    while True:
        await asyncio.sleep(30)
        try:
            await asyncio.to_thread(run_due)
            HEARTBEAT.update(at=datetime.now(timezone.utc).isoformat(), error=None)
        except Exception as e:
            HEARTBEAT.update(error=str(e)[:300])
            log.exception("scheduler tick failed")

