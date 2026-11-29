from datetime import datetime, timezone
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import Decision, Project, Task
from ..services import intelligence, providers, records
from .common import check_fresh, get_or_404, page, router, row

r = router("decisions", "decisions")
DStatus = Literal["proposed", "active", "superseded", "reversed"]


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
    risks: str = ""
    status: DStatus = "active"
    review_at: datetime | None = None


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
    risks: str | None = None
    status: DStatus | None = None
    review_at: datetime | None = None
    note: str = Field("", max_length=1000)  # why it changed; kept in the history
    expected_updated_at: datetime | None = None


TRACKED = ("title", "decision", "rationale", "alternatives", "status", "outcome", "risks", "review_at")


@r.get("")
def list_decisions(project_id: int | None = None, q: str | None = None, status: str | None = None, due_review: bool = False,
                   limit: int = 100, offset: int = 0, db: Session = Depends(get_db)):
    s = select(Decision).order_by(Decision.decided_at.desc())
    if status:
        s = s.where(Decision.status == status)
    if due_review:
        s = s.where(Decision.review_at <= datetime.now(timezone.utc))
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
    data = body.model_dump(exclude_unset=True)
    check_fresh(d, data)
    note = data.pop("note", "")
    if data.get("project_id"):
        get_or_404(db, Project, data["project_id"])
    changed = [k for k in TRACKED if k in data and data[k] != getattr(d, k)]
    if changed:  # never overwrite silently: keep the previous version of what changed
        prev = {k: (getattr(d, k).isoformat() if isinstance(getattr(d, k), datetime) else getattr(d, k)) for k in changed}
        d.history = [*d.history, {"at": datetime.now(timezone.utc).isoformat(), "by": "user", "previous": prev, "note": note}]
    for k, v in data.items():
        setattr(d, k, v)
    records.sync(db, d)
    kind = "decision.reconsidered" if "status" in changed or "decision" in changed else "decision.updated"
    events.log(db, kind, f"Decision {'reconsidered' if kind.endswith('reconsidered') else 'updated'}: {d.title}",
               entity_type="decision", entity_id=d.id)
    db.commit()
    return row(d)


@r.post("/{did}/analyse")
def analyse(did: int, db: Session = Depends(get_db)):
    d = get_or_404(db, Decision, did)
    try:
        out = intelligence.analyse_decision(db, d)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    db.commit()
    return out


class FollowUpIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str = ""
    due_date: datetime | None = None


@r.post("/{did}/follow-up")
def follow_up(did: int, body: FollowUpIn, db: Session = Depends(get_db)):
    """Create a task that carries the decision forward, linked to it in the graph."""
    from ..services import graph
    d = get_or_404(db, Decision, did)
    t = Task(title=body.title, description=body.description or f"Follow-up to decision: {d.title}", due_date=body.due_date,
             project_id=d.project_id, context=f"From decision #{d.id}: {d.decision[:300]}",
             history=[{"at": datetime.now(timezone.utc).isoformat(), "by": "user", "event": f"follow-up to decision #{d.id}"}])
    db.add(t)
    db.flush()
    records.sync(db, t)
    graph.link_refs(db, ("task", t.id), ("decision", d.id), "DERIVED_FROM", created_by="user")
    events.log(db, "task.created", f"Follow-up task: {t.title}", entity_type="task", entity_id=t.id)
    db.commit()
    return row(t)


@r.delete("/{did}")
def delete(did: int, db: Session = Depends(get_db)):
    d = get_or_404(db, Decision, did)
    records.drop(db, "decision", did)
    events.log(db, "decision.deleted", f"Decision deleted: {d.title}", entity_type="decision", entity_id=did)
    db.delete(d)
    db.commit()
    return {"ok": True}
