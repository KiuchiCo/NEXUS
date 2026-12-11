"""Workflow engine: manual / scheduled / event triggers → conditions → ordered actions.
Actions marked requires_approval (and any consequential tool) pause the run until the user
approves. Events caused by workflows never trigger workflows (no loops)."""
import asyncio
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..db import SessionLocal
from ..models import Agent, Approval, Integration, Notification, Project, Task, Tool, Workflow, WorkflowRun
from ..security import action_secrets, decrypt, encrypt, redact_action
from . import approvals, memory, records, tools

log = logging.getLogger("nexus.workflows")
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="workflow")
ACTION_TYPES = ["create_task", "create_memory", "run_agent", "notify", "run_tool", "sync_integration", "update_project", "update_graphify"]
OPS = ["equals", "not_equals", "contains", "exists"]


# What an event or scheduled run carries; conditions can only test these (data.* for event details).
PAYLOAD_FIELDS = ("type", "summary", "entity_type", "entity_id", "actor", "level", "data", "at")


class WorkflowSelection(NamedTuple):
    id: int
    revision: int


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
        def replace(match):
            field = _field(payload, match.group(1))
            return "" if field is None else str(field)
        return re.sub(r"\{\{\s*([\w.]+)\s*\}\}", replace, value)
    if isinstance(value, dict):
        return {k: render(v, payload) for k, v in value.items()}
    if isinstance(value, list):
        return [render(v, payload) for v in value]
    return value


def _payload(run: WorkflowRun) -> dict:
    """Keep the API-visible event snapshot redacted and resolve actions from encrypted input."""
    if run.trigger_payload_enc:
        decrypted = decrypt(run.trigger_payload_enc)
        if not decrypted:
            raise approvals.DispatchDenied("The stored workflow trigger payload cannot be decrypted")
        return json.loads(decrypted)
    return run.trigger_payload or {}


def _event_selects_scope(action: dict) -> bool:
    """An event may fill action content; event-selected resources need a fresh approval."""
    params = action.get("params", {})
    fields = {"run_tool": ("tool", "args"), "run_agent": ("agent",), "sync_integration": ("integration_id",),
              "create_task": ("project_id",), "update_project": ("project_id",)}.get(action.get("type"), ())
    def templated(value):
        if isinstance(value, str):
            return bool(re.search(r"\{\{\s*[\w.]+\s*\}\}", value))
        if isinstance(value, dict):
            return any(templated(item) for item in value.values())
        if isinstance(value, list):
            return any(templated(item) for item in value)
        return False
    return any(templated(params.get(field)) for field in fields)


def _safe_content(params: dict, fields: tuple[str, ...], secrets: set[str]) -> dict:
    """Redact free text while leaving already-authorized identifiers and enums exact."""
    safe = dict(params)
    for field in fields:
        if isinstance(safe.get(field), str):
            safe[field] = redact_action(safe[field], secrets)
        elif field == "tags" and isinstance(safe.get(field), list):
            safe[field] = [redact_action(item, secrets) if isinstance(item, str) else item for item in safe[field]]
    return safe


def _resolve_action(db: Session, action: dict, payload: dict) -> tuple[dict, dict, bool]:
    """Resolve parameters and authorize the target under the execution lock."""
    action_type = action["type"]
    p = render(action.get("params", {}), payload)
    needs_approval = action.get("requires_approval", False)
    target = {"type": action_type}
    if action_type == "run_tool":
        tool, identity = approvals.tool_target(db, p.get("tool"), p.get("args", {}), lock=True)
        p = {"tool": tool.name, "args": p.get("args", {})}
        target.update(identity)
        needs_approval = needs_approval or tool.consequential
    elif action_type == "run_agent":
        agent = db.scalar(select(Agent).where(Agent.slug == p.get("agent")).with_for_update()
                          .execution_options(populate_existing=True))
        if not agent:
            slug = redact_action(str(p.get("agent", "")))[:80]
            raise approvals.DispatchDenied(f"Unknown agent '{slug}'")
        if agent.status != "active" or agent.lifecycle_state != "active":
            raise approvals.DispatchDenied("The workflow's target agent is unavailable")
        p = {"agent": agent.slug, "prompt": p.get("prompt", "")}
        target.update(id=agent.id, grants=approvals.agent_grants(agent))
    elif action_type == "sync_integration":
        integration = approvals.lock_row(db, Integration, int(p.get("integration_id", 0)))
        if not integration or integration.status != "connected":
            raise approvals.DispatchDenied("The workflow's target integration is unavailable")
        p = {"integration_id": integration.id}
        target.update(id=integration.id, kind=integration.kind,
                      signature=approvals.digest({"config": integration.config, "credentials": integration.credentials_enc}))
    elif action_type in ("create_task", "update_project"):
        project_id = int(p["project_id"]) if p.get("project_id") else None
        if (project_id or action_type == "update_project") and not approvals.lock_row(db, Project, project_id):
            raise approvals.DispatchDenied("The workflow's target project is unavailable")
        target["project_id"] = project_id
        if action_type == "create_task":
            p = {"title": p.get("title", "Workflow task")[:300], "description": p.get("description", ""),
                 "priority": p.get("priority", "medium"), "project_id": project_id}
        else:
            p = {"project_id": project_id, "status": p.get("status"), "note": p.get("note")}
    elif action_type == "create_memory":
        p = {"title": p.get("title", "Workflow note"), "content": p.get("content", ""),
             "type": p.get("type", "fact"), "layer": p.get("layer", "semantic"), "tags": p.get("tags", [])}
    elif action_type == "notify":
        p = {"title": p.get("title", "Workflow"), "body": p.get("body", "")}
    elif action_type == "update_graphify":
        p = {}
    else:
        raise approvals.DispatchDenied("Workflow action is unsupported")
    approvals.digest(p)
    return {"type": action_type, "params": p}, target, needs_approval


def _do(db: Session, run: WorkflowRun, action: dict) -> str:
    p, actor = action["params"], f"workflow:{run.workflow_id}"
    secrets = action_secrets([p, _payload(run)])
    t = action["type"]
    if t == "create_task":
        safe_params = _safe_content(p, ("title", "description", "notes", "context"), secrets)
        task = Task(**safe_params, created_by=actor)
        db.add(task)
        records.sync(db, task)
        events.log(db, "task.created", f"Task: {task.title}", entity_type="task", entity_id=task.id, actor=actor)
        return f"created task #{task.id}"
    if t == "create_memory":
        safe_params = _safe_content(p, ("title", "content", "tags"), secrets)
        m = memory.create(db, safe_params,
                          actor=actor, sources=[{"source_type": "event", "detail": f"workflow run #{run.id}"}])
        return f"created memory #{m.id}"
    if t == "notify":
        safe_params = _safe_content(p, ("title", "body"), secrets)
        db.add(Notification(**safe_params, level="info"))
        return "notification sent"
    if t == "run_agent":
        from . import agents
        a = db.scalar(select(Agent).where(Agent.slug == p.get("agent")))
        if not a:
            raise ValueError(f"unknown agent '{p.get('agent')}'")
        prompt = _safe_content(p, ("prompt",), secrets).get("prompt", "")
        r = agents.start(db, a, prompt)
        return f"started agent run #{r.id}"
    if t == "run_tool":
        tool = db.scalar(select(Tool).where(Tool.name == p["tool"]))
        ctx = tools.Ctx(db, None, None, workflow_actor=actor)
        tools.require_permission(ctx, tool)
        result = tools.run_tool(ctx, tool, p["args"])
        if tools.reported_failure(result):
            raise tools.ReportedFailure("The workflow tool reported an execution failure")
        return str(redact_action(result, action_secrets(p["args"]) | action_secrets(result)))[:1000]
    if t == "sync_integration":
        from . import integrations
        import json
        i = db.get(Integration, int(p.get("integration_id", 0)))
        if not i:
            raise ValueError("integration not found")
        return f"synced {integrations.sync(db, i, json.loads(decrypt(i.credentials_enc) or '{}'))} items"
    if t == "update_project":
        proj = db.get(Project, int(p.get("project_id") or 0))
        if not proj:
            raise ValueError("project not found")
        if p.get("status"):
            proj.status = p["status"]
        safe_note = _safe_content(p, ("note",), secrets).get("note")
        if safe_note:
            proj.notes = f"{proj.notes}\n{safe_note}".strip()
        records.sync(db, proj)
        events.log(db, "project.updated", f"Project updated by workflow: {proj.name}", entity_type="project", entity_id=proj.id, actor=actor)
        return f"updated project #{proj.id}"
    if t == "update_graphify":
        from . import graphify
        out = graphify.update()
        events.log(db, "graphify.updated", f"Graphify synchronized — {out['after']['nodes']} entities and {out['after']['edges']} relationships", actor=actor)
        return f"graph has {out['after']['nodes']} nodes"
    raise ValueError(f"unknown action type '{t}'")


def advance(db: Session, run: WorkflowRun | None) -> WorkflowRun | None:
    """Execute admitted steps in order and pause for an explicit decision when required."""
    if run is None:
        return None
    run_id, workflow_id = run.id, run.workflow_id
    while True:
        policy = approvals.dispatch_policy(db)
        wf = approvals.lock_row(db, Workflow, workflow_id)
        run = approvals.lock_row(db, WorkflowRun, run_id)
        if not run or run.status != "running":
            db.commit()
            return run
        if not wf or not wf.enabled or wf.revision != run.workflow_revision or policy.get("execution_stopped"):
            run.status, run.error, run.finished_at = "blocked", "Workflow execution is no longer authorized", datetime.now(timezone.utc)
            db.commit()
            return run
        if run.next_action >= len(wf.actions):
            run.status, run.finished_at = "completed", datetime.now(timezone.utc)
            events.log(db, "workflow.completed", f"Workflow '{wf.name}' completed", entity_type="workflow", entity_id=wf.id,
                       actor=f"workflow:{wf.id}")
            db.commit()
            return run
        raw_action = wf.actions[run.next_action]
        source_payload = run.trigger_payload or {}
        try:
            event_scoped = wf.trigger.get("type") == "event" and _event_selects_scope(raw_action)
            source_payload = _payload(run)
            action, target, needs_approval = _resolve_action(db, raw_action, source_payload)
            needs_approval = needs_approval or event_scoped
            if needs_approval:
                binding = {"principal": {"type": "workflow", "id": wf.id}, "workflow_revision": wf.revision,
                           "workflow_run_id": run.id, "index": run.next_action, "action": action, "target": target}
                preview = {**binding, "target": {k: v for k, v in target.items() if k not in ("signature", "grants")}}
                ap = approvals.request(db, kind="workflow_action", title=f"Workflow '{wf.name}': {action['type']}",
                                       actor=f"workflow:{wf.id}", binding=binding, preview=preview, workflow_run_id=run.id)
                run.status = "waiting_approval"
                run.log = [*run.log, {"action": run.next_action, "status": "waiting_approval", "approval_id": ap.id}]
                db.commit()
                return run
            execute_step(db, run, action)
            db.commit()
        except Exception as e:
            db.rollback()
            run = approvals.lock_row(db, WorkflowRun, run_id)
            if run:
                # The encrypted source can be unreadable (for example after a key
                # rotation). Record a terminal generic failure from the safe view;
                # never try to decrypt again while handling the decrypt failure.
                error = redact_action(str(e), action_secrets([raw_action, source_payload]))[:500]
                run.log = [*run.log, {"action": run.next_action, "type": raw_action["type"], "status": "error", "error": error}]
                run.status, run.error, run.finished_at = "failed", error, datetime.now(timezone.utc)
                events.log(db, "workflow.failed", f"Workflow failed: {error}", entity_type="workflow", entity_id=workflow_id,
                           actor=f"workflow:{workflow_id}", level="error", notify="Workflow failed")
            db.commit()
            return run


def trigger(db: Session, selected: WorkflowSelection | Workflow, payload: dict) -> WorkflowRun:
    workflow_id, selected_revision = selected.id, selected.revision
    policy = approvals.dispatch_policy(db)
    wf = approvals.lock_row(db, Workflow, workflow_id)
    if wf is None:
        raise approvals.DispatchDenied("Workflow is unavailable")
    run = WorkflowRun(workflow_id=wf.id, workflow_revision=selected_revision,
                      trigger_payload=redact_action(payload, action_secrets(payload)),
                      trigger_payload_enc=encrypt(json.dumps(payload, ensure_ascii=False, separators=(",", ":"))))
    db.add(run)
    if wf.revision != selected_revision or not wf.enabled or policy.get("execution_stopped"):
        run.status, run.finished_at = "blocked", datetime.now(timezone.utc)
        run.error = ("Workflow definition changed before dispatch" if wf.revision != selected_revision else
                     "Workflow execution is paused")
        db.commit()
        return run
    wf.last_run_at = datetime.now(timezone.utc)
    if not matches(wf.conditions, payload):
        run.status, run.finished_at = "skipped", datetime.now(timezone.utc)
        run.log = [{"status": "skipped", "reason": "conditions not met"}]
        db.commit()
        return run
    db.commit()  # the run must survive a rollback in advance()
    return advance(db, run)


def _awaits_approval(run: WorkflowRun | None, ap: Approval) -> bool:
    return bool(run and run.status == "waiting_approval" and run.log
                and run.log[-1].get("approval_id") == ap.id and run.log[-1].get("action") == run.next_action)


def authorize_approval(db: Session, ap: Approval, binding: dict) -> tuple[WorkflowRun, dict]:
    principal = binding["principal"]
    wf = approvals.lock_row(db, Workflow, principal["id"])
    run = approvals.lock_row(db, WorkflowRun, ap.workflow_run_id)
    if not _awaits_approval(run, ap) or run.id != binding["workflow_run_id"] or run.next_action != binding["index"]:
        raise approvals.DispatchDenied("The workflow run is no longer waiting for this approval")
    if (principal["type"] != "workflow" or not wf or not wf.enabled or wf.id != run.workflow_id
            or wf.revision != binding["workflow_revision"] or wf.revision != run.workflow_revision
            or run.next_action >= len(wf.actions)):
        raise approvals.DispatchDenied("The workflow definition has changed. Request a new approval.")
    action, target, _ = _resolve_action(db, wf.actions[run.next_action], _payload(run))
    if approvals.digest([action, target]) != approvals.digest([binding["action"], binding["target"]]):
        raise approvals.DispatchDenied("The resolved workflow action or target has changed")
    return run, binding["action"]


def execute_step(db: Session, run: WorkflowRun, action: dict) -> str:
    msg = _do(db, run, action)
    run.log = [*run.log, {"action": run.next_action, "type": action["type"], "status": "ok", "result": redact_action(msg)}]
    run.next_action += 1
    run.status = "running"
    return msg


def stop_after_approval(db: Session, ap: Approval, state: str, reason: str) -> None:
    run = approvals.lock_row(db, WorkflowRun, ap.workflow_run_id)
    if _awaits_approval(run, ap):
        run.status, run.finished_at, run.error = state, datetime.now(timezone.utc), reason
        run.log = [*run.log, {"action": run.next_action, "status": state, "approval_id": ap.id, "error": reason}]


def reject_approval(db: Session, ap: Approval) -> None:
    stop_after_approval(db, ap, "rejected", "Action rejected by user")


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
                    trigger(db, WorkflowSelection(wf.id, wf.revision), ev)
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
        if approvals.dispatch_policy(db).get("execution_stopped"):
            return n
        db.commit()
        now = datetime.now(timezone.utc)
        for wf in db.scalars(select(Workflow).where(Workflow.enabled)):
            every = (wf.trigger or {}).get("every_minutes")
            if wf.trigger.get("type") == "schedule" and every and (
                    not wf.last_run_at or wf.last_run_at + timedelta(minutes=float(every)) <= now):
                trigger(db, WorkflowSelection(wf.id, wf.revision), {"type": "schedule", "at": now.isoformat(),
                                                                    "summary": f"Scheduled run of {wf.name}"})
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

