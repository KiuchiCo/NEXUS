from datetime import datetime
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import Agent, Decision, Document, Memory, Project, Task
from ..services import graph, intelligence, naming, records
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
    naming_prefix: str | None = Field(None, max_length=60)  # titles of this project's records start "<prefix> | "; none = no prefix
    color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")  # empty: one is assigned automatically


class ProjectPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    status: Status | None = None
    objectives: list[str] | None = None
    milestones: list[dict] | None = None
    notes: str | None = None
    naming_prefix: str | None = Field(None, max_length=60)
    color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    expected_updated_at: datetime | None = None


def progress(db: Session) -> dict[int, dict]:
    tasks = list(db.scalars(select(Task).where(Task.project_id.is_not(None))))
    verified_done = intelligence.verified_task_ids(db, [t for t in tasks if t.status == "done"])
    out: dict[int, dict] = {}
    for t in tasks:
        d = out.setdefault(t.project_id, {"total": 0, "done": 0, "open": 0})
        if t.status in ("proposed", "rejected"):
            continue
        d["total"] += 1
        d["done" if t.status == "done" and t.id in verified_done else "open"] += 1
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


def _check_prefix(db: Session, prefix: str | None, pid: int | None = None) -> None:
    if prefix is not None and (why := naming.validate_prefix(db, prefix, pid)):
        raise HTTPException(422, why)


class TitleCheck(BaseModel):
    title: str = Field(max_length=300)
    project_id: int | None = None


@r.post("/naming/check")
def check_title(body: TitleCheck, db: Session = Depends(get_db)):
    """Pre-flight: the title that would be stored, whether it was corrected, and what was wrong (stacked, duplicate,
    cross-project, format, empty)."""
    return naming.check(db, body.title, body.project_id)


class Repair(BaseModel):
    approve: bool = False
    records: list[tuple[str, int]] = []  # [("memory", 5), ...]; only these are retitled
    old_prefix: str | None = None


@r.get("/{pid}/naming")
def naming_state(pid: int, old_prefix: str | None = None, db: Session = Depends(get_db)):
    """The project's prefix, its retired prefixes, and the records whose title no longer matches it (nothing is changed)."""
    p = get_or_404(db, Project, pid)
    return {"prefix": p.naming_prefix, "retired": p.retired_prefixes, "stale": naming.preview(db, pid, old_prefix),
            "graph_stale": naming.graph_stale(db, pid)}


@r.post("/{pid}/naming/repair")
def naming_repair(pid: int, body: Repair, db: Session = Depends(get_db)):
    """Retitle the listed records to the current prefix. Needs approve=true; keeps previous titles, logs, reads back."""
    get_or_404(db, Project, pid)
    if not body.approve:
        raise HTTPException(422, "Set approve=true to rewrite titles. GET /naming first to preview them.")
    done = naming.repair(db, pid, body.records, actor="user", old_prefix=body.old_prefix)
    db.commit()
    return {"repaired": done, "all_verified": all(x["verified"] for x in done)}


@r.post("/{pid}/naming/resync")
def naming_resync(pid: int, body: Repair, db: Session = Depends(get_db)):
    """Refresh the graph label and search title of the listed records of this project (needs approve=true)."""
    get_or_404(db, Project, pid)
    if not body.approve:
        raise HTTPException(422, "Set approve=true to refresh graph labels. GET /naming first to preview them.")
    done = naming.resync(db, pid, body.records, actor="user")
    db.commit()
    return {"resynced": done, "all_verified": all(x["verified"] for x in done)}


@r.post("")
def create(body: ProjectIn, db: Session = Depends(get_db)):
    _check_prefix(db, body.naming_prefix)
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
    old = (p.naming_prefix or "").strip()
    if "naming_prefix" in data:
        data["naming_prefix"] = (data["naming_prefix"] or "").strip()
        _check_prefix(db, data["naming_prefix"], pid)
    for k, v in data.items():
        setattr(p, k, v)
    changed = "naming_prefix" in data and data["naming_prefix"] != old
    if changed:  # existing titles are never rewritten here: the old prefix is retired and the repair is a separate, approved step
        p.retired_prefixes = [x for x in dict.fromkeys([*(p.retired_prefixes or []), *([old] if old else [])]) if x.lower() != data["naming_prefix"].lower()]
        events.log(db, "project.naming_prefix_changed", f"Naming prefix of {p.name}: {old or '(none)'} → {data['naming_prefix'] or '(none)'}",
                   entity_type="project", entity_id=p.id, data={"old": old, "new": data["naming_prefix"]})
    records.sync(db, p)
    events.log(db, "project.updated", f"Project updated: {p.name}", entity_type="project", entity_id=p.id)
    db.commit()
    return row(p, naming_stale=len(naming.preview(db, pid, old or None)) if changed else None)


@r.delete("/{pid}")
def delete(pid: int, db: Session = Depends(get_db)):
    p = get_or_404(db, Project, pid)
    records.drop(db, "project", pid)
    events.log(db, "project.deleted", f"Project deleted: {p.name}", entity_type="project", entity_id=pid)
    db.delete(p)  # tasks/memories/documents keep existing, unlinked (FK SET NULL)
    db.commit()
    return {"ok": True}
