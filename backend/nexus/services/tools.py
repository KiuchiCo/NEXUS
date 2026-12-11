"""Tool registry + permission-checked execution. Every call is logged to tool_executions;
consequential tools (external effects) become approval requests instead of running."""
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..models import Agent, AgentRun, Decision, Document, Memory, Notification, Project, Task, Tool, ToolExecution
from ..security import action_secrets, redact_action
from . import approvals, context, graph, indexing, memory, records, settings_svc


@dataclass
class Ctx:
    db: Session
    agent: Agent | None
    run: AgentRun | None
    workflow_actor: str | None = None

    @property
    def actor(self) -> str:
        return f"agent:{self.agent.slug}" if self.agent else self.workflow_actor or "user"


class ToolDenied(Exception):
    pass


class ReportedFailure(Exception):
    pass


def reported_failure(result) -> bool:
    return isinstance(result, dict) and bool(result.get("error") or result.get("is_error") is True)


def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or []}


S, I = {"type": "string"}, {"type": "integer"}

# name: (description, permission, consequential, schema)
BUILTINS: dict[str, tuple[str, str, bool, dict]] = {
    "search_knowledge": ("Hybrid semantic + full-text search over the shared NEXUS brain: memories, documents, decisions, tasks and projects. "
                         "Leave `types` empty to search everything (recommended); decisions often hold the 'why'.",
                         "memory.read", False, _obj({"query": S, "types": {"type": "array", "items": S}, "project_id": I}, ["query"])),
    "get_memory": ("Read one memory by id, with its sources.", "memory.read", False, _obj({"memory_id": I}, ["memory_id"])),
    "save_memory": ("Store a durable memory (fact, preference, lesson, research...). Agent-written memories are queued for user review.",
                    "memory.write", False, _obj({"title": S, "content": S, "type": S, "layer": S, "tags": {"type": "array", "items": S},
                                                 "importance": I, "project_id": I}, ["title", "content"])),
    "get_project_context": ("Project details, objectives, open tasks and recent decisions.", "projects.read", False,
                            _obj({"project_id": I}, ["project_id"])),
    "list_projects": ("List projects with status.", "projects.read", False, _obj({})),
    "list_tasks": ("List tasks, optionally filtered by project and status.", "projects.read", False,
                   _obj({"project_id": I, "status": S})),
    "create_task": ("Create a task. Agent-created tasks start as 'proposed' until the user approves them.", "tasks.create", False,
                    _obj({"title": S, "description": S, "priority": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                          "project_id": I}, ["title"])),
    "update_task": ("Update a task's status, progress or notes.", "tasks.edit", False,
                    _obj({"task_id": I, "status": {"type": "string", "enum": ["backlog", "todo", "in_progress", "blocked", "done", "cancelled"]},
                          "progress": I, "notes": S}, ["task_id"])),
    "record_decision": ("Record a decision with rationale and alternatives in the decision log.", "decisions.write", False,
                        _obj({"title": S, "decision": S, "rationale": S, "alternatives": {"type": "array", "items": S},
                              "project_id": I}, ["title", "decision"])),
    "graph_neighbors": ("Explore the knowledge graph around a record (ref_type + ref_id) or a named entity (label).", "memory.read", False,
                        _obj({"ref_type": S, "ref_id": I, "label": S})),
    "link_entities": ("Create a typed relationship (e.g. RELATED_TO, DEPENDS_ON, SUPPORTS) between two records or named concepts.",
                      "graph.write", False, _obj({"source_type": S, "source_id": I, "source_label": S, "target_type": S, "target_id": I,
                                                  "target_label": S, "relation": S}, ["relation"])),
    "delegate_to_agent": ("Hand a sub-task to another NEXUS agent (by slug) and receive its result.", "agents.delegate", False,
                          _obj({"agent": S, "task": S}, ["agent", "task"])),
    "codebase_query": ("Ask the Graphify codebase graph about NEXUS source: which files, classes and functions relate to a topic, "
                       "and how they connect. Returns a scoped subgraph with file locations.", "code.read", False,
                       _obj({"question": S}, ["question"])),
    "list_decisions": ("List recorded decisions (optionally for a project) so new proposals do not contradict them.", "projects.read", False,
                       _obj({"project_id": I})),
    "list_integrations": ("List connected integrations and their health.", "integrations.use", False, _obj({})),
    "memory_review": ("Report duplicate, conflicting, outdated and unconfirmed memories.", "memory.read", False, _obj({})),
    "notify_user": ("Send the user an in-app notification.", "", False, _obj({"title": S, "body": S}, ["title"])),
    "fetch_url": ("HTTP GET a public URL and return its text (requires user approval).", "tools.external", True,
                  _obj({"url": S}, ["url"])),
}


def sync_registry(db: Session) -> None:
    for name, (desc, perm, cons, schema) in BUILTINS.items():
        t = db.scalar(select(Tool).where(Tool.name == name))
        if not t:
            db.add(Tool(name=name, description=desc, permission=perm, consequential=cons, schema=schema, provider="builtin"))
        else:  # code is the source of truth for builtin definitions; enabled/consequential stay user-editable
            t.description, t.schema, t.permission = desc, schema, perm


def specs_for(db: Session, agent: Agent) -> list[dict]:
    tools = db.scalars(select(Tool).where(Tool.enabled, Tool.name.in_(agent.tools or [])))
    return [{"name": t.name, "description": t.description, "schema": t.schema} for t in tools
            if not t.permission or t.permission in agent.permissions]


def require_permission(ctx: Ctx, tool: Tool | None) -> None:
    if not tool or not tool.enabled:
        raise ToolDenied("Tool is unavailable")
    if ctx.agent:
        if tool.name not in (ctx.agent.tools or []):
            raise ToolDenied(f"agent '{ctx.agent.slug}' is not allowed to use '{tool.name}'")
        if tool.permission and tool.permission not in (ctx.agent.permissions or []):
            raise ToolDenied(f"agent '{ctx.agent.slug}' lacks permission '{tool.permission}'")


def execute(ctx: Ctx, name: str, args: dict) -> dict:
    db, t0 = ctx.db, time.time()
    tool = db.scalar(select(Tool).where(Tool.name == name))
    secrets = action_secrets(args)
    log = ToolExecution(tool_name=tool.name if tool else "unregistered tool", run_id=ctx.run.id if ctx.run else None,
                        agent_id=ctx.agent.id if ctx.agent else None, args=redact_action(args, secrets))
    try:
        require_permission(ctx, tool)
        if tool.consequential and ctx.agent:
            ap = approvals.request_tool(ctx, tool, args)
            log.status, log.result = "pending_approval", {"approval_id": ap.id}
            return {"status": "pending_approval", "approval_id": ap.id,
                    "message": "This action needs the user's approval before dispatch. Continue without it for now."}
        result = run_tool(ctx, tool, args)
        log.status = "error" if reported_failure(result) else "ok"
        log.result = redact_action(json.loads(json.dumps(result, default=str)), secrets | action_secrets(result))
        return result
    except (ToolDenied, approvals.DispatchDenied) as e:
        log.status, log.error = "denied", redact_action(str(e), secrets)
        events.log(db, "tool.denied", f"Denied {log.tool_name}: {log.error}", actor=ctx.actor, level="warn")
        return {"error": f"permission denied: {log.error}"}
    except Exception as e:  # tool errors go back to the model, they don't crash the run
        log.status, log.error = "error", redact_action(str(e), secrets)[:1000]
        return {"error": log.error[:500]}
    finally:
        log.duration_ms = int((time.time() - t0) * 1000)
        db.add(log)
        db.flush()


def run_tool(ctx: Ctx, tool: Tool, a: dict):
    if tool.provider.startswith("mcp:"):
        from . import mcp_client
        return mcp_client.call(ctx.db, int(tool.provider.split(":")[1]), tool.config.get("remote_name", tool.name), a)
    return globals()[f"_t_{tool.name}"](ctx, a)


def _external_run(ctx: Ctx) -> bool:
    routing = ((ctx.run.context or {}).get("routing") or {}) if ctx.run else {}
    return not routing.get("local", False)


def _require_project_access(ctx: Ctx, project_id: int | None, *, write: bool = False) -> None:
    if ctx.agent and not (ctx.agent.is_system and not ctx.agent.project_ids):
        if project_id is None and write:
            raise ToolDenied("agent must select an assigned project for this write")
        if project_id is not None and project_id not in ctx.agent.project_ids:
            raise ToolDenied("agent has no access to this project")


def _can_read_ref(ctx: Ctx, ref_type: str, ref_id: int) -> bool:
    """Apply agent scope before returning record labels or content through search/graph tools."""
    agent = ctx.agent
    if not agent:
        return True
    external = _external_run(ctx)
    privacy = settings_svc.get(ctx.db, "privacy")
    sensitive_access = context._sensitive_access_allowed(agent, external=external, privacy=privacy)
    if ref_type == "memory":
        item = ctx.db.get(Memory, ref_id)
        layers = set(agent.memory_layers or [])
        layer_access = (agent.is_system and not layers) or item is not None and item.layer in layers
        return bool(item and "memory.read" in agent.permissions and item.status == "active"
                    and layer_access
                    and context._allowed_project(agent, item.project_id)
                    and (sensitive_access or item.privacy != "sensitive"))
    if ref_type == "document":
        item = ctx.db.get(Document, ref_id)
        return bool(item and "documents.read" in agent.permissions
                    and context._allowed_project(agent, item.project_id)
                    and (item.privacy != "sensitive" or sensitive_access)
                    and (not external or item.allow_ai))
    if ref_type == "project":
        return "projects.read" in agent.permissions and context._allowed_project(agent, ref_id)
    if ref_type in ("task", "decision"):
        item = ctx.db.get(Task if ref_type == "task" else Decision, ref_id)
        return bool(item and "projects.read" in agent.permissions
                    and context._allowed_project(agent, item.project_id))
    if ref_type == "conversation":
        from ..models import Conversation
        item = ctx.db.get(Conversation, ref_id)
        return bool(item and "memory.read" in agent.permissions and item.retain
                    and context._allowed_project(agent, item.project_id))
    if ref_type == "agent":
        return "agents.delegate" in agent.permissions
    # Unlinked concepts inherit visibility from accessible records connected to them.
    return True


# ---------------- builtin implementations ----------------

def _t_search_knowledge(ctx: Ctx, a):
    skip = [("conversation", ctx.run.conversation_id)] if ctx.run and ctx.run.conversation_id else None
    requested_project = a.get("project_id")
    _require_project_access(ctx, requested_project)
    external = _external_run(ctx)
    privacy = settings_svc.get(ctx.db, "privacy")
    sensitive_access = context._sensitive_access_allowed(ctx.agent, external=external, privacy=privacy)
    exclude = [] if sensitive_access else ["sensitive"]
    hits = indexing.search(ctx.db, a["query"], types=a.get("types") or None, project_id=requested_project,
                           exclude_privacy=exclude, exclude_refs=skip)
    allowed = []
    for hit in hits:
        if not context._allowed_project(ctx.agent, hit["project_id"]):
            continue
        if not _can_read_ref(ctx, hit["ref_type"], hit["ref_id"]):
            continue
        allowed.append(hit)
    return allowed


def _t_get_memory(ctx: Ctx, a):
    m = ctx.db.get(Memory, a["memory_id"])
    if not m or not _can_read_ref(ctx, "memory", m.id):
        return {"error": "not found"}
    return {"id": m.id, "title": m.title, "content": m.content, "type": m.type, "layer": m.layer, "tags": m.tags,
            "status": m.status, "confidence": m.confidence, "source": m.source}


def _t_save_memory(ctx: Ctx, a):
    _require_project_access(ctx, a.get("project_id"), write=True)
    src = [{"source_type": "agent", "source_id": ctx.agent.id if ctx.agent else None,
            "detail": f"run #{ctx.run.id}" if ctx.run else ctx.actor}]
    m = memory.create(ctx.db, {"title": a["title"], "content": a["content"], "type": a.get("type", "fact"),
                               "layer": a.get("layer", "semantic"), "tags": a.get("tags", []),
                               "importance": a.get("importance", 3), "project_id": a.get("project_id"),
                               "source": ctx.actor, "confidence": 0.8}, actor=ctx.actor, sources=src)
    return {"memory_id": m.id, "status": m.status}


def _t_get_project_context(ctx: Ctx, a):
    from .context import _allowed_project
    if not _allowed_project(ctx.agent, a["project_id"]):
        raise ToolDenied("agent has no access to this project")
    p = ctx.db.get(Project, a["project_id"])
    if not p:
        return {"error": "not found"}
    tasks = ctx.db.scalars(select(Task).where(Task.project_id == p.id).order_by(Task.updated_at.desc()).limit(20))
    decs = ctx.db.scalars(select(Decision).where(Decision.project_id == p.id).order_by(Decision.decided_at.desc()).limit(10))
    return {"name": p.name, "status": p.status, "description": p.description, "objectives": p.objectives, "notes": p.notes,
            "tasks": [{"id": t.id, "title": t.title, "status": t.status, "priority": t.priority} for t in tasks],
            "decisions": [{"id": d.id, "title": d.title, "decision": d.decision} for d in decs]}


def _t_list_projects(ctx: Ctx, a):
    from .context import _allowed_project
    return [{"id": p.id, "name": p.name, "status": p.status} for p in ctx.db.scalars(select(Project))
            if _allowed_project(ctx.agent, p.id)]


def _t_list_tasks(ctx: Ctx, a):
    _require_project_access(ctx, a.get("project_id"))
    q = select(Task).order_by(Task.updated_at.desc()).limit(50)
    if a.get("project_id") is not None:
        q = q.where(Task.project_id == a["project_id"])
    elif ctx.agent and not (ctx.agent.is_system and not ctx.agent.project_ids):
        q = q.where(Task.project_id.in_(ctx.agent.project_ids))
    if a.get("status"):
        q = q.where(Task.status == a["status"])
    return [{"id": t.id, "title": t.title, "status": t.status, "priority": t.priority, "project_id": t.project_id}
            for t in ctx.db.scalars(q)]


def _t_create_task(ctx: Ctx, a):
    _require_project_access(ctx, a.get("project_id"), write=True)
    t = Task(title=a["title"][:300], description=a.get("description", ""), priority=a.get("priority", "medium"),
             project_id=a.get("project_id"), created_by=ctx.actor, status="proposed" if ctx.agent else "todo",
             history=[{"at": datetime.now(timezone.utc).isoformat(), "by": ctx.actor, "event": "created"}])
    ctx.db.add(t)
    records.sync(ctx.db, t)
    if ctx.agent:
        graph.link_refs(ctx.db, ("task", t.id), ("agent", ctx.agent.id), "CREATED_BY")
    events.log(ctx.db, "task.proposed" if ctx.agent else "task.created", f"Task: {t.title}", entity_type="task",
               entity_id=t.id, actor=ctx.actor, notify="Agent proposed a task" if ctx.agent else None)
    return {"task_id": t.id, "status": t.status}


def _t_update_task(ctx: Ctx, a):
    t = ctx.db.get(Task, a["task_id"])
    if not t:
        return {"error": "not found"}
    _require_project_access(ctx, t.project_id, write=True)
    if t.status in ("proposed", "rejected"):
        raise ToolDenied("task has not been approved by the user")
    from ..api.tasks import apply_task_update
    apply_task_update(ctx.db, t, {k: a[k] for k in ("status", "progress", "notes") if k in a}, ctx.actor)
    return {"task_id": t.id, "status": t.status, "progress": t.progress}


def _t_record_decision(ctx: Ctx, a):
    _require_project_access(ctx, a.get("project_id"), write=True)
    d = Decision(title=a["title"][:300], decision=a["decision"], rationale=a.get("rationale", ""),
                 alternatives=a.get("alternatives", []), project_id=a.get("project_id"), source=ctx.actor,
                 agent_ids=[ctx.agent.id] if ctx.agent else [])
    ctx.db.add(d)
    records.sync(ctx.db, d)
    events.log(ctx.db, "decision.recorded", f"Decision: {d.title}", entity_type="decision", entity_id=d.id, actor=ctx.actor)
    return {"decision_id": d.id}


def _node(ctx: Ctx, t, i, label):
    if t and i:
        return graph.node_for(ctx.db, t, i)
    if label:
        return graph.entity(ctx.db, "concept", label)
    return None


def _t_graph_neighbors(ctx: Ctx, a):
    n = _node(ctx, a.get("ref_type"), a.get("ref_id"), None) if a.get("ref_id") else None
    if not n and a.get("label"):
        from ..models import GraphNode
        n = ctx.db.scalar(select(GraphNode).where(GraphNode.label.ilike(f"%{a['label']}%")).limit(1))
    if not n:
        return {"error": "node not found"}
    if n.ref_type and n.ref_id and not _can_read_ref(ctx, n.ref_type, n.ref_id):
        return {"error": "node not found"}
    nodes, edges = graph.neighborhood(ctx.db, [n.id], depth=1, limit=40)
    nodes = [x for x in nodes if not x.ref_type or not x.ref_id or _can_read_ref(ctx, x.ref_type, x.ref_id)]
    visible = {x.id for x in nodes}
    edges = [e for e in edges if e.source_id in visible and e.target_id in visible]
    lab = {x.id: f"{x.kind}:{x.label}" + (f" [{x.ref_type}#{x.ref_id}]" if x.ref_id else "") for x in nodes}
    return {"node": lab[n.id], "relationships": [f"{lab[e.source_id]} -{e.rel}-> {lab[e.target_id]}" for e in edges]}


def _t_link_entities(ctx: Ctx, a):
    s = _node(ctx, a.get("source_type"), a.get("source_id"), a.get("source_label"))
    t = _node(ctx, a.get("target_type"), a.get("target_id"), a.get("target_label"))
    if not s or not t:
        return {"error": "source or target not found"}
    if s.ref_type and s.ref_id and not _can_read_ref(ctx, s.ref_type, s.ref_id):
        raise ToolDenied("agent cannot link a record outside its access scope")
    if t.ref_type and t.ref_id and not _can_read_ref(ctx, t.ref_type, t.ref_id):
        raise ToolDenied("agent cannot link a record outside its access scope")
    e = graph.link(ctx.db, s, t, a["relation"], created_by=ctx.actor, confidence=0.8)
    events.log(ctx.db, "graph.linked", f"{s.label} -{a['relation'].upper()}-> {t.label}", actor=ctx.actor)
    return {"edge_id": e.id if e else None}


def _t_delegate_to_agent(ctx: Ctx, a):
    from .agents import delegate
    return delegate(ctx, a["agent"], a["task"])


def _t_codebase_query(ctx: Ctx, a):
    from . import graphify
    return graphify.query(a["question"], budget=1500)


def _t_list_decisions(ctx: Ctx, a):
    _require_project_access(ctx, a.get("project_id"))
    q = select(Decision).order_by(Decision.decided_at.desc()).limit(30)
    if a.get("project_id") is not None:
        q = q.where(Decision.project_id == a["project_id"])
    elif ctx.agent and not (ctx.agent.is_system and not ctx.agent.project_ids):
        q = q.where(Decision.project_id.in_(ctx.agent.project_ids))
    return [{"id": d.id, "title": d.title, "decision": d.decision, "rationale": d.rationale[:300], "project_id": d.project_id,
             "decided_at": d.decided_at.date().isoformat()} for d in ctx.db.scalars(q)]


def _t_list_integrations(ctx: Ctx, a):
    from ..models import Integration
    return [{"name": i.name, "kind": i.kind, "status": i.status, "error": i.last_error, "last_sync": i.last_sync_at}
            for i in ctx.db.scalars(select(Integration))]


def _t_memory_review(ctx: Ctx, a):
    r = memory.consolidate(ctx.db)
    brief = lambda p: f"#{p['a']['id']} '{p['a']['title']}' ~ #{p['b']['id']} '{p['b']['title']}' ({p['similarity']})"  # noqa: E731
    return {"duplicates": [brief(p) for p in r["duplicates"][:10]], "conflicts": [brief(p) for p in r["conflicts"][:10]],
            "outdated": [f"#{m['id']} {m['title']}" for m in r["outdated"][:10]],
            "needs_confirmation": [f"#{m['id']} {m['title']}" for m in r["needs_confirmation"][:10]]}


def _t_notify_user(ctx: Ctx, a):
    ctx.db.add(Notification(title=a["title"][:300], body=a.get("body", ""), level="info"))
    return {"ok": True}


def _t_fetch_url(ctx: Ctx, a):
    url = a["url"]
    import ipaddress
    import socket
    from urllib.parse import urlparse
    host = urlparse(url).hostname
    if not url.startswith(("http://", "https://")) or not host:
        raise ValueError("only http(s) URLs are allowed")
    for info in socket.getaddrinfo(host, None):
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ToolDenied("fetching private or local network addresses is blocked")
    # shortcut: redirects are not re-checked against the private-address rule; disable them instead.
    r = httpx.get(url, timeout=20, follow_redirects=False, headers={"User-Agent": "NEXUS/0.1"})
    return {"status": r.status_code, "content_type": r.headers.get("content-type"), "text": r.text[:8000]}
