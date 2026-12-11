"""Context assembly: decide what an agent sees before it runs. Relevance-ranked, permission-
filtered, privacy-filtered for external providers, and capped to a character budget."""
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..models import Agent, Decision, Document, Memory, Project, Task
from . import graph, indexing, settings_svc

PERMISSIONS = {
    "memory.read": "Read memories", "memory.write": "Propose / write memories",
    "documents.read": "Read documents", "documents.write": "Create documents",
    "projects.read": "Read project context", "tasks.create": "Create tasks", "tasks.edit": "Edit tasks",
    "decisions.write": "Record decisions", "graph.write": "Create graph relationships",
    "integrations.use": "Use connected integrations", "tools.external": "Use external / MCP tools",
    "agents.delegate": "Delegate to other agents", "code.read": "Query the codebase graph (Graphify)",
}


def _allowed_project(agent: Agent | None, pid: int | None) -> bool:
    if not agent:
        return True
    if agent.is_system and not agent.project_ids:
        return True
    return pid is None or pid in agent.project_ids


def _sensitive_access_allowed(agent: Agent | None, *, external: bool, privacy: dict) -> bool:
    """Sensitive content requires an explicit per-agent policy and provider-level opt-in."""
    config = agent.config if agent and isinstance(agent.config, dict) else {}
    policy = config.get("privacy") if isinstance(config.get("privacy"), dict) else {}
    return bool(policy.get("sensitive_data")) and (not external or bool(privacy.get("send_sensitive_to_external")))


def assemble(db: Session, request: str, *, agent: Agent | None = None, project_id: int | None = None,
             external: bool = True, conversation_id: int | None = None) -> dict:
    cfg = settings_svc.get(db, "retrieval")
    privacy = settings_svc.get(db, "privacy")
    perms = set(agent.permissions) if agent else set(PERMISSIONS)
    sensitive_access = _sensitive_access_allowed(agent, external=external, privacy=privacy)
    exclude = [] if sensitive_access else ["sensitive"]
    types = [t for t, p in [("memory", "memory.read"), ("document", "documents.read"), ("decision", "projects.read"),
                            ("task", "projects.read"), ("project", "projects.read"), ("conversation", "memory.read")]
             if p in perms]
    pkg: dict = {"request": request, "external_provider": external, "excluded_privacy": exclude,
                 "preferences": [], "hits": [], "project": None, "graph": [], "withheld": 0}

    if "memory.read" in perms:
        q = select(Memory).where(Memory.status == "active", or_(Memory.type.in_(["preference", "instruction"]), Memory.category == "preferences"),
                                 or_(Memory.expires_at.is_(None), Memory.expires_at > func.now()),
                                 or_(Memory.project_id.is_(None), Memory.project_id == project_id))
        if agent and not (agent.is_system and not agent.memory_layers):
            q = q.where(Memory.layer.in_(agent.memory_layers))
        if not sensitive_access:
            q = q.where(Memory.privacy != "sensitive")
        prefs = db.scalars(q.order_by(Memory.pinned.desc(), Memory.importance.desc()).limit(6))
        pkg["preferences"] = [{"id": m.id, "title": m.title, "content": m.content} for m in prefs]

    skip = [("conversation", conversation_id)] if conversation_id else None
    hits = indexing.search(db, request, types=types, limit=cfg["limit"] * 2, exclude_privacy=exclude, exclude_refs=skip,
                           prefer_project_id=project_id) if types else []
    doc_ids = [h["ref_id"] for h in hits if h["ref_type"] == "document"]
    docs = {d.id: d for d in db.scalars(select(Document).where(Document.id.in_(doc_ids)))} if doc_ids else {}
    layers = set(agent.memory_layers) if agent and (agent.memory_layers or not agent.is_system) else None
    mem_ids = [h["ref_id"] for h in hits if h["ref_type"] == "memory"]
    mem_layer = dict(db.execute(select(Memory.id, Memory.layer).where(Memory.id.in_(mem_ids))).all()) if mem_ids else {}
    pref_ids = {p["id"] for p in pkg["preferences"]}
    for h in hits:
        if not _allowed_project(agent, h["project_id"]):
            pkg["withheld"] += 1
            continue
        if h["ref_type"] == "document" and h["ref_id"] in docs:
            doc = docs[h["ref_id"]]
            if external and not doc.allow_ai:
                pkg["withheld"] += 1  # user has not cleared this document for external AI providers
                continue
            if doc.privacy == "sensitive" and not sensitive_access:
                pkg["withheld"] += 1
                continue
        if h["ref_type"] == "memory" and (h["ref_id"] in pref_ids or (layers and mem_layer.get(h["ref_id"]) not in layers)):
            continue
        pkg["hits"].append(h)
        if len(pkg["hits"]) >= cfg["limit"]:
            break

    if project_id and "projects.read" in perms and _allowed_project(agent, project_id):
        p = db.get(Project, project_id)
        if p:
            tasks = db.scalars(select(Task).where(Task.project_id == p.id, Task.status.in_(["todo", "in_progress", "blocked"]))
                               .order_by(Task.priority.desc()).limit(8))
            decs = db.scalars(select(Decision).where(Decision.project_id == p.id, Decision.status.in_(["active", "proposed"]))
                              .order_by(Decision.decided_at.desc()).limit(5))
            cont = db.scalar(select(Document).where(Document.project_id == p.id, Document.category == "continuation")
                             .order_by(Document.created_at.desc()))
            pkg["project"] = {"id": p.id, "name": p.name, "status": p.status, "description": p.description,
                              "objectives": p.objectives, "open_tasks": [f"#{t.id} [{t.status}/{t.priority}] {t.title}" for t in tasks],
                              "recent_decisions": [f"{d.title}: {d.decision}" + (" (proposed, not final)" if d.status == "proposed" else "") for d in decs],
                              "last_session": {"document_id": cont.id, "text": cont.text[:1500]} if cont else None}

    # One hop of graph context around the top hits: what each is connected to.
    starts = [n.id for h in pkg["hits"][:4] if (n := graph.node_for(db, h["ref_type"], h["ref_id"]))]
    if starts and cfg["graph_depth"] > 0:
        nodes, edges = graph.neighborhood(db, starts, depth=cfg["graph_depth"], limit=40)
        label = {n.id: f"{n.kind}:{n.label}" for n in nodes}
        pkg["graph"] = [f"{label[e.source_id]} -{e.rel}-> {label[e.target_id]}" for e in edges[:25]]
    return pkg


def render(pkg: dict, budget: int) -> str:
    parts: list[str] = []
    if pkg["preferences"]:
        parts.append("## User preferences & standing instructions\n" + "\n".join(f"- {p['title']}: {p['content']}" for p in pkg["preferences"]))
    if pkg["project"]:
        p = pkg["project"]
        parts.append(f"## Active project: {p['name']} ({p['status']})\n{p['description']}\n"
                     + "".join(f"- Objective: {o}\n" for o in p["objectives"])
                     + ("Open tasks:\n" + "\n".join(f"- {t}" for t in p["open_tasks"]) + "\n" if p["open_tasks"] else "")
                     + ("Recent decisions:\n" + "\n".join(f"- {d}" for d in p["recent_decisions"]) + "\n" if p["recent_decisions"] else "")
                     + (f"Last continuation record [document#{p['last_session']['document_id']}]:\n{p['last_session']['text']}" if p.get("last_session") else ""))
    if pkg["hits"]:
        parts.append("## Relevant knowledge (cite as [type#id])\n" + "\n".join(
            f"[{h['ref_type']}#{h['ref_id']}] {h['title']}: {h['snippet']}" for h in pkg["hits"]))
    if pkg["graph"]:
        parts.append("## Knowledge graph connections\n" + "\n".join(f"- {g}" for g in pkg["graph"]))
    text = "\n\n".join(parts) or "(No stored knowledge matched this request.)"
    return text if len(text) <= budget else text[:budget] + "\n…(context truncated to budget)"
