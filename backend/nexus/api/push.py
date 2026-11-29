"""Register devices for push notifications and test delivery."""
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import PushSubscription
from ..services import push
from .common import router

r = router("push", "push")


class SubIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=2000)
    keys: dict


@r.get("/key")
def key(db: Session = Depends(get_db)):
    return {"public_key": push.vapid(db)[0]}


@r.get("/devices")
def devices(db: Session = Depends(get_db)):
    return [{"id": s.id, "device": s.device, "last_ok_at": s.last_ok_at, "failures": s.failures, "created_at": s.created_at,
             "endpoint_tail": s.endpoint[-12:]} for s in db.scalars(select(PushSubscription).order_by(PushSubscription.created_at))]


@r.post("/subscribe")
def subscribe(body: SubIn, request: Request, db: Session = Depends(get_db)):
    if not body.endpoint.startswith("https://") or not {"p256dh", "auth"} <= set(body.keys):
        raise HTTPException(400, "Not a valid push subscription")
    s = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint)) or PushSubscription(endpoint=body.endpoint)
    s.keys, s.device, s.failures = {k: str(body.keys[k])[:200] for k in ("p256dh", "auth")}, request.headers.get("user-agent", "")[:200], 0
    db.add(s)
    events.log(db, "security.push_device_added", f"Push notifications enabled on {s.device[:100] or 'a device'}", actor="user")
    db.commit()
    return {"ok": True, "id": s.id}


class UnsubIn(BaseModel):
    endpoint: str | None = None
    id: int | None = None


@r.post("/unsubscribe")
def unsubscribe(body: UnsubIn, db: Session = Depends(get_db)):
    s = db.get(PushSubscription, body.id) if body.id else \
        db.scalar(select(PushSubscription).where(PushSubscription.endpoint == (body.endpoint or "")))
    if s:
        db.delete(s)
        events.log(db, "security.push_device_removed", f"Push notifications disabled on {s.device[:100] or 'a device'}", actor="user")
        db.commit()
    return {"ok": True}


@r.post("/test")
def test(db: Session = Depends(get_db)):
    n = push.send(db, "NEXUS test notification", "Notifications from NEXUS reach this device.", "/")
    if not n:
        raise HTTPException(400, "No device received it. Enable notifications on the device first.")
    return {"sent": n}
