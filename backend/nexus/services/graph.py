"""Runtime knowledge graph (separate from Graphify, which maps the codebase).
Records (memory, project, task, ...) are mirrored as nodes keyed by (ref_type, ref_id);
free entities (concept, topic, organisation, person) have no ref."""
import re

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from ..models import GraphEdge, GraphNode

RELATIONS = ["RELATED_TO", "BELONGS_TO", "CREATED_BY", "IMPLEMENTS", "DEPENDS_ON", "CONNECTS_TO", "REFERENCES",
             "USES", "DISCUSSED_IN", "DECIDED_IN", "ASSIGNED_TO", "EXECUTED_BY", "STORED_IN", "DERIVED_FROM",
             "SUPPORTS", "CONFLICTS_WITH", "SUPERSEDES", "TAGGED_WITH", "MENTIONS"]
ENTITY_KINDS = ["concept", "topic", "organisation", "person", "event", "tool", "workflow", "integration"]
_REL_RE = re.compile(r"^[A-Z][A-Z_]{1,39}$")  # relation types are extensible but must look like this


def ensure_node(db: Session, ref_type: str, ref_id: int, label: str, kind: str | None = None, props: dict | None = None) -> GraphNode:
    node = db.scalar(select(GraphNode).where(GraphNode.ref_type == ref_type, GraphNode.ref_id == ref_id))
    if node:
        node.label = label[:300]
        if props is not None:
            node.props = props
    else:
        node = GraphNode(kind=kind or ref_type, label=label[:300], ref_type=ref_type, ref_id=ref_id, props=props or {})
        db.add(node)
        db.flush()
    return node


def node_for(db: Session, ref_type: str, ref_id: int) -> GraphNode | None:
    return db.scalar(select(GraphNode).where(GraphNode.ref_type == ref_type, GraphNode.ref_id == ref_id))


def entity(db: Session, kind: str, label: str) -> GraphNode:
    label = label.strip()[:300]
    node = db.scalar(select(GraphNode).where(GraphNode.kind == kind, GraphNode.ref_type.is_(None),
                                             GraphNode.label.ilike(label)))
    if not node:
        node = GraphNode(kind=kind, label=label)
        db.add(node)
        db.flush()
    return node


def remove_node(db: Session, ref_type: str, ref_id: int) -> None:
    db.execute(delete(GraphNode).where(GraphNode.ref_type == ref_type, GraphNode.ref_id == ref_id))


def link(db: Session, source: GraphNode, target: GraphNode, rel: str, *, created_by: str = "system",
         confidence: float = 1.0, props: dict | None = None) -> GraphEdge | None:
    rel = rel.upper()
    if not _REL_RE.match(rel):
        raise ValueError(f"invalid relationship type: {rel}")
    if source.id == target.id:
        return None
    edge = db.scalar(select(GraphEdge).where(GraphEdge.source_id == source.id, GraphEdge.target_id == target.id,
                                             GraphEdge.rel == rel))
    if not edge:
        edge = GraphEdge(source_id=source.id, target_id=target.id, rel=rel, created_by=created_by,
                         confidence=confidence, props=props or {})
        db.add(edge)
        db.flush()
    return edge


def link_refs(db: Session, src: tuple[str, int], tgt: tuple[str, int], rel: str, **kw) -> GraphEdge | None:
    a, b = node_for(db, *src), node_for(db, *tgt)
    return link(db, a, b, rel, **kw) if a and b else None


def sync_belongs_to(db: Session, node: GraphNode, project_id: int | None, rel: str = "BELONGS_TO") -> None:
    """Keep exactly one BELONGS_TO edge from a record node to its project."""
    proj_nodes = select(GraphNode.id).where(GraphNode.ref_type == "project")
    db.execute(delete(GraphEdge).where(GraphEdge.source_id == node.id, GraphEdge.rel == rel,
                                       GraphEdge.target_id.in_(proj_nodes)))
    if project_id:
        p = node_for(db, "project", project_id)
        if p:
            link(db, node, p, rel)


def sync_tags(db: Session, node: GraphNode, tags: list[str]) -> None:
    topics = select(GraphNode.id).where(GraphNode.kind == "topic")
    db.execute(delete(GraphEdge).where(GraphEdge.source_id == node.id, GraphEdge.rel == "TAGGED_WITH",
                                       GraphEdge.target_id.in_(topics)))
    for t in {t.strip().lower() for t in tags if t.strip()}:
        link(db, node, entity(db, "topic", t), "TAGGED_WITH")


def edges_of(db: Session, node_ids: set[int]) -> list[GraphEdge]:
    if not node_ids:
        return []
    return list(db.scalars(select(GraphEdge).where(or_(GraphEdge.source_id.in_(node_ids), GraphEdge.target_id.in_(node_ids)))))


def neighborhood(db: Session, start_ids: list[int], depth: int = 1, rels: list[str] | None = None,
                 limit: int = 300) -> tuple[list[GraphNode], list[GraphEdge]]:
    """BFS over edges in both directions; one query per depth level."""
    seen: set[int] = set(start_ids)
    frontier: set[int] = set(start_ids)
    edges: dict[int, GraphEdge] = {}
    for _ in range(depth):
        if not frontier or len(seen) >= limit:
            break
        nxt: set[int] = set()
        for e in edges_of(db, frontier):
            if rels and e.rel not in rels:
                continue
            edges[e.id] = e
            for other in (e.source_id, e.target_id):
                if other not in seen and len(seen) < limit:
                    seen.add(other)
                    nxt.add(other)
        frontier = nxt
    nodes = list(db.scalars(select(GraphNode).where(GraphNode.id.in_(seen))))
    return nodes, [e for e in edges.values() if e.source_id in seen and e.target_id in seen]


def overview(db: Session, kinds: list[str] | None = None, rels: list[str] | None = None,
             limit: int = 400) -> tuple[list[GraphNode], list[GraphEdge]]:
    # Every project first, then the best-connected nodes, so the hubs (and what hangs off them) are never crowded out
    # by a burst of recent records, which a newest-first window would do.
    degree = (select(func.count(GraphEdge.id)).where((GraphEdge.source_id == GraphNode.id) | (GraphEdge.target_id == GraphNode.id))
              .correlate(GraphNode).scalar_subquery())
    q = select(GraphNode).order_by((GraphNode.kind == "project").desc(), degree.desc(), GraphNode.created_at.desc()).limit(limit)
    if kinds:
        q = q.where(GraphNode.kind.in_(kinds))
    nodes = list(db.scalars(q))
    ids = {n.id for n in nodes}
    edges = [e for e in edges_of(db, ids) if e.source_id in ids and e.target_id in ids and (not rels or e.rel in rels)]
    return nodes, edges


def node_json(n: GraphNode, degree: int | None = None) -> dict:
    return {"id": n.id, "kind": n.kind, "label": n.label, "ref_type": n.ref_type, "ref_id": n.ref_id,
            "props": n.props, "degree": degree}


def edge_json(e: GraphEdge) -> dict:
    return {"id": e.id, "source": e.source_id, "target": e.target_id, "rel": e.rel,
            "confidence": e.confidence, "created_by": e.created_by, "props": e.props}
