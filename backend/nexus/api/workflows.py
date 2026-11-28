from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import Agent, Approval, Workflow, WorkflowRun
from ..services import agents, tools, workflows as svc
from .common import get_or_404, router, row

r = router("workflows", "workflows")
approvals_r = router("approvals", "approvals")


class Action(BaseModel):
    type: str
    params: dict = {}
    requires_approval: bool = False


class WorkflowIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    enabled: bool = True
    trigger: dict = {"type": "manual"}
    conditions: list[dict] = []
    actions: list[Action] = Field(min_length=1)


def _validate(body: WorkflowIn) -> None:
    t = body.trigger.get("type")
    if t not in ("manual", "schedule", "event"):
        raise HTTPException(400, "trigger.type must be manual, schedule or event")
    if t == "schedule" and not (isinstance(body.trigger.get("every_minutes"), (int, float)) and body.trigger["every_minutes"] >= 1):
        raise HTTPException(400, "schedule triggers need every_minutes >= 1")
    if t == "event" and not body.trigger.get("event"):
        raise HTTPException(400, "event triggers need an event name, e.g. memory.created or task.*")
    for a in body.actions:
        if a.type not in svc.ACTION_TYPES:
            raise HTTPException(400, f"Unknown action '{a.type}'")
    for c in body.conditions:
        if c.get("op", "equals") not in svc.OPS or not c.get("field"):
            raise HTTPException(400, f"Conditions need a field and op in {svc.OPS}")
        if str(c["field"]).split(".")[0] not in svc.PAYLOAD_FIELDS:
            raise HTTPException(400, f"“{c['field']}” is not part of an event. Use one of: {', '.join(svc.PAYLOAD_FIELDS)} "
                                     "(task status changes appear in summary, e.g. summary contains “→ blocked”).")


@r.get("/meta")
def meta():
    return {"actions": svc.ACTION_TYPES, "ops": svc.OPS, "fields": [f for f in svc.PAYLOAD_FIELDS if f != "data"],
            "events": ["memory.created", "memory.proposed", "memory.updated", "task.created", "task.updated", "task.proposed",
                       "decision.recorded", "document.uploaded", "project.created", "agent.run_completed",
                       "agent.run_failed", "integration.synced", "task.*", "memory.*"]}


class DraftIn(BaseModel):
    request: str = Field(min_length=5, max_length=2000)


@r.post("/draft")
def draft(body: DraftIn, db: Session = Depends(get_db)):
    """Describe an automation in plain words; returns an unsaved, disabled draft for the builder to review."""
    from ..services import intelligence, providers
    m = meta()
    try:
        return intelligence.draft_workflow(db, body.request, actions_=m["actions"], ops=m["ops"], events_=m["events"])
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@r.get("")
def list_workflows(db: Session = Depends(get_db)):
    out = []
    for w in db.scalars(select(Workflow).order_by(Workflow.id)):
        last = db.scalar(select(WorkflowRun).where(WorkflowRun.workflow_id == w.id).order_by(WorkflowRun.id.desc()).limit(1))
        out.append(row(w, last_run=row(last) if last else None))
    return out


@r.post("")
def create(body: WorkflowIn, db: Session = Depends(get_db)):
    _validate(body)
    w = Workflow(**{**body.model_dump(), "actions": [a.model_dump() for a in body.actions]})
    db.add(w)
    db.flush()
    events.log(db, "workflow.created", f"Workflow created: {w.name}", entity_type="workflow", entity_id=w.id)
    db.commit()
    return row(w)


@r.get("/{wid}")
def detail(wid: int, db: Session = Depends(get_db)):
    w = get_or_404(db, Workflow, wid)
    runs = db.scalars(select(WorkflowRun).where(WorkflowRun.workflow_id == wid).order_by(WorkflowRun.id.desc()).limit(30))
    return row(w, runs=[row(x) for x in runs])


@r.put("/{wid}")
def update(wid: int, body: WorkflowIn, db: Session = Depends(get_db)):
    _validate(body)
    w = get_or_404(db, Workflow, wid)
    for k, v in {**body.model_dump(), "actions": [a.model_dump() for a in body.actions]}.items():
        setattr(w, k, v)
    db.commit()
    return row(w)


@r.post("/{wid}/run")
def run_now(wid: int, db: Session = Depends(get_db)):
    w = get_or_404(db, Workflow, wid)
    run = svc.trigger(db, w, {"type": "manual", "summary": f"Manual run of {w.name}",
                              "at": datetime.now(timezone.utc).isoformat()})
    return row(run)


@r.delete("/{wid}")
def delete(wid: int, db: Session = Depends(get_db)):
    w = get_or_404(db, Workflow, wid)
    db.delete(w)
    db.commit()
    return {"ok": True}


# ---------------- approvals ----------------

@approvals_r.get("")
def list_approvals(status: str | None = "pending", db: Session = Depends(get_db)):
    q = select(Approval).order_by(Approval.created_at.desc()).limit(100)
    if status:
        q = q.where(Approval.status == status)
    return [row(a) for a in db.scalars(q)]


def _decide(db: Session, ap: Approval, status: str) -> Approval:
    if ap.status != "pending":
        raise HTTPException(400, "Approval already decided")
    ap.status, ap.decided_at = status, datetime.now(timezone.utc)
    events.log(db, f"approval.{status}", f"{ap.title} — {status}", entity_type="approval", entity_id=ap.id, actor="user")
    if ap.kind == "tool_call" and status == "approved":
        agent = db.get(Agent, ap.payload.get("agent_id"))
        tool = db.scalar(select(tools.Tool).where(tools.Tool.name == ap.payload["tool"]))
        try:
            if not tool or not tool.enabled:
                raise ValueError("tool is no longer available")
            ap.result = {"ok": True, "result": tools.run_tool(tools.Ctx(db, agent, None), tool, ap.payload.get("args", {}))}
        except Exception as e:
            ap.result = {"ok": False, "error": str(e)[:500]}
        db.commit()
    elif ap.kind == "workflow_action":
        db.commit()
        svc.resume_after_approval(db, ap)
    else:
        db.commit()
    return ap


@approvals_r.post("/{aid}/approve")
def approve(aid: int, db: Session = Depends(get_db)):
    return row(_decide(db, get_or_404(db, Approval, aid), "approved"))


@approvals_r.post("/{aid}/reject")
def reject(aid: int, db: Session = Depends(get_db)):
    return row(_decide(db, get_or_404(db, Approval, aid), "rejected"))


@approvals_r.post("/{aid}/review")
def security_review(aid: int, db: Session = Depends(get_db)):
    """Ask the Security Agent to assess a pending action before the user decides."""
    ap = get_or_404(db, Approval, aid)
    sec = db.scalar(select(Agent).where(Agent.slug == "security"))
    if not sec:
        raise HTTPException(400, "Security Agent not found")
    import json
    try:
        run = agents.start(db, sec, f"Review this pending action and recommend approve or reject.\nTitle: {ap.title}\n"
                                    f"Requested by: {ap.requested_by}\nPayload: {json.dumps(ap.payload)[:3000]}")
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"run_id": run.id}
