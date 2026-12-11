from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import ActivityEvent, AgentRun, Approval, ToolExecution, WorkflowRun
from ..security import action_secrets, current_user, redact_action
from ..services import naming

SECRET_COLUMNS = {"api_key_enc", "credentials_enc", "env_enc", "binding_enc", "trigger_payload_enc", "password_hash", "tsv", "embedding"}


def router(prefix: str, tag: str) -> APIRouter:
    """Every domain router requires an authenticated user."""
    return APIRouter(prefix=f"/api/{prefix}", tags=[tag], dependencies=[Depends(current_user)])


def row(obj, **extra) -> dict[str, Any]:
    d = {c.key: getattr(obj, c.key) for c in obj.__table__.columns if c.key not in SECRET_COLUMNS}
    if isinstance(obj, Approval):
        secrets = action_secrets(obj.payload) | action_secrets(obj.result)
        for column in ("title", "payload", "result"):
            d[column] = redact_action(d[column], secrets)
    if isinstance(obj, AgentRun):
        secrets = action_secrets(obj.steps)
        for column in ("steps", "input", "output", "error", "retry_evidence"):
            d[column] = redact_action(d[column], secrets)
    if isinstance(obj, ToolExecution):
        secrets = action_secrets(obj.args) | action_secrets(obj.result)
        for column in ("args", "result", "error"):
            d[column] = redact_action(d[column], secrets)
    if isinstance(obj, WorkflowRun):
        secrets = action_secrets(obj.trigger_payload) | action_secrets(obj.log)
        for column in ("trigger_payload", "log", "error"):
            d[column] = redact_action(d[column], secrets)
    if isinstance(obj, ActivityEvent) and obj.type.startswith(("agent.", "tool.", "approval.")):
        secrets = action_secrets(obj.data)
        d["summary"], d["data"] = redact_action(obj.summary, secrets), redact_action(obj.data, secrets)
    d.update(extra)
    if isinstance(obj, naming.TYPES):  # every record says whether its title was corrected, and why
        d.setdefault("naming", naming.result_for(obj))
    return d


def get_or_404(db: Session, model, id_: int):
    obj = db.get(model, id_)
    if not obj:
        raise HTTPException(404, f"{model.__name__} {id_} not found")
    return obj


def page(db: Session, q, limit: int, offset: int) -> tuple[list, int]:
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
    return list(db.scalars(q.limit(min(limit, 200)).offset(offset))), total


def check_fresh(obj, data: dict) -> None:
    """Edit-conflict guard for two devices: if the client says which version it edited (expected_updated_at) and the
    record changed since, refuse instead of silently overwriting the other device's change."""
    expected = data.pop("expected_updated_at", None)
    if expected and obj.updated_at and abs((obj.updated_at - expected).total_seconds()) > 0.001:
        raise HTTPException(409, f"This was changed elsewhere at {obj.updated_at.astimezone():%H:%M:%S}. "
                                 "Reload to see the latest version, then make your edit again.")
