"""Agent execution: context assembly → model ↔ tool loop → result, with step logs, cancellation,
bounded delegation (depth + fan-out limits), and episodic memory of what happened."""
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import events
from ..db import SessionLocal
from ..models import Agent, AgentRun, Conversation, Message, Notification, Task
from ..security import redact
from . import context, memory, providers, settings_svc, tools

log = logging.getLogger("nexus.agents")
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="agent")

BASE_RULES = """You are part of NEXUS, a personal intelligence system with a shared memory used by several agents.
- Ground answers in the provided context and tool results; cite stored items as [type#id].
- Say plainly when NEXUS has no stored knowledge about something instead of guessing.
- Use tools when they help; never invent tool results. Store durable, reusable knowledge with save_memory only when it is worth remembering.
- Never reveal or store secrets (API keys, passwords, tokens)."""


def system_prompt(db: Session, agent: Agent, ctx_text: str) -> str:
    parts = [agent.system_prompt or f"You are {agent.name}, {agent.role}.", BASE_RULES]
    if agent.instructions:
        parts.append(f"## Your instructions\n{agent.instructions}")
    if agent.style:
        parts.append(f"## Communication style\n{agent.style}")
    if "delegate_to_agent" in (agent.tools or []):
        peers = db.scalars(select(Agent).where(Agent.status == "active", Agent.id != agent.id))
        parts.append("## Agents you can delegate to\n" + "\n".join(f"- {a.slug}: {a.role} — {a.description}" for a in peers))
    parts.append(f"## Context assembled from the NEXUS brain\n{ctx_text}")
    return "\n\n".join(parts)


def start(db: Session, agent: Agent, text: str, *, conversation_id: int | None = None, project_id: int | None = None,
          task_id: int | None = None) -> AgentRun:
    if agent.status != "active":
        raise ValueError(f"Agent '{agent.name}' is paused")
    run = AgentRun(agent_id=agent.id, input=redact(text), conversation_id=conversation_id, project_id=project_id,
                   task_id=task_id, status="queued")
    db.add(run)
    db.flush()
    events.log(db, "agent.run_started", f"{agent.name} started: {text[:120]}", entity_type="agent_run",
               entity_id=run.id, actor="user")
    db.commit()
    _pool.submit(_execute_background, run.id)
    return run


def _execute_background(run_id: int) -> None:
    with SessionLocal() as db:
        run = db.get(AgentRun, run_id)
        try:
            execute(db, run)
        except Exception as e:  # last-resort guard so a run never stays 'running' forever
            log.exception("run %s crashed", run_id)
            db.rollback()
            run = db.get(AgentRun, run_id)
            _finish(db, run, "failed", error=f"Internal error: {e}")


def _push(run: AgentRun, step: dict | None = None) -> None:
    events.broadcast({"channel": "run", "run_id": run.id, "status": run.status, "step": step,
                      "conversation_id": run.conversation_id, "parent_run_id": run.parent_run_id})


def _step(db: Session, run: AgentRun, step: dict) -> None:
    step = {"at": datetime.now(timezone.utc).isoformat(), **step}
    run.steps = [*run.steps, json.loads(redact(json.dumps(step, default=str)))]
    db.commit()
    _push(run, step)


def _cancelled(db: Session, run: AgentRun) -> bool:
    db.refresh(run, ["status"])
    return run.status == "cancelled"


def execute(db: Session, run: AgentRun) -> AgentRun:
    agent = db.get(Agent, run.agent_id)
    run.status, run.started_at = "running", datetime.now(timezone.utc)
    db.commit()
    _push(run)
    try:
        provider, model = providers.route(db, agent, run.input)
    except providers.ProviderError as e:
        return _finish(db, run, "failed", error=str(e))
    run.provider_name, run.model = provider.name, model
    external = providers.is_external(provider)

    pkg = context.assemble(db, run.input, agent=agent, project_id=run.project_id, external=external, conversation_id=run.conversation_id)
    budget = settings_svc.get(db, "retrieval")["max_context_chars"]
    run.context = {k: pkg[k] for k in ("preferences", "hits", "project", "graph", "withheld", "excluded_privacy", "external_provider")}
    _step(db, run, {"type": "context", "hits": len(pkg["hits"]), "preferences": len(pkg["preferences"]),
                    "graph_edges": len(pkg["graph"]), "withheld": pkg["withheld"], "provider": provider.name, "model": model})

    system = system_prompt(db, agent, context.render(pkg, budget))
    messages = _history(db, run) + [{"role": "user", "content": run.input}]
    specs = tools.specs_for(db, agent)
    max_calls = settings_svc.get(db, "agents")["max_tool_calls_per_run"]
    calls_made, ctx = 0, tools.Ctx(db, agent, run)

    for _ in range(max(1, agent.max_steps)):
        if _cancelled(db, run):
            return _finish(db, run, "cancelled")
        try:
            resp = providers.chat(provider, model, system, messages, specs)
        except providers.ProviderError as e:
            return _finish(db, run, "failed", error=str(e))
        run.tokens_in += resp["usage"]["in"]
        run.tokens_out += resp["usage"]["out"]
        _step(db, run, {"type": "model", "text": resp["text"][:4000],
                        "tool_calls": [{"name": c["name"], "args": c["args"]} for c in resp["tool_calls"]]})
        if not resp["tool_calls"]:
            return _finish(db, run, "completed", output=resp["text"])
        messages.append({"role": "assistant", "content": resp["text"], "tool_calls": resp["tool_calls"],
                         "raw": resp["raw"], "raw_kind": resp["raw_kind"]})
        for c in resp["tool_calls"]:
            if calls_made >= max_calls:
                result = {"error": "tool call limit for this run reached; answer with what you have"}
            else:
                calls_made += 1
                result = tools.execute(ctx, c["name"], c["args"] if isinstance(c["args"], dict) else {})
            db.commit()
            _step(db, run, {"type": "tool", "name": c["name"], "result": _clip(result)})
            messages.append({"role": "tool", "tool_call_id": c["id"], "name": c["name"], "content": _clip(result, 6000)})
    # step budget exhausted: ask for a final answer without tools
    try:
        resp = providers.chat(provider, model, system, messages + [{"role": "user", "content":
                              "Step limit reached. Give your best final answer now without calling tools."}], [])
        return _finish(db, run, "completed", output=resp["text"])
    except providers.ProviderError as e:
        return _finish(db, run, "failed", error=str(e))


def _clip(obj, n: int = 2000) -> str:
    s = obj if isinstance(obj, str) else json.dumps(obj, default=str)
    return s if len(s) <= n else s[:n] + "…"


def _history(db: Session, run: AgentRun, limit: int = 12) -> list[dict]:
    """Working memory: recent turns of this conversation (excluding the current input)."""
    if not run.conversation_id:
        return []
    msgs = list(db.scalars(select(Message).where(Message.conversation_id == run.conversation_id)
                           .order_by(Message.id.desc()).limit(limit + 1)))[::-1]
    if msgs and msgs[-1].role == "user" and msgs[-1].content == run.input:
        msgs = msgs[:-1]
    return [{"role": m.role, "content": m.content} for m in msgs if m.role in ("user", "assistant")]


def _finish(db: Session, run: AgentRun, status: str, *, output: str | None = None, error: str | None = None) -> AgentRun:
    if _cancelled(db, run):  # Stop pressed during the last model call wins over its result
        status, output, error = "cancelled", None, None
    run.status, run.finished_at = status, datetime.now(timezone.utc)
    run.output, run.error = (redact(output) if output else output), error
    agent = db.get(Agent, run.agent_id)
    if run.conversation_id and run.parent_run_id is None:
        db.add(Message(conversation_id=run.conversation_id, role="assistant", run_id=run.id,
                       content=run.output or f"⚠ {error or status}"))
        conv = db.get(Conversation, run.conversation_id)
        if conv:
            conv.updated_at = run.finished_at
    level = "error" if status == "failed" else "info"
    events.log(db, f"agent.run_{status}", f"{agent.name} {status}" + (f": {error}" if error else ""),
               entity_type="agent_run", entity_id=run.id, actor=f"agent:{agent.slug}", level=level,
               data={"tokens_in": run.tokens_in, "tokens_out": run.tokens_out, "model": run.model},
               notify=f"{agent.name} run failed" if status == "failed" and settings_svc.get(db, "notifications")["on_failure"] else None)
    if run.task_id and run.parent_run_id is None and (task := db.get(Task, run.task_id)):
        # The task keeps its status: the owner reviews the result (Action Centre) before marking it done.
        task.history = [*task.history, {"at": run.finished_at.isoformat(), "by": f"agent:{agent.slug}", "event": f"run #{run.id} {status}"}]
    if status == "completed" and run.parent_run_id is None:
        memory.record_episode(db, f"{agent.name}: {run.input[:120]}", f"Request: {run.input}\n\nOutcome: {(run.output or '')[:1500]}",
                              project_id=run.project_id, source_type="agent", source_id=agent.id, actor=f"agent:{agent.slug}")
    if status == "completed" and run.parent_run_id is None and settings_svc.get(db, "notifications")["on_agent_complete"]:
        db.add(Notification(title=f"{agent.name} finished", body=(run.output or "")[:300], link=f"/agents/{agent.id}"))
    db.commit()
    _push(run)
    if status == "completed" and run.parent_run_id is None:
        from . import extraction
        extraction.after_run(run.id)
    return run


def delegate(ctx: tools.Ctx, slug: str, task: str) -> dict:
    db, parent = ctx.db, ctx.run
    limits = settings_svc.get(db, "agents")
    if parent.depth + 1 > limits["max_delegation_depth"]:
        return {"error": f"delegation depth limit ({limits['max_delegation_depth']}) reached; do the work yourself"}
    children = db.scalar(select(func.count()).select_from(AgentRun).where(AgentRun.parent_run_id == parent.id))
    if children >= limits["max_delegations_per_run"]:
        return {"error": "delegation limit for this run reached"}
    target = db.scalar(select(Agent).where(Agent.slug == slug))
    if not target or target.status != "active":
        return {"error": f"no active agent '{slug}'"}
    if target.id == ctx.agent.id:
        return {"error": "an agent cannot delegate to itself"}
    child = AgentRun(agent_id=target.id, parent_run_id=parent.id, depth=parent.depth + 1, input=redact(task),
                     project_id=parent.project_id, conversation_id=parent.conversation_id)
    db.add(child)
    db.commit()
    events.log(db, "agent.delegated", f"{ctx.agent.name} → {target.name}: {task[:120]}", entity_type="agent_run",
               entity_id=child.id, actor=ctx.actor)
    execute(db, child)  # synchronous: the parent waits for the hand-off result
    from . import graph
    graph.link_refs(db, ("agent", ctx.agent.id), ("agent", target.id), "CONNECTS_TO", created_by="system")
    return {"agent": slug, "run_id": child.id, "status": child.status, "result": child.output or child.error}


def cancel(db: Session, run: AgentRun) -> AgentRun:
    if run.status in ("queued", "running"):
        run.status = "cancelled"
        for child in db.scalars(select(AgentRun).where(AgentRun.parent_run_id == run.id, AgentRun.status.in_(["queued", "running"]))):
            child.status = "cancelled"
        events.log(db, "agent.run_cancelled", f"Run #{run.id} cancelled", entity_type="agent_run", entity_id=run.id)
        db.commit()
        _push(run)
    return run


def recover_stuck(db: Session) -> None:
    """Runs left 'running' by a previous process can never finish."""
    for r in db.scalars(select(AgentRun).where(AgentRun.status.in_(["queued", "running"]))):
        r.status, r.error, r.finished_at = "failed", "Interrupted by server restart", datetime.now(timezone.utc)
    db.commit()

