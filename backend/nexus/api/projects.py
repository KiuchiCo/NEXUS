from datetime import datetime
from typing import Literal

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import Agent, Decision, Document, Memory, Project, Task
from ..services import graph, intelligence, records
from .common import check_fresh, get_or_404, router, row

r = router("projects", "projects")
Status = Literal["planning", "active", "paused", "done", "archived"]


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    status: Status = "active"
    objectives: list[str] = []
    milestones: list[dict] = []
    notes: str = ""


class ProjectPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    status: Status | None = None
    objectives: list[str] | None = None
    milestones: list[dict] | None = None
    notes: str | None = None
    expected_updated_at: datetime | None = None


def progress(db: Session) -> dict[int, dict]:
    rows = db.execute(select(Task.project_id, Task.status, func.count()).where(Task.project_id.is_not(None))
                      .group_by(Task.project_id, Task.status)).all()
    out: dict[int, dict] = {}
    for pid, st, n in rows:
        d = out.setdefault(pid, {"total": 0, "done": 0, "open": 0})
        if st in ("proposed", "rejected"):
            continue
        d["total"] += n
        d["done" if st == "done" else "open"] += n
    for d in out.values():
        d["progress"] = round(100 * d["done"] / d["total"]) if d["total"] else 0
    return out


@r.get("")
def list_projects(status: str | None = None, db: Session = Depends(get_db)):
    q = select(Project).order_by(Project.updated_at.desc())
    if status:
        q = q.where(Project.status == status)
    prog = progress(db)
    mem = dict(db.execute(select(Memory.project_id, func.count()).group_by(Memory.project_id)).all())
    return [row(p, stats=prog.get(p.id, {"total": 0, "done": 0, "open": 0, "progress": 0}), memories=mem.get(p.id, 0),
                health=intelligence.project_health(db, p)["status"]) for p in db.scalars(q)]


@r.post("")
def create(body: ProjectIn, db: Session = Depends(get_db)):
    p = Project(**body.model_dump())
    db.add(p)
    records.sync(db, p)
    events.log(db, "project.created", f"Project created: {p.name}", entity_type="project", entity_id=p.id)
    db.commit()
    return row(p)


@r.get("/{pid}")
def detail(pid: int, db: Session = Depends(get_db)):
    p = get_or_404(db, Project, pid)
    tasks = list(db.scalars(select(Task).where(Task.project_id == pid).order_by(Task.updated_at.desc())))
    decs = list(db.scalars(select(Decision).where(Decision.project_id == pid).order_by(Decision.decided_at.desc())))
    docs = list(db.scalars(select(Document).where(Document.project_id == pid).order_by(Document.created_at.desc())))
    mems = list(db.scalars(select(Memory).where(Memory.project_id == pid, Memory.status != "archived")
                           .order_by(Memory.updated_at.desc()).limit(100)))
    all_agents = list(db.scalars(select(Agent)))
    agents = [a for a in all_agents if not a.project_ids or pid in a.project_ids]
    from ..models import AgentRun, Conversation
    names = {a.id: a.name for a in agents}
    runs = [row(r, steps=None, context=None, agent_name=names.get(r.agent_id)) for r in db.scalars(
        select(AgentRun).where(AgentRun.project_id == pid, AgentRun.parent_run_id.is_(None)).order_by(AgentRun.created_at.desc()).limit(15))]
    convs = [row(c) for c in db.scalars(select(Conversation).where(Conversation.project_id == pid).order_by(Conversation.updated_at.desc()).limit(10))]
    timeline = sorted([{"at": t.created_at, "kind": "task", "id": t.id, "label": t.title} for t in tasks]
                      + [{"at": d.decided_at, "kind": "decision", "id": d.id, "label": d.title} for d in decs]
                      + [{"at": d.created_at, "kind": "document", "id": d.id, "label": d.title} for d in docs]
                      + [{"at": m.created_at, "kind": "memory", "id": m.id, "label": m.title} for m in mems],
                      key=lambda x: x["at"], reverse=True)[:60]
    node = graph.node_for(db, "project", pid)
    nodes, edges = graph.neighborhood(db, [node.id], depth=1, limit=80) if node else ([], [])
    return row(p, stats=progress(db).get(pid, {"total": 0, "done": 0, "open": 0, "progress": 0}), health=intelligence.project_health(db, p),
               tasks=[row(t) for t in tasks], decisions=[row(d) for d in decs],
               documents=[row(d, text=None) for d in docs], memories=[row(m) for m in mems],
               agents=[{"id": a.id, "name": a.name, "role": a.role} for a in agents], all_agents=len(agents) == len(all_agents), timeline=timeline, runs=runs, conversations=convs,
               graph={"nodes": [graph.node_json(n) for n in nodes], "edges": [graph.edge_json(e) for e in edges]})


@r.patch("/{pid}")
def update(pid: int, body: ProjectPatch, db: Session = Depends(get_db)):
    p = get_or_404(db, Project, pid)
    data = body.model_dump(exclude_unset=True)
    check_fresh(p, data)
    for k, v in data.items():
        setattr(p, k, v)
    records.sync(db, p)
    events.log(db, "project.updated", f"Project updated: {p.name}", entity_type="project", entity_id=p.id)
    db.commit()
    return row(p)


@r.delete("/{pid}")
def delete(pid: int, db: Session = Depends(get_db)):
    p = get_or_404(db, Project, pid)
    records.drop(db, "project", pid)
    events.log(db, "project.deleted", f"Project deleted: {p.name}", entity_type="project", entity_id=pid)
    db.delete(p)  # tasks/memories/documents keep existing, unlinked (FK SET NULL)
    db.commit()
    return {"ok": True}
