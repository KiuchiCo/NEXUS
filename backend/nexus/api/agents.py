import re
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import ActivityEvent, Agent, AgentRun, Approval, ModelAttempt, Project, Provider, Task, Tool, ToolExecution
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
    reporting_format: Literal["structured", "narrative", "json"] = "structured"
    provider_id: int | None = None
    model: str | None = None
    tools: list[str] = []
    permissions: list[str] = []
    project_ids: list[int] = []
    memory_layers: list[str] = []
    max_steps: int = Field(6, ge=1, le=20)
    config: dict = {}


class AgentPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = None
    role: str | None = None
    instructions: str | None = None
    system_prompt: str | None = None
    style: str | None = None
    reporting_format: Literal["structured", "narrative", "json"] | None = None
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
    for aid, st, n, tin, tout, cost in db.execute(select(AgentRun.agent_id, AgentRun.status, func.count(), func.sum(AgentRun.tokens_in),
                                                   func.sum(AgentRun.tokens_out), func.sum(AgentRun.cost_usd)).group_by(AgentRun.agent_id, AgentRun.status)):
        d = out.setdefault(aid, {"runs": 0, "completed": 0, "failed": 0, "running": 0, "tokens": 0, "cost_usd": 0.0})
        d["runs"] += n
        d["tokens"] += (tin or 0) + (tout or 0)
        d["cost_usd"] += float(cost or 0)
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
    a = Agent(slug=slug, status="paused", lifecycle_state="proposed", version=1, **data)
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
    retry_parent = db.get(AgentRun, run.retry_of_run_id) if run.retry_of_run_id else None
    children = db.scalars(select(AgentRun).where(AgentRun.parent_run_id == rid).order_by(AgentRun.id))
    tool_log = db.scalars(select(ToolExecution).where(ToolExecution.run_id == rid).order_by(ToolExecution.id))
    return row(run, agent_name=names.get(run.agent_id),
               attempts=[row(a) for a in db.scalars(select(ModelAttempt).where(ModelAttempt.run_id == rid).order_by(ModelAttempt.call_index))],
               retry_parent=row(retry_parent, steps=None, context=None) if retry_parent else None,
               children=[row(c, context=None, agent_name=names.get(c.agent_id)) for c in children],
               tool_executions=[row(t) for t in tool_log])


class RetryIn(BaseModel):
    revised_input: str = Field(min_length=1, max_length=10000)
    failure_evidence: str = Field(min_length=1, max_length=6000)


@r.post("/runs/{rid}/retry")
def retry(rid: int, body: RetryIn, db: Session = Depends(get_db)):
    """Create a linked retry only when new objective text and failure evidence are provided."""
    old = get_or_404(db, AgentRun, rid)
    if old.execution_mode == "test":
        raise HTTPException(400, "Lifecycle smoke tests cannot be retried as production work")
    if old.status in ("queued", "running"):
        raise HTTPException(400, "This run is still going")
    if body.revised_input.strip() == old.input.strip():
        raise HTTPException(400, "Change the request using the previous result or failure evidence; unchanged retries are not allowed")
    try:
        new = svc.start(db, get_or_404(db, Agent, old.agent_id), body.revised_input,
                        conversation_id=old.conversation_id, project_id=old.project_id, task_id=old.task_id,
                        retry_of_run_id=old.id, retry_evidence=body.failure_evidence)
    except ValueError as e:
        raise HTTPException(400, str(e))
    events.log(db, "agent.retried", f"Created evidence-based retry #{new.id} from run #{old.id}",
               entity_type="agent_run", entity_id=new.id, data={"retry_of": old.id})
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
    if run.execution_mode == "test" or run.status != "completed" or not run.output:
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
    if not a.is_system and a.lifecycle_state == "retired" and set(data) - {"status"}:
        raise HTTPException(400, "Retired agents cannot be reconfigured; create a new agent instead")
    if not a.is_system and data.get("status") == "active":
        raise HTTPException(400, "Use the lifecycle activation action after approval")
    data = {k: v for k, v in data.items() if getattr(a, k) != v}
    configuration_changed = bool(set(data) - {"status"})
    for k, v in data.items():
        setattr(a, k, v)
    if not a.is_system and configuration_changed:
        a.version += 1
        a.lifecycle_state = "configured"
        a.lifecycle_approved_version = None
        a.status = "paused"
    elif not a.is_system and data.get("status") == "paused" and a.lifecycle_state == "active":
        a.lifecycle_state = "suspended"
    if configuration_changed:
        a.config = {**(a.config or {}), "user_edited": True}  # seed will no longer overwrite this agent
    records.sync(db, a)
    events.log(db, "agent.updated", f"Agent updated: {a.name}", entity_type="agent", entity_id=a.id)
    db.commit()
    return row(a)


@r.post("/{aid}/lifecycle/validate")
def validate_lifecycle(aid: int, db: Session = Depends(get_db)):
    a = get_or_404(db, Agent, aid)
    if a.is_system:
        raise HTTPException(400, "Built-in agents are governed by the application release process")
    if a.lifecycle_state != "configured":
        raise HTTPException(400, "Save a proposed or revised configuration before validation")
    problems = []
    if not a.description.strip(): problems.append("mission/description is required")
    if not a.role.strip(): problems.append("role and domain are required")
    if not a.instructions.strip(): problems.append("system instructions are required")
    if a.reporting_format not in ("structured", "narrative", "json"): problems.append("reporting format is invalid")
    if not 1 <= a.max_steps <= 20: problems.append("execution limit must be between 1 and 20 steps")
    if any(pid not in set(db.scalars(select(Project.id))) for pid in (a.project_ids or [])):
        problems.append("one or more project scopes do not exist")
    if any(layer not in ("episodic", "semantic", "procedural", "project") for layer in (a.memory_layers or [])):
        problems.append("one or more memory layers are invalid")
    tool_rows = {t.name: t for t in db.scalars(select(Tool).where(Tool.name.in_(a.tools or [])))} if a.tools else {}
    for name in a.tools or []:
        tool = tool_rows.get(name)
        if not tool or not tool.enabled:
            problems.append(f"tool '{name}' is unknown or disabled")
        elif tool.permission and tool.permission not in (a.permissions or []):
            problems.append(f"tool '{name}' requires permission '{tool.permission}'")
    if problems:
        raise HTTPException(400, {"message": "Agent policy validation failed", "checks": problems})
    a.lifecycle_state = "validated"
    records.sync(db, a)
    events.log(db, "agent.lifecycle_validated", f"Agent policy validation passed: {a.name}",
               entity_type="agent", entity_id=a.id, actor="user")
    db.commit()
    return row(a, validation={"passed": True, "checks": ["identity", "mission", "limits", "scope", "tool permissions"]})


@r.post("/{aid}/lifecycle/test")
def test_lifecycle(aid: int, db: Session = Depends(get_db)):
    a = get_or_404(db, Agent, aid)
    if a.is_system or a.lifecycle_state != "validated":
        raise HTTPException(400, "Only a policy-validated custom agent can run the lifecycle smoke test")
    pending_test = db.scalar(select(AgentRun.id).where(AgentRun.agent_id == aid, AgentRun.execution_mode == "test",
                                    AgentRun.status.in_(["queued", "running"])).limit(1))
    if pending_test:
        raise HTTPException(409, f"Lifecycle smoke test run #{pending_test} is still in progress")
    prompt = ("Lifecycle smoke test: return a JSON object with non-empty string keys 'mission' and 'limitation'. Do not use tools."
              if a.reporting_format == "json" else
              "Lifecycle smoke test: state your mission in one sentence and one limitation. Do not use tools.")
    try:
        run = svc.start(db, a, prompt, execution_mode="test")
    except ValueError as e:
        raise HTTPException(400, str(e))
    return row(run, steps=None, context=None)


@r.post("/{aid}/lifecycle/approve")
def approve_lifecycle(aid: int, db: Session = Depends(get_db)):
    a = get_or_404(db, Agent, aid)
    if a.is_system or a.lifecycle_state != "tested":
        raise HTTPException(400, "A successful isolated smoke test is required before approval")
    a.lifecycle_state = "approved"
    a.lifecycle_approved_version = a.version
    a.status = "paused"
    records.sync(db, a)
    events.log(db, "agent.lifecycle_approved", f"Agent approved for version {a.version}: {a.name}",
               entity_type="agent", entity_id=a.id, actor="user", data={"version": a.version})
    db.commit()
    return row(a)


@r.post("/{aid}/lifecycle/activate")
def activate_lifecycle(aid: int, db: Session = Depends(get_db)):
    a = get_or_404(db, Agent, aid)
    if a.is_system or a.lifecycle_state not in ("approved", "suspended") or a.lifecycle_approved_version != a.version:
        raise HTTPException(400, "This configuration has no current approval")
    a.lifecycle_state, a.status = "active", "active"
    records.sync(db, a)
    events.log(db, "agent.lifecycle_activated", f"Agent activated: {a.name}",
               entity_type="agent", entity_id=a.id, actor="user", data={"version": a.version})
    db.commit()
    return row(a)


@r.post("/{aid}/lifecycle/retire")
def retire_lifecycle(aid: int, db: Session = Depends(get_db)):
    a = get_or_404(db, Agent, aid)
    if a.is_system:
        raise HTTPException(400, "Built-in agents cannot be retired through custom-agent lifecycle")
    a.lifecycle_state, a.status = "retired", "paused"
    records.sync(db, a)
    events.log(db, "agent.lifecycle_retired", f"Agent retired: {a.name}",
               entity_type="agent", entity_id=a.id, actor="user")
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
