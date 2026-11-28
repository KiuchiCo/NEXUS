from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import GraphEdge, GraphNode
from ..services import graph, graphify, records
from .common import get_or_404, router, row

r = router("graph", "graph")


def _split(s: str | None) -> list[str] | None:
    return [x for x in (s or "").split(",") if x] or None


@r.get("")
def overview(kinds: str | None = None, rels: str | None = None, limit: int = 400, db: Session = Depends(get_db)):
    nodes, edges = graph.overview(db, _split(kinds), _split(rels), min(limit, 2000))
    deg: dict[int, int] = {}
    for e in edges:
        deg[e.source_id] = deg.get(e.source_id, 0) + 1
        deg[e.target_id] = deg.get(e.target_id, 0) + 1
    return {"nodes": [graph.node_json(n, deg.get(n.id, 0)) for n in nodes], "edges": [graph.edge_json(e) for e in edges]}


@r.get("/meta")
def meta(db: Session = Depends(get_db)):
    return {"kinds": dict(db.execute(select(GraphNode.kind, func.count()).group_by(GraphNode.kind)).all()),
            "relations": {**{k: 0 for k in graph.RELATIONS},
                          **dict(db.execute(select(GraphEdge.rel, func.count()).group_by(GraphEdge.rel)).all())},
            "entity_kinds": graph.ENTITY_KINDS,
            "nodes": db.scalar(select(func.count(GraphNode.id))), "edges": db.scalar(select(func.count(GraphEdge.id)))}


@r.get("/search")
def search_nodes(q: str, limit: int = 20, db: Session = Depends(get_db)):
    return [graph.node_json(n) for n in db.scalars(select(GraphNode).where(GraphNode.label.ilike(f"%{q}%"))
                                                   .order_by(func.length(GraphNode.label)).limit(limit))]


@r.get("/nodes/{nid}")
def node(nid: int, db: Session = Depends(get_db)):
    n = get_or_404(db, GraphNode, nid)
    nodes, edges = graph.neighborhood(db, [n.id], depth=1, limit=150)
    by = {x.id: x for x in nodes}
    rels = [{"edge": graph.edge_json(e), "direction": "out" if e.source_id == n.id else "in",
             "node": graph.node_json(by[e.target_id if e.source_id == n.id else e.source_id])} for e in edges]
    record = None
    if n.ref_type in records.MODELS and n.ref_id:
        obj = db.get(records.MODELS[n.ref_type], n.ref_id)
        if obj:
            record = row(obj)
            record.pop("text", None)
            record.pop("system_prompt", None)
    grouped: dict[str, list] = {}
    for x in rels:
        grouped.setdefault(x["node"]["kind"], []).append(x["node"])
    return {"node": graph.node_json(n, len(edges)), "record": record, "relationships": rels, "associated": grouped}


@r.get("/neighborhood/{nid}")
def neighborhood(nid: int, depth: int = 1, rels: str | None = None, db: Session = Depends(get_db)):
    get_or_404(db, GraphNode, nid)
    nodes, edges = graph.neighborhood(db, [nid], depth=max(1, min(depth, 3)), rels=_split(rels), limit=300)
    return {"nodes": [graph.node_json(n) for n in nodes], "edges": [graph.edge_json(e) for e in edges]}


@r.get("/path")
def path(source: int, target: int, db: Session = Depends(get_db)):
    """Shortest undirected path (BFS, max 6 hops)."""
    prev, frontier = {source: None}, [source]
    for _ in range(6):
        nxt = []
        for e in graph.edges_of(db, set(frontier)):
            for a, b in ((e.source_id, e.target_id), (e.target_id, e.source_id)):
                if a in frontier and b not in prev:
                    prev[b] = (a, e)
                    nxt.append(b)
        if target in prev or not nxt:
            break
        frontier = nxt
    if target not in prev:
        return {"found": False, "nodes": [], "edges": []}
    ids, edges, cur = [target], [], target
    while prev[cur]:
        cur, e = prev[cur]
        ids.append(cur)
        edges.append(e)
    nodes = {n.id: n for n in db.scalars(select(GraphNode).where(GraphNode.id.in_(ids)))}
    return {"found": True, "nodes": [graph.node_json(nodes[i]) for i in reversed(ids)], "edges": [graph.edge_json(e) for e in edges]}


class EntityIn(BaseModel):
    kind: str = Field(min_length=2, max_length=30)
    label: str = Field(min_length=1, max_length=300)


@r.post("/entities")
def create_entity(body: EntityIn, db: Session = Depends(get_db)):
    if body.kind not in graph.ENTITY_KINDS:
        raise HTTPException(400, f"kind must be one of {graph.ENTITY_KINDS}")
    n = graph.entity(db, body.kind, body.label)
    events.log(db, "graph.entity_created", f"Entity {body.kind}: {body.label}", actor="user")
    db.commit()
    return graph.node_json(n)


class EdgeIn(BaseModel):
    source_id: int
    target_id: int
    rel: str = Field(min_length=2, max_length=40)
    confidence: float = Field(1.0, ge=0, le=1)


@r.post("/edges")
def create_edge(body: EdgeIn, db: Session = Depends(get_db)):
    s, t = get_or_404(db, GraphNode, body.source_id), get_or_404(db, GraphNode, body.target_id)
    try:
        e = graph.link(db, s, t, body.rel, created_by="user", confidence=body.confidence)
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    if not e:
        raise HTTPException(400, "Cannot link a node to itself")
    events.log(db, "graph.linked", f"{s.label} -{e.rel}-> {t.label}", actor="user")
    db.commit()
    return graph.edge_json(e)


class RecordLink(BaseModel):
    source_type: str
    source_id: int
    target_type: str
    target_id: int
    rel: str = "RELATED_TO"


@r.post("/link-records")
def link_records(body: RecordLink, db: Session = Depends(get_db)):
    try:
        e = graph.link_refs(db, (body.source_type, body.source_id), (body.target_type, body.target_id), body.rel, created_by="user")
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    if not e:
        raise HTTPException(404, "Source or target record not found")
    events.log(db, "graph.linked", f"{body.source_type} #{body.source_id} -{e.rel}-> {body.target_type} #{body.target_id}", actor="user")
    db.commit()
    return graph.edge_json(e)


@r.delete("/edges/{eid}")
def delete_edge(eid: int, db: Session = Depends(get_db)):
    e = get_or_404(db, GraphEdge, eid)
    events.log(db, "graph.unlinked", f"Removed {e.rel} edge #{eid}", actor="user")
    db.delete(e)
    db.commit()
    return {"ok": True}


@r.delete("/entities/{nid}")
def delete_entity(nid: int, db: Session = Depends(get_db)):
    n = get_or_404(db, GraphNode, nid)
    if n.ref_type:
        raise HTTPException(400, "Record nodes are removed by deleting the record itself")
    db.delete(n)
    db.commit()
    return {"ok": True}


@r.get("/export")
def export(db: Session = Depends(get_db)):
    """Graph export in a node-link JSON shape compatible with networkx / Gephi importers."""
    return {"directed": True, "nodes": [graph.node_json(n) for n in db.scalars(select(GraphNode))],
            "links": [graph.edge_json(e) for e in db.scalars(select(GraphEdge))]}


@r.get("/codebase")
def codebase(kinds: str | None = None, q: str | None = None, limit: int = 500):
    """Graphify's development-time codebase graph (files, classes, functions, docs)."""
    return {**graphify.codebase_graph(_split(kinds), q, min(limit, 3000)), "status": graphify.status()}


@r.get("/codebase/node")
def codebase_node(id: str):
    d = graphify.node_detail(id)
    if not d:
        raise HTTPException(404, "Node not in the codebase graph")
    return d
