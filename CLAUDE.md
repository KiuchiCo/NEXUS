# J.A.R.V.I.S. / NEXUS — instructions for AI coding sessions

J.A.R.V.I.S. is the user-facing assistant. NEXUS is its FastAPI + PostgreSQL/pgvector intelligence core
(`backend/nexus`) with a React 19 + Vite + Tailwind 4 frontend
(`frontend/src`). See README.md, docs/ARCHITECTURE.md and GRAPHIFY_GUIDE.md.

## Mandatory Graphify-first workflow

BEFORE CODING
1. Query Graphify for the feature or task: `graphify query "<task>"`.
2. Identify the relevant architecture and graph nodes (`graphify explain "<symbol>"`).
3. Identify dependencies and relationships (`graphify path "<A>" "<B>"`, `graphify affected "<symbol>"`).
4. Retrieve the relevant project context. Decisions are recorded in the NEXUS decision log; GRAPH_REPORT.md is for broad reviews only.
5. Read only the source files and lines the graph located.
6. Check the graph findings against the source (source code is authoritative; the graph can be stale).
7. Plan the change.

DURING DEVELOPMENT
8. Follow the existing architecture: routers in `nexus/api/*` stay thin; logic lives in `nexus/services/*`; every
   user-facing record goes through `services/records.sync()` (graph mirror + search index) and `events.log()` (activity).
9. If you change architecture (new module, table, service or dependency), note it for the graph update and the docs.

AFTER DEVELOPMENT
10. Run the tests: `cd backend && .venv/bin/pytest -q` and `cd frontend && npx vitest run && npx tsc -b`.
11. Check the behaviour (API at :8000/docs, UI at :5173).
12. Run `graphify update .` (use `--force` if code was deleted).
13. Confirm the graph reflects the change: `graphify explain "<new symbol>"`.
14. Update README.md, docs/ARCHITECTURE.md or GRAPHIFY_GUIDE.md when behaviour or setup changes.
15. Record significant architectural decisions in the NEXUS decision log (Decisions module).
16. At the end of a long session, bring its knowledge into NEXUS with the `import_session_knowledge` MCP tool (or
    `POST /api/gateway/import`): preview with dry_run, then apply. Label what the owner said versus what Claude proposed.

## Conventions and boundaries

- Database changes need an Alembic migration (`cd backend && .venv/bin/alembic revision --autogenerate -m "…"`).
  Add `server_default` for new NOT NULL columns.
- Never put secrets in code, memory, embeddings, logs or the graph. Redact with `security.redact()`. Credentials are
  stored only via `security.encrypt()`.
- Agent-created memories and tasks stay `proposed` until the owner approves them. Keep it that way. AI-suggested
  subtasks and document action items are `proposed` too; plans create tasks only on the user's explicit Apply.
- Intelligence features (`services/intelligence.py`) compute facts from records first; a model only writes prose on
  top, and the facts are always returned with it. Never let a model invent metrics, health or statuses.
- An agent finishing work on a task never marks it done: the owner reviews it via the Action Centre.
- Decision edits keep the previous values in `decisions.history`; do not overwrite decisions silently.
- Workflow conditions may only use event fields (`workflows.PAYLOAD_FIELDS`); the API enforces it.
- Consequential tools (`Tool.consequential`) must go through approvals; do not bypass `services/tools.execute()`.
- Embeddings are local only (Ollama or hash). Do not send memory text to cloud embedding APIs.
- The Anthropic adapter uses the official `anthropic` SDK with an explicit `base_url` and key (never host env vars).

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
