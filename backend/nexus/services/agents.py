"""Agent execution: context assembly → model ↔ tool loop → result, with step logs, cancellation,
bounded delegation (depth + fan-out limits), and episodic memory of what happened."""
import asyncio
import hashlib
import json
import logging
import math
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from threading import Event, Lock, Thread
from uuid import uuid4

from sqlalchemy import and_, func, or_, select, text as sql_text, update
from sqlalchemy.orm import Session

from .. import events
from ..db import SessionLocal
from ..models import Agent, AgentRun, Conversation, Message, ModelAttempt, Notification, Task
from ..security import action_secrets, redact_action
from . import context, memory, providers, records, settings_svc, tools

log = logging.getLogger("nexus.agents")
WORKER_COUNT = 4
_pool = ThreadPoolExecutor(max_workers=WORKER_COUNT, thread_name_prefix="agent")
RECOVERY_LOCK_KEY = 81_773_443_766_355
LEASE_SECONDS = 45
HEARTBEAT_SECONDS = 10
LEGACY_RUN_GRACE_SECONDS = 90
RECOVERY_SECONDS = 10
RECOVERY_BATCH_SIZE = 100
ACTIVE_STATUSES = ("queued", "running")
_recovery_tick: datetime | None = None
_recovery_error = False
_scheduled_lock = Lock()
_scheduled_run_ids: set[int] = set()

BASE_RULES = """You are part of J.A.R.V.I.S., the central assistant powered by the NEXUS Intelligence Core.
- Ground answers in the provided context and tool results; cite stored items as [type#id].
- Say plainly when the NEXUS Intelligence Core has no stored knowledge about something instead of guessing.
- Use tools when they help; never invent tool results. Store durable, reusable knowledge with save_memory only when it is worth remembering.
- Never reveal or store secrets (API keys, passwords, tokens)."""


def system_prompt(db: Session, agent: Agent, ctx_text: str) -> str:
    parts = [agent.system_prompt or f"You are {agent.name}, {agent.role}.", BASE_RULES]
    if agent.instructions:
        parts.append(f"## Your instructions\n{agent.instructions}")
    if agent.style:
        parts.append(f"## Communication style\n{agent.style}")
    if not agent.is_system:
        fmt = agent.reporting_format or "structured"
        guidance = {"structured": "Use clear headings and concise, evidence-aware bullets.",
                    "narrative": "Write in concise connected prose.",
                    "json": "Return only one valid JSON object; do not wrap it in Markdown fences."}.get(fmt)
        if guidance:
            parts.append(f"## Required reporting format: {fmt}\n{guidance}")
    if "delegate_to_agent" in (agent.tools or []):
        peers = db.scalars(select(Agent).where(Agent.status == "active", Agent.id != agent.id))
        parts.append("## Agents you can delegate to\n" + "\n".join(f"- {a.slug}: {a.role} — {a.description}" for a in peers))
    parts.append(f"## Context assembled from the NEXUS Intelligence Core\n{ctx_text}")
    return "\n\n".join(parts)


def start(db: Session, agent: Agent, text: str, *, conversation_id: int | None = None, project_id: int | None = None,
          task_id: int | None = None, retry_of_run_id: int | None = None,
          retry_evidence: str | None = None, execution_mode: str = "production") -> AgentRun:
    # Serialize run creation with emergency stop, so no run can slip through the stop boundary.
    settings_svc.lock_agent_execution(db)
    cfg = settings_svc.get(db, "agents")
    if cfg.get("execution_stopped"):
        raise ValueError("System emergency stop is active; agent execution is paused")
    if execution_mode not in ("production", "test"):
        raise ValueError("execution_mode must be production or test")
    if execution_mode == "test":
        if agent.lifecycle_state != "validated":
            raise ValueError("Agent must pass policy validation before its test run")
    elif agent.status != "active" or agent.lifecycle_state != "active":
        raise ValueError(f"Agent '{agent.name}' is paused")
    run = AgentRun(agent_id=agent.id, input=redact_action(text, action_secrets(text)),
                   conversation_id=conversation_id, project_id=project_id,
                   task_id=task_id, retry_of_run_id=retry_of_run_id,
                   retry_evidence=redact_action(retry_evidence) if retry_evidence else None, status="queued",
                   execution_mode=execution_mode,
                   timeout_seconds=cfg["run_timeout_seconds"])
    db.add(run)
    db.flush()
    events.log(db, "agent.run_started", f"{agent.name} started: {run.input[:120]}", entity_type="agent_run",
               entity_id=run.id, actor="user")
    db.commit()
    _dispatch_queued(run.id)
    return run


def _dispatch_queued(run_id: int) -> bool:
    """Submit a persisted queued run once per process; DB claim remains authoritative across processes."""
    with _scheduled_lock:
        if run_id in _scheduled_run_ids or len(_scheduled_run_ids) >= WORKER_COUNT:
            return False
        _scheduled_run_ids.add(run_id)
    try:
        future = _pool.submit(_execute_background, run_id)
        if hasattr(future, "add_done_callback"):
            future.add_done_callback(lambda done: _worker_done(run_id, done))
        else:  # synchronous test executor
            _forget_scheduled(run_id)
        return True
    except RuntimeError:
        _forget_scheduled(run_id)
        log.exception("run %s could not be submitted to the worker pool", run_id)
        return False


def _forget_scheduled(run_id: int) -> None:
    with _scheduled_lock:
        _scheduled_run_ids.discard(run_id)


def _worker_done(run_id: int, future) -> None:
    _forget_scheduled(run_id)
    if not future.cancelled() and (exc := future.exception()) is not None:
        log.error("Worker for run %s failed", run_id, exc_info=exc)


def _execute_background(run_id: int) -> None:
    with SessionLocal() as db:
        if run := db.get(AgentRun, run_id):
            execute(db, run)


def _db_now(db: Session) -> datetime:
    # PostgreSQL's clock keeps lease comparisons consistent across API processes.
    return db.scalar(select(func.clock_timestamp()))


def _locked_run(db: Session, run_id: int, *, skip_locked: bool = False) -> AgentRun | None:
    return db.scalar(select(AgentRun).where(AgentRun.id == run_id)
                     .with_for_update(key_share=True, skip_locked=skip_locked)
                     .execution_options(populate_existing=True))


def _claim(db: Session, run: AgentRun, owner: str) -> bool:
    # A status-qualified update is the cross-process claim. Share the admission
    # lock with emergency stop so a queued run cannot start after stop commits.
    settings_svc.lock_agent_execution(db)
    if settings_svc.get(db, "agents").get("execution_stopped"):
        db.commit()
        return False
    now = _db_now(db)
    claimed = db.execute(update(AgentRun).where(AgentRun.id == run.id, AgentRun.status == "queued")
                         .values(status="running", started_at=now, heartbeat_at=now, lease_owner=owner,
                                 lease_expires_at=now + timedelta(seconds=LEASE_SECONDS))
                         .execution_options(synchronize_session=False))
    db.commit()
    return claimed.rowcount == 1


def _heartbeat_loop(run_id: int, owner: str, stop: Event) -> None:
    while not stop.wait(HEARTBEAT_SECONDS):
        try:
            with SessionLocal() as db:
                if not heartbeat_once(db, run_id, owner):
                    return
        except Exception:
            log.exception("heartbeat failed for agent run %s", run_id)


def _interruption_reason(run: AgentRun, now: datetime) -> str | None:
    deadline = run.started_at + timedelta(seconds=run.timeout_seconds) if run.started_at else None
    expiry = run.lease_expires_at if run.lease_owner else None
    if deadline and deadline <= now and (not expiry or deadline <= expiry):
        return "agent_run_timeout"
    if expiry and expiry <= now:
        return "worker_lease_expired"
    if not expiry and (run.started_at or run.created_at) <= now - timedelta(seconds=LEGACY_RUN_GRACE_SECONDS):
        return "worker_lease_missing"
    return None


def _end_interrupted(db: Session, run: AgentRun, now: datetime, reason: str) -> list[AgentRun]:
    if reason == "agent_run_timeout":
        status, detail = "timed_out", f"Timed out after {run.timeout_seconds} seconds"
    elif reason == "worker_lease_expired":
        status, detail = "failed", "Worker lease expired"
    else:
        status, detail = "failed", "Worker lease missing"
    detail += ". Inspect any in-flight action before retrying."
    _close_run(db, run, now, status, reason, detail)
    return [run, *_cancel_descendants(db, run.id, now, "parent_run_interrupted", "Parent run was interrupted")]


def _commit_terminal_runs(db: Session, ended: list[AgentRun]) -> None:
    db.commit()
    for run in ended:
        _push(run)


def _lock_active(db: Session, run: AgentRun) -> bool:
    owner = run.lease_owner
    current = _locked_run(db, run.id)
    if current is None or current.status != "running" or not owner or current.lease_owner != owner:
        db.commit()
        return False
    now = _db_now(db)
    if reason := _interruption_reason(current, now):
        _commit_terminal_runs(db, _end_interrupted(db, current, now, reason))
        return False
    return True


def heartbeat_once(db: Session, run_id: int, owner: str, *, now: datetime | None = None) -> bool:
    """Renew a live owned lease or durably terminate the run if its limit passed."""
    run = _locked_run(db, run_id)
    if run is None or run.status != "running" or run.lease_owner != owner:
        db.commit()
        return False
    now = now if now is not None else _db_now(db)
    if reason := _interruption_reason(run, now):
        _commit_terminal_runs(db, _end_interrupted(db, run, now, reason))
        return False
    run.heartbeat_at = now
    run.lease_expires_at = now + timedelta(seconds=LEASE_SECONDS)
    db.commit()
    return True


def _mark_started_attempts_unknown(db: Session, run_id: int, now: datetime, reason: str) -> None:
    attempts = db.scalars(select(ModelAttempt).where(ModelAttempt.run_id == run_id, ModelAttempt.status == "started"))
    for attempt in attempts:
        attempt.status, attempt.failure_category = "unknown", reason
        attempt.failure_reason = "The run ended before the provider result was durably recorded; reserved cost remains pending reconciliation."
        attempt.finished_at, attempt.verification_status = now, "not_applicable"


def _push(run: AgentRun, step: dict | None = None) -> None:
    events.broadcast({"channel": "run", "run_id": run.id, "status": run.status, "step": step,
                      "conversation_id": run.conversation_id, "parent_run_id": run.parent_run_id})


def _step(db: Session, run: AgentRun, step: dict, **fields) -> bool:
    if not _lock_active(db, run):
        return False
    for key, value in fields.items():
        setattr(run, key, value)
    step = _append_step(run, step, datetime.now(timezone.utc))
    db.commit()
    _push(run, step)
    return True


def _append_step(run: AgentRun, step: dict, now: datetime) -> dict:
    stored = redact_action(json.loads(json.dumps({"at": now.isoformat(), **step}, default=str)), action_secrets(step))
    run.steps = [*run.steps, stored]
    return stored


def _cancelled(db: Session, run: AgentRun) -> bool:
    # Keep the emergency-stop boundary through the next model reservation or tool
    # transaction. A tool already admitted can finish while its worker is fenced.
    settings_svc.lock_agent_execution(db)
    state = db.execute(select(AgentRun.status, AgentRun.lease_owner, AgentRun.lease_expires_at,
                              AgentRun.started_at, AgentRun.timeout_seconds, AgentRun.created_at)
                       .where(AgentRun.id == run.id)).one_or_none()
    if (state is None or state.status != "running" or state.lease_owner != run.lease_owner
            or _interruption_reason(state, _db_now(db))):
        return True
    if settings_svc.get(db, "agents").get("execution_stopped"):
        return True
    agent = db.get(Agent, run.agent_id)
    if agent:
        db.refresh(agent, ["status", "lifecycle_state"])
        return (agent.lifecycle_state != "validated" if run.execution_mode == "test"
                else agent.status != "active" or agent.lifecycle_state != "active")
    return False


def execute(db: Session, run: AgentRun) -> AgentRun:
    owner = uuid4().hex
    claimed = _claim(db, run, owner)
    db.refresh(run)
    if not claimed or run.lease_owner != owner:
        return run
    run_id = run.id
    stop = Event()
    heartbeat = Thread(target=_heartbeat_loop, args=(run_id, owner, stop),
                       name=f"agent-heartbeat-{run_id}", daemon=True)
    heartbeat.start()
    try:
        return _execute(db, run)
    except Exception as exc:
        log.error("Run %s crashed (%s)", run_id, type(exc).__name__)
        db.rollback()
        return _finish(db, run, "failed", error=f"Internal error: {type(exc).__name__}")
    finally:
        stop.set()
        heartbeat.join(timeout=1)


def _execute(db: Session, run: AgentRun) -> AgentRun:
    agent = db.get(Agent, run.agent_id)
    if not agent:
        return _finish(db, run, "failed", error="Agent no longer exists")
    if _cancelled(db, run):
        return _finish(db, run, "cancelled")
    db.commit()
    _push(run)
    test_mode = run.execution_mode == "test"
    try:
        provider, model = providers.route(db, agent, run.input)
    except providers.ProviderError as e:
        return _finish(db, run, "failed", error=str(e))
    routing = providers.route_details(agent, run.input, provider, model,
                                      threshold=settings_svc.get(db, "routing")["complex_threshold_chars"])
    external = providers.is_external(provider)

    if test_mode:
        # Lifecycle smoke tests are provider-backed but receive no user memory, project context,
        # conversation history, or production tools.
        pkg = {"preferences": [], "hits": [], "project": None, "graph": [], "withheld": 0,
               "excluded_privacy": [], "external_provider": external}
    else:
        pkg = context.assemble(db, run.input, agent=agent, project_id=run.project_id, external=external,
                               conversation_id=run.conversation_id)
    budget = settings_svc.get(db, "retrieval")["max_context_chars"]
    run_context = {k: pkg[k] for k in ("preferences", "hits", "project", "graph", "withheld", "excluded_privacy", "external_provider")}
    run_context["routing"] = routing
    if not _step(db, run, {"type": "context", "hits": len(pkg["hits"]), "preferences": len(pkg["preferences"]),
                           "graph_edges": len(pkg["graph"]), "withheld": pkg["withheld"], "provider": provider.name, "model": model},
                 provider_name=provider.name, model=model, context=run_context):
        return run

    system = system_prompt(db, agent, context.render(pkg, budget))
    if run.retry_evidence:
        system += "\n\n## Evidence from the previous attempt\n" + run.retry_evidence[:6000]
    messages = _history(db, run) + [{"role": "user", "content": run.input}]
    specs = [] if test_mode else tools.specs_for(db, agent)
    max_calls = settings_svc.get(db, "agents")["max_tool_calls_per_run"]
    calls_made, ctx = 0, tools.Ctx(db, agent, run)
    secrets: set[str] = set()

    for _ in range(max(1, agent.max_steps)):
        try:
            resp = _run_chat(db, run, agent, provider, model, system, messages, specs, secrets=secrets)
        except providers.ProviderError as e:
            return _finish(db, run, "failed", error=redact_action(str(e), secrets))
        tool_calls = [{"name": call["name"], "args": call["args"]} for call in resp["tool_calls"]]
        secrets.update(action_secrets(tool_calls))
        text = redact_action(resp["text"], secrets)
        if not _step(db, run, {"type": "model", "text": text[:4000], "tool_calls": redact_action(tool_calls, secrets)}):
            return run
        if not tool_calls:
            return _finish(db, run, "completed", output=text)
        if test_mode:
            return _finish(db, run, "failed", error="Lifecycle smoke test attempted to call a production tool")
        messages.append({"role": "assistant", "content": resp["text"], "tool_calls": resp["tool_calls"],
                         "raw": resp["raw"], "raw_kind": resp["raw_kind"]})
        for c in resp["tool_calls"]:
            if _cancelled(db, run):
                return _finish(db, run, "cancelled")
            if calls_made >= max_calls:
                result = {"error": "tool call limit for this run reached; answer with what you have"}
            else:
                calls_made += 1
                result = tools.execute(ctx, c["name"], c["args"] if isinstance(c["args"], dict) else {})
            db.commit()
            secrets.update(action_secrets(result))
            if not _step(db, run, {"type": "tool", "name": redact_action(c["name"], secrets),
                                   "result": _clip(redact_action(result, secrets))}):
                return run
            messages.append({"role": "tool", "tool_call_id": c["id"], "name": c["name"], "content": _clip(result, 6000)})
    # step budget exhausted: ask for a final answer without tools
    try:
        resp = _run_chat(db, run, agent, provider, model, system, messages + [{"role": "user", "content":
                              "Step limit reached. Give your best final answer now without calling tools."}], [], secrets=secrets)
        secrets.update(action_secrets(resp["tool_calls"]))
        return _finish(db, run, "completed", output=redact_action(resp["text"], secrets))
    except providers.ProviderError as e:
        return _finish(db, run, "failed", error=redact_action(str(e), secrets))


def _run_chat(db: Session, run: AgentRun, agent: Agent, provider, model: str, system: str,
              messages: list[dict], specs: list[dict], *, secrets=()) -> dict:
    """Bound each call and account provider-reported usage against configurable USD limits.

    A transaction-scoped PostgreSQL lock serializes budget checks and durable reservations. Prices
    are owner-entered because rates change; the reserved input estimate is still approximate.
    """
    if _cancelled(db, run):
        raise providers.ProviderError("Run stopped before the model request")
    cfg = settings_svc.get(db, "routing")
    cap = max(1, min(200000, int(cfg.get("max_output_tokens") or 4096)))
    prices = cfg.get("model_prices") or {}
    rate = prices.get(f"{provider.id}:{model}") or {}
    pin, pout = rate.get("input_usd_per_million"), rate.get("output_usd_per_million")
    enabled_limits = [cfg.get(k) for k in ("per_run_budget_usd", "per_task_budget_usd",
                      "per_agent_daily_budget_usd", "global_daily_budget_usd", "global_monthly_budget_usd")]
    estimate_in = math.ceil((len(system.encode()) + len(json.dumps(messages, default=str).encode())
                             + len(json.dumps(specs, default=str).encode()) + 512) / 3)
    estimate = (estimate_in * float(pin or 0) + cap * float(pout or 0)) / 1_000_000
    now = datetime.now(timezone.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    scopes = [("per_run_budget_usd", [AgentRun.id == run.id], "run")]
    if run.task_id:
        scopes.append(("per_task_budget_usd", [AgentRun.task_id == run.task_id], "task"))
    else:
        scopes.append(("per_task_budget_usd", [AgentRun.id == run.id], "task"))
    scopes.extend([
        ("per_agent_daily_budget_usd", [AgentRun.agent_id == agent.id, AgentRun.created_at >= day_start], "agent daily"),
        ("global_daily_budget_usd", [AgentRun.created_at >= day_start], "global daily"),
        ("global_monthly_budget_usd", [AgentRun.created_at >= month_start], "global monthly"),
    ])
    # Include completed calls from run totals plus active/ambiguous reservations. These sets are
    # disjoint: a successful attempt moves to run.cost_usd in the same transaction that closes it.
    def spend(conditions) -> float:
        settled = select(func.coalesce(func.sum(AgentRun.cost_usd), 0)).where(*conditions)
        reserved = (select(func.coalesce(func.sum(ModelAttempt.estimated_cost_usd), 0))
                    .join(AgentRun, ModelAttempt.run_id == AgentRun.id)
                    .where(*conditions, ModelAttempt.status.in_(
                        ["started", "unknown", "infrastructure_error", "provider_error"])))
        return float(db.scalar(select(settled.scalar_subquery() + reserved.scalar_subquery())))

    # Hold through budget read + attempt insert/commit. Every caller reserves before it can invoke
    # the provider, so parallel requests cannot all pass against the same unspent balance.
    db.execute(sql_text("SELECT pg_advisory_xact_lock(:key)"), {"key": 20_818_249_015_740_738})
    if not _lock_active(db, run):
        raise providers.ProviderError("Run stopped before the model request")

    attempt = ModelAttempt(
        run_id=run.id,
        call_index=(db.scalar(select(func.max(ModelAttempt.call_index)).where(ModelAttempt.run_id == run.id)) or 0) + 1,
        provider_id=provider.id, provider_name=provider.name, model=model,
        lane=(run.context or {}).get("routing", {}).get("class"),
        route_reason=(run.context or {}).get("routing", {}).get("reason"),
        config_fingerprint=hashlib.sha256(json.dumps({"agent": agent.id, "model": model, "system": system,
            "tools": specs}, sort_keys=True, default=str).encode()).hexdigest(),
        status="started", verification_status="unverified", estimated_cost_usd=estimate,
    )
    db.add(attempt)
    db.flush()
    if any(v is not None for v in enabled_limits) and (pin is None or pout is None):
        attempt.status, attempt.failure_category = "blocked", "pricing_unconfigured"
        attempt.failure_reason = f"No token pricing configured for {provider.name}/{model}."
        attempt.verification_status, attempt.finished_at = "not_applicable", now
        db.commit()
        raise providers.ProviderError(f"No token pricing configured for {provider.name}/{model}; budgeted call stopped.")
    for key, conditions, label in scopes:
        ceiling = cfg.get(key)
        if ceiling is not None and spend(conditions) > float(ceiling):
            attempt.status, attempt.failure_category = "blocked", "budget"
            attempt.failure_reason = f"{label.title()} budget would be exceeded by the conservative preflight estimate."
            attempt.verification_status, attempt.finished_at = "not_applicable", now
            db.commit()
            raise providers.ProviderError(f"{label.title()} model budget would be exceeded; call stopped before provider request.")
    db.commit()  # Persist reservation before external work; a crash leaves a visible reserved attempt.

    @contextmanager
    def admit_request(*, record_handoff: bool = True):
        # Run after reservation and at transport admission. The same advisory lock
        # orders each admission against the emergency-stop acknowledgement.
        if _cancelled(db, run):
            db.commit()
            raise _DispatchStopped("Run stopped before the model request was dispatched")
        if not _lock_active(db, run):
            raise _DispatchStopped("Run stopped before the model request was dispatched")
        if record_handoff:
            # Distinct from a reservation. This records entry into the transport
            # header write under the admission lock, including ambiguous writes.
            _append_step(run, {"type": "model_handoff", "attempt_id": attempt.id}, _db_now(db))
        try:
            yield
        finally:
            db.commit()

    try:
        # One durable reservation covers one transport request. A timeout or lost
        # connection can hide a billable outcome, including after the run has ended.
        with admit_request(record_handoff=False):
            pass
        resp = providers.chat(provider, model, system, messages, specs, max_output_tokens=cap,
                              retry_transport=False, before_request=admit_request)
    except _DispatchStopped:
        raise
    except Exception as exc:
        if _lock_active(db, run):
            if isinstance(exc, providers.ProviderError):
                transient = any(x in str(exc).lower() for x in ("rate limit", "cannot reach", "http 429", "http 5"))
                attempt.status = "infrastructure_error" if transient else "provider_error"
                attempt.failure_category = "infrastructure" if transient else "provider"
            else:
                attempt.status, attempt.failure_category = "unknown", "unexpected_error"
            attempt.failure_reason = redact_action(str(exc), secrets)[:1000]
            attempt.finished_at = _db_now(db)
            attempt.verification_status = "not_applicable"
            db.commit()
        raise
    if not _lock_active(db, run):
        raise providers.ProviderError("Run stopped before the model response could be recorded")
    used_in, used_out = resp["usage"]["in"], resp["usage"]["out"]
    call_cost = (used_in * float(pin or 0) + used_out * float(pout or 0)) / 1_000_000
    attempt.status, attempt.finished_at = "completed", datetime.now(timezone.utc)
    attempt.tokens_in, attempt.tokens_out = used_in, used_out
    attempt.estimated_cost_usd = call_cost
    run.tokens_in += used_in
    run.tokens_out += used_out
    run.cost_usd += call_cost
    db.commit()
    _step(db, run, {"type": "usage", "provider": provider.name, "provider_id": provider.id, "model": model,
                    "tokens_in": used_in, "tokens_out": used_out, "estimated_cost_usd": call_cost})
    return resp


class _DispatchStopped(providers.ProviderError):
    """Local dispatch ended before an external provider call could start."""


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
    stopped = _cancelled(db, run)
    if not _lock_active(db, run):
        return run
    if stopped:
        _commit_terminal_runs(db, _cancel_tree(db, run, _db_now(db), "agent_run_cancelled",
                                               "Run stopped by execution policy"))
        return run
    if run.execution_mode == "test" and status == "completed":
        agent_for_test = db.get(Agent, run.agent_id)
        valid = bool(output and len(output.strip()) >= 20)
        if agent_for_test and agent_for_test.reporting_format == "json" and output:
            try:
                parsed = json.loads(output)
                valid = isinstance(parsed, dict) and all(isinstance(parsed.get(k), str) and parsed[k].strip()
                                                        for k in ("mission", "limitation"))
            except (json.JSONDecodeError, TypeError):
                valid = False
        if not valid:
            status, output, error = "failed", None, "Lifecycle smoke test did not return the required reporting format and mission/limitation fields."
    run.status, run.finished_at = status, _db_now(db)
    run.output, run.error = redact_action(output), redact_action(error)
    run.lease_owner, run.lease_expires_at = None, None
    if status != "completed":
        _mark_started_attempts_unknown(db, run.id, run.finished_at, "agent_run_failed")
    agent = db.get(Agent, run.agent_id)
    if run.execution_mode == "test" and agent and agent.lifecycle_state == "validated":
        if status == "completed" and output:
            agent.lifecycle_state = "tested"
            records.sync(db, agent)
            events.log(db, "agent.lifecycle_test_passed", f"Agent smoke test passed: {agent.name}",
                       entity_type="agent", entity_id=agent.id, actor="system")
    if run.conversation_id and run.parent_run_id is None:
        db.add(Message(conversation_id=run.conversation_id, role="assistant", run_id=run.id,
                       content=run.output or f"⚠ {run.error or status}"))
        conv = db.get(Conversation, run.conversation_id)
        if conv:
            conv.updated_at = run.finished_at
    level = "error" if status == "failed" else "info"
    events.log(db, f"agent.run_{status}", f"{agent.name if agent else 'Agent'} {status}" + (f": {run.error}" if run.error else ""),
               entity_type="agent_run", entity_id=run.id, actor=f"agent:{agent.slug}" if agent else "system", level=level,
               data={"tokens_in": run.tokens_in, "tokens_out": run.tokens_out, "model": run.model},
               notify=f"{agent.name} run failed" if agent and status == "failed" and settings_svc.get(db, "notifications")["on_failure"] else None)
    if agent and run.task_id and run.parent_run_id is None and (task := db.get(Task, run.task_id)):
        # The task keeps its status: the owner reviews the result (Action Centre) before marking it done.
        task.history = [*task.history, {"at": run.finished_at.isoformat(), "by": f"agent:{agent.slug}", "event": f"run #{run.id} {status}"}]
    if status == "completed" and run.parent_run_id is None and run.execution_mode != "test":
        memory.record_episode(db, f"{agent.name}: {run.input[:120]}", f"Request: {run.input}\n\nOutcome: {(run.output or '')[:1500]}",
                              project_id=run.project_id, source_type="agent", source_id=agent.id, actor=f"agent:{agent.slug}")
    if status == "completed" and run.parent_run_id is None and run.execution_mode != "test" and settings_svc.get(db, "notifications")["on_agent_complete"]:
        db.add(Notification(title=f"{agent.name} finished", body=(run.output or "")[:300], link=f"/agents/{agent.id}"))
    db.commit()
    _push(run)
    if status == "completed" and run.parent_run_id is None and run.execution_mode != "test":
        from . import extraction
        extraction.after_run(run.id)
    return run


def delegate(ctx: tools.Ctx, slug: str, task: str) -> dict:
    db, parent = ctx.db, ctx.run
    if not ctx.agent or not parent:
        return {"error": "delegation is only available inside an agent run"}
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
    if not _delegation_scope_fits(ctx.agent, target):
        return {"error": f"agent '{slug}' has broader project, memory or sensitive-data access than the delegating agent"}
    if not _lock_active(db, parent):
        return {"error": "parent run stopped before delegation"}
    child = AgentRun(agent_id=target.id, parent_run_id=parent.id, depth=parent.depth + 1, task_id=parent.task_id,
                     input=redact_action(task), timeout_seconds=parent.timeout_seconds,
                     project_id=parent.project_id, conversation_id=parent.conversation_id)
    db.add(child)
    db.flush()
    events.log(db, "agent.delegated", f"{ctx.agent.name} → {target.name}: {child.input[:120]}", entity_type="agent_run",
               entity_id=child.id, actor=ctx.actor)
    execute(db, child)  # synchronous: the parent waits for the hand-off result
    from . import graph
    graph.link_refs(db, ("agent", ctx.agent.id), ("agent", target.id), "CONNECTS_TO", created_by="system")
    return {"agent": slug, "run_id": child.id, "status": child.status, "result": child.output or child.error}


def _delegation_scope_fits(parent: Agent, target: Agent) -> bool:
    """A delegated run must not expand project, memory-layer or sensitive-data access."""
    def subset(field: str) -> bool:
        parent_values = set(getattr(parent, field) or [])
        target_values = set(getattr(target, field) or [])
        parent_unbounded = parent.is_system and not parent_values
        target_unbounded = target.is_system and not target_values
        return parent_unbounded or (not target_unbounded and target_values.issubset(parent_values))

    parent_privacy = parent.config.get("privacy", {}) if isinstance(parent.config, dict) else {}
    target_privacy = target.config.get("privacy", {}) if isinstance(target.config, dict) else {}
    return (subset("project_ids") and subset("memory_layers")
            and (not target_privacy.get("sensitive_data") or bool(parent_privacy.get("sensitive_data"))))


def _close_run(db: Session, run: AgentRun, now: datetime, status: str, reason: str, detail: str,
               *, actor: str = "system") -> None:
    run.status, run.finished_at = status, now
    run.error, run.output = detail, None
    run.lease_owner, run.lease_expires_at = None, None
    _mark_started_attempts_unknown(db, run.id, now, reason)
    events.log(db, f"agent.run_{status}", f"Run #{run.id}: {detail}",
               entity_type="agent_run", entity_id=run.id, actor=actor,
               level="warning" if status == "cancelled" else "error", data={"reason": reason})


def _cancel_descendants(db: Session, parent_id: int, now: datetime, reason: str, detail: str,
                        *, actor: str = "system") -> list[AgentRun]:
    ended = []
    parents = [parent_id]
    while parents:
        children = list(db.scalars(select(AgentRun).where(AgentRun.parent_run_id.in_(parents)).order_by(AgentRun.id)
                                   .with_for_update(key_share=True).execution_options(populate_existing=True)))
        parents = [child.id for child in children]
        for child in children:
            if child.status in ACTIVE_STATUSES:
                _close_run(db, child, now, "cancelled", reason, detail, actor=actor)
                ended.append(child)
    return ended


def _cancel_tree(db: Session, run: AgentRun, now: datetime, reason: str, detail: str,
                 *, actor: str = "system") -> list[AgentRun]:
    _close_run(db, run, now, "cancelled", reason, detail, actor=actor)
    return [run, *_cancel_descendants(db, run.id, now, reason, detail, actor=actor)]


def cancel(db: Session, run: AgentRun) -> AgentRun:
    current = _locked_run(db, run.id)
    if current is not None and current.status in ACTIVE_STATUSES:
        _commit_terminal_runs(db, _cancel_tree(db, current, _db_now(db), "agent_run_cancelled",
                                               "Run cancelled by user", actor="user"))
    else:
        db.commit()
    return run


def emergency_stop(db: Session) -> int:
    settings_svc.put(db, "agents", {"execution_stopped": True})
    active = list(db.scalars(select(AgentRun).where(AgentRun.status.in_(ACTIVE_STATUSES)).order_by(AgentRun.id)
                             .with_for_update(key_share=True).execution_options(populate_existing=True)))
    now = _db_now(db)
    for run in active:
        _close_run(db, run, now, "cancelled", "system_emergency_stop", "Run cancelled by system emergency stop",
                   actor="user")
    events.log(db, "system.emergency_stop", f"Emergency stop activated; {len(active)} run(s) cancelled",
               actor="user", level="warning")
    _commit_terminal_runs(db, active)
    return len(active)


def _interruption_candidates(now: datetime):
    missing_lease = or_(AgentRun.lease_owner.is_(None), AgentRun.lease_expires_at.is_(None))
    return and_(AgentRun.status == "running", or_(
        and_(AgentRun.lease_owner.is_not(None), AgentRun.lease_expires_at <= now),
        AgentRun.started_at + AgentRun.timeout_seconds * timedelta(seconds=1) <= now,
        and_(missing_lease, func.coalesce(AgentRun.started_at, AgentRun.created_at)
             <= now - timedelta(seconds=LEGACY_RUN_GRACE_SECONDS)),
    ))


def recover_stuck(db: Session, *, now: datetime | None = None) -> None:
    """Reconcile stale work and dispatch only unclaimed top-level runs."""
    acquired = db.scalar(sql_text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": RECOVERY_LOCK_KEY})
    if not acquired:
        db.rollback()
        return
    sweep_at = now if now is not None else _db_now(db)
    ended = []
    stale_ids = db.scalars(select(AgentRun.id).where(_interruption_candidates(sweep_at))
                           .order_by(AgentRun.id).limit(RECOVERY_BATCH_SIZE)).all()
    for run_id in stale_ids:
        # Walk the tree before locking another candidate. Locking the entire batch
        # up front could take a child lock while another worker holds its parent.
        run = _locked_run(db, run_id, skip_locked=True)
        if run is not None and run.status == "running" and (reason := _interruption_reason(run, sweep_at)):
            ended.extend(_end_interrupted(db, run, sweep_at, reason))

    parent_is_active = select(AgentRun.id).where(AgentRun.status.in_(ACTIVE_STATUSES))
    orphaned = db.scalars(select(AgentRun).where(AgentRun.status == "queued", AgentRun.depth > 0,
                                               or_(AgentRun.parent_run_id.is_(None),
                                                   AgentRun.parent_run_id.not_in(parent_is_active)))
                          .order_by(AgentRun.id).limit(RECOVERY_BATCH_SIZE)
                          .with_for_update(key_share=True, skip_locked=True))
    for run in orphaned:
        ended.extend(_cancel_tree(db, run, sweep_at, "parent_run_interrupted", "Parent run was interrupted"))

    queued_ids = []
    if not settings_svc.get(db, "agents").get("execution_stopped"):
        queued_ids = list(db.scalars(select(AgentRun.id)
                                     .where(AgentRun.status == "queued", AgentRun.parent_run_id.is_(None), AgentRun.depth == 0)
                                     .order_by(AgentRun.id).limit(RECOVERY_BATCH_SIZE)))
    _commit_terminal_runs(db, ended)
    for run_id in queued_ids:
        _dispatch_queued(run_id)


def _recovery_tick_once() -> None:
    global _recovery_tick, _recovery_error
    try:
        with SessionLocal() as db:
            recover_stuck(db)
    except Exception:
        _recovery_error = True
        log.exception("Agent recovery sweep failed")
    else:
        _recovery_tick = datetime.now(timezone.utc)
        _recovery_error = False


async def recovery_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        await asyncio.to_thread(_recovery_tick_once)
        try:
            await asyncio.wait_for(stop.wait(), RECOVERY_SECONDS)
        except TimeoutError:
            continue


def worker_health(db: Session) -> dict:
    db_now = _db_now(db)
    queued = and_(AgentRun.status == "queued", AgentRun.parent_run_id.is_(None), AgentRun.depth == 0)
    running = AgentRun.status == "running"
    leased = and_(AgentRun.lease_owner.is_not(None), AgentRun.lease_expires_at > db_now)
    result = db.execute(select(
        func.count().filter(queued).label("queued"),
        func.min(AgentRun.created_at).filter(queued).label("oldest_queued_at"),
        func.count().filter(running).label("running"),
        func.count().filter(running, leased, ~func.coalesce(_interruption_candidates(db_now), False)).label("live_leases"),
        func.count().filter(_interruption_candidates(db_now)).label("recoverable"),
        func.count().filter(AgentRun.status == "timed_out", AgentRun.finished_at >= db_now - timedelta(days=1))
        .label("timed_out_24h"),
    )).one()._asdict()
    with _scheduled_lock:
        scheduled_locally = len(_scheduled_run_ids)
    if _recovery_error:
        state = "error"
    elif _recovery_tick is None or datetime.now(timezone.utc) - _recovery_tick > timedelta(seconds=3 * RECOVERY_SECONDS):
        state = "stale"
    else:
        state = "ok"
    return {**result, "local_slots": WORKER_COUNT, "scheduled_locally": scheduled_locally,
            "supervisor": {"state": state, "last_check_at": _recovery_tick, "interval_seconds": RECOVERY_SECONDS}}
