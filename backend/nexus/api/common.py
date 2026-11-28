from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..security import current_user

SECRET_COLUMNS = {"api_key_enc", "credentials_enc", "env_enc", "password_hash", "tsv", "embedding"}


def router(prefix: str, tag: str) -> APIRouter:
    """Every domain router requires an authenticated user."""
    return APIRouter(prefix=f"/api/{prefix}", tags=[tag], dependencies=[Depends(current_user)])


def row(obj, **extra) -> dict[str, Any]:
    d = {c.key: getattr(obj, c.key) for c in obj.__table__.columns if c.key not in SECRET_COLUMNS}
    d.update(extra)
    return d


def get_or_404(db: Session, model, id_: int):
    obj = db.get(model, id_)
    if not obj:
        raise HTTPException(404, f"{model.__name__} {id_} not found")
    return obj


def page(db: Session, q, limit: int, offset: int) -> tuple[list, int]:
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
    return list(db.scalars(q.limit(min(limit, 200)).offset(offset))), total
