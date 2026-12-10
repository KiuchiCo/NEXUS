"""Mirror every record into the runtime graph and the search index. Call sync() after
creating/updating a record and drop() before deleting it."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Agent, Conversation, Decision, Document, Memory, Message, Project, Task
from . import graph, indexing


def sync(db: Session, obj) -> None:
    db.flush()
    if isinstance(obj, Memory):
        node = graph.ensure_node(db, "memory", obj.id, obj.title, props={"layer": obj.layer, "type": obj.type, "status": obj.status})
        graph.sync_belongs_to(db, node, obj.project_id)
        graph.sync_tags(db, node, obj.tags)
        indexing.index(db, "memory", obj.id, obj.title, obj.content, project_id=obj.project_id, privacy=obj.privacy)
    elif isinstance(obj, Project):
        graph.ensure_node(db, "project", obj.id, obj.name, props={"status": obj.status, "color": obj.color})
        body = "\n".join([obj.description, *[f"Objective: {o}" for o in obj.objectives], obj.notes])
        indexing.index(db, "project", obj.id, obj.name, body, project_id=obj.id)
    elif isinstance(obj, Task):
        node = graph.ensure_node(db, "task", obj.id, obj.title, props={"status": obj.status, "priority": obj.priority})
        graph.sync_belongs_to(db, node, obj.project_id)
        _replace_edges(db, node, "ASSIGNED_TO", [("agent", obj.assigned_agent_id)] if obj.assigned_agent_id else [])
        deps = [("task", d) for d in obj.depends_on] + ([("task", obj.parent_id)] if obj.parent_id else [])
        _replace_edges(db, node, "DEPENDS_ON", deps)
        indexing.index(db, "task", obj.id, obj.title, f"{obj.description}\n{obj.notes}\n{obj.context}", project_id=obj.project_id)
    elif isinstance(obj, Decision):
        node = graph.ensure_node(db, "decision", obj.id, obj.title)
        graph.sync_belongs_to(db, node, obj.project_id, rel="DECIDED_IN")
        _replace_edges(db, node, "RELATED_TO", [("agent", a) for a in obj.agent_ids])
        body = (f"Decision: {obj.decision}\nContext: {obj.context}\nRationale: {obj.rationale}\n"
                f"Alternatives: {'; '.join(map(str, obj.alternatives))}\nOutcome: {obj.outcome}")
        indexing.index(db, "decision", obj.id, obj.title, body, project_id=obj.project_id)
    elif isinstance(obj, Document):
        node = graph.ensure_node(db, "document", obj.id, obj.title, props={"category": obj.category, "mime": obj.mime})
        graph.sync_belongs_to(db, node, obj.project_id)
        graph.sync_tags(db, node, obj.tags)
        indexing.index(db, "document", obj.id, obj.title, obj.text or obj.summary, project_id=obj.project_id,
                       privacy=obj.privacy, chunked=True)
    elif isinstance(obj, Agent):
        graph.ensure_node(db, "agent", obj.id, obj.name, props={"role": obj.role, "system": obj.is_system})
        indexing.index(db, "agent", obj.id, obj.name, f"{obj.role}\n{obj.description}\n{obj.instructions}")
    elif isinstance(obj, Conversation):
        node = graph.ensure_node(db, "conversation", obj.id, obj.title)
        graph.sync_belongs_to(db, node, obj.project_id, rel="DISCUSSED_IN")
        if obj.retain:
            # Latest 120 messages: long gateway sessions would otherwise re-embed an ever-growing text on every turn.
            msgs = list(db.scalars(select(Message).where(Message.conversation_id == obj.id).order_by(Message.id.desc()).limit(120)))[::-1]
            indexing.index(db, "conversation", obj.id, obj.title,
                           "\n".join(f"{m.role}: {m.content}" for m in msgs), project_id=obj.project_id, chunked=True)
        else:
            indexing.unindex(db, "conversation", obj.id)


def _replace_edges(db: Session, node, rel: str, targets: list[tuple[str, int]]) -> None:
    for e in graph.edges_of(db, {node.id}):
        if e.source_id == node.id and e.rel == rel:
            db.delete(e)
    db.flush()
    for t in targets:
        tn = graph.node_for(db, *t)
        if tn:
            graph.link(db, node, tn, rel)


def drop(db: Session, ref_type: str, ref_id: int) -> None:
    graph.remove_node(db, ref_type, ref_id)
    indexing.unindex(db, ref_type, ref_id)


MODELS = {"memory": Memory, "project": Project, "task": Task, "decision": Decision, "document": Document,
          "agent": Agent, "conversation": Conversation}


def label_of(obj) -> str:
    return getattr(obj, "title", None) or getattr(obj, "name", None) or f"#{obj.id}"
