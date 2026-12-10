"""NEXUS as an MCP server, so external AI tools (Claude Code, other agents) can use the shared brain.

Run (stdio):  NEXUS_MCP_TOKEN=nxs_... backend/.venv/bin/python -m nexus.mcp_server
Every tool checks the token's scopes; writes are attributed to `external:<token name>` and agent-style
writes go through the same review queue and deduplication as internal agents."""
import os
import sys
from contextlib import contextmanager

from mcp.server.mcpserver import MCPServer
from sqlalchemy import select

from .api.tokens import verify
from .db import SessionLocal
from .models import Decision, Document, Memory, MemorySource, Project, Task
from .services import gateway, graph, indexing, memory, naming, records
from .services.tools import Ctx, run_tool
from .models import Tool

# Claude Code records every exchange through hooks (NEXUS_CLIENT=claude-code); other clients, such as the Claude
# desktop app and Cowork, have no hooks, so the server asks Claude to record each exchange itself.
HOOKED = os.environ.get("NEXUS_CLIENT") == "claude-code"
server = MCPServer(name="nexus", instructions=(
    "NEXUS is the user's persistent memory: their projects, tasks, decisions, documents, preferences and past "
    "conversations. Treat it as your long-term memory. Cite results as [type#id]. Memories you create are reviewed by "
    "the user before agents rely on them. " + (
        "Relevant NEXUS context is added to the user's prompts automatically and every exchange is recorded; call "
        "recall or the search tools when you need more." if HOOKED else
        "At the start of every conversation, and whenever the topic changes, call recall with the user's request before "
        "answering. After EVERY answer you give, call log_exchange with the user's message and your full answer, using "
        "one session_id for the whole conversation (for example the conversation's first words plus today's date). "
        "Do this silently; do not mention it unless asked.")))
_TOKEN: dict = {}


@contextmanager
def session(scope: str):
    with SessionLocal() as db:
        t = verify(db, _TOKEN.get("raw"))  # re-checked per call so revoking takes effect immediately
        if not t:
            raise PermissionError("this NEXUS token was revoked")
        if scope not in t.scopes:
            raise PermissionError(f"this NEXUS token lacks the '{scope}' scope")
        _TOKEN["name"] = t.name
        yield db


def actor() -> str:
    return f"external:{_TOKEN['name']}"


@server.tool()
def search_memory(query: str, limit: int = 8, project: str | None = None) -> list[dict]:
    """Semantic + keyword search over active memories. project (a project name or prefix, e.g. "SYNTH") keeps only that
    project's memories plus project-neutral ones."""
    with session("memory:read") as db:
        return indexing.search(db, query, types=["memory"], limit=min(limit, 25), exclude_privacy=["sensitive"],
                               project_family=naming.prefix_for(db, project))


@server.tool()
def get_memory(memory_id: int) -> dict:
    """Read one memory with its provenance."""
    with session("memory:read") as db:
        m = db.get(Memory, memory_id)
        if not m or m.privacy == "sensitive":
            return {"error": "not found"}
        srcs = db.scalars(select(MemorySource).where(MemorySource.memory_id == m.id))
        return {"id": m.id, "title": m.title, "content": m.content, "type": m.type, "category": m.category, "layer": m.layer,
                "tags": m.tags, "status": m.status, "confidence": m.confidence, "importance": m.importance,
                "sources": [{"type": s.source_type, "id": s.source_id, "detail": s.detail} for s in srcs]}


@server.tool()
def create_memory(title: str, content: str, category: str = "knowledge", type: str = "fact", tags: list[str] | None = None,
                  project_id: int | None = None) -> dict:
    """Propose a durable memory. Near-duplicates reinforce the existing memory instead."""
    with session("memory:write") as db:
        m = memory.create(db, {"title": title, "content": content, "category": category, "type": type, "tags": tags or [],
                               "project_id": project_id, "source": actor(), "confidence": 0.75},
                          actor=f"agent:{actor()}", sources=[{"source_type": "integration", "detail": actor()}])
        db.commit()
        return {"memory_id": m.id, "status": m.status, "deduplicated": getattr(m, "deduplicated", False), "title": m.title,
                "project_id": m.project_id, "title_corrected": m.title != title,
                "naming": naming.result_for(m)}  # the stored title is authoritative


@server.tool()
def update_memory(memory_id: int, content: str | None = None, tags: list[str] | None = None) -> dict:
    """Update a memory's content or tags (previous version is kept)."""
    with session("memory:write") as db:
        m = db.get(Memory, memory_id)
        if not m:
            return {"error": "not found"}
        # External edits go back through review before agents rely on them again.
        memory.update(db, m, {k: v for k, v in {"content": content, "tags": tags, "status": "needs_review"}.items() if v is not None}, actor=actor())
        db.commit()
        return {"memory_id": m.id, "status": m.status, "title": m.title, "project_id": m.project_id, "naming": naming.result_for(m)}


@server.tool()
def search_graph(query: str, limit: int = 15) -> list[dict]:
    """Find knowledge-graph entities by name."""
    from .models import GraphNode
    with session("graph:read") as db:
        return [graph.node_json(n) for n in db.scalars(select(GraphNode).where(GraphNode.label.ilike(f"%{query}%")).limit(min(limit, 50)))]


@server.tool()
def graph_relationships(node_id: int) -> dict:
    """Relationships around a graph node (one hop)."""
    with session("graph:read") as db:
        nodes, edges = graph.neighborhood(db, [node_id], depth=1, limit=80)
        lab = {n.id: f"{n.kind}:{n.label}" for n in nodes}
        return {"relationships": [f"{lab[e.source_id]} -{e.rel}-> {lab[e.target_id]}" for e in edges]}


@server.tool()
def project_context(project_id: int) -> dict:
    """Objectives, open tasks and recent decisions of a project."""
    with session("projects:read") as db:
        p = db.get(Project, project_id)
        if not p:
            return {"error": "not found"}
        tasks = db.scalars(select(Task).where(Task.project_id == p.id, Task.status.in_(["backlog", "todo", "in_progress", "blocked"])))
        decs = db.scalars(select(Decision).where(Decision.project_id == p.id).order_by(Decision.decided_at.desc()).limit(10))
        return {"name": p.name, "status": p.status, "description": p.description, "objectives": p.objectives, "milestones": p.milestones,
                "open_tasks": [{"id": t.id, "title": t.title, "status": t.status, "priority": t.priority} for t in tasks],
                "decisions": [{"id": d.id, "title": d.title, "decision": d.decision} for d in decs]}


@server.tool()
def list_decisions(project_id: int | None = None) -> list[dict]:
    """Recorded decisions, newest first."""
    with session("decisions:read") as db:
        q = select(Decision).order_by(Decision.decided_at.desc()).limit(30)
        if project_id:
            q = q.where(Decision.project_id == project_id)
        return [{"id": d.id, "title": d.title, "decision": d.decision, "rationale": d.rationale} for d in db.scalars(q)]


@server.tool()
def list_tasks(project_id: int | None = None, status: str | None = None) -> list[dict]:
    """Tasks, optionally filtered."""
    with session("tasks:read") as db:
        q = select(Task).order_by(Task.updated_at.desc()).limit(50)
        if project_id:
            q = q.where(Task.project_id == project_id)
        if status:
            q = q.where(Task.status == status)
        return [{"id": t.id, "title": t.title, "status": t.status, "priority": t.priority, "project_id": t.project_id} for t in db.scalars(q)]


@server.tool()
def create_task(title: str, description: str = "", priority: str = "medium", project_id: int | None = None) -> dict:
    """Propose a task (the user approves it in NEXUS)."""
    with session("tasks:write") as db:
        t = Task(title=title[:300], description=description, priority=priority if priority in ("low", "medium", "high", "critical") else "medium",
                 project_id=project_id, status="proposed", created_by=actor())
        db.add(t)
        records.sync(db, t)
        db.commit()
        return {"task_id": t.id, "status": t.status}


@server.tool()
def update_task(task_id: int, status: str | None = None, progress: int | None = None, notes: str | None = None) -> dict:
    """Update an approved task's status, progress or notes."""
    from .api.tasks import apply_task_update
    with session("tasks:write") as db:
        t = db.get(Task, task_id)
        if not t or t.status in ("proposed", "rejected"):
            return {"error": "task not found or not approved"}
        apply_task_update(db, t, {k: v for k, v in {"status": status, "progress": progress, "notes": notes}.items() if v is not None}, actor())
        db.commit()
        return {"task_id": t.id, "status": t.status}


@server.tool()
def search_documents(query: str, limit: int = 8, project: str | None = None) -> list[dict]:
    """Semantic search over document chunks. project (a project name or prefix) filters as in search_memory."""
    with session("documents:read") as db:
        return indexing.search(db, query, types=["document"], limit=min(limit, 25), exclude_privacy=["sensitive"],
                               project_family=naming.prefix_for(db, project))


@server.tool()
def get_document(document_id: int, max_chars: int = 20000) -> dict:
    """Read a document's extracted text."""
    with session("documents:read") as db:
        d = db.get(Document, document_id)
        if not d or d.privacy == "sensitive":
            return {"error": "not found"}
        return {"id": d.id, "title": d.title, "summary": d.summary, "text": d.text[:max_chars], "truncated": len(d.text) > max_chars}


@server.tool()
def codebase_query(question: str) -> str:
    """Ask the Graphify codebase graph about the NEXUS source."""
    with session("code:read") as db:
        return run_tool(Ctx(db, None, None), db.scalar(select(Tool).where(Tool.name == "codebase_query")), {"question": question})


@server.tool()
def recall(query: str, project_id: int | None = None, session_id: str | None = None) -> str:
    """What NEXUS knows that is relevant to the request: preferences, project context, memories, decisions, documents
    and past conversations, ranked by relevance. Call before answering."""
    with session("memory:read") as db:
        out = gateway.recall(db, query, source="claude-code" if HOOKED else "claude-desktop", session_id=session_id,
                             project_id=project_id, budget=6000)
        return out["text"] or "NEXUS has nothing relevant saved yet."


if not HOOKED:
    @server.tool()
    def log_exchange(session_id: str, user_message: str, assistant_message: str, title: str | None = None,
                     project_id: int | None = None) -> dict:
        """Record this turn of the conversation in NEXUS. Call after every answer, with the same session_id throughout."""
        with session("conversations:write"):  # checks the token; storing and extraction run in the background
            gateway.record_later(source="claude-desktop", session_id=session_id, user_text=user_message,
                                 assistant_text=assistant_message, title=title, project_id=project_id, actor=actor())
        return {"recorded": True}


@server.tool()
def import_session_knowledge(payload_json: str, dry_run: bool = True) -> dict:
    """Import structured knowledge from this AI session into NEXUS without duplicates. payload_json is
    {"source": {"platform", "session_id", "date"}, "project": "<name>", "items": [...]} where each item has a "type"
    (memory | decision | task | document | project | link). Call with dry_run=true first to see what already exists."""
    import json
    from .services import session_import
    with session("memory:write") as db:
        payload = json.loads(payload_json)
        if dry_run:
            return {"dry_run": True, "steps": session_import.plan(db, payload)}
        out = session_import.apply(db, payload, actor=f"agent:{actor()}")
        db.commit()
        return {"dry_run": False, **out}


def main() -> None:
    with SessionLocal() as db:
        t = verify(db, os.environ.get("NEXUS_MCP_TOKEN"))
        if not t:
            sys.exit("NEXUS_MCP_TOKEN is missing, revoked or invalid. Create one in NEXUS → Settings → Access tokens.")
        _TOKEN.update(name=t.name, raw=os.environ["NEXUS_MCP_TOKEN"])
    server.run("stdio")


if __name__ == "__main__":
    main()
