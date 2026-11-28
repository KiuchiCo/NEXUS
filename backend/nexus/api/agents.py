import re
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import ActivityEvent, Agent, AgentRun, Approval, Provider, Task, Tool, ToolExecution
from ..services import agents as svc, context, records
from .common import get_or_404, page, router, row

r = router("agents", "agents")


class AgentIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(None, max_length=80)
    description: str = ""
    role: str = ""
    instructions: str = ""
    system_prompt: str = ""
    style: str = ""
    provider_id: int | None = None
    model: str | None = None
    tools: list[str] = []
    permissions: list[str] = []
    project_ids: list[int] = []
    memory_layers: list[str] = []
    max_steps: int = Field(6, ge=1, le=20)
    status: str = "active"
    config: dict = {}


class AgentPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = None
    role: str | None = None
    instructions: str | None = None
    system_prompt: str | None = None
    style: str | None = None
    provider_id: int | None = None
    model: str | None = None
    tools: list[str] | None = None
    permissions: list[str] | None = None
    project_ids: list[int] | None = None
    memory_layers: list[str] | None = None
    max_steps: int | None = Field(None, ge=1, le=20)
    status: str | None = None
    config: dict | None = None


def _validate(db: Session, data: dict) -> None:
    bad = [p for p in data.get("permissions") or [] if p not in context.PERMISSIONS]
    if bad:
        raise HTTPException(400, f"Unknown permissions: {bad}")
    known = set(db.scalars(select(Tool.name)))
    bad = [t for t in data.get("tools") or [] if t not in known]
    if bad:
        raise HTTPException(400, f"Unknown tools: {bad}")
    if data.get("provider_id"):
        get_or_404(db, Provider, data["provider_id"])
    if data.get("status") and data["status"] not in ("active", "paused"):
        raise HTTPException(400, "status must be active or paused")


def _stats(db: Session) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for aid, st, n, tin, tout in db.execute(select(AgentRun.agent_id, AgentRun.status, func.count(), func.sum(AgentRun.tokens_in),
                                                   func.sum(AgentRun.tokens_out)).group_by(AgentRun.agent_id, AgentRun.status)):
        d = out.setdefault(aid, {"runs": 0, "completed": 0, "failed": 0, "running": 0, "tokens": 0})
        d["runs"] += n
        d["tokens"] += (tin or 0) + (tout or 0)
        if st in d:
            d[st] += n
    for d in out.values():
        d["success_rate"] = round(100 * d["completed"] / max(1, d["completed"] + d["failed"]))
    return out


@r.get("/meta")
def meta(db: Session = Depends(get_db)):
    return {"permissions": context.PERMISSIONS,
            "tools": [{"name": t.name, "description": t.description, "permission": t.permission, "consequential": t.consequential,
                       "provider": t.provider, "enabled": t.enabled} for t in db.scalars(select(Tool).order_by(Tool.name))],
            "memory_layers": ["episodic", "semantic", "procedural", "project"]}


@r.get("")
def list_agents(db: Session = Depends(get_db)):
    st = _stats(db)
    return [row(a, stats=st.get(a.id, {"runs": 0, "completed": 0, "failed": 0, "running": 0, "tokens": 0, "success_rate": 0}))
            for a in db.scalars(select(Agent).order_by(Agent.slug != "orchestrator", Agent.is_system.desc(), Agent.name))]


@r.post("")
def create(body: AgentIn, db: Session = Depends(get_db)):
    data = body.model_dump()
    _validate(db, data)
    slug = data.pop("slug") or re.sub(r"[^a-z0-9]+", "-", body.name.lower()).strip("-")
    if db.scalar(select(Agent).where(Agent.slug == slug)):
        raise HTTPException(409, f"An agent with slug '{slug}' already exists")
    a = Agent(slug=slug, **data)
    db.add(a)
    records.sync(db, a)
    events.log(db, "agent.created", f"Agent created: {a.name}", entity_type="agent", entity_id=a.id)
    db.commit()
    return row(a)


@r.get("/runs")
def runs(agent_id: int | None = None, status: str | None = None, top_level: bool = False, limit: int = 50, offset: int = 0,
         db: Session = Depends(get_db)):
    q = select(AgentRun).order_by(AgentRun.created_at.desc())
    if agent_id:
        q = q.where(AgentRun.agent_id == agent_id)
    if status:
        q = q.where(AgentRun.status == status)
    if top_level:
        q = q.where(AgentRun.parent_run_id.is_(None))
    items, total = page(db, q, limit, offset)
    names = dict(db.execute(select(Agent.id, Agent.name)).all())
    return {"items": [row(x, steps=None, context=None, agent_name=names.get(x.agent_id)) for x in items], "total": total}


@r.get("/runs/{rid}")
def run_detail(rid: int, db: Session = Depends(get_db)):
    run = get_or_404(db, AgentRun, rid)
    names = dict(db.execute(select(Agent.id, Agent.name)).all())
    children = db.scalars(select(AgentRun).where(AgentRun.parent_run_id == rid).order_by(AgentRun.id))
    tool_log = db.scalars(select(ToolExecution).where(ToolExecution.run_id == rid).order_by(ToolExecution.id))
    return row(run, agent_name=names.get(run.agent_id),
               children=[row(c, context=None, agent_name=names.get(c.agent_id)) for c in children],
               tool_executions=[row(t) for t in tool_log])


@r.post("/runs/{rid}/retry")
def retry(rid: int, db: Session = Depends(get_db)):
    """Run the same request again with the same agent, project and task."""
    old = get_or_404(db, AgentRun, rid)
    if old.status in ("queued", "running"):
        raise HTTPException(400, "This run is still going")
    try:
        new = svc.start(db, get_or_404(db, Agent, old.agent_id), old.input, conversation_id=old.conversation_id,
                        project_id=old.project_id, task_id=old.task_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    events.log(db, "agent.retried", f"Retried run #{old.id} as #{new.id}", entity_type="agent_run", entity_id=new.id, data={"retry_of": old.id})
    db.commit()
    return row(new, steps=None)


class SaveRunIn(BaseModel):
    title: str = Field("", max_length=300)
    category: Literal["research", "report", "general"] = "research"


@r.post("/runs/{rid}/save")
def save_output(rid: int, body: SaveRunIn, db: Session = Depends(get_db)):
    """Keep a run's answer as a document (research record), linked to its project and to the run's agent."""
    from ..services import documents, graph
    run = get_or_404(db, AgentRun, rid)
    if run.status != "completed" or not run.output:
        raise HTTPException(400, "Only a completed run with an answer can be saved")
    a = db.get(Agent, run.agent_id)
    text_ = f"Objective: {run.input}\n\n{run.output}\n\n---\nProduced by {a.name if a else 'an agent'} (run #{run.id}, " \
            f"{run.provider_name or '?'}/{run.model or '?'}, {run.finished_at:%d %b %Y %H:%M}). Sources are only those cited above; " \
            "unverified claims are not marked as verified."
    d = documents.upsert_text(db, source=f"nexus:run:{run.id}", title=body.title or run.input[:120], text=text_,
                              category=body.category, mime="text/markdown", project_id=run.project_id)
    d.allow_ai = True
    db.flush()
    if a:
        graph.link_refs(db, ("document", d.id), ("agent", a.id), "CREATED_BY", created_by="user")
    events.log(db, "document.created", f"Saved {a.name if a else 'agent'} output as {body.category}: {d.title}", entity_type="document", entity_id=d.id)
    db.commit()
    return {"document_id": d.id}


@r.post("/runs/{rid}/cancel")
def cancel(rid: int, db: Session = Depends(get_db)):
    return row(svc.cancel(db, get_or_404(db, AgentRun, rid)), steps=None)


def _performance(db: Session, aid: int) -> dict:
    """Measured from stored runs, tool calls and approvals only."""
    dur = db.scalar(select(func.avg(func.extract("epoch", AgentRun.finished_at - AgentRun.started_at)))
                    .where(AgentRun.agent_id == aid, AgentRun.status == "completed", AgentRun.started_at.is_not(None)))
    tools_ = db.execute(select(ToolExecution.tool_name, ToolExecution.status, func.count()).where(ToolExecution.agent_id == aid)
                        .group_by(ToolExecution.tool_name, ToolExecution.status)).all()
    usage: dict[str, dict] = {}
    for name, st, n in tools_:
        usage.setdefault(name, {"calls": 0, "errors": 0})
        usage[name]["calls"] += n
        usage[name]["errors"] += n if st == "error" else 0
    appr = dict(db.execute(select(Approval.status, func.count()).join(AgentRun, Approval.run_id == AgentRun.id)
                           .where(AgentRun.agent_id == aid).group_by(Approval.status)).all())
    tasks_done = db.scalar(select(func.count(func.distinct(Task.id))).join(AgentRun, AgentRun.task_id == Task.id)
                           .where(AgentRun.agent_id == aid, Task.status == "done"))
    retries = db.scalar(select(func.count(ActivityEvent.id)).where(ActivityEvent.type == "agent.retried", ActivityEvent.entity_id.in_(
        select(AgentRun.id).where(AgentRun.agent_id == aid))))
    decided = appr.get("approved", 0) + appr.get("rejected", 0)
    return {"avg_seconds": round(dur, 1) if dur else None, "tool_usage": dict(sorted(usage.items(), key=lambda x: -x[1]["calls"])[:10]),
            "approvals": appr, "approval_rate": round(100 * appr.get("approved", 0) / decided) if decided else None,
            "tasks_completed": tasks_done, "retries": retries}


@r.get("/{aid}")
def detail(aid: int, db: Session = Depends(get_db)):
    a = get_or_404(db, Agent, aid)
    return row(a, stats=_stats(db).get(aid, {"runs": 0, "completed": 0, "failed": 0, "running": 0, "tokens": 0, "success_rate": 0}),
               performance=_performance(db, aid))


@r.patch("/{aid}")
def update(aid: int, body: AgentPatch, db: Session = Depends(get_db)):
    a = get_or_404(db, Agent, aid)
    data = body.model_dump(exclude_unset=True)
    _validate(db, data)
    for k, v in data.items():
        setattr(a, k, v)
    if set(data) - {"status"}:
        a.config = {**(a.config or {}), "user_edited": True}  # seed will no longer overwrite this agent
    records.sync(db, a)
    events.log(db, "agent.updated", f"Agent updated: {a.name}", entity_type="agent", entity_id=a.id)
    db.commit()
    return row(a)


@r.delete("/{aid}")
def delete(aid: int, db: Session = Depends(get_db)):
    a = get_or_404(db, Agent, aid)
    if a.is_system:
        raise HTTPException(400, "System agents can be paused or edited, not deleted")
    records.drop(db, "agent", aid)
    events.log(db, "agent.deleted", f"Agent deleted: {a.name}", entity_type="agent", entity_id=aid)
    db.delete(a)
    db.commit()
    return {"ok": True}


class RunIn(BaseModel):
    input: str = Field(min_length=1, max_length=20000)
    project_id: int | None = None
    task_id: int | None = None


@r.post("/{aid}/run")
def run(aid: int, body: RunIn, db: Session = Depends(get_db)):
    a = get_or_404(db, Agent, aid)
    try:
        return row(svc.start(db, a, body.input, project_id=body.project_id, task_id=body.task_id))
    except ValueError as e:
        raise HTTPException(400, str(e))
