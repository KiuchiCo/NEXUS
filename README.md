# J.A.R.V.I.S. — Personal AI Operating System

J.A.R.V.I.S. is the central assistant and orchestrator, powered by the NEXUS Intelligence Core. NEXUS remains the
memory, retrieval and knowledge-graph subsystem. Projects, tasks,
decisions, documents, conversations and memories live in PostgreSQL + pgvector, are mirrored into a runtime
knowledge graph, and are retrieved (semantic + full-text + graph) into the context of J.A.R.V.I.S. and its named
specialists. A Graphify codebase graph maps the NEXUS source itself for development sessions and K.A.R.E.N.

![stack](https://img.shields.io/badge/FastAPI-Postgres%20%2B%20pgvector-8b5cf6) ![ui](https://img.shields.io/badge/React%2019-Vite%20%2B%20Tailwind%204-8b5cf6)

## Quick start

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), Node 20+, and optionally [Ollama](https://ollama.com) for local models.

```bash
docker compose up -d db                       # PostgreSQL 17 + pgvector on 127.0.0.1:5433
cp .env.example .env                          # then set NEXUS_SECRET_KEY to a long random string
```

```bash
cd backend && uv sync && uv run alembic upgrade head
```

```bash
cd backend && uv run uvicorn nexus.main:app --port 8000 --timeout-graceful-shutdown 3
```

```bash
cd frontend && npm install && npm run dev     # http://localhost:5173 (proxies /api to :8000)
```

Open http://localhost:5173 and create the owner account. For local AI with no API key:

```bash
ollama pull qwen2.5:7b && ollama pull nomic-embed-text
```

NEXUS registers a running Ollama automatically on first start. Production build: `npm run build` in
`frontend/`; the API then serves `frontend/dist` on port 8000.

## Run NEXUS as an app (no dev servers)

`scripts/nexus-start.sh` starts the database, applies migrations, rebuilds the interface when it changed, and serves
everything at **http://localhost:8000**. The login item runs it in **live mode** (`NEXUS_LIVE=1`): open
**http://localhost:5173**, and code changes show up without a restart. Interface edits hot-swap into open pages
and backend edits reload the API; data changes already stream in over the WebSocket. To use the built app on
:8000 instead, remove the `EnvironmentVariables` entry from the plist. To start it automatically at login (and
restart it if it crashes):

```bash
cp scripts/com.nexus.app.plist ~/Library/LaunchAgents/ && launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.nexus.app.plist
```

Then open http://localhost:5173 (or :8000 without live mode) once and install it as an app:
- **Chrome / Edge / Arc:** ⋮ menu → *Cast, save and share* → *Install page as app…* (or the install icon in the address bar).
- **Safari:** File → *Add to Dock*.

NEXUS then opens from the Dock or Launchpad in its own window. Logs: `~/Library/Logs/nexus.log`.
Stop it with `launchctl bootout gui/$(id -u)/com.nexus.app` (do this before running the dev servers, which also use port 8000).

## Environment variables (`.env`, prefix `NEXUS_`)

| Variable | Default | Purpose |
|---|---|---|
| `NEXUS_SECRET_KEY` | generated on first start | Signs sessions and encrypts stored credentials. If unset, NEXUS writes a random one to `.env`. Changing it invalidates stored API keys. |
| `NEXUS_DATABASE_URL` | `postgresql+psycopg://nexus:nexus@127.0.0.1:5433/nexus` | Database |
| `NEXUS_EMBEDDING_BACKEND` | `ollama` | `ollama` (semantic, local) or `hash` (lexical, offline) |
| `NEXUS_OLLAMA_URL` / `NEXUS_OLLAMA_EMBED_MODEL` | `http://127.0.0.1:11434` / `nomic-embed-text` | Local embeddings (768 dimensions) |
| `NEXUS_FILES_ROOTS` | `~/Documents` | Folders the Files integration may import from |
| `NEXUS_CORS_ORIGINS` | localhost:5173 | Allowed browser origins |
| `NEXUS_MAX_UPLOAD_MB` | 20 | Upload limit |
| `POSTGRES_PASSWORD` | `nexus` | docker compose database password |

AI provider keys (Anthropic, OpenAI, Google, OpenAI-compatible) are entered in **Settings → AI providers**,
encrypted at rest and never returned to the browser.

## What's inside

| Module | What it does |
|---|---|
| Home | First-run “Start here” guide, then a live dashboard: command bar with inline grounded answers, approvals waiting for you, *Needs attention* (deadlines, blockers, failures, reviews), metrics, 3D knowledge-graph preview, agents, system health, activity, projects |
| Intelligence | Where your work stands: overview figures, project health with its reasons, the Action Centre (complete, approve, retry, snooze, dismiss), daily/weekly/project briefings, **Resume work** (continuation records agents pick up), the **planner** (objective → reviewed plan → tasks), recommendations you can dismiss, and Ask J.A.R.V.I.S. sessions with context inspection |
| Memory | Layers (episodic / semantic / procedural / project), custom categories, provenance, version history, verify, split, archive/restore, usage by agents, import (Markdown, text, JSON, CSV) with duplicate preview, automatic archiving on expiry, consolidation (duplicates, conflicts, outdated) |
| Knowledge Graph | Interactive Cytoscape graph of runtime knowledge **and** the Graphify codebase graph; filters, search, neighbourhood expansion, path finding, manual relationships |
| Projects / Tasks / Decisions / Documents | Project health, briefings and planning per project; tasks with dependencies (“waiting on”), completion criteria, AI breakdown into suggested subtasks and “run with agent” with review; decision log with status, review dates, risks, preserved history, AI analysis and follow-up tasks; documents (PDF, DOCX, text, code) with semantic search, summaries, memory and task extraction |
| Agent HQ | J.A.R.V.I.S. plus seven named specialists (F.R.I.D.A.Y., E.D.I.T.H., K.A.R.E.N., D.U.M-E., S.E.N.T.R.Y., V.I.S.I.O.N., U.L.T.R.O.N.) and supporting memory, project and integration agents; per-agent model, tools, permissions, project and memory scope; full run traces and measured performance |
| Automations | Describe one in plain words or start from a template; manual / scheduled / event triggers, validated conditions, actions (tasks, memory, agents, tools, integrations, project updates, Graphify updates) with approval gates |
| Connections | GitHub, Notion, Google Drive, Google Calendar, Slack, IMAP email, local files; MCP servers; tool registry with approval toggles |
| Settings | Providers and routing, memory and retrieval, agent limits, Graphify, privacy, access tokens for external agents, notifications, data export, live system diagnostics with a fix for each problem |

## NEXUS on your iPhone

The same NEXUS (same database, memory and agents on your Mac) from your phone, at home or away, through a private
Tailscale network with HTTPS: run `scripts/nexus-remote.sh`, open the printed address in Safari, sign in, and
**Share → Add to Home Screen**. Phone layout with a tab bar, offline handling, push notifications and edit-conflict
protection are built in. Full setup, security and troubleshooting: [docs/MOBILE.md](docs/MOBILE.md).

## Claude gateway: Claude thinks, NEXUS remembers

Use Claude on your own subscription (Claude Code, the Claude desktop app, Cowork) with NEXUS as its memory. NEXUS
never calls Claude and no Anthropic API key is involved.

- **Claude Code (automatic):** two hooks in `~/.claude/settings.json` run `scripts/claude_nexus_hook.py`.
  *UserPromptSubmit* adds the most relevant NEXUS context (preferences, the project matched from the working folder,
  memories, decisions, documents, past sessions) to each prompt; *Stop* records the finished exchange, saving your prompt and Claude's answer together as one memory (Memory → *Claude
conversations & activity history*). Each Claude Code
  session becomes a NEXUS session (“Claude Code · …”), linked to its project, searchable, and mined for proposed
  memories by the local model only. The hook never blocks Claude: if NEXUS is down it does nothing. Turn it off for one
  session with `NEXUS_GATEWAY=off`.
- **Claude desktop app and Cowork:** NEXUS is a local connector (`claude_desktop_config.json`, `NEXUS_CLIENT=claude-desktop`).
  Its instructions ask Claude to call `recall` before answering and `log_exchange` after every answer. This relies on
  Claude following the instructions; it has no hooks to enforce it.
- **Token:** a dedicated “Claude gateway” access token in `~/.config/nexus/claude-gateway-token` (mode 600). Revoke it
  in Settings → Security & access to cut Claude off at once.
- Context sent to Claude follows the external-provider rules: no `sensitive` records, only documents cleared for AI.
  Secrets are redacted before an exchange is stored.

## External agents (MCP)

Create a token in **Settings → Security & access**, then connect, for example from Claude Code (the UI shows
the exact command):

```bash
claude mcp add nexus --env NEXUS_MCP_TOKEN=nxs_… --env PYTHONPATH=/path/to/NEXUS/backend -- /path/to/NEXUS/backend/.venv/bin/python -m nexus.mcp_server
```

Tools: `search_memory`, `get_memory`, `create_memory`, `update_memory`, `search_graph`, `graph_relationships`,
`project_context`, `list_decisions`, `list_tasks`, `create_task`, `update_task`, `search_documents`,
`get_document`, `codebase_query`, `recall`, `log_exchange` (clients without hooks) and `import_session_knowledge`
(reconcile a whole session's knowledge into NEXUS without duplicates; preview first). Every call checks the token's scopes; writes are attributed and queued for review.

## Tests

```bash
cd backend && uv run pytest          # 91 tests against the real Postgres/pgvector test database (nexus_test)
```

```bash
cd frontend && npx vitest run && npx tsc -b
```

## J.A.R.V.I.S. migration

The first migration slice keeps the existing NEXUS schema, memory records, IDs, embeddings, graph and project links in
place. The orchestrator and primary specialists now have their J.A.R.V.I.S. identities while retaining their
existing internal slugs and run history. See [docs/JARVIS_MIGRATION.md](docs/JARVIS_MIGRATION.md) for the capability
audit, preservation gates and remaining rollout work. No memory conversion or production cutover has occurred.

## Documentation

- [docs/MOBILE.md](docs/MOBILE.md) — iPhone access, Home Screen install, notifications, troubleshooting
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — architecture, database, memory, retrieval, agents, security, integrations, limitations
- [docs/JARVIS_MIGRATION.md](docs/JARVIS_MIGRATION.md) — NEXUS capability audit, migration decisions and memory-preservation gates
- [GRAPHIFY_GUIDE.md](GRAPHIFY_GUIDE.md) — Graphify installation, update pipeline, queries and the development workflow
- [CLAUDE.md](CLAUDE.md) — rules for AI coding sessions in this repository
- API reference: http://localhost:8000/docs (OpenAPI)
