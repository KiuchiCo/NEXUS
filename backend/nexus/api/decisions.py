from datetime import datetime

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import Decision, Project
from ..services import records
from .common import get_or_404, page, router, row

r = router("decisions", "decisions")


class DecisionIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    decision: str = Field(min_length=1)
    context: str = ""
    alternatives: list[str] = []
    rationale: str = ""
    decided_at: datetime | None = None
    project_id: int | None = None
    agent_ids: list[int] = []
    source: str = "user"
    outcome: str = ""
    consequences: str = ""
    follow_up: str = ""


class DecisionPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=300)
    decision: str | None = None
    context: str | None = None
    alternatives: list[str] | None = None
    rationale: str | None = None
    decided_at: datetime | None = None
    project_id: int | None = None
    agent_ids: list[int] | None = None
    outcome: str | None = None
    consequences: str | None = None
    follow_up: str | None = None


@r.get("")
def list_decisions(project_id: int | None = None, q: str | None = None, limit: int = 100, offset: int = 0,
                   db: Session = Depends(get_db)):
    s = select(Decision).order_by(Decision.decided_at.desc())
    if project_id:
        s = s.where(Decision.project_id == project_id)
    if q:
        s = s.where(or_(Decision.title.ilike(f"%{q}%"), Decision.decision.ilike(f"%{q}%")))
    items, total = page(db, s, limit, offset)
    return {"items": [row(d) for d in items], "total": total}


@r.post("")
def create(body: DecisionIn, db: Session = Depends(get_db)):
    data = body.model_dump(exclude_none=True)
    if data.get("project_id"):
        get_or_404(db, Project, data["project_id"])
    d = Decision(**data)
    db.add(d)
    records.sync(db, d)
    events.log(db, "decision.recorded", f"Decision: {d.title}", entity_type="decision", entity_id=d.id)
    db.commit()
    return row(d)


@r.get("/{did}")
def detail(did: int, db: Session = Depends(get_db)):
    from ..services import graph
    d = get_or_404(db, Decision, did)
    node = graph.node_for(db, "decision", did)
    nodes, edges = graph.neighborhood(db, [node.id], depth=1, limit=60) if node else ([], [])
    by = {n.id: n for n in nodes}
    related = [{"edge_id": e.id, "rel": e.rel, "node": graph.node_json(by[e.target_id if e.source_id == node.id else e.source_id])} for e in edges]
    return row(d, related=related)


@r.patch("/{did}")
def update(did: int, body: DecisionPatch, db: Session = Depends(get_db)):
    d = get_or_404(db, Decision, did)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(d, k, v)
    records.sync(db, d)
    events.log(db, "decision.updated", f"Decision updated: {d.title}", entity_type="decision", entity_id=d.id)
    db.commit()
    return row(d)


@r.delete("/{did}")
def delete(did: int, db: Session = Depends(get_db)):
    d = get_or_404(db, Decision, did)
    records.drop(db, "decision", did)
    events.log(db, "decision.deleted", f"Decision deleted: {d.title}", entity_type="decision", entity_id=did)
    db.delete(d)
    db.commit()
    return {"ok": True}
