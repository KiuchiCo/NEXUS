"""Authorize and durably claim a resolved action before dispatching it once."""
import hashlib
import json
from datetime import datetime, timezone

from jsonschema.validators import validator_for
from referencing import Registry
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import events
from ..models import Agent, AgentRun, Approval, McpServer, Tool, User, WorkflowRun
from ..security import action_secrets, decrypt, encrypt, redact_action
from . import context, settings_svc


class DispatchDenied(ValueError):
    pass


class AlreadyDecided(ValueError):
    pass


def lock_row(db, model, row_id):
    return db.get(model, row_id, with_for_update=True, populate_existing=True) if row_id is not None else None


def digest(value) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def dispatch_policy(db: Session) -> dict:
    settings_svc.lock_agent_execution(db)
    return settings_svc.get(db, "agents")


def request(db: Session, *, kind: str, title: str, actor: str, binding: dict, preview: dict,
            run_id: int | None = None, workflow_run_id: int | None = None) -> Approval:
    policy = dispatch_policy(db)
    if policy.get("execution_stopped"):
        raise DispatchDenied("System emergency stop is active")
    secrets = action_secrets(preview)
    ap = Approval(kind=kind, title=redact_action(title, secrets)[:300], requested_by=actor,
                  payload=redact_action(preview, secrets),
                  binding_enc=encrypt({**binding, "stop_generation": policy.get("approval_stop_generation", 0)}),
                  run_id=run_id, workflow_run_id=workflow_run_id)
    db.add(ap)
    db.flush()
    events.log(db, "approval.requested", ap.title, entity_type="approval", entity_id=ap.id,
               actor=actor, notify="Approval needed")
    return ap


def agent_grants(agent: Agent) -> str:
    return digest({"version": agent.version, "tools": agent.tools, "permissions": agent.permissions,
                   "projects": agent.project_ids, "memory_layers": agent.memory_layers,
                   "privacy": (agent.config or {}).get("privacy")})


def tool_target(db: Session, name: str, args: dict, *, tool: Tool | None = None, lock: bool = False) -> tuple[Tool, dict]:
    if tool is None:
        stmt = select(Tool).where(Tool.name == name).execution_options(populate_existing=True)
        tool = db.scalar(stmt.with_for_update() if lock else stmt)
    if not tool or not tool.enabled:
        raise DispatchDenied("Tool is unavailable")
    if not isinstance(args, dict):
        raise DispatchDenied("Tool arguments must be an object")
    try:
        # Resolve local schema references only. Validation must never fetch a remote schema.
        validator_for(tool.schema)(tool.schema, registry=Registry()).validate(args)
        digest(args)
    except Exception as exc:
        raise DispatchDenied("Tool arguments could not be validated against the registered schema") from exc
    connection = None
    if tool.provider.startswith("mcp:"):
        server_id = int(tool.provider.split(":", 1)[1])
        server = lock_row(db, McpServer, server_id) if lock else db.get(McpServer, server_id)
        if not server or not server.enabled:
            raise DispatchDenied("Tool connection is unavailable")
        connection = {"id": server.id, "transport": server.transport, "url": server.url,
                      "command": server.command, "args": server.args, "credentials": server.env_enc}
    signature = digest({"name": tool.name, "provider": tool.provider, "config": tool.config, "schema": tool.schema,
                        "permission": tool.permission, "consequential": tool.consequential, "connection": connection})
    return tool, {"id": tool.id, "name": tool.name, "provider": tool.provider,
                  "operation": (tool.config or {}).get("remote_name", tool.name), "signature": signature}


def request_tool(ctx, tool: Tool, args: dict) -> Approval:
    if not ctx.run or ctx.run.execution_mode != "production":
        raise DispatchDenied("A production source run is required")
    _, target = tool_target(ctx.db, tool.name, args, tool=tool)
    binding = {"principal": {"type": "agent", "id": ctx.agent.id, "grants": agent_grants(ctx.agent)},
               "source_run_id": ctx.run.id, "source_project_id": ctx.run.project_id, "target": target, "args": args}
    return request(ctx.db, kind="tool_call", title=f"{ctx.agent.name} wants to run {tool.name}", actor=ctx.actor,
                   binding=binding, preview={"tool": tool.name, "args": args, "agent_id": ctx.agent.id,
                                             "target": {k: v for k, v in target.items() if k != "signature"}},
                   run_id=ctx.run.id)


def _tool_dispatch(db: Session, ap: Approval, binding: dict):
    from . import tools

    principal = binding["principal"]
    run = lock_row(db, AgentRun, ap.run_id)
    agent = lock_row(db, Agent, principal["id"])
    if (principal["type"] != "agent" or not agent or not run or run.id != binding["source_run_id"]
            or run.agent_id != agent.id or run.project_id != binding["source_project_id"]
            or not context._allowed_project(agent, run.project_id) or run.execution_mode != "production"
            or run.status not in ("running", "completed")):
        raise DispatchDenied("The originating agent run is no longer eligible")
    if run.status == "running":
        now = db.scalar(select(func.clock_timestamp()))
        if (not run.lease_owner or not run.lease_expires_at or run.lease_expires_at <= now
                or not run.started_at or (now - run.started_at).total_seconds() >= run.timeout_seconds):
            raise DispatchDenied("The originating worker lease is no longer eligible")
    if (agent.status != "active" or agent.lifecycle_state != "active" or agent_grants(agent) != principal["grants"]):
        raise DispatchDenied("The requesting agent or its permissions have changed")
    target, args = binding["target"], binding["args"]
    tool, current = tool_target(db, target["name"], args, lock=True)
    if current != target:
        raise DispatchDenied("The registered tool or its connection has changed")
    ctx = tools.Ctx(db, agent, run)
    tools.require_permission(ctx, tool)
    return ctx, tool, args


def _binding(ap: Approval, policy: dict) -> dict:
    if policy.get("execution_stopped"):
        raise DispatchDenied("System emergency stop is active")
    if not (data := decrypt(ap.binding_enc)):
        raise DispatchDenied("This approval has no usable action binding. Request a new approval.")
    binding = json.loads(data)
    if binding.get("stop_generation") != policy.get("approval_stop_generation", 0):
        raise DispatchDenied("This approval predates an emergency stop. Request a new approval.")
    return binding


def decide(db: Session, ap: Approval, status: str, user_id: int) -> Approval:
    from . import workflows

    if ap.status != "pending":
        raise AlreadyDecided("Approval already decided")
    ap.status, ap.decided_at = status, datetime.now(timezone.utc)
    ap.decided_by_user_id = user_id
    events.log(db, f"approval.{status}", ap.title, entity_type="approval", entity_id=ap.id,
               actor=f"user:{user_id}", data={"approval_id": ap.id})
    if status == "approved":
        ap.dispatch_state = "ready"
    elif ap.kind == "workflow_action":
        workflows.reject_approval(db, ap)
    db.commit()
    return dispatch_ready(db, ap.id) if status == "approved" else ap


def _receipt(db: Session, ap: Approval, state: str, result: dict) -> None:
    ap.dispatch_state, ap.dispatch_finished_at = state, datetime.now(timezone.utc)
    ap.result = result
    events.log(db, f"approval.dispatch_{state}", ap.title, entity_type="approval", entity_id=ap.id,
               actor=ap.requested_by, data={"approval_id": ap.id, "state": state, "run_id": ap.run_id,
                                           "workflow_run_id": ap.workflow_run_id})


def dispatch_ready(db: Session, approval_id: int) -> Approval:
    from . import tools, workflows

    ap = lock_row(db, Approval, approval_id)
    if ap.status != "approved" or ap.dispatch_state != "ready":
        db.commit()
        return ap
    ap.dispatch_state, ap.dispatch_started_at = "dispatching", datetime.now(timezone.utc)
    events.log(db, "approval.dispatch_started", ap.title, entity_type="approval", entity_id=ap.id,
               actor=ap.requested_by, data={"approval_id": ap.id})
    db.commit()

    # This invocation owns the committed claim. A restarted process must never
    # replay a dispatching receipt, because the effect may already have happened.
    invoked = False
    workflow_run_id = None
    try:
        policy = dispatch_policy(db)
        ap = lock_row(db, Approval, approval_id)
        binding = _binding(ap, policy)
        if not lock_row(db, User, ap.decided_by_user_id):
            raise DispatchDenied("The approver is no longer available")
        if ap.kind == "tool_call":
            ctx, tool, args = _tool_dispatch(db, ap, binding)
            invoked = True
            result = tools.run_tool(ctx, tool, args)
            if tools.reported_failure(result):
                raise tools.ReportedFailure("The approved tool reported an execution failure")
            result = redact_action(result, action_secrets(args) | action_secrets(result))
        elif ap.kind == "workflow_action":
            run, action = workflows.authorize_approval(db, ap, binding)
            workflow_run_id = run.id
            invoked = True
            result = workflows.execute_step(db, run, action)
        else:
            raise DispatchDenied("Approval kind is unsupported")
        _receipt(db, ap, "succeeded", {"ok": True, "result": json.loads(json.dumps(result, default=str))})
        db.commit()
    except Exception as exc:
        db.rollback()
        ap = lock_row(db, Approval, approval_id)
        if ap and ap.dispatch_state == "dispatching":
            if invoked and isinstance(exc, tools.ReportedFailure):
                state, reason = "failed", str(exc)
            elif invoked:
                state, reason = "needs_reconciliation", "Dispatch may have started. Inspect the target before retrying."
            else:
                state = "blocked"
                reason = str(exc) if isinstance(exc, (DispatchDenied, tools.ToolDenied)) else "Dispatch authorization failed"
            _receipt(db, ap, state, {"ok": False, "error": reason})
            if ap.kind == "workflow_action":
                workflows.stop_after_approval(db, ap, state, reason)
        db.commit()
        return ap

    if workflow_run_id is not None:
        workflows.advance(db, db.get(WorkflowRun, workflow_run_id))
    return ap
