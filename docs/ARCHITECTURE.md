# NEXUS architecture

## Overview

```
React 19 + Vite + Tailwind 4 (frontend/src)
  │  REST /api/*  +  WebSocket /api/ws (activity + run events)
FastAPI (backend/nexus)
  ├─ api/          thin domain routers: auth, memory, projects, tasks, decisions, documents, search, graph,
  │                ai (sessions), agents, workflows+approvals, connectors (providers, integrations, MCP, tools),
  │                insights, tokens, system (status, dashboard, Graphify, export), activity, notifications, settings
  ├─ services/     records (graph mirror + index), indexing (hybrid search), embeddings, graph, memory,
  │                extraction, context (assembly), providers (model adapters + routing), tools (registry +
  │                permission-checked execution), agents (runner + delegation), workflows (engine + scheduler),
  │                integrations, mcp_client, documents, graphify (codebase graph bridge), seed, settings_svc
  ├─ events.py     activity log + notifications + post-commit fan-out to WebSockets and the workflow engine
  ├─ security.py   scrypt passwords, HMAC session tokens, Fernet credential encryption, redaction, rate limits
  └─ mcp_server.py NEXUS exposed to external agents over MCP (stdio), scoped by access tokens
PostgreSQL 17 + pgvector (docker compose, port 5433)
Ollama (local chat models + nomic-embed-text embeddings), optional cloud providers
Graphify (graphify-out/graph.json): development-time codebase graph
```

## Database (Alembic migrations in `backend/migrations`)

| Area | Tables |
|---|---|
| Identity and configuration | `users`, `settings` (JSON groups), `api_tokens` (SHA-256 hashes plus scopes) |
| AI | `providers` (encrypted keys), `agents` (instructions, model, tools, permissions, project and memory scope), `agent_runs` (steps, context, tokens, parent/depth), `tools`, `tool_executions` |
| Knowledge | `memories` (layer, type, category, privacy, importance, confidence, status, pinned, expiry), `memory_versions`, `memory_sources` (provenance) |
| Work | `projects` (objectives, milestones), `tasks` (status, priority, dependencies, subtasks, history), `decisions` (alternatives, rationale, consequences, outcome) |
| Content | `documents` (extracted text, summary, privacy, `allow_ai`), `conversations`, `messages` |
| Retrieval | `search_index`: one row per record chunk with a generated `tsvector` (GIN) and a `vector(768)` (HNSW cosine). Document chunks live here. |
| Graph | `graph_nodes` (record nodes keyed by `(ref_type, ref_id)` plus free entities: concept, topic, organisation, person…), `graph_edges` (typed, extensible relationships with confidence and author) |
| Integrations and automation | `integrations` (encrypted credentials), `mcp_servers`, `workflows`, `workflow_runs`, `approvals` |
| Audit | `activity_events`, `notifications` |

Every user-facing record goes through `records.sync()`: it upserts a graph node, maintains `BELONGS_TO` /
`DECIDED_IN` / `ASSIGNED_TO` / `DEPENDS_ON` / `TAGGED_WITH` edges, and re-indexes the text with redaction.

## Memory system

- **Layers:** working memory (the current session's messages, never indexed when a session is not retained),
  episodic (runs, completed tasks, calendar events; written automatically), semantic (facts, preferences,
  knowledge), procedural (instructions, workflows), project (project-scoped context), and graph memory (edges).
- **Categories** are free-form (defaults: personal, projects, technical, research, decisions, preferences, work,
  development, conversations, tasks, knowledge) and filterable.
- **Provenance:** every memory has `memory_sources` rows and `DERIVED_FROM` edges to the record it came from.
- **User-controlled persistence:** agent and extracted writes are `proposed` until approved. Conversations become
  durable only via *Remember* or extraction.
- **Duplicate detection:** before a non-user write, `memory.find_similar()` checks cosine similarity against live
  memories. At or above `memory.duplicate_threshold` (0.92) the existing memory is *reinforced* (adds a source,
  raises confidence, merges tags) instead of being duplicated. User writes get a `possible_duplicates` warning,
  and the editor checks while you type.
- **Automatic extraction** (`services/extraction.py`): after each completed top-level agent run (setting
  `memory.auto_extract`), and on demand for documents and sessions, the routed model returns at most 5 durable
  facts as JSON. A quality floor and the redaction filter apply, each fact is deduplicated, and the results are
  queued for review.
- **Consolidation:** duplicates, conflicts (same subject, different content), outdated and unconfirmed memories.
  Merge archives one copy with a `SUPERSEDES` edge; conflicts are flagged `needs_review` with `CONFLICTS_WITH`.
  Nothing is deleted automatically.

## Retrieval and context assembly

`indexing.search()` combines pgvector cosine (top candidates above `min_similarity`, kept only within
`similarity_window` of the best non-conversation match), Postgres full-text (`websearch_to_tsquery`, `ts_rank_cd`),
recency decay, memory importance and pins. Conversations are down-weighted. Results are one hit per record,
using its best chunk.

`context.assemble()` (before every run) collects standing preferences and instructions, ranked hits filtered by
the agent's permissions, project scope and memory layers, the active project's objectives, open tasks and
decisions, and one hop of graph relationships around the top hits. Sensitive memories are excluded for
external providers, documents without `allow_ai` are withheld from them, and the active conversation is
excluded. The result is rendered within `max_context_chars`. *Preview context* in Intelligence shows exactly this
package.

## Agents and orchestration

`agents.execute()` runs: route provider and model, assemble context, then loop the model with permitted tools
(at most `max_steps`, `max_tool_calls_per_run`, with a cancellation check between steps), then finish. Every step
is stored and pushed over WebSocket. `delegate_to_agent` runs a child agent synchronously with
`max_delegation_depth` (2) and `max_delegations_per_run` (4); an agent cannot delegate to itself. Completed
top-level runs record an episodic memory and trigger extraction.

Tools are registered in the `tools` table (built-ins plus discovered MCP tools). `tools.execute()` checks that
the tool is enabled, that the agent has it, and that the agent has the permission. Consequential tools create an
`approval` instead of running; the user (optionally after a Security Agent review) approves or rejects it.

Agents: Orchestrator, Research, Memory, Coding (`codebase_query` via Graphify), Planning, Data, Integration,
Project, Analyst, Execution, Security. Code-defined agents stay in sync with `seed.py` until a user edits them.

## Model providers

Adapters: Anthropic (official SDK, explicit base URL and key, server-side refusal fallbacks on supported models,
thinking blocks replayed unchanged), OpenAI and OpenAI-compatible including Ollama (Chat Completions with tool
calls), and Google Gemini (REST with thought-signature replay). Retries with backoff on 429/5xx. Routing order:
the agent's own model, then the routing provider's fast or complex model by request size and intent, then the
provider default.

## Workflows

Triggers: manual, schedule (`every_minutes`, 30s scheduler tick), or event (exact or `prefix.*`). Conditions use
`equals`, `not_equals`, `contains` and `exists` on event fields. Actions: `create_task`, `create_memory`,
`run_agent`, `notify`, `run_tool`, `sync_integration`, `update_project`, `update_graphify`, with `{{field}}`
templating. Actions that are `requires_approval`, or that use consequential tools, pause the run until approved.
Events caused by workflows never trigger workflows. The scheduler also sends task-deadline notifications.

## Security

Owner account (scrypt) with HMAC-signed bearer tokens keyed by the secret and the password hash (a password change signs out every other session). The WebSocket receives its token as the first message, never in the URL (URLs land in access logs). A random secret is generated into `.env` on first start. Rate limits on setup and
login. Credentials (provider keys, integration secrets, MCP env) are Fernet-encrypted with a key derived from
`NEXUS_SECRET_KEY` and only returned masked. A redaction filter (API key formats, JWTs, private keys,
`password=`-style pairs) runs before memory, indexing, activity and tool logs. Uploads are allowlisted by
extension, size-limited and stored under random names. `fetch_url` blocks private and loopback addresses and needs
approval. MCP servers start disabled, are contacted only when tested, and run with the SDK's minimal environment (never NEXUS's own secrets). Memory extraction always uses the provider of the run it reads, so local-only runs stay local. External agents use scoped tokens
(hash stored, re-checked on every MCP call so revocation is immediate; external edits return to review).

## Integrations

Integrations are marked connected only after a real verification call: GitHub (`/user`; sync repos and open
issues into documents), Notion (`/users/me`; sync pages), Google Drive (export Google Docs), Google Calendar
(upcoming events become episodic memories), Slack (`auth.test`, verify only), IMAP email (login, verify only),
and local files (import from `NEXUS_FILES_ROOTS`). Google uses a pasted OAuth access token that expires after
about an hour; a full OAuth client flow is not implemented.

## Testing

- Backend: 60 pytest tests against a real Postgres/pgvector database (`nexus_test`), with the real Alembic
  migration, deterministic hash embeddings and a scripted fake LLM. They cover auth, security helpers, memory
  CRUD/versions/provenance/redaction, hybrid search, dedupe and reinforcement, extraction, consolidation,
  bulk actions, linking, graph and path queries, projects and tasks, agent tool loop, permissions, approvals,
  delegation limits, cancellation, privacy filtering, documents, providers, integrations, MCP servers and scopes,
  workflows (events, conditions, approval gates, project updates), insights, the Graphify bridge, settings and
  the dashboard.
- Frontend: Vitest (markdown escaping and citations, helpers, shared components) plus `tsc -b`.
- Manual end-to-end checks in the browser on real data: ask NEXUS, then context retrieval, tool use, a cited
  answer, extraction and a proposed memory in the review queue; Graphify update from the UI (789 → 1962 entities).

## Known limitations

- Local 7B models are slow (roughly 20–60 s per run with tools) and sometimes make unnecessary delegations. A
  stronger cloud model improves quality.
- Delegated child runs execute synchronously inside the parent's worker thread; the pool runs 4 concurrent runs.
- Rate limiting and the realtime bus are in-process (single worker). Use Redis for multi-worker deployments.
- Slack and IMAP are verify-only; Google needs a manually supplied short-lived access token.
- OCR for scanned PDFs is not included.
- Graphify git hooks only fire on git operations; uncommitted edits need *Update now* (the UI flags them as stale).
