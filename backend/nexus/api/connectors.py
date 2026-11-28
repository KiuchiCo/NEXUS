"""AI providers, integrations, MCP servers and the tool registry. Credentials are write-only:
they are encrypted at rest and only ever returned masked."""
import json

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update as sa_update
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import Integration, McpServer, Provider, Tool, ToolExecution
from ..security import decrypt, encrypt, mask
from ..services import integrations as integ, mcp_client, providers as prov
from .common import get_or_404, page, router, row

providers_r = router("providers", "providers")
integrations_r = router("integrations", "integrations")
mcp_r = router("mcp", "mcp")
tools_r = router("tools", "tools")


# ---------------- providers ----------------

class ProviderIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: str
    base_url: str | None = None
    api_key: str | None = None
    default_model: str | None = None
    is_local: bool | None = None
    is_default: bool = False
    enabled: bool = True


class ProviderPatch(BaseModel):
    name: str | None = None
    base_url: str | None = None
    api_key: str | None = None  # "" clears the key
    default_model: str | None = None
    is_local: bool | None = None
    is_default: bool | None = None
    enabled: bool | None = None


def _p(p: Provider) -> dict:
    return row(p, api_key=mask(decrypt(p.api_key_enc)), has_key=bool(p.api_key_enc), effective_base_url=prov.base_url(p))


@providers_r.get("/kinds")
def kinds():
    return {k: {**v, "needs_key": k in prov.NEEDS_KEY} for k, v in prov.KINDS.items()}


@providers_r.get("")
def list_providers(db: Session = Depends(get_db)):
    return [_p(p) for p in db.scalars(select(Provider).order_by(Provider.id))]


def _make_default(db: Session, p: Provider) -> None:
    db.execute(sa_update(Provider).where(Provider.id != p.id).values(is_default=False))
    p.is_default = True


@providers_r.post("")
def create_provider(body: ProviderIn, db: Session = Depends(get_db)):
    if body.kind not in prov.KINDS:
        raise HTTPException(400, f"kind must be one of {list(prov.KINDS)}")
    if body.kind == "openai_compatible" and not body.base_url:
        raise HTTPException(400, "OpenAI-compatible providers need a base URL")
    p = Provider(name=body.name, kind=body.kind, base_url=body.base_url or None, api_key_enc=encrypt(body.api_key),
                 default_model=body.default_model, enabled=body.enabled,
                 is_local=prov.KINDS[body.kind]["local"] if body.is_local is None else body.is_local)
    db.add(p)
    db.flush()
    if body.is_default or not db.scalar(select(Provider).where(Provider.is_default, Provider.id != p.id)):
        _make_default(db, p)
    prov.check(db, p)
    events.log(db, "provider.added", f"AI provider added: {p.name} ({p.kind}) — {p.status}", actor="user")
    db.commit()
    return _p(p)


@providers_r.patch("/{pid}")
def update_provider(pid: int, body: ProviderPatch, db: Session = Depends(get_db)):
    p = get_or_404(db, Provider, pid)
    data = body.model_dump(exclude_unset=True)
    if "api_key" in data:
        p.api_key_enc = encrypt(data.pop("api_key"))
    if data.pop("is_default", None):
        _make_default(db, p)
    for k, v in data.items():
        setattr(p, k, v)
    events.log(db, "provider.updated", f"AI provider updated: {p.name}", actor="user")
    db.commit()
    return _p(p)


@providers_r.post("/{pid}/test")
def test_provider(pid: int, db: Session = Depends(get_db)):
    p = prov.check(db, get_or_404(db, Provider, pid))
    db.commit()
    return _p(p)


class ChatTest(BaseModel):
    model: str | None = None


@providers_r.post("/{pid}/chat-test")
def chat_test(pid: int, body: ChatTest, db: Session = Depends(get_db)):
    p = get_or_404(db, Provider, pid)
    try:
        r = prov.chat(p, body.model or p.default_model or "", "Reply with exactly: NEXUS online",
                      [{"role": "user", "content": "Status check"}])
    except prov.ProviderError as e:
        raise HTTPException(502, str(e))
    return {"reply": r["text"], "usage": r["usage"]}


@providers_r.delete("/{pid}")
def delete_provider(pid: int, db: Session = Depends(get_db)):
    p = get_or_404(db, Provider, pid)
    events.log(db, "provider.removed", f"AI provider removed: {p.name}", actor="user")
    db.delete(p)
    db.commit()
    return {"ok": True}


# ---------------- integrations ----------------

class IntegrationIn(BaseModel):
    kind: str
    name: str | None = None
    config: dict = {}
    credentials: dict = {}


class IntegrationPatch(BaseModel):
    name: str | None = None
    config: dict | None = None
    credentials: dict | None = None


def _i(i: Integration) -> dict:
    creds = json.loads(decrypt(i.credentials_enc) or "{}")
    return row(i, credentials={k: mask(v) for k, v in creds.items()}, label=integ.ADAPTERS[i.kind]["label"],
               can_sync=bool(integ.ADAPTERS[i.kind]["sync"]))


@integrations_r.get("/catalog")
def catalog():
    return {k: {"label": v["label"], "credentials": v["credentials"], "config": v["config"], "help": v["help"],
                "can_sync": bool(v["sync"])} for k, v in integ.ADAPTERS.items()}


@integrations_r.get("")
def list_integrations(db: Session = Depends(get_db)):
    return [_i(i) for i in db.scalars(select(Integration).order_by(Integration.id))]


@integrations_r.post("")
def create_integration(body: IntegrationIn, db: Session = Depends(get_db)):
    if body.kind not in integ.ADAPTERS:
        raise HTTPException(400, f"Unknown integration '{body.kind}'")
    i = Integration(kind=body.kind, name=body.name or integ.ADAPTERS[body.kind]["label"], config=body.config,
                    credentials_enc=encrypt({k: v for k, v in body.credentials.items() if v}))
    db.add(i)
    db.flush()
    integ.verify(db, i, body.credentials)
    events.log(db, "integration.added", f"Integration {i.name}: {i.status}" + (f" ({i.last_error})" if i.last_error else ""),
               entity_type="integration", entity_id=i.id, level="info" if i.status == "connected" else "warn")
    db.commit()
    return _i(i)


@integrations_r.patch("/{iid}")
def update_integration(iid: int, body: IntegrationPatch, db: Session = Depends(get_db)):
    i = get_or_404(db, Integration, iid)
    if body.name is not None:
        i.name = body.name
    if body.config is not None:
        i.config = body.config
    if body.credentials is not None:
        creds = {**json.loads(decrypt(i.credentials_enc) or "{}"), **{k: v for k, v in body.credentials.items() if v}}
        i.credentials_enc = encrypt(creds)
    i.status = "unverified"
    db.commit()
    return _i(i)


@integrations_r.post("/{iid}/verify")
def verify_integration(iid: int, db: Session = Depends(get_db)):
    i = get_or_404(db, Integration, iid)
    integ.verify(db, i, json.loads(decrypt(i.credentials_enc) or "{}"))
    events.log(db, "integration.verified", f"{i.name}: {i.status}", entity_type="integration", entity_id=i.id,
               level="info" if i.status == "connected" else "warn")
    db.commit()
    return _i(i)


@integrations_r.post("/{iid}/sync")
def sync_integration(iid: int, db: Session = Depends(get_db)):
    i = get_or_404(db, Integration, iid)
    try:
        n = integ.sync(db, i, json.loads(decrypt(i.credentials_enc) or "{}"))
    except integ.IntegrationError as e:
        db.rollback()
        raise HTTPException(400, str(e))
    events.log(db, "integration.synced", f"{i.name}: synced {n} items", entity_type="integration", entity_id=i.id)
    db.commit()
    return {"synced": n, "integration": _i(i)}


@integrations_r.delete("/{iid}")
def disconnect(iid: int, db: Session = Depends(get_db)):
    i = get_or_404(db, Integration, iid)
    events.log(db, "integration.removed", f"Integration disconnected: {i.name}", actor="user")
    db.delete(i)  # credentials are destroyed with the row
    db.commit()
    return {"ok": True}


# ---------------- MCP ----------------

class McpIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    transport: str = "stdio"
    command: str | None = None
    args: list[str] = []
    url: str | None = None
    env: dict[str, str] = {}


class McpPatch(BaseModel):
    command: str | None = None
    args: list[str] | None = None
    url: str | None = None
    env: dict[str, str] | None = None
    enabled: bool | None = None


def _m(s: McpServer, db: Session) -> dict:
    tools = db.scalars(select(Tool).where(Tool.provider == f"mcp:{s.id}"))
    return row(s, env_keys=list(json.loads(decrypt(s.env_enc) or "{}")),
               tools=[{"id": t.id, "name": t.name, "description": t.description, "enabled": t.enabled,
                       "consequential": t.consequential} for t in tools])


@mcp_r.get("")
def list_mcp(db: Session = Depends(get_db)):
    return [_m(s, db) for s in db.scalars(select(McpServer).order_by(McpServer.id))]


@mcp_r.post("")
def create_mcp(body: McpIn, db: Session = Depends(get_db)):
    if body.transport not in ("stdio", "http"):
        raise HTTPException(400, "transport must be stdio or http")
    s = McpServer(name=body.name, transport=body.transport, command=body.command, args=body.args, url=body.url,
                  env_enc=encrypt(json.dumps(body.env)) if body.env else None, enabled=False)
    db.add(s)
    events.log(db, "mcp.added", f"MCP server registered (disabled until tested): {s.name}", actor="user")
    db.commit()
    return _m(s, db)


@mcp_r.patch("/{sid}")
def update_mcp(sid: int, body: McpPatch, db: Session = Depends(get_db)):
    s = get_or_404(db, McpServer, sid)
    data = body.model_dump(exclude_unset=True)
    if "env" in data:
        s.env_enc = encrypt(json.dumps(data.pop("env")))
    if data.get("enabled") and s.status != "connected":
        raise HTTPException(400, "Test the server successfully before enabling it")
    for k, v in data.items():
        setattr(s, k, v)
    db.commit()
    return _m(s, db)


@mcp_r.post("/{sid}/test")
def test_mcp(sid: int, db: Session = Depends(get_db)):
    s = get_or_404(db, McpServer, sid)
    names = mcp_client.discover(db, s)
    events.log(db, "mcp.tested", f"MCP {s.name}: {s.status}, {len(names)} tools", actor="user",
               level="info" if s.status == "connected" else "warn")
    db.commit()
    return _m(s, db)


@mcp_r.delete("/{sid}")
def delete_mcp(sid: int, db: Session = Depends(get_db)):
    s = get_or_404(db, McpServer, sid)
    mcp_client.remove_tools(db, s)
    db.delete(s)
    db.commit()
    return {"ok": True}


# ---------------- tools ----------------

class ToolPatch(BaseModel):
    enabled: bool | None = None
    consequential: bool | None = None


@tools_r.get("")
def list_tools(db: Session = Depends(get_db)):
    return [row(t) for t in db.scalars(select(Tool).order_by(Tool.provider, Tool.name))]


@tools_r.patch("/{tid}")
def update_tool(tid: int, body: ToolPatch, db: Session = Depends(get_db)):
    t = get_or_404(db, Tool, tid)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    events.log(db, "tool.updated", f"Tool {t.name}: enabled={t.enabled}, approval={t.consequential}", actor="user")
    db.commit()
    return row(t)


@tools_r.get("/executions")
def executions(tool_name: str | None = None, limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    q = select(ToolExecution).order_by(ToolExecution.created_at.desc())
    if tool_name:
        q = q.where(ToolExecution.tool_name == tool_name)
    items, total = page(db, q, limit, offset)
    return {"items": [row(x) for x in items], "total": total}
