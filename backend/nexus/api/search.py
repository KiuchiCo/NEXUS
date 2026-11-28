from fastapi import Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import ActivityEvent, Agent, Conversation, Decision, Document, GraphNode, Memory, Project, Task
from ..services import embeddings, records
from .common import router

r = router("search", "search")


@r.get("")
def search(q: str = Query(min_length=1, max_length=500), types: str | None = None, project_id: int | None = None,
           limit: int = 20, db: Session = Depends(get_db)):
    from ..services import indexing
    type_list = [t for t in (types or "").split(",") if t]
    record_types = [t for t in type_list if t not in ("entity", "activity")] or None
    hits = indexing.search(db, q, types=record_types, project_id=project_id, limit=limit,
                           include_inactive_memories=True) if (not type_list or record_types) else []
    entities, activity = [], []
    if not type_list or "entity" in type_list:
        entities = [{"id": n.id, "kind": n.kind, "label": n.label, "ref_type": n.ref_type, "ref_id": n.ref_id}
                    for n in db.scalars(select(GraphNode).where(GraphNode.label.ilike(f"%{q}%")).limit(12))]
    if not type_list or "activity" in type_list:
        activity = [{"id": a.id, "type": a.type, "summary": a.summary, "created_at": a.created_at}
                    for a in db.scalars(select(ActivityEvent).where(ActivityEvent.summary.ilike(f"%{q}%"))
                                        .order_by(ActivityEvent.created_at.desc()).limit(8))]
    return {"query": q, "hits": hits, "entities": entities, "activity": activity, "embeddings": embeddings.status()}


@r.post("/reindex")
def reindex(db: Session = Depends(get_db)):
    """Rebuild embeddings + graph mirrors for every record (after changing embedding backend)."""
    n = 0
    for model in (Project, Agent, Memory, Task, Decision, Document, Conversation):
        for obj in db.scalars(select(model)):
            records.sync(db, obj)
            n += 1
    events.log(db, "system.reindexed", f"Reindexed {n} records", actor="user")
    db.commit()
    return {"reindexed": n, "embeddings": embeddings.status()}


@r.get("/suggest")
def suggest(q: str = Query(min_length=1), db: Session = Depends(get_db)):
    """Fast title matches for the command palette."""
    out = []
    for kind, model, col in (("project", Project, Project.name), ("memory", Memory, Memory.title), ("task", Task, Task.title),
                             ("decision", Decision, Decision.title), ("document", Document, Document.title),
                             ("agent", Agent, Agent.name)):
        for obj in db.scalars(select(model).where(or_(col.ilike(f"%{q}%"))).order_by(func.length(col)).limit(4)):
            out.append({"ref_type": kind, "ref_id": obj.id, "title": records.label_of(obj)})
    return out
