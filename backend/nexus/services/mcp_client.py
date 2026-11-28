"""MCP client (official `mcp` SDK). Servers are never contacted until the user tests or enables
them. Discovered tools are registered as `mcp_<server>__<tool>`, require `tools.external`, and
are consequential (approval) by default."""
import asyncio
import json
import re
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import McpServer, Tool
from ..security import decrypt

TIMEOUT = 30


@asynccontextmanager
async def _session(s: McpServer):
    env = json.loads(decrypt(s.env_enc) or "{}")
    if s.transport == "stdio":
        if not s.command:
            raise ValueError("stdio server needs a command")
        # Only the SDK's minimal safe environment: never leak NEXUS's own secrets to tool servers.
        params = StdioServerParameters(command=s.command, args=s.args or [], env={**get_default_environment(), **env} if env else None)
        async with stdio_client(params) as (r, w), ClientSession(r, w) as sess:
            await sess.initialize()
            yield sess
    else:
        if not s.url:
            raise ValueError("http server needs a URL")
        async with streamable_http_client(s.url) as streams, ClientSession(streams[0], streams[1]) as sess:
            await sess.initialize()
            yield sess


def _run(coro):
    return asyncio.run(asyncio.wait_for(coro, TIMEOUT))


async def _list(s: McpServer):
    async with _session(s) as sess:
        return (await sess.list_tools()).tools


async def _call(s: McpServer, name: str, args: dict):
    async with _session(s) as sess:
        return await sess.call_tool(name, args)


def tool_name(server: McpServer, remote: str) -> str:
    return f"mcp_{re.sub(r'[^a-zA-Z0-9]+', '_', server.name).lower()}__{remote}"[:120]


def discover(db: Session, s: McpServer) -> list[str]:
    """Connect, list tools, and sync them into the tool registry."""
    try:
        remote = _run(_list(s))
    except Exception as e:
        s.status, s.last_error = "error", f"{type(e).__name__}: {e}"[:500]
        return []
    s.status, s.last_error = "connected", None
    names = []
    for t in remote:
        name = tool_name(s, t.name)
        names.append(name)
        row = db.scalar(select(Tool).where(Tool.name == name))
        if not row:
            row = Tool(name=name, permission="tools.external", consequential=True, provider=f"mcp:{s.id}")
            db.add(row)
        row.description = (t.description or t.name)[:2000]
        row.schema = t.input_schema or {"type": "object", "properties": {}}
        row.config = {"remote_name": t.name, "server": s.name}
        row.status = "available"
    db.execute(delete(Tool).where(Tool.provider == f"mcp:{s.id}", Tool.name.not_in(names)))
    return names


def remove_tools(db: Session, s: McpServer) -> None:
    db.execute(delete(Tool).where(Tool.provider == f"mcp:{s.id}"))


def call(db: Session, server_id: int, remote_name: str, args: dict):
    s = db.get(McpServer, server_id)
    if not s or not s.enabled:
        raise PermissionError("MCP server is disabled")
    r = _run(_call(s, remote_name, args))
    out = [c.text if getattr(c, "type", "") == "text" else c.model_dump(mode="json") for c in r.content]
    return {"is_error": r.is_error, "content": out, "structured": r.structured_content}
