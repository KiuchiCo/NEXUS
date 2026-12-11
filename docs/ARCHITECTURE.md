# NEXUS architecture

## Overview

```
React 19 + Vite + Tailwind 4 (frontend/src)
  │  REST /api/*  +  WebSocket /api/ws (activity + run events)
FastAPI (backend/nexus)
  ├─ api/          thin domain routers: auth, memory, projects, tasks, decisions, documents, search, graph,
  │                ai (sessions), agents, workflows+approvals, connectors (providers, integrations, MCP, tools),
  │                insights, hub (intelligence overview, Action Centre, briefings, resume, planner), tokens,
  │                system (status, diagnostics, dashboard, Graphify, export), activity, notifications, settings
  ├─ services/     records (graph mirror + index), indexing (hybrid search), embeddings, graph, memory,
  │                extraction, context (assembly), providers (model adapters + routing), tools (registry +
  │                permission-checked execution), agents (runner + delegation), workflows (engine + scheduler),
  │                integrations, mcp_client, documents, graphify (codebase graph bridge), seed, settings_svc,
  │                intelligence (Action Centre, project health, briefings, continuation records, planner,
  │                task breakdown, decision analysis, document tasks, workflow drafts)
  ├─ events.py     activity log + notifications + post-commit fan-out to WebSockets and the workflow engine
  ├─ security.py   scrypt passwords, HMAC session tokens, Fernet credential encryption, redaction, rate limits
  ├─ mcp_server.py NEXUS exposed to external agents over MCP (stdio), scoped by access tokens
  └─ gateway       services/gateway.py + api/gateway.py: Claude (Code, desktop, Cowork) recalls NEXUS context before
                   answering and records every exchange; Claude Code via hooks (scripts/claude_nexus_hook.py)
PostgreSQL 17 + pgvector (docker compose, port 5433)
Ollama (local chat models + nomic-embed-text embeddings), optional cloud providers
Graphify (graphify-out/graph.json): development-time codebase graph
```

## Database (Alembic migrations in `backend/migrations`)

| Area | Tables |
|---|---|
| Identity and configuration | `users`, `settings` (JSON groups), `api_tokens` (SHA-256 hashes plus scopes), `action_states` (dismissed / snoozed Action Centre items and recommendations, keyed by a stable item key) |
| AI | `providers` (encrypted keys), `agents` (instructions, model, tools, permissions, project and memory scope), `agent_runs` (steps, context, tokens, parent/depth), `tools`, `tool_executions` |
| Knowledge | `memories` (layer, type, category, privacy, importance, confidence, status, pinned, verified, expiry), `memory_versions`, `memory_sources` (provenance) |
| Work | `projects` (objectives, milestones), `tasks` (status, priority, dependencies, subtasks, completion criteria, history), `decisions` (status, review date, alternatives, rationale, risks, consequences, outcome, version history) |
| Content | `documents` (extracted text, summary, privacy, `allow_ai`), `conversations`, `messages` |
| Retrieval | `search_index`: one row per record chunk with a generated `tsvector` (GIN) and a `vector(768)` (HNSW cosine). Document chunks live here. |
| Graph | `graph_nodes` (record nodes keyed by `(ref_type, ref_id)` plus free entities: concept, topic, organisation, person…), `graph_edges` (typed, extensible relationships with confidence and author) |
| Integrations and automation | `integrations` (encrypted credentials), `mcp_servers`, `workflows`, `workflow_runs`, `approvals` |
| Audit | `activity_events`, `notifications` |

Migration `edfcd69a3dfb` (intelligence hub) is additive: new columns carry server defaults and existing rows keep
their data. Rolling back drops only the new columns and `action_states`.

Every user-facing record goes through `records.sync()`: it upserts a graph node, maintains `BELONGS_TO` /
`DECIDED_IN` / `ASSIGNED_TO` / `DEPENDS_ON` / `TAGGED_WITH` edges, and re-indexes the text with redaction.

## Memory system

J.A.R.V.I.S. is the user-facing assistant and orchestrator. NEXUS is its underlying intelligence core; this naming
does not introduce a second memory store or change storage ownership.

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
- **Project naming policy:** each project owns its title prefix (`projects.naming_prefix`; empty = no prefix) and
  keeps the ones it retired (`retired_prefixes`). A `before_flush` hook in `services/naming.py` enforces it for
  memories, tasks, decisions, documents and conversations on every write path (API, MCP, gateway, session import,
  workflows). A record with a `project_id` gets exactly that project's prefix; any other leading prefix (another
  project's, a retired one, a legacy form such as `AVEN: `, or a stack like `AVEN. | SYNTH | x`) is removed. A record
  with no project whose title starts with one project's prefix is filed under it. Nothing is inferred from words or
  descriptions and no project name is hardcoded. Callers see the result: the response carries the stored title, MCP
  `create_memory` adds `title_corrected`, `POST /api/projects/naming/check` previews a title (issues: stacked,
  duplicate, cross-project, format, empty), and each contamination fix is a `naming.corrected` event (and the graph
  node and search index are resynced). Prefixes are validated on save (no `|`, brackets or trailing colon, 60
  characters, unique across active and retired prefixes).
  **Changing a prefix** (`PATCH /api/projects/{id}`) never rewrites records: the old prefix is retired (so it is still
  stripped, never stacked) and the response says how many titles are stale. `GET /api/projects/{id}/naming` previews
  them; `POST …/naming/repair` with `approve: true` and an explicit record list retitles only those, keeps the previous
  title (memory version or `history`), logs `naming.repaired`, resyncs graph and search and reads each title back.
  Every record returned by REST carries `naming` {corrected, original_title, corrected_title, project_id, reason,
  reasons}; MCP `create_memory`/`update_memory` and session-import steps return the same object, and import previews
  add `naming_preview`. `GET …/naming` also lists `graph_stale` (graph label or search title differing from the record)
  and `POST …/naming/resync` (approve=true, explicit records) refreshes only those; nodes and records are never deleted.
  The repair endpoints need the owner's session (API tokens get 401) and act only on records of the project in the URL.

## Retrieval and context assembly

`indexing.search()` combines pgvector cosine (top candidates above `min_similarity`, kept only within
`similarity_window` of the best non-conversation match), Postgres full-text (`websearch_to_tsquery`, `ts_rank_cd`),
recency decay, memory importance and pins. Conversations are down-weighted. Results are one hit per record,
using its best chunk. With `prefer_project_id` (passed by `context.assemble()` and so by the Claude gateway's recall)
the requested project's records score ×1.2 and other projects' ×0.5, judged by title prefix, else `project_id`;
`project_family` (the MCP `search_memory` / `search_documents` `project` argument) keeps only that project's records
plus neutral ones.

`context.assemble()` (before every run) collects standing preferences and instructions, ranked hits filtered by
the agent's permissions, project scope and memory layers, the active project's objectives, open tasks and
decisions, and one hop of graph relationships around the top hits. Sensitive memories are excluded for
external providers, documents without `allow_ai` are withheld from them, and the active conversation is
excluded. Superseded and reversed decisions are left out, preferences past their expiry are skipped, and the
project's latest continuation record (see below) is included. The result is rendered within `max_context_chars`.
*Preview context* in Intelligence shows exactly this package, and every run stores it: the run page lists the
records the agent saw, the scores, the preferences, the graph links and how many items were withheld and why.

## Intelligence hub (`services/intelligence.py`, `api/hub.py`)

The rule throughout: facts are computed from stored records; a model only writes prose on top of them, and every
narrative is returned (and saved) together with the facts it was given.

- **Action Centre** (`actions()`): pending approvals, review queues, overdue and soon-due tasks, tasks waiting on
  unfinished dependencies *when they are started or due within 7 days* (a plan's normal sequence is not a
  blocker), failed top-level runs, finished agent work on a task that still needs your review, failed workflow
  runs, failing integrations and providers, decisions due for review or still proposed. One item per task (its
  reasons are merged), ranked by a priority that adds task priority. Dismiss and snooze are stored in
  `action_states`; recommendations (`/intelligence/insights`) use the same table with a key derived from their
  wording, so a dismissed one returns only when its numbers change.
- **Project health** (`project_health()`): a status (`on_track`, `at_risk`, `off_track`, `not_started`) plus the
  signals that produced it: progress, overdue tasks, blockers, milestones past due, days since the last change.
  Off track means 3+ overdue tasks or a missed milestone; at risk means anything overdue or blocked, or no change
  for 3 weeks.
- **Briefings** (daily, weekly, project) and **Resume work** (a continuation record for a project or a session):
  `gather()` builds the fact sheet with `[type#id]` citations; the Planning or Project agent's provider writes the
  narrative. If no model is reachable the facts are returned alone with the reason. Saved briefings and
  continuation records are documents (`category` `briefing` / `continuation`), so they are searchable, linkable and
  retrieved as context.
- **Planner**: objective + constraints + existing tasks + relevant knowledge → a JSON plan (≤5 phases, ≤20 tasks,
  dependencies by title, suggested agents, completion criteria) that is validated, stripped of tasks the project
  already has, and shown for editing. Nothing is created until the user applies it.
- **Task breakdown**, **document action items**: suggested tasks are created as `proposed` (and subtasks never
  inherit a due date that has passed). **Decision analysis** compares the decision with related decisions,
  memories and documents and says what is missing. **Workflow drafts** from plain words are validated against the
  real events, actions, operators and event fields, and arrive switched off.
- **Agents on tasks**: `POST /tasks/{id}/run` hands the task to an agent with objective, criteria, context and
  constraints, refuses while dependencies are unfinished, and never marks the task done; the run is recorded in
  the task history and the Action Centre asks the owner to review it.

## Agents and orchestration

`agents.execute()` runs: route provider and model, assemble context, then loop the model with permitted tools
(at most `max_steps`, `max_tool_calls_per_run`, with a cancellation check between steps), then finish. Every step
is stored and pushed over WebSocket. `delegate_to_agent` runs a child agent synchronously with
`max_delegation_depth` (2) and `max_delegations_per_run` (4); an agent cannot delegate to itself. Completed
top-level runs record an episodic memory and trigger extraction.

Custom agents follow a versioned lifecycle: proposed → configured → policy-validated → isolated smoke-tested →
approved → active. New registrations are paused with no tools, permissions, project scopes or memory layers. The smoke
test is provider-backed but receives no user context and no production tools; its run does not write episodic memory
or trigger extraction. Approval is bound to the configuration version. Editing an active or approved agent pauses it,
increments its version and clears the approval. This is a minimal runtime gate, not a substitute for the broader
capability, security and reliability evaluation still required for production readiness.
Lifecycle endpoints require an authenticated NEXUS user. The current single-owner authentication model has no separate
administrator role, so multi-user role-based approval is still a deployment prerequisite.

Conversations retain an optional active `agent_id`. The Intelligence workspace can switch that identity and return to
J.A.R.V.I.S.; each change is validated against the active registry and recorded as an `agent.handover` activity event.
Prior messages and runs keep their own author identity. This is a text-interface handover; it does not claim voice
summoning or transition animations.

Tools are registered in the `tools` table (built-ins plus discovered MCP tools). `tools.execute()` checks that
the tool is enabled, that the agent has it, and that the agent has the permission. Consequential tools create an
`approval` instead of running; the user (optionally after a S.E.N.T.R.Y. security review) approves or rejects it.

Primary roster: J.A.R.V.I.S. (`orchestrator`), E.D.I.T.H. (`research`), K.A.R.E.N. (`coding`, `codebase_query` via
Graphify), F.R.I.D.A.Y. (`planning`), D.U.M-E. (`execution`), S.E.N.T.R.Y. (`security`), V.I.S.I.O.N. (`analyst`)
and U.L.T.R.O.N. (`data`). Memory, integration and project agents remain supporting specialists. The internal slugs
stay stable so persisted agent runs retain their existing references. Code-defined agents stay in sync with `seed.py`
until a user edits them.

## Model providers

Adapters: Anthropic (official SDK, explicit base URL and key, server-side refusal fallbacks on supported models,
thinking blocks replayed unchanged), OpenAI and OpenAI-compatible including Ollama (Chat Completions with tool
calls), and Google Gemini (REST with thought-signature replay). Retries with backoff on 429/5xx. Routing order:
the agent's own model, then a deterministic easy/standard/hard assessment, then the configured lane or provider
default. The assessment records a score, evidence factors, reason and heuristic confidence in the run context and
context preview. The easy lane can fall back to the legacy fast model; standard and hard lanes fall back to the
provider default. Provider model IDs remain configurable; automatic verified-reasoning retries, durable escalation
history and cost budgets remain migration work.

## Workflows

Triggers: manual, schedule (`every_minutes`, 30s scheduler tick), or event (exact or `prefix.*`). Conditions use
`equals`, `not_equals`, `contains` and `exists` on event fields. Actions: `create_task`, `create_memory`,
`run_agent`, `notify`, `run_tool`, `sync_integration`, `update_project`, `update_graphify`, with `{{field}}`
templating. Actions that are `requires_approval`, or that use consequential tools, pause the run until approved.
Events caused by workflows never trigger workflows. Conditions may only use fields events carry (`type`, `summary`,
`entity_type`, `entity_id`, `actor`, `level`, `data.*`); the API rejects others. The scheduler also sends
task-deadline notifications and archives (never deletes) unpinned memories past their expiry date.

## Memory import and controls

`POST /memory/import/preview` parses Markdown (split at headings), plain text (paragraphs), JSON or CSV and flags
items that look like existing memories by meaning; `POST /memory/import` stores only the items the user kept, each
as a new memory with an `import` source. Memories can also be verified, split (parts keep the metadata and
sources, the original is archived and linked with `DERIVED_FROM`), restored from the archive, and show how often
agents retrieved them (from stored run context).

## Claude gateway

Claude runs on the user's subscription; NEXUS is its memory and never calls Claude. `gateway.recall()` reuses
`context.assemble(external=True)` (no sensitive records, only AI-cleared documents), matches the working folder to a
project by name, and excludes the session's own conversation. `gateway.record()` stores each exchange in a
`conversations` row keyed by `external_id` (`claude-code:<session>` / `claude-desktop:<session>`, migration
`6c8436bcc27a`), redacted and capped at 20k characters per message, re-indexes the latest 120 messages, and proposes
memories with the Memory agent's model only when that model is local. Each exchange is also saved as **one episodic
memory** (prompt as title, prompt and answer as content, category `conversations`); facts extracted from it link back
to it with `DERIVED_FROM`. Turns are keyed by the client's prompt id (`messages.turn_id`, migration `2b237767a3c0`):
a turn reported again updates its messages and memory instead of adding new ones. The Claude Code hook treats typed
prompts, `!` shell commands and slash commands as turns; command output and notifications are not.
`POST /api/gateway/recall` and `/api/gateway/exchange` take an access token (`memory:read`, `conversations:write`),
not a browser session; exchanges are queued so the hook returns immediately. Claude Code's hooks call these
endpoints; the desktop app uses the MCP tools `recall` and `log_exchange` (registered only when `NEXUS_CLIENT` is not
`claude-code`, so hooked clients cannot double-record).

## Session import

`services/session_import.py` brings structured knowledge from an AI session (e.g. a Claude Code transcript in
`~/.claude/projects/<folder>/<session>.jsonl`) into NEXUS. The caller extracts items (`memory`, `decision`, `task`,
`document`, `project`, `link`); `plan()` reconciles each against existing records (memories by meaning, decisions and
tasks by title or id, documents by key, projects by name) and `apply()` creates, reinforces or updates them, then links
them. Every record carries its source (platform, session id, date, transcript path); an `import.completed` activity entry
keeps the history. Session text is stored redacted and never interpreted; memories and new tasks arrive `proposed`;
decisions are never overwritten (previous values go to `history`). Events logged during an import are tagged
`bulk_import` and do not trigger automations. Entry points: `POST /api/gateway/import` (access token with
`memory:write` and `tasks:write`; `dry_run` previews) and the MCP tool `import_session_knowledge`.

## Mobile access and cross-device use

One NEXUS instance serves every device; the phone is another client of the same API (see docs/MOBILE.md).

- **Access:** `scripts/nexus-remote.sh` runs `tailscale serve --https=443 http://127.0.0.1:8000`: HTTPS with a tailnet
  certificate, reachable only by the owner's Tailscale devices. NEXUS and Postgres stay on loopback. Live mode
  (`NEXUS_LIVE=1`) runs `vite build --watch` so the :8000 build the phone uses stays current.
- **PWA:** `frontend/public/sw.js` caches the app shell only (navigation network-first with an offline fallback,
  hashed assets cache-first) and never `/api`; registered in production builds only. iPhone meta tags,
  `viewport-fit=cover` and safe-area padding; inputs are 16px on touch screens so iOS doesn't zoom.
- **Mobile shell:** a bottom tab bar under `lg` (Home, Intelligence, Tasks, Memory, More = the full navigation drawer),
  hidden inside a conversation so the composer sits at the bottom. An offline/reconnecting banner. Session list and
  search on the Intelligence page for phones; copy and retry on answers; drafts kept per conversation in
  localStorage and cleared on sign-out.
- **Sync:** the existing WebSocket invalidates queries on every event; after a dropped connection the client reloads
  everything, and it reconnects immediately on `visibilitychange`/`online`. PATCH on tasks, memories, projects and
  decisions accepts `expected_updated_at` and answers 409 if the record changed since (`api/common.check_fresh`);
  the edit forms send it.
- **Sessions:** tokens are signed with the secret, the password hash and `users.token_version`;
  `POST /api/auth/sign-out-everywhere` bumps the version (migration `bd022d75e999`). Sign-ins and failures are logged
  with the device's user agent.
- **Push:** `services/push.py` mirrors every in-app `Notification` (so existing notification settings decide what is
  sent) to `push_subscriptions` via Web Push (`pywebpush`, VAPID key generated once and stored encrypted in the
  settings table, never returned). Gone devices (404/410) are removed. `api/push.py`: key, subscribe, unsubscribe,
  devices, test.

## Diagnostics

`GET /system/diagnostics` runs live checks (database latency, a real embedding call, scheduler heartbeat, stuck or
failed runs, workflow failures, review backlog, records without embeddings, failed or stuck documents, Graphify
staleness) and reports stored provider and integration status with the time it was last checked. Settings → System
health shows them with a fix for each problem.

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

- Backend: 91 pytest tests against a real Postgres/pgvector database (`nexus_test`), with the real Alembic
  migration, deterministic hash embeddings and a scripted fake LLM. They cover auth, security helpers, memory
  CRUD/versions/provenance/redaction, hybrid search, dedupe and reinforcement, extraction, consolidation,
  bulk actions, linking, graph and path queries, projects and tasks, agent tool loop, permissions, approvals,
  delegation limits, cancellation, privacy filtering, documents, providers, integrations, MCP servers and scopes,
  workflows (events, conditions, approval gates, project updates), insights, the Graphify bridge, settings and
  the dashboard, and (`test_intelligence.py`) the Action Centre with dismiss/snooze, dependencies, project health,
  briefings with and without a model, continuation records reaching agent context, the planner and its
  validation, task breakdown, decision history/analysis/follow-ups, memory import/split/expiry, workflow drafts,
  the activity feed filters, diagnostics, and run retry/save/performance. Model calls in tests are scripted mocks.
- Live checks (local Ollama, qwen2.5:7b + nomic-embed-text) on a throwaway instance: daily briefing, planner →
  apply (7 tasks with dependencies), task breakdown, decision analysis, workflow draft, resume record, memory
  import with duplicate detection, diagnostics, and the phone layout.
- Frontend: Vitest (markdown escaping and citations, helpers, shared components, the 3D graph scene) plus `tsc -b`.
  No linter is configured in this repository (no ESLint config, ruff not installed).
- Manual end-to-end checks in the browser on real data: ask NEXUS, then context retrieval, tool use, a cited
  answer, extraction and a proposed memory in the review queue; Graphify update from the UI (789 → 1962 entities).

## Known limitations

- Local 7B models are slow (roughly 20–60 s per run with tools) and sometimes make unnecessary delegations. A
  stronger cloud model improves quality.
- Delegated child runs execute synchronously inside the parent's worker thread; the pool runs 4 concurrent runs.
- Rate limiting and the realtime bus are in-process (single worker). Use Redis for multi-worker deployments.
- Slack and IMAP are verify-only; Google needs a manually supplied short-lived access token.
- OCR for scanned PDFs is not included.
- Phone access needs the Mac awake with NEXUS running, and Tailscale on both devices. Push delivery to a real iPhone
  could not be tested from the development machine (it needs the installed app on a phone).
- The Claude desktop app and Cowork record exchanges only when Claude follows the connector's instructions; only
  Claude Code (hooks) is guaranteed to record every exchange.
- Briefings, plans and analyses on a local 7B model take 30–90 s and can be generic; the attached facts are the
  source of truth. Plan tasks can be edited, reordered within a phase and removed, not moved between phases.
- The activity feed's project filter covers events about the project and about its tasks, memories, decisions,
  documents and runs; events about agents or workflows are not attributed to a project.
- Graphify git hooks only fire on git operations; uncommitted edits need *Update now* (the UI flags them as stale).
