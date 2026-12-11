"""All NEXUS tables. Every user-facing record also gets a graph node (services/graph.py)
and a row in search_index (services/indexing.py), so search and graph stay uniform."""
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean, Computed, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from .config import settings
from .db import Base, now

J = JSONB


def created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=now, index=True)


def updated() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # bump = sign out every device
    created_at: Mapped[datetime] = created()


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(J)


class Provider(Base):
    __tablename__ = "providers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    kind: Mapped[str] = mapped_column(String(30))  # anthropic|openai|google|openai_compatible|ollama
    base_url: Mapped[str | None] = mapped_column(String(300))
    api_key_enc: Mapped[str | None] = mapped_column(Text)
    default_model: Mapped[str | None] = mapped_column(String(120))
    models: Mapped[list] = mapped_column(J, default=list)
    is_local: Mapped[bool] = mapped_column(Boolean, default=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(30), default="unverified")
    last_error: Mapped[str | None] = mapped_column(Text)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()


class Agent(Base):
    __tablename__ = "agents"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    role: Mapped[str] = mapped_column(String(120), default="")
    instructions: Mapped[str] = mapped_column(Text, default="")
    system_prompt: Mapped[str] = mapped_column(Text, default="")
    style: Mapped[str] = mapped_column(String(300), default="")
    reporting_format: Mapped[str] = mapped_column(String(30), default="structured", server_default="structured")
    provider_id: Mapped[int | None] = mapped_column(ForeignKey("providers.id", ondelete="SET NULL"))
    model: Mapped[str | None] = mapped_column(String(120))
    tools: Mapped[list] = mapped_column(J, default=list)
    permissions: Mapped[list] = mapped_column(J, default=list)
    project_ids: Mapped[list] = mapped_column(J, default=list)  # empty = all only for system agents; none for custom agents
    memory_layers: Mapped[list] = mapped_column(J, default=list)  # empty = all only for system agents; none for custom agents
    max_steps: Mapped[int] = mapped_column(Integer, default=6)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|paused
    lifecycle_state: Mapped[str] = mapped_column(String(20), default="active", server_default="active")
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    lifecycle_approved_version: Mapped[int | None] = mapped_column(Integer)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    config: Mapped[dict] = mapped_column(J, default=dict)
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    parent_run_id: Mapped[int | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"))
    retry_of_run_id: Mapped[int | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"), index=True)
    retry_evidence: Mapped[str | None] = mapped_column(Text)
    execution_mode: Mapped[str] = mapped_column(String(20), default="production", server_default="production")
    conversation_id: Mapped[int | None] = mapped_column(ForeignKey("conversations.id", ondelete="SET NULL"))
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"))
    input: Mapped[str] = mapped_column(Text)
    output: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="queued", index=True)
    lease_owner: Mapped[str | None] = mapped_column(String(80), index=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=900, server_default="900")
    depth: Mapped[int] = mapped_column(Integer, default=0)
    steps: Mapped[list] = mapped_column(J, default=list)
    context: Mapped[dict] = mapped_column(J, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    provider_name: Mapped[str | None] = mapped_column(String(100))
    model: Mapped[str | None] = mapped_column(String(120))
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()


class ModelAttempt(Base):
    """One durable provider call made while executing an agent run.

    Completion is not verification: attempts begin as `unverified` and only a separate,
    evidence-bearing verifier may later change that state.
    """
    __tablename__ = "model_attempts"
    __table_args__ = (UniqueConstraint("run_id", "call_index", name="uq_model_attempt_run_call"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True)
    call_index: Mapped[int] = mapped_column(Integer)
    provider_id: Mapped[int | None] = mapped_column(ForeignKey("providers.id", ondelete="SET NULL"))
    provider_name: Mapped[str] = mapped_column(String(100))
    model: Mapped[str] = mapped_column(String(120))
    lane: Mapped[str | None] = mapped_column(String(20))
    route_reason: Mapped[str | None] = mapped_column(Text)
    config_fingerprint: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(30), default="started", index=True)
    failure_category: Mapped[str | None] = mapped_column(String(40))
    failure_reason: Mapped[str | None] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified", index=True)
    verification_evidence: Mapped[str | None] = mapped_column(Text)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="active")  # planning|active|paused|done|archived
    objectives: Mapped[list] = mapped_column(J, default=list)
    milestones: Mapped[list] = mapped_column(J, default=list)  # [{title, due, done}]
    notes: Mapped[str] = mapped_column(Text, default="")
    naming_prefix: Mapped[str | None] = mapped_column(String(60))  # titles of this project's records start "<prefix> | "
    color: Mapped[str | None] = mapped_column(String(7))  # "#rrggbb", assigned on creation (services/colors.py)
    retired_prefixes: Mapped[list] = mapped_column(J, default=list, server_default="[]")  # earlier prefixes: still stripped from titles
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="todo", index=True)  # proposed|backlog|todo|in_progress|blocked|done|cancelled|rejected
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), index=True)
    assigned_agent_id: Mapped[int | None] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    depends_on: Mapped[list] = mapped_column(J, default=list)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    context: Mapped[str] = mapped_column(Text, default="")
    criteria: Mapped[str] = mapped_column(Text, default="", server_default="")  # what "done" means
    created_by: Mapped[str] = mapped_column(String(100), default="user")
    history: Mapped[list] = mapped_column(J, default=list)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()


class TaskVerification(Base):
    """Human or system evidence that a task's current acceptance criteria were checked."""
    __tablename__ = "task_verifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"), index=True)
    verifier_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    outcome: Mapped[str] = mapped_column(String(20), index=True)  # passed|failed
    evidence: Mapped[str] = mapped_column(Text)
    criteria_snapshot: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = created()
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Decision(Base):
    __tablename__ = "decisions"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    decision: Mapped[str] = mapped_column(Text)
    context: Mapped[str] = mapped_column(Text, default="")
    alternatives: Mapped[list] = mapped_column(J, default=list)
    rationale: Mapped[str] = mapped_column(Text, default="")
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), index=True)
    agent_ids: Mapped[list] = mapped_column(J, default=list)
    source: Mapped[str] = mapped_column(String(300), default="user")
    outcome: Mapped[str] = mapped_column(Text, default="")
    consequences: Mapped[str] = mapped_column(Text, default="")
    follow_up: Mapped[str] = mapped_column(Text, default="")
    risks: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(20), default="active", server_default="active")  # proposed|active|superseded|reversed
    review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    history: Mapped[list] = mapped_column(J, default=list, server_default="[]")  # earlier versions, never overwritten silently
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()


class Memory(Base):
    __tablename__ = "memories"
    id: Mapped[int] = mapped_column(primary_key=True)
    layer: Mapped[str] = mapped_column(String(20), default="semantic", index=True)  # episodic|semantic|procedural|project
    type: Mapped[str] = mapped_column(String(40), default="fact")
    category: Mapped[str] = mapped_column(String(60), default="knowledge", index=True)  # free-form, user-extensible
    title: Mapped[str] = mapped_column(String(300))
    content: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(300), default="user")
    tags: Mapped[list] = mapped_column(J, default=list)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), index=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    privacy: Mapped[str] = mapped_column(String(20), default="internal")  # public|internal|sensitive
    importance: Mapped[int] = mapped_column(Integer, default=3)  # 1..5
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)  # active|proposed|needs_review|archived
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")  # owner confirmed it is true
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str] = mapped_column(String(100), default="user")
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()


class MemoryVersion(Base):
    __tablename__ = "memory_versions"
    id: Mapped[int] = mapped_column(primary_key=True)
    memory_id: Mapped[int] = mapped_column(ForeignKey("memories.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    content: Mapped[str] = mapped_column(Text)
    changed_by: Mapped[str] = mapped_column(String(100))
    changed_at: Mapped[datetime] = created()


class MemorySource(Base):
    __tablename__ = "memory_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    memory_id: Mapped[int] = mapped_column(ForeignKey("memories.id", ondelete="CASCADE"), index=True)
    source_type: Mapped[str] = mapped_column(String(30))  # user|conversation|document|project|agent|task|event|integration
    source_id: Mapped[int | None] = mapped_column(Integer)
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = created()


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    filename: Mapped[str] = mapped_column(String(300))
    mime: Mapped[str] = mapped_column(String(120), default="")
    size: Mapped[int] = mapped_column(Integer, default=0)
    path: Mapped[str | None] = mapped_column(String(500))
    category: Mapped[str] = mapped_column(String(80), default="general")
    tags: Mapped[list] = mapped_column(J, default=list)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), index=True)
    privacy: Mapped[str] = mapped_column(String(20), default="internal")
    allow_ai: Mapped[bool] = mapped_column(Boolean, default=False)  # may be sent to external AI providers
    source: Mapped[str] = mapped_column(String(200), default="upload")
    text: Mapped[str] = mapped_column(Text, default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="processing")  # processing|ready|failed
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()


class SearchIndex(Base):
    """Chunks + embeddings for every searchable record (document chunks included)."""
    __tablename__ = "search_index"
    id: Mapped[int] = mapped_column(primary_key=True)
    ref_type: Mapped[str] = mapped_column(String(30))
    ref_id: Mapped[int] = mapped_column(Integer)
    chunk: Mapped[int] = mapped_column(Integer, default=0)
    project_id: Mapped[int | None] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(300))
    content: Mapped[str] = mapped_column(Text)
    privacy: Mapped[str] = mapped_column(String(20), default="internal")
    tsv: Mapped[Any] = mapped_column(
        TSVECTOR, Computed("to_tsvector('english', coalesce(title,'') || ' ' || coalesce(content,''))", persisted=True)
    )
    embedding: Mapped[Any] = mapped_column(Vector(settings.embedding_dim), nullable=True)
    updated_at: Mapped[datetime] = updated()
    __table_args__ = (
        UniqueConstraint("ref_type", "ref_id", "chunk"),
        Index("ix_search_tsv", "tsv", postgresql_using="gin"),
        Index("ix_search_embedding", "embedding", postgresql_using="hnsw",
              postgresql_ops={"embedding": "vector_cosine_ops"}),
    )


class GraphNode(Base):
    __tablename__ = "graph_nodes"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)
    label: Mapped[str] = mapped_column(String(300))
    ref_type: Mapped[str | None] = mapped_column(String(30))
    ref_id: Mapped[int | None] = mapped_column(Integer)
    props: Mapped[dict] = mapped_column(J, default=dict)
    created_at: Mapped[datetime] = created()
    __table_args__ = (UniqueConstraint("ref_type", "ref_id"), Index("ix_graph_label", "kind", "label"))


class GraphEdge(Base):
    __tablename__ = "graph_edges"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("graph_nodes.id", ondelete="CASCADE"), index=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("graph_nodes.id", ondelete="CASCADE"), index=True)
    rel: Mapped[str] = mapped_column(String(40))
    props: Mapped[dict] = mapped_column(J, default=dict)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = created()
    __table_args__ = (UniqueConstraint("source_id", "target_id", "rel"),)


class Conversation(Base):
    """A session with NEXUS. Messages are working memory; retain=False conversations are purgeable."""
    __tablename__ = "conversations"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300), default="New session")
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"))
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"))
    retain: Mapped[bool] = mapped_column(Boolean, default=True)
    external_id: Mapped[str | None] = mapped_column(String(200), unique=True)  # e.g. claude-code:<session id> (gateway)
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"))
    turn_id: Mapped[str | None] = mapped_column(String(100), index=True)  # gateway: the client's prompt id for this turn
    created_at: Mapped[datetime] = created()


class Integration(Base):
    __tablename__ = "integrations"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))  # github|slack|notion|google|email|files
    name: Mapped[str] = mapped_column(String(120))
    config: Mapped[dict] = mapped_column(J, default=dict)
    credentials_enc: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="disconnected")
    last_error: Mapped[str | None] = mapped_column(Text)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()


class McpServer(Base):
    __tablename__ = "mcp_servers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    transport: Mapped[str] = mapped_column(String(20))  # stdio|http
    command: Mapped[str | None] = mapped_column(String(300))
    args: Mapped[list] = mapped_column(J, default=list)
    url: Mapped[str | None] = mapped_column(String(500))
    env_enc: Mapped[str | None] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="untested")
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()


class Tool(Base):
    __tablename__ = "tools"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text)
    schema: Mapped[dict] = mapped_column(J, default=dict)
    provider: Mapped[str] = mapped_column(String(60), default="builtin")  # builtin|mcp:<id>
    permission: Mapped[str] = mapped_column(String(40))
    consequential: Mapped[bool] = mapped_column(Boolean, default=False)  # needs user approval
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="available")
    config: Mapped[dict] = mapped_column(J, default=dict)


class ToolExecution(Base):
    __tablename__ = "tool_executions"
    id: Mapped[int] = mapped_column(primary_key=True)
    tool_name: Mapped[str] = mapped_column(String(120), index=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"))
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"))
    args: Mapped[dict] = mapped_column(J, default=dict)
    result: Mapped[Any] = mapped_column(J, nullable=True)
    status: Mapped[str] = mapped_column(String(20))  # ok|error|denied|pending_approval
    error: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = created()


class Workflow(Base):
    __tablename__ = "workflows"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    trigger: Mapped[dict] = mapped_column(J, default=dict)  # {type: manual|schedule|event, every_minutes, event}
    conditions: Mapped[list] = mapped_column(J, default=list)  # [{field, op, value}]
    actions: Mapped[list] = mapped_column(J, default=list)  # [{type, params, requires_approval}]
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflows.id", ondelete="CASCADE"), index=True)
    workflow_revision: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30), default="running")  # running|waiting_approval|completed|failed|skipped
    trigger_payload: Mapped[dict] = mapped_column(J, default=dict)
    trigger_payload_enc: Mapped[str | None] = mapped_column(Text)
    next_action: Mapped[int] = mapped_column(Integer, default=0)
    log: Mapped[list] = mapped_column(J, default=list)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = created()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))  # tool_call|workflow_action
    title: Mapped[str] = mapped_column(String(300))
    payload: Mapped[dict] = mapped_column(J, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    requested_by: Mapped[str] = mapped_column(String(100))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"))
    workflow_run_id: Mapped[int | None] = mapped_column(ForeignKey("workflow_runs.id", ondelete="SET NULL"))
    result: Mapped[Any] = mapped_column(J, nullable=True)
    created_at: Mapped[datetime] = created()
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    binding_enc: Mapped[str | None] = mapped_column(Text)
    decided_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    dispatch_state: Mapped[str | None] = mapped_column(String(24))
    dispatch_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dispatch_finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ActivityEvent(Base):
    __tablename__ = "activity_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(60), index=True)  # e.g. memory.created
    summary: Mapped[str] = mapped_column(Text)
    entity_type: Mapped[str | None] = mapped_column(String(30))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    actor: Mapped[str] = mapped_column(String(100), default="user")
    level: Mapped[str] = mapped_column(String(10), default="info")  # info|warn|error
    data: Mapped[dict] = mapped_column(J, default=dict)
    created_at: Mapped[datetime] = created()


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str | None] = mapped_column(String(300))
    level: Mapped[str] = mapped_column(String(10), default="info")
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = created()


class ApiToken(Base):
    """Scoped token for external agents (MCP server). Only a SHA-256 hash is stored."""
    __tablename__ = "api_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    prefix: Mapped[str] = mapped_column(String(12))
    scopes: Mapped[list] = mapped_column(J, default=list)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = created()


class ActionState(Base):
    """Dismissed or snoozed Action Centre items and recommendations, keyed by a stable item key."""
    __tablename__ = "action_states"
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    state: Mapped[str] = mapped_column(String(20))  # dismissed|snoozed|accepted
    until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = updated()


class PushSubscription(Base):
    """A device that receives NEXUS notifications through Web Push (e.g. NEXUS installed on an iPhone Home Screen)."""
    __tablename__ = "push_subscriptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    endpoint: Mapped[str] = mapped_column(Text, unique=True)
    keys: Mapped[dict] = mapped_column(J, default=dict)  # p256dh + auth, from the browser
    device: Mapped[str] = mapped_column(String(200), default="")
    failures: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_ok_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()


from .services import colors as _colors, naming as _naming  # noqa: E402,F401  register the title-prefix and colour hooks on every Session
