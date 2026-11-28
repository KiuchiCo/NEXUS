"""Intelligence hub API: overview, Action Centre, briefings, resume work and the planner."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import (Agent, AgentRun, Conversation, Decision, Document, GraphEdge, Memory, Project, Task, Workflow, WorkflowRun)
from ..services import intelligence as svc, providers
from .common import get_or_404, router, row

r = router("intelligence", "intelligence")


def _ai(fn):
    """Model errors become a clear 400/502 instead of a stack trace."""
    try:
        return fn()
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@r.get("/overview")
def overview(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    week = now - timedelta(days=7)
    cnt = lambda m, *w: db.scalar(select(func.count(m.id)).where(*w))  # noqa: E731
    projects = list(db.scalars(select(Project).where(Project.status.in_(["active", "planning", "paused"])).order_by(Project.updated_at.desc())))
    runs = db.execute(select(AgentRun.status, func.count(AgentRun.id)).where(AgentRun.created_at >= week).group_by(AgentRun.status)).all()
    return {
        "projects": [{"id": p.id, "name": p.name, "status": p.status, "health": svc.project_health(db, p)} for p in projects[:12]],
        "tasks": {"open": cnt(Task, Task.status.in_(svc.OPEN)),
                  "overdue": cnt(Task, Task.status.in_(svc.OPEN), Task.due_date < now),
                  "due_week": cnt(Task, Task.status.in_(svc.OPEN), Task.due_date >= now, Task.due_date < now + timedelta(days=7)),
                  "done_week": cnt(Task, Task.status == "done", Task.completed_at >= week)},
        "agents": {"active": cnt(Agent, Agent.status == "active"), "runs_week": dict(runs),
                   "running": cnt(AgentRun, AgentRun.status.in_(["queued", "running"]))},
        "workflows": {"enabled": cnt(Workflow, Workflow.enabled), "runs_week": cnt(WorkflowRun, WorkflowRun.started_at >= week),
                      "failed_week": cnt(WorkflowRun, WorkflowRun.status == "failed", WorkflowRun.started_at >= week)},
        "knowledge": {"learned_week": cnt(Memory, Memory.status == "active", Memory.layer != "episodic", Memory.created_at >= week),
                      "updated_week": cnt(Memory, Memory.updated_at >= week, Memory.created_at < week),
                      "relationships_week": cnt(GraphEdge, GraphEdge.created_at >= week),
                      "proposed": cnt(Memory, Memory.status == "proposed")},
        "important_memories": [row(m) for m in db.scalars(select(Memory).where(Memory.status == "active", Memory.layer != "episodic",
                               (Memory.pinned | (Memory.importance >= 4))).order_by(Memory.pinned.desc(), Memory.importance.desc(),
                                                                                    Memory.updated_at.desc()).limit(6))],
        "recent_decisions": [row(d) for d in db.scalars(select(Decision).order_by(Decision.decided_at.desc()).limit(5))],
        "recent_documents": [{"id": d.id, "title": d.title, "category": d.category, "created_at": d.created_at}
                             for d in db.scalars(select(Document).where(Document.category.not_in(["briefing", "continuation"]))
                                                 .order_by(Document.created_at.desc()).limit(5))],
    }


# ---------------- Action Centre ----------------

@r.get("/actions")
def actions(project_id: int | None = None, db: Session = Depends(get_db)):
    return svc.actions(db, project_id)


class StateIn(BaseModel):
    state: Literal["dismissed", "snoozed", "accepted", "active"]
    hours: int | None = Field(None, ge=1, le=24 * 90)


@r.post("/actions/state")
def set_state(key: str, body: StateIn, db: Session = Depends(get_db)):
    """Dismiss, snooze or accept an Action Centre item or a recommendation (insight); 'active' restores it."""
    if not key or len(key) > 200:
        raise HTTPException(400, "Invalid key")
    if body.state == "snoozed" and not body.hours:
        raise HTTPException(400, "Snoozing needs a number of hours")
    if body.state == "active":
        from ..models import ActionState
        s = db.get(ActionState, key)
        if s:
            db.delete(s)
    else:
        svc.set_state(db, key, body.state, body.hours if body.state == "snoozed" else None)
    db.commit()
    return {"ok": True}


# ---------------- Briefings & resume ----------------

class BriefingIn(BaseModel):
    kind: Literal["daily", "weekly", "project", "resume"]
    project_id: int | None = None
    conversation_id: int | None = None
    save: bool = False


@r.post("/briefings")
def briefing(body: BriefingIn, db: Session = Depends(get_db)):
    if body.project_id:
        get_or_404(db, Project, body.project_id)
    if body.conversation_id:
        get_or_404(db, Conversation, body.conversation_id)
    out = _ai(lambda: svc.briefing(db, body.kind, project_id=body.project_id, conversation_id=body.conversation_id, save=body.save))
    db.commit()
    return out


class SaveBriefingIn(BaseModel):
    kind: Literal["daily", "weekly", "project", "resume"]
    title: str = Field(min_length=1, max_length=300)
    text: str = ""
    facts: str = Field(min_length=1)
    project_id: int | None = None


@r.post("/briefings/save")
def save_briefing(body: SaveBriefingIn, db: Session = Depends(get_db)):
    """Save a briefing the user already reviewed, without generating it again."""
    d = svc.save_briefing(db, body.model_dump())
    db.commit()
    return {"document_id": d.id}


@r.get("/briefings")
def briefings(project_id: int | None = None, db: Session = Depends(get_db)):
    q = select(Document).where(Document.category.in_(["briefing", "continuation"])).order_by(Document.created_at.desc()).limit(30)
    if project_id:
        q = q.where(Document.project_id == project_id)
    return [{"id": d.id, "title": d.title, "category": d.category, "project_id": d.project_id, "created_at": d.created_at}
            for d in db.scalars(q)]


@r.get("/resume-candidates")
def resume_candidates(db: Session = Depends(get_db)):
    """What could be resumed: projects and conversations with recent work, newest first."""
    projects = db.execute(select(Project.id, Project.name, func.max(AgentRun.created_at)).join(AgentRun, AgentRun.project_id == Project.id)
                          .group_by(Project.id).order_by(func.max(AgentRun.created_at).desc()).limit(6)).all()
    convs = db.scalars(select(Conversation).order_by(Conversation.updated_at.desc()).limit(6))
    active = db.scalars(select(Project).where(Project.status.in_(["active", "planning"])).order_by(Project.updated_at.desc()).limit(6))
    seen = {p[0] for p in projects}
    return {"projects": [{"id": i, "name": n, "last_work": t} for i, n, t in projects]
            + [{"id": p.id, "name": p.name, "last_work": p.updated_at} for p in active if p.id not in seen],
            "conversations": [{"id": c.id, "title": c.title, "project_id": c.project_id, "last_work": c.updated_at} for c in convs]}


# ---------------- Planner ----------------

class PlanIn(BaseModel):
    objective: str = Field(min_length=5, max_length=4000)
    constraints: str = Field("", max_length=4000)
    project_id: int | None = None


@r.post("/plan")
def plan(body: PlanIn, db: Session = Depends(get_db)):
    if body.project_id:
        get_or_404(db, Project, body.project_id)
    out = _ai(lambda: svc.plan(db, body.objective, constraints=body.constraints, project_id=body.project_id))
    events.log(db, "plan.generated", f"Plan drafted: {body.objective[:100]}", actor="agent:planning")
    db.commit()
    return out


class ApplyIn(BaseModel):
    plan: dict
    project_id: int | None = None
    new_project: str | None = Field(None, max_length=200)


@r.post("/plan/apply")
def apply_plan(body: ApplyIn, db: Session = Depends(get_db)):
    if body.project_id:
        get_or_404(db, Project, body.project_id)
    out = _ai(lambda: svc.apply_plan(db, body.plan, project_id=body.project_id, new_project=(body.new_project or "").strip() or None))
    db.commit()
    return out
