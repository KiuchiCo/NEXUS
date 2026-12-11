"""Auth tokens, password hashing, credential encryption, secret redaction, rate limiting."""
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from collections import defaultdict, deque
from urllib.parse import unquote, unquote_plus, urlsplit, urlunsplit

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


_ACTION_URL = re.compile(r"""(https?://[^\s<>"'`]+)""", re.IGNORECASE)
_ACTION_SECRET_FIELDS = ("password", "passwd", "secret", "token", "credential", "authorization",
                         "cookie", "api_key", "apikey", "api-key")


def _is_action_secret(key: str) -> bool:
    key = key.lower().replace("-", "_")
    if key in {"tokens_in", "tokens_out", "input_tokens", "output_tokens", "max_output_tokens",
               "total_tokens", "token_count", "token_type"}:
        return False
    return any(field in key for field in _ACTION_SECRET_FIELDS)


def _action_url(value: str) -> tuple[str, set[str]]:
    try:
        url = urlsplit(value)
    except ValueError:
        return "[invalid URL]", set()
    secrets = set()
    query = []
    for part in url.query.split("&"):
        key, sep, item = part.partition("=")
        if sep and _is_action_secret(unquote_plus(key)):
            secrets.update((item, unquote_plus(item)))
            item = "[REDACTED]"
        else:
            item = redact(item)
        query.append(key + sep + item)
    netloc = url.netloc
    if "@" in netloc:
        _, host = netloc.rsplit("@", 1)
        netloc = "redacted@" + host
        # Both user and password components are credentials. A username-only
        # token must also be removed from any echoed sibling text.
        for credential in (url.username, url.password):
            if credential:
                secrets.update((credential, unquote(credential)))
    return urlunsplit(url._replace(netloc=netloc, path=redact(url.path), query="&".join(query),
                                   fragment=redact(url.fragment))), secrets


def _action_json(value: str):
    value = value.strip()
    if value.startswith(("{", "[")) and value.endswith(("}", "]")):
        try:
            return json.loads(value)
        except (ValueError, RecursionError):
            pass
    return None


def action_secrets(value, *, sensitive: bool = False) -> set[str]:
    """Collect recognizable secret values so later free-text echoes can be removed."""
    if isinstance(value, dict):
        return {secret for key, item in value.items()
                for secret in action_secrets(item, sensitive=sensitive or _is_action_secret(str(key)))}
    if isinstance(value, list):
        return {secret for item in value for secret in action_secrets(item, sensitive=sensitive)}
    if not isinstance(value, str):
        return set()
    structured = _action_json(value)
    if structured is not None:
        return action_secrets(structured, sensitive=sensitive)
    secrets = {value} if sensitive else set()
    for url in _ACTION_URL.findall(value):
        secrets.update(_action_url(url)[1])
    return {secret for secret in secrets if len(secret) >= 4 and secret != "[REDACTED]"}


def redact_action(value, secrets=()):
    """Redact structured approval and trace data before persistence or display."""
    if isinstance(value, dict):
        return {key: "[REDACTED]" if _is_action_secret(str(key)) else redact_action(item, secrets)
                for key, item in value.items()}
    if isinstance(value, list):
        return [redact_action(item, secrets) for item in value]
    if not isinstance(value, str):
        return value
    structured = _action_json(value)
    if structured is not None:
        cleaned = redact_action(structured, secrets)
        return value if cleaned == structured else json.dumps(cleaned, ensure_ascii=False)
    parts = _ACTION_URL.split(value)
    result = "".join(_action_url(part)[0] if i % 2 else redact(part) for i, part in enumerate(parts))
    for secret in sorted(secrets, key=len, reverse=True):
        result = result.replace(secret, "[REDACTED]")
    return result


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
