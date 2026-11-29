"""Web Push: NEXUS notifications reach installed devices (the iPhone Home Screen app, desktop browsers) even when
NEXUS is closed. Every in-app Notification is mirrored, so the existing notification settings decide what is pushed.
Payloads are encrypted end to end to the device; Apple/Google only relay them. Bodies are kept short."""
import base64
import json
import logging
import re
import threading
from datetime import datetime, timezone

from cryptography.hazmat.primitives import serialization
from py_vapid import Vapid
from pywebpush import WebPushException, webpush
from sqlalchemy import event, select
from sqlalchemy.orm import Session, object_session

from ..db import SessionLocal
from ..models import Notification, PushSubscription, Setting
from ..security import decrypt, encrypt

log = logging.getLogger("nexus.push")
KEY = "push_vapid"  # not in settings_svc.DEFAULTS, so /api/settings never returns it
CONTACT = "mailto:nexus@example.com"  # push services require a contact claim; deliberately not the owner's address
ROUTES = {"task": "/tasks?open={}", "memory": "/memory?open={}", "decision": "/decisions?open={}",
          "document": "/documents?open={}", "project": "/projects/{}", "agent": "/agents/{}", "workflow": "/workflows"}


def vapid(db: Session) -> tuple[str, Vapid]:
    """The server's push identity: (public key for browsers, private key). Created once, stored encrypted."""
    row = db.get(Setting, KEY)
    if not row:
        v = Vapid()
        v.generate_keys()
        pub = base64.urlsafe_b64encode(v.public_key.public_bytes(serialization.Encoding.X962,
                                                                 serialization.PublicFormat.UncompressedPoint)).rstrip(b"=").decode()
        row = Setting(key=KEY, value={"public": pub, "private": encrypt(v.private_pem().decode())})
        db.add(row)
        db.commit()
    return row.value["public"], Vapid.from_pem(decrypt(row.value["private"]).encode())


def url_for(link: str | None) -> str:
    """Notification links look like /tasks/5; the app opens records as /tasks?open=5."""
    m = re.fullmatch(r"/([a-z_]+?)s?/(\d+)", link or "")
    if m and m.group(1) in ROUTES:
        return ROUTES[m.group(1)].format(m.group(2))
    return link if link and link.startswith("/") else "/"


def send(db: Session, title: str, body: str = "", link: str | None = None) -> int:
    subs = list(db.scalars(select(PushSubscription)))
    if not subs:
        return 0
    _, key = vapid(db)
    payload = json.dumps({"title": title[:80], "body": body[:120], "url": url_for(link)})
    sent = 0
    for s in subs:
        try:
            webpush({"endpoint": s.endpoint, "keys": s.keys}, payload, vapid_private_key=key,
                    vapid_claims={"sub": CONTACT}, ttl=3600)
            s.failures, s.last_ok_at, sent = 0, datetime.now(timezone.utc), sent + 1
        except WebPushException as e:
            code = getattr(e.response, "status_code", None)
            if code in (404, 410):  # the device unsubscribed or the app was removed
                db.delete(s)
            else:
                s.failures += 1
                log.warning("push to %s failed (%s)", s.device or "a device", code)
    db.commit()
    return sent


def _send_later(items: list[tuple[str, str, str | None]]) -> None:
    def work():
        with SessionLocal() as db:
            for title, body, link in items:
                try:
                    send(db, title, body, link)
                except Exception:
                    log.exception("push delivery failed")
    threading.Thread(target=work, name="push", daemon=True).start()


@event.listens_for(Notification, "after_insert")
def _queue(mapper, connection, target: Notification) -> None:  # noqa: ARG001
    s = object_session(target)
    if s is not None:
        s.info.setdefault("nexus_push", []).append((target.title, target.body or "", target.link))


@event.listens_for(Session, "after_commit")
def _flush(session: Session) -> None:
    items = session.info.pop("nexus_push", None)
    if items:
        _send_later(items)


@event.listens_for(Session, "after_rollback")
def _drop(session: Session) -> None:
    session.info.pop("nexus_push", None)
