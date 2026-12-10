"""Auth tokens, password hashing, credential encryption, secret redaction, rate limiting."""
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from collections import defaultdict, deque

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import User

# ---------- passwords ----------

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
    except ValueError:
        return False
    got = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(got.hex(), digest)


# ---------- session tokens (HMAC-signed, stateless) ----------

def _sign(body: str, user: User) -> str:
    # Keyed by the password hash too, so changing the password voids every older token.
    key = (settings.secret_key + user.password_hash + (str(user.token_version) if user.token_version else "")).encode()  # 0 keeps existing sessions valid
    return hmac.new(key, body.encode(), hashlib.sha256).hexdigest()


def make_token(user: User) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"u": user.id, "exp": int(time.time()) + settings.token_ttl_hours * 3600}).encode()).decode()
    return f"{body}.{_sign(body, user)}"


def read_token(db: Session, token: str) -> User | None:
    try:
        body, sig = token.rsplit(".", 1)
        data = json.loads(base64.urlsafe_b64decode(body))
        user = db.get(User, int(data["u"]))
        if user and data["exp"] > time.time() and hmac.compare_digest(sig, _sign(body, user)):
            return user
    except Exception:
        pass
    return None


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("authorization", "")
    user = read_token(db, auth.removeprefix("Bearer ").strip()) if auth.startswith("Bearer ") else None
    if not user:
        raise HTTPException(401, "Not authenticated")
    return user


# ---------- credential encryption at rest ----------

_fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(("nexus-cred:" + settings.secret_key).encode()).digest()))


def encrypt(value: str | dict | None) -> str | None:
    if value in (None, "", {}):
        return None
    raw = value if isinstance(value, str) else json.dumps(value)
    return _fernet.encrypt(raw.encode()).decode()


def decrypt(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return _fernet.decrypt(value.encode()).decode()
    except InvalidToken:
        return None  # secret key changed: credential must be re-entered


def mask(secret: str | None) -> str | None:
    return None if not secret else ("•" * 6 + secret[-4:] if len(secret) > 8 else "•" * 6)


# ---------- secret redaction (applied before memory, embeddings, logs) ----------

_SECRET_PATTERNS = [
    re.compile(r"sk-(?:ant-|proj-)?[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bnxs_[A-Za-z0-9_\-]{20,}"),  # NEXUS's own access tokens
    re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"\bsecret_[A-Za-z0-9]{30,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(password|passwd|pwd|api[_-]?key|secret|token)\b(\s*[:=]\s*)\S+"),
]


def redact(text: str | None) -> str:
    if not text:
        return text or ""
    for p in _SECRET_PATTERNS:
        text = p.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]" if m.re.groups == 2 else "[REDACTED]", text)
    return text


# ---------- rate limiting ----------
# shortcut: in-process sliding window; move to Redis if NEXUS ever runs multiple workers.
_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(key: str, limit: int, window_s: int = 60) -> None:
    q, t = _hits[key], time.time()
    while q and q[0] < t - window_s:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many requests, slow down")
    q.append(t)


def limiter(name: str, limit: int):
    def dep(request: Request):
        rate_limit(f"{name}:{request.client.host if request.client else '?'}", limit)
    return dep
