"""Integration adapters. An integration is 'connected' only after verify() succeeds against the
real service with the stored credentials; nothing is assumed."""
import imaplib
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Integration
from . import documents, memory


class IntegrationError(Exception):
    pass


def _get(url: str, headers: dict, **kw) -> dict:
    try:
        r = httpx.get(url, headers=headers, timeout=20, **kw)
    except httpx.HTTPError as e:
        raise IntegrationError(f"Cannot reach {url}: {e}")
    if r.status_code >= 400:
        raise IntegrationError(f"HTTP {r.status_code}: {r.text[:300]}")
    return r.json()


# ---- GitHub ----
def _gh_h(c):
    return {"Authorization": f"Bearer {c['token']}", "Accept": "application/vnd.github+json", "User-Agent": "NEXUS"}


def gh_verify(c, cfg):
    return _get("https://api.github.com/user", _gh_h(c))["login"]


def gh_sync(db, i, c, cfg):
    repos = cfg.get("repos") or [r["full_name"] for r in _get("https://api.github.com/user/repos?sort=updated&per_page=10", _gh_h(c))]
    for full in repos:
        r = _get(f"https://api.github.com/repos/{full}", _gh_h(c))
        issues = _get(f"https://api.github.com/repos/{full}/issues?state=open&per_page=50", _gh_h(c))
        lines = [f"# {full}", r.get("description") or "", f"Language: {r.get('language')} · Stars: {r.get('stargazers_count')}",
                 "", "## Open issues and pull requests"]
        lines += [f"- #{x['number']} {'[PR] ' if 'pull_request' in x else ''}{x['title']} "
                  f"({', '.join(lbl['name'] for lbl in x.get('labels', []))})" for x in issues]
        documents.upsert_text(db, source=f"github:{full}", title=f"GitHub · {full}", text="\n".join(lines), category="github")
    return len(repos)


# ---- Slack ----
def slack_verify(c, cfg):
    try:
        d = httpx.post("https://slack.com/api/auth.test", headers={"Authorization": f"Bearer {c['bot_token']}"}, timeout=20).json()
    except httpx.HTTPError as e:
        raise IntegrationError(str(e))
    if not d.get("ok"):
        raise IntegrationError(f"Slack: {d.get('error')}")
    return f"{d.get('team')} / {d.get('user')}"


# ---- Notion ----
def _no_h(c):
    return {"Authorization": f"Bearer {c['token']}", "Notion-Version": "2022-06-28"}


def notion_verify(c, cfg):
    return _get("https://api.notion.com/v1/users/me", _no_h(c)).get("name") or "Notion integration"


def notion_sync(db, i, c, cfg):
    try:
        res = httpx.post("https://api.notion.com/v1/search", headers=_no_h(c), timeout=30,
                         json={"filter": {"property": "object", "value": "page"}, "page_size": 20}).json()
    except httpx.HTTPError as e:
        raise IntegrationError(str(e))
    n = 0
    for page in res.get("results", []):
        title = next((("".join(t["plain_text"] for t in p.get("title", []))) for p in page.get("properties", {}).values()
                      if p.get("type") == "title"), "Untitled")
        blocks = _get(f"https://api.notion.com/v1/blocks/{page['id']}/children?page_size=100", _no_h(c)).get("results", [])
        text = "\n".join("".join(t["plain_text"] for t in b.get(b["type"], {}).get("rich_text", [])) for b in blocks)
        documents.upsert_text(db, source=f"notion:{page['id']}", title=f"Notion · {title}", text=f"{title}\n\n{text}", category="notion")
        n += 1
    return n


# ---- Google (Drive / Calendar) ----
def _go_h(c):
    return {"Authorization": f"Bearer {c['access_token']}"}


def gdrive_verify(c, cfg):
    return _get("https://www.googleapis.com/drive/v3/about?fields=user", _go_h(c))["user"]["emailAddress"]


def gdrive_sync(db, i, c, cfg):
    files = _get("https://www.googleapis.com/drive/v3/files", _go_h(c), params={
        "q": "mimeType='application/vnd.google-apps.document' and trashed=false", "pageSize": 20,
        "fields": "files(id,name)", "orderBy": "modifiedTime desc"})["files"]
    for f in files:
        try:
            r = httpx.get(f"https://www.googleapis.com/drive/v3/files/{f['id']}/export", params={"mimeType": "text/plain"},
                          headers=_go_h(c), timeout=30)
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise IntegrationError(f"export failed for {f['name']}: {e}")
        documents.upsert_text(db, source=f"gdrive:{f['id']}", title=f"Drive · {f['name']}", text=r.text, category="google-drive")
    return len(files)


def gcal_verify(c, cfg):
    return _get("https://www.googleapis.com/calendar/v3/users/me/calendarList?maxResults=1", _go_h(c)).get("items", [{}])[0].get("id", "calendar")


def gcal_sync(db, i, c, cfg):
    evs = _get("https://www.googleapis.com/calendar/v3/calendars/primary/events", _go_h(c), params={
        "timeMin": datetime.now(timezone.utc).isoformat(), "maxResults": 20, "singleEvents": "true", "orderBy": "startTime"})
    for e in evs.get("items", []):
        start = e.get("start", {}).get("dateTime") or e.get("start", {}).get("date")
        memory.record_episode(db, f"Calendar: {e.get('summary', 'Event')} ({start})",
                              f"{e.get('summary')}\nWhen: {start}\nWhere: {e.get('location', '')}\n{e.get('description', '')}",
                              source_type="integration", source_id=i.id, actor="integration:google_calendar")
    return len(evs.get("items", []))


# ---- Email (IMAP) ----
def email_verify(c, cfg):
    try:
        with imaplib.IMAP4_SSL(cfg["imap_host"], int(cfg.get("port") or 993), timeout=20) as m:
            m.login(cfg["username"], c["password"])
            m.select("INBOX", readonly=True)
    except (imaplib.IMAP4.error, OSError, KeyError) as e:
        raise IntegrationError(f"IMAP: {e}")
    return cfg["username"]


# ---- Local files ----
def _files_root(cfg) -> Path:
    p = Path(cfg.get("path", "")).expanduser().resolve()
    roots = [Path(r).expanduser().resolve() for r in settings.files_roots.split(",") if r.strip()]
    if not any(p == r or r in p.parents for r in roots):
        raise IntegrationError(f"Path must be inside an allowed root ({settings.files_roots}); set NEXUS_FILES_ROOTS to change.")
    if not p.is_dir():
        raise IntegrationError(f"Not a directory: {p}")
    return p


def files_verify(c, cfg):
    return str(_files_root(cfg))


def files_sync(db, i, c, cfg):
    root, n = _files_root(cfg), 0
    for f in sorted(root.rglob("*")):
        if n >= 200:
            break
        if f.is_file() and f.suffix.lower() in documents.TEXT_EXT | {".pdf", ".docx"} and f.stat().st_size < 2_000_000 \
                and not any(part.startswith(".") for part in f.relative_to(root).parts):
            documents.upsert_text(db, source=f"files:{f}", title=f.name, text=documents.extract(f.name, f.read_bytes()), category="files")
            n += 1
    return n


ADAPTERS = {
    "github": {"label": "GitHub", "credentials": ["token"], "config": ["repos"], "verify": gh_verify, "sync": gh_sync,
               "help": "Fine-grained personal access token with read access to repositories and issues."},
    "slack": {"label": "Slack", "credentials": ["bot_token"], "config": [], "verify": slack_verify, "sync": None,
              "help": "Bot token (xoxb-…) from a Slack app installed in your workspace."},
    "notion": {"label": "Notion", "credentials": ["token"], "config": [], "verify": notion_verify, "sync": notion_sync,
               "help": "Internal integration secret; share the pages you want synced with the integration."},
    "google_drive": {"label": "Google Drive", "credentials": ["access_token"], "config": [], "verify": gdrive_verify, "sync": gdrive_sync,
                     "help": "OAuth access token with drive.readonly scope (expires after ~1 hour)."},
    "google_calendar": {"label": "Google Calendar", "credentials": ["access_token"], "config": [], "verify": gcal_verify, "sync": gcal_sync,
                        "help": "OAuth access token with calendar.readonly scope (expires after ~1 hour)."},
    "email": {"label": "Email (IMAP)", "credentials": ["password"], "config": ["imap_host", "port", "username"],
              "verify": email_verify, "sync": None, "help": "IMAP over SSL. Use an app password where your provider supports it."},
    "files": {"label": "Local files", "credentials": [], "config": ["path"], "verify": files_verify, "sync": files_sync,
              "help": "Imports text, Markdown, PDF and DOCX files from a folder inside NEXUS_FILES_ROOTS."},
}


def verify(db: Session, i: Integration, creds: dict) -> Integration:
    i.last_checked_at = datetime.now(timezone.utc)
    try:
        missing = [k for k in ADAPTERS[i.kind]["credentials"] if not creds.get(k)]
        if missing:
            raise IntegrationError(f"Missing credential: {', '.join(missing)}")
        account = ADAPTERS[i.kind]["verify"](creds, i.config)
        i.status, i.last_error, i.config = "connected", None, {**i.config, "account": account}
    except IntegrationError as e:
        i.status, i.last_error = "error", str(e)
    return i


def sync(db: Session, i: Integration, creds: dict) -> int:
    fn = ADAPTERS[i.kind]["sync"]
    if not fn:
        raise IntegrationError(f"{ADAPTERS[i.kind]['label']} supports connection checks only; data sync is not implemented yet.")
    if i.status != "connected":
        raise IntegrationError("Connect and verify the integration before syncing.")
    n = fn(db, i, creds, i.config)
    i.last_sync_at = datetime.now(timezone.utc)
    return n
