from datetime import datetime
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Memory, MemorySource, MemoryVersion, Project
from ..services import graph, memory as svc
from .common import get_or_404, page, router, row

r = router("memory", "memory")
Layer = Literal["episodic", "semantic", "procedural", "project"]
Privacy = Literal["public", "internal", "sensitive"]
Status = Literal["active", "proposed", "needs_review", "archived"]


class MemoryIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=1, max_length=50000)
    layer: Layer = "semantic"
    type: str = "fact"
    category: str = Field("knowledge", min_length=1, max_length=60)
    source: str = "user"
    tags: list[str] = []
    project_id: int | None = None
    confidence: float = Field(1.0, ge=0, le=1)
    privacy: Privacy = "internal"
    importance: int = Field(3, ge=1, le=5)
    pinned: bool = False
    expires_at: datetime | None = None


class MemoryPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=300)
    content: str | None = Field(None, min_length=1, max_length=50000)
    layer: Layer | None = None
    type: str | None = None
    category: str | None = Field(None, min_length=1, max_length=60)
    tags: list[str] | None = None
    project_id: int | None = None
    confidence: float | None = Field(None, ge=0, le=1)
    privacy: Privacy | None = None
    importance: int | None = Field(None, ge=1, le=5)
    status: Status | None = None
    pinned: bool | None = None
    expires_at: datetime | None = None


@r.get("")
def list_memories(q: str | None = None, layer: str | None = None, type: str | None = None, status: str | None = None,
                  project_id: int | None = None, pinned: bool | None = None, tag: str | None = None, category: str | None = None,
                  source: str | None = None, min_importance: int | None = None, since: str | None = None, sort: str = "recent",
                  limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    order = {"importance": (Memory.importance.desc(), Memory.updated_at.desc()), "confidence": (Memory.confidence.desc(),),
             "created": (Memory.created_at.desc(),), "title": (Memory.title,)}.get(sort, (Memory.updated_at.desc(),))
    s = select(Memory).order_by(Memory.pinned.desc(), *order)
    if source:
        s = s.where(Memory.created_by.ilike(f"{source}%"))
    if min_importance:
        s = s.where(Memory.importance >= min_importance)
    if since:
        s = s.where(Memory.created_at >= datetime.fromisoformat(since))
    for col, val in ((Memory.layer, layer), (Memory.type, type), (Memory.status, status), (Memory.project_id, project_id),
                     (Memory.pinned, pinned), (Memory.category, category)):
        if val is not None:
            s = s.where(col == val)
    if status is None:
        s = s.where(Memory.status != "archived")
    if layer is None:  # automatic activity history only shows when asked for
        s = s.where(Memory.layer != "episodic")
    if tag:
        s = s.where(Memory.tags.contains([tag]))
    if q:
        s = s.where(or_(Memory.title.ilike(f"%{q}%"), Memory.content.ilike(f"%{q}%")))
    items, total = page(db, s, limit, offset)
    return {"items": [row(m) for m in items], "total": total}


@r.get("/stats")
def stats(db: Session = Depends(get_db)):
    by = lambda col: dict(db.execute(select(col, func.count()).group_by(col)).all())  # noqa: E731
    return {"by_layer": by(Memory.layer), "by_status": by(Memory.status), "by_type": by(Memory.type), "by_category": by(Memory.category),
            "categories": sorted(set(svc.CATEGORIES) | set(by(Memory.category))),
            "total": db.scalar(select(func.count(Memory.id)))}


@r.get("/consolidation")
def consolidation(db: Session = Depends(get_db)):
    return svc.consolidate(db)


class Pair(BaseModel):
    a_id: int
    b_id: int


@r.post("/merge")
def merge(body: Pair, db: Session = Depends(get_db)):
    keep, drop = get_or_404(db, Memory, body.a_id), get_or_404(db, Memory, body.b_id)
    svc.merge(db, keep, drop)
    db.commit()
    return row(keep)


@r.post("/conflict")
def conflict(body: Pair, db: Session = Depends(get_db)):
    svc.flag_conflict(db, get_or_404(db, Memory, body.a_id), get_or_404(db, Memory, body.b_id))
    db.commit()
    return {"ok": True}


@r.get("/similar")
def similar(text: str, db: Session = Depends(get_db)):
    """Pre-save duplicate check for the editor."""
    return [{"id": x.id, "title": x.title, "content": x.content[:200], "similarity": round(sim, 3)}
            for x, sim in svc.find_similar(db, text, threshold=0.75, limit=5)]


class Bulk(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    action: Literal["archive", "activate", "delete", "pin", "unpin", "categorise", "tag", "approve"]
    value: str | None = None


@r.post("/bulk")
def bulk(body: Bulk, db: Session = Depends(get_db)):
    mems = list(db.scalars(select(Memory).where(Memory.id.in_(body.ids))))
    for m in mems:
        if body.action == "delete":
            svc.delete(db, m)
        elif body.action == "categorise" and body.value:
            svc.update(db, m, {"category": body.value.strip().lower()[:60]})
        elif body.action == "tag" and body.value:
            svc.update(db, m, {"tags": sorted(set(m.tags) | {body.value.strip().lower()})})
        elif body.action in ("pin", "unpin"):
            svc.update(db, m, {"pinned": body.action == "pin"})
        elif body.action in ("archive", "activate", "approve"):
            svc.update(db, m, {"status": "archived" if body.action == "archive" else "active"})
    db.commit()
    return {"updated": len(mems)}


@r.post("")
def create(body: MemoryIn, db: Session = Depends(get_db)):
    if body.project_id:
        get_or_404(db, Project, body.project_id)
    data = body.model_dump()
    similar = svc.find_similar(db, f"{data['title']}\n{data['content']}", threshold=svc.settings_svc.get(db, "memory")["duplicate_threshold"], limit=3)
    m = svc.create(db, data)
    db.commit()
    return row(m, possible_duplicates=[{"id": x.id, "title": x.title, "similarity": round(sim, 3)} for x, sim in similar])


@r.get("/{mid}")
def detail(mid: int, db: Session = Depends(get_db)):
    m = get_or_404(db, Memory, mid)
    node = graph.node_for(db, "memory", m.id)
    nodes, edges = graph.neighborhood(db, [node.id], depth=1, limit=60) if node else ([], [])
    by_id = {n.id: n for n in nodes}
    related = [{"rel": e.rel, "direction": "out" if e.source_id == node.id else "in",
                "node": graph.node_json(by_id[e.target_id if e.source_id == node.id else e.source_id])} for e in edges]
    return row(m, sources=[row(s) for s in db.scalars(select(MemorySource).where(MemorySource.memory_id == m.id))],
               versions=[row(v) for v in db.scalars(select(MemoryVersion).where(MemoryVersion.memory_id == m.id)
                                                    .order_by(MemoryVersion.changed_at.desc()))],
               related=related, node_id=node.id if node else None,
               similar=[{"id": x.id, "title": x.title, "category": x.category, "similarity": round(sim, 3)}
                        for x, sim in svc.find_similar(db, None, threshold=0.6, exclude_id=m.id, limit=6)],
               project=row(db.get(Project, m.project_id)) if m.project_id else None)


@r.patch("/{mid}")
def update(mid: int, body: MemoryPatch, db: Session = Depends(get_db)):
    m = get_or_404(db, Memory, mid)
    svc.update(db, m, body.model_dump(exclude_unset=True))
    db.commit()
    return row(m)


@r.post("/{mid}/approve")
def approve(mid: int, db: Session = Depends(get_db)):
    m = get_or_404(db, Memory, mid)
    if m.status not in ("proposed", "needs_review"):
        raise HTTPException(400, "Memory is not awaiting review")
    svc.update(db, m, {"status": "active"})
    db.commit()
    return row(m)


@r.post("/{mid}/reject")
def reject(mid: int, db: Session = Depends(get_db)):
    m = get_or_404(db, Memory, mid)
    if m.status != "proposed":
        raise HTTPException(400, "Only proposed memories can be rejected")
    svc.delete(db, m)
    db.commit()
    return {"ok": True}


@r.delete("/{mid}")
def delete(mid: int, db: Session = Depends(get_db)):
    svc.delete(db, get_or_404(db, Memory, mid))
    db.commit()
    return {"ok": True}
