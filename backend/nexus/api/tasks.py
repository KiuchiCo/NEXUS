from datetime import datetime, timezone
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import Agent, AgentRun, Project, Task
from ..services import intelligence, memory, providers, records
from .common import check_fresh, get_or_404, page, router, row

r = router("tasks", "tasks")
Status = Literal["proposed", "backlog", "todo", "in_progress", "blocked", "done", "cancelled", "rejected"]
Priority = Literal["low", "medium", "high", "critical"]


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str = ""
    status: Status = "todo"
    priority: Priority = "medium"
    due_date: datetime | None = None
    project_id: int | None = None
    assigned_agent_id: int | None = None
    parent_id: int | None = None
    depends_on: list[int] = []
    notes: str = ""
    context: str = ""
    criteria: str = ""


class TaskPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=300)
    description: str | None = None
    status: Status | None = None
    priority: Priority | None = None
    due_date: datetime | None = None
    project_id: int | None = None
    assigned_agent_id: int | None = None
    parent_id: int | None = None
    depends_on: list[int] | None = None
    progress: int | None = Field(None, ge=0, le=100)
    notes: str | None = None
    context: str | None = None
    criteria: str | None = None
    expected_updated_at: datetime | None = None


def _validate_refs(db: Session, data: dict, task_id: int | None = None) -> None:
    if data.get("project_id"):
        get_or_404(db, Project, data["project_id"])
    if data.get("assigned_agent_id"):
        get_or_404(db, Agent, data["assigned_agent_id"])
    for dep in data.get("depends_on") or []:
        if dep == task_id:
            raise HTTPException(400, "A task cannot depend on itself")
        get_or_404(db, Task, dep)
    if data.get("parent_id") and data["parent_id"] == task_id:
        raise HTTPException(400, "A task cannot be its own parent")


def apply_task_update(db: Session, t: Task, data: dict, actor: str) -> Task:
    """Shared by the API and the update_task agent tool so history and side effects match."""
    changes = {k: v for k, v in data.items() if getattr(t, k) != v}
    for k, v in changes.items():
        setattr(t, k, v)
    if "status" in changes:
        if t.status == "done":
            t.completed_at, t.progress = datetime.now(timezone.utc), 100
            memory.record_episode(db, f"Completed task: {t.title}", f"{t.title}\n{t.description}\nNotes: {t.notes}",
                                  project_id=t.project_id, source_type="task", source_id=t.id, actor=actor)
        elif t.completed_at:
            t.completed_at = None
    if changes:
        t.history = [*t.history, {"at": datetime.now(timezone.utc).isoformat(), "by": actor,
                                  "changes": {k: str(v) for k, v in changes.items()}}]
        records.sync(db, t)
        events.log(db, "task.updated", f"Task updated: {t.title}" + (f" → {t.status}" if "status" in changes else ""),
                   entity_type="task", entity_id=t.id, actor=actor)
    return t


@r.get("")
def list_tasks(status: str | None = None, project_id: int | None = None, priority: str | None = None,
               assigned_agent_id: int | None = None, parent_id: int | None = None, q: str | None = None, sort: str = "updated",
               limit: int = 100, offset: int = 0, db: Session = Depends(get_db)):
    from sqlalchemy import case
    prio = case({"critical": 0, "high": 1, "medium": 2, "low": 3}, value=Task.priority, else_=4)
    order = {"priority": (prio, Task.due_date.asc().nulls_last()), "due": (Task.due_date.asc().nulls_last(),),
             "created": (Task.created_at.desc(),), "title": (Task.title,)}.get(sort, (Task.updated_at.desc(),))
    s = select(Task).order_by(*order)
    for col, val in ((Task.status, status), (Task.project_id, project_id), (Task.priority, priority),
                     (Task.assigned_agent_id, assigned_agent_id), (Task.parent_id, parent_id)):
        if val is not None:
            s = s.where(col == val)
    if q:
        s = s.where(Task.title.ilike(f"%{q}%"))
    items, total = page(db, s, limit, offset)
    waits = intelligence.waiting_on(db, items)
    return {"items": [row(t, waiting_on=[d.id for d in waits.get(t.id, [])]) for t in items], "total": total}


@r.post("")
def create(body: TaskIn, db: Session = Depends(get_db)):
    data = body.model_dump()
    _validate_refs(db, data)
    t = Task(**data, history=[{"at": datetime.now(timezone.utc).isoformat(), "by": "user", "event": "created"}])
    db.add(t)
    records.sync(db, t)
    events.log(db, "task.created", f"Task created: {t.title}", entity_type="task", entity_id=t.id)
    db.commit()
    return row(t)


@r.get("/{tid}")
def detail(tid: int, db: Session = Depends(get_db)):
    t = get_or_404(db, Task, tid)
    subs = db.scalars(select(Task).where(Task.parent_id == tid))
    deps = db.scalars(select(Task).where(Task.id.in_(t.depends_on or [0])))
    blocks = db.scalars(select(Task).where(Task.depends_on.contains([tid])))
    runs = db.scalars(select(AgentRun).where(AgentRun.task_id == tid).order_by(AgentRun.created_at.desc()).limit(5))
    return row(t, subtasks=[row(s) for s in subs], dependencies=[row(d) for d in deps], blocks=[row(b) for b in blocks],
               runs=[{"id": x.id, "agent_id": x.agent_id, "status": x.status, "created_at": x.created_at, "output": (x.output or "")[:600],
                      "error": x.error} for x in runs])


@r.patch("/{tid}")
def update(tid: int, body: TaskPatch, db: Session = Depends(get_db)):
    t = get_or_404(db, Task, tid)
    data = body.model_dump(exclude_unset=True)
    check_fresh(t, data)
    _validate_refs(db, data, tid)
    apply_task_update(db, t, data, "user")
    db.commit()
    return row(t)


@r.post("/{tid}/breakdown")
def breakdown(tid: int, db: Session = Depends(get_db)):
    """Ask the Planning agent for subtasks; they arrive as 'proposed' for the user to approve."""
    t = get_or_404(db, Task, tid)
    try:
        subs = intelligence.breakdown(db, t)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    db.commit()
    return [row(x) for x in subs]


class RunTaskIn(BaseModel):
    agent_id: int | None = None
    instructions: str = Field("", max_length=4000)


@r.post("/{tid}/run")
def run_task(tid: int, body: RunTaskIn, db: Session = Depends(get_db)):
    """Hand the task to an agent with its objective, scope, constraints and success criteria."""
    from ..services import agents as agent_svc
    t = get_or_404(db, Task, tid)
    if t.status in ("proposed", "rejected", "done", "cancelled"):
        raise HTTPException(400, f"A {t.status} task cannot be assigned to an agent")
    a = get_or_404(db, Agent, body.agent_id or t.assigned_agent_id or 0) if (body.agent_id or t.assigned_agent_id) else None
    if not a:
        raise HTTPException(400, "Choose an agent for this task")
    waits = intelligence.waiting_on(db, [t]).get(t.id)
    if waits:
        raise HTTPException(400, "This task is waiting on: " + ", ".join(d.title for d in waits))
    brief = "\n".join(x for x in [
        f"Task #{t.id}: {t.title}", f"Objective: {t.description}" if t.description else "",
        f"Success criteria: {t.criteria}" if t.criteria else "Success criteria: state clearly what you did and what remains.",
        f"Context: {t.context}" if t.context else "", f"Notes: {t.notes}" if t.notes else "",
        f"Constraints and extra instructions: {body.instructions}" if body.instructions else "",
        "Report the result and whether each criterion is met. Do not mark the task done; the owner reviews it."] if x)
    try:
        run = agent_svc.start(db, a, brief, project_id=t.project_id, task_id=t.id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    apply_task_update(db, t, {"assigned_agent_id": a.id, "status": "in_progress"}, "user")
    db.commit()
    return {"run_id": run.id, "agent_id": a.id}


@r.post("/{tid}/approve")
def approve(tid: int, db: Session = Depends(get_db)):
    t = get_or_404(db, Task, tid)
    if t.status != "proposed":
        raise HTTPException(400, "Task is not awaiting approval")
    apply_task_update(db, t, {"status": "todo"}, "user")
    db.commit()
    return row(t)


@r.post("/{tid}/reject")
def reject(tid: int, db: Session = Depends(get_db)):
    t = get_or_404(db, Task, tid)
    if t.status != "proposed":
        raise HTTPException(400, "Task is not awaiting approval")
    apply_task_update(db, t, {"status": "rejected"}, "user")
    db.commit()
    return row(t)


@r.delete("/{tid}")
def delete(tid: int, db: Session = Depends(get_db)):
    t = get_or_404(db, Task, tid)
    records.drop(db, "task", tid)
    events.log(db, "task.deleted", f"Task deleted: {t.title}", entity_type="task", entity_id=tid)
    db.delete(t)
    db.commit()
    return {"ok": True}
