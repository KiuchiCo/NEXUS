from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException
from sqlalchemy import func, literal_column, select, text, update
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import (ActivityEvent, Agent, AgentRun, Approval, Conversation, Decision, Document, GraphEdge, GraphNode,
                      Integration, McpServer, Memory, Notification, Project, Provider, Task, Workflow)
from ..services import embeddings, graphify, settings_svc
from .common import page, router, row
from .projects import progress

activity_r = router("activity", "activity")
notifications_r = router("notifications", "notifications")
settings_r = router("settings", "settings")
system_r = router("system", "system")


@activity_r.get("")
def activity(type: str | None = None, level: str | None = None, actor: str | None = None, entity_type: str | None = None,
             q: str | None = None, limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    s = select(ActivityEvent).order_by(ActivityEvent.created_at.desc())
    if type:
        s = s.where(ActivityEvent.type.like(f"{type}%"))
    if level:
        s = s.where(ActivityEvent.level == level)
    if actor:
        s = s.where(ActivityEvent.actor.like(f"{actor}%"))
    if entity_type:
        s = s.where(ActivityEvent.entity_type == entity_type)
    if q:
        s = s.where(ActivityEvent.summary.ilike(f"%{q}%"))
    items, total = page(db, s, limit, offset)
    return {"items": [row(a) for a in items], "total": total}


@notifications_r.get("")
def notifications(db: Session = Depends(get_db)):
    items = db.scalars(select(Notification).order_by(Notification.created_at.desc()).limit(50))
    return {"items": [row(n) for n in items],
            "unread": db.scalar(select(func.count(Notification.id)).where(Notification.read.is_(False)))}


@notifications_r.post("/read-all")
def read_all(db: Session = Depends(get_db)):
    db.execute(update(Notification).values(read=True))
    db.commit()
    return {"ok": True}


@notifications_r.post("/{nid}/read")
def read_one(nid: int, db: Session = Depends(get_db)):
    n = db.get(Notification, nid)
    if n:
        n.read = True
        db.commit()
    return {"ok": True}


@settings_r.get("")
def get_settings(db: Session = Depends(get_db)):
    return settings_svc.all_settings(db)


@settings_r.put("/{key}")
def put_setting(key: str, value: dict, db: Session = Depends(get_db)):
    try:
        out = settings_svc.put(db, key, value)
    except KeyError:
        raise HTTPException(404, f"Unknown settings group '{key}'")
    except ValueError as e:
        raise HTTPException(400, str(e))
    events.log(db, "settings.updated", f"Settings updated: {key}", actor="user")
    db.commit()
    return out


@system_r.get("/status")
def status(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        pgv = db.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
        db_ok = {"ok": True, "pgvector": pgv}
    except Exception as e:
        db_ok = {"ok": False, "error": str(e)[:200]}
    cnt = lambda m, *w: db.scalar(select(func.count(m.id)).where(*w))  # noqa: E731
    return {"database": db_ok, "embeddings": embeddings.status(),
            "providers": [{"id": p.id, "name": p.name, "kind": p.kind, "status": p.status, "is_default": p.is_default,
                           "default_model": p.default_model, "local": p.is_local, "error": p.last_error}
                          for p in db.scalars(select(Provider))],
            "integrations": {"total": cnt(Integration), "connected": cnt(Integration, Integration.status == "connected")},
            "mcp": {"total": cnt(McpServer), "connected": cnt(McpServer, McpServer.status == "connected")},
            "graph": {"nodes": cnt(GraphNode), "edges": cnt(GraphEdge)},
            "graphify": graphify.status(),
            "runs_active": cnt(AgentRun, AgentRun.status.in_(["queued", "running"]))}


@system_r.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    week = now - timedelta(days=7)
    cnt = lambda m, *w: db.scalar(select(func.count(m.id)).where(*w))  # noqa: E731
    learned = Memory.layer != "episodic"  # activity history is not something the user taught NEXUS
    # Built-in agents, chats and automatic history entries are not knowledge the user added.
    knowledge = GraphNode.kind.not_in(["agent", "conversation"]) & ~GraphNode.props.contains({"layer": "episodic"})
    agent_names = dict(db.execute(select(Agent.id, Agent.name)).all())
    prog = progress(db)
    open_tasks = list(db.scalars(select(Task).where(Task.status.in_(["todo", "in_progress", "blocked"]))
                                 .order_by(Task.due_date.asc().nulls_last(), Task.updated_at.desc()).limit(8)))
    overdue = cnt(Task, Task.status.in_(["todo", "in_progress", "blocked"]), Task.due_date < now)
    return {
        "counts": {"memories": cnt(Memory, Memory.status == "active", learned), "memories_week": cnt(Memory, Memory.created_at >= week, learned),
                   "projects": cnt(Project, Project.status.in_(["active", "planning"])),
                   "open_tasks": cnt(Task, Task.status.in_(["todo", "in_progress", "blocked"])), "overdue_tasks": overdue,
                   "decisions": cnt(Decision), "documents": cnt(Document), "agents": cnt(Agent, Agent.status == "active"),
                   "runs_week": cnt(AgentRun, AgentRun.created_at >= week),
                   "graph_nodes": cnt(GraphNode, knowledge), "graph_edges": cnt(GraphEdge),
                   "graph_edges_week": cnt(GraphEdge, GraphEdge.created_at >= week),
                   "projects_week": cnt(Project, Project.created_at >= week), "graph_nodes_week": cnt(GraphNode, GraphNode.created_at >= week, knowledge),
                   "tasks_created_week": cnt(Task, Task.created_at >= week), "tasks_done_week": cnt(Task, Task.completed_at >= week),
                   "pending_review": cnt(Memory, Memory.status.in_(["proposed", "needs_review"]))
                                     + cnt(Task, Task.status == "proposed") + cnt(Approval, Approval.status == "pending")},
        "agents": _agent_activity(db, now),
        "active_runs": [row(r, steps=None, context=None, agent_name=agent_names.get(r.agent_id))
                        for r in db.scalars(select(AgentRun).where(AgentRun.status.in_(["queued", "running"])).limit(10))],
        "recent_runs": [row(r, steps=None, context=None, agent_name=agent_names.get(r.agent_id))
                        for r in db.scalars(select(AgentRun).where(AgentRun.parent_run_id.is_(None))
                                            .order_by(AgentRun.created_at.desc()).limit(6))],
        "recent_memories": [row(m) for m in db.scalars(select(Memory).where(Memory.layer != "episodic")
                                                       .order_by(Memory.updated_at.desc()).limit(6))],
        "projects": [row(p, stats=prog.get(p.id, {"total": 0, "done": 0, "open": 0, "progress": 0}))
                     for p in db.scalars(select(Project).where(Project.status.in_(["active", "planning"]))
                                         .order_by(Project.updated_at.desc()).limit(6))],
        "open_tasks": [row(t) for t in open_tasks],
        "decisions": [row(d) for d in db.scalars(select(Decision).order_by(Decision.decided_at.desc()).limit(5))],
        "sessions": [row(c) for c in db.scalars(select(Conversation).order_by(Conversation.updated_at.desc()).limit(5))],
        "review": {"memories": [row(m) for m in db.scalars(select(Memory).where(Memory.status.in_(["proposed", "needs_review"]))
                                                           .order_by(Memory.created_at.desc()).limit(10))],
                   "tasks": [row(t) for t in db.scalars(select(Task).where(Task.status == "proposed").limit(10))],
                   "approvals": [row(a) for a in db.scalars(select(Approval).where(Approval.status == "pending").limit(10))]},
        "activity_by_day": [{"day": d.isoformat(), "count": n} for d, n in db.execute(
            select(func.date_trunc("day", ActivityEvent.created_at).label("d"), func.count())
            .where(ActivityEvent.created_at >= now - timedelta(days=14)).group_by("d").order_by("d"))],
        "recent_activity": [row(a) for a in db.scalars(select(ActivityEvent).order_by(ActivityEvent.created_at.desc()).limit(12))],
        "integrations": [{"name": i.name, "kind": i.kind, "status": i.status} for i in db.scalars(select(Integration))],
        "workflows": {"enabled": cnt(Workflow, Workflow.enabled), "total": cnt(Workflow)},
    }


@system_r.get("/graphify")
def graphify_status():
    return graphify.status()


@system_r.post("/graphify/update")
def graphify_update(db: Session = Depends(get_db)):
    try:
        out = graphify.update()
    except Exception as e:
        events.log(db, "graphify.update_failed", f"Graphify update failed: {e}", actor="user", level="error")
        db.commit()
        raise HTTPException(500, str(e)[:500])
    a = out["after"]
    events.log(db, "graphify.updated", f"Graphify synchronized — {a['nodes']} entities and {a['edges']} relationships", actor="user",
               data={"before": out["before"], "nodes": a["nodes"], "edges": a["edges"]})
    db.commit()
    return out


@system_r.get("/export")
def export(db: Session = Depends(get_db)):
    """Portable JSON export of the user's knowledge (no credentials)."""
    out = {"exported_at": datetime.now(timezone.utc).isoformat()}
    for name, model in (("projects", Project), ("memories", Memory), ("tasks", Task), ("decisions", Decision), ("agents", Agent),
                        ("workflows", Workflow)):
        out[name] = [row(x) for x in db.scalars(select(model))]
    out["documents"] = [row(d, path=None) for d in db.scalars(select(Document))]
    events.log(db, "data.exported", "Knowledge exported", actor="user")
    db.commit()
    return out


def _agent_activity(db: Session, now: datetime) -> list[dict]:
    """Each agent's live state plus runs per day for the last 12 days (real run records)."""
    since = (now - timedelta(days=11)).replace(hour=0, minute=0, second=0, microsecond=0)
    per_day: dict[int, dict] = {}
    day = func.date_trunc(literal_column("'day'"), AgentRun.created_at).label("d")
    for aid, d, n in db.execute(select(AgentRun.agent_id, day, func.count())
                                .where(AgentRun.created_at >= since).group_by(AgentRun.agent_id, "d")):
        per_day.setdefault(aid, {})[d.date()] = n
    running = {r.agent_id: r for r in db.scalars(select(AgentRun).where(AgentRun.status.in_(["queued", "running"])))}
    out = []
    for a in db.scalars(select(Agent).order_by(Agent.is_system.desc(), Agent.id)):
        days = [(since + timedelta(days=i)).date() for i in range(12)]
        r = running.get(a.id)
        out.append({"id": a.id, "slug": a.slug, "name": a.name, "role": a.role, "description": a.description,
                    "state": "running" if r else ("paused" if a.status != "active" else "idle"),
                    "current": r.input[:140] if r else None, "spark": [per_day.get(a.id, {}).get(d, 0) for d in days]})
    return out
