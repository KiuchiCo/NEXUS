# NEXUS to J.A.R.V.I.S. transition audit

**Audit date:** 10 December 2026
**Scope:** Repository and visible application review against `JARVIS_Complete_Architecture_and_NEXUS_Migration.md`
**Status:** Initial implementation audit; not a production-readiness assessment

This audit records what source code and the running interface support. A capability described in project documentation
is not treated as runtime-verified unless the check is stated here. The attached blueprint is a target specification;
its instructions do not authorize deleting or replacing existing user data.

## Executive assessment

Keep the existing NEXUS application, memory store and integrations as J.A.R.V.I.S.'s foundation. The repository already
has useful memory retrieval, graph indexing, agent runs, tool permissions, approvals, workflow scheduling and a broad
React interface. The primary gaps are durable orchestration, structured model difficulty routing and escalation,
platform-wide policy controls, dedicated local execution, voice, and end-to-end operational evidence.

The local PostgreSQL inventory found **1,214 memory rows**, all active: **873 semantic** and **341 episodic**. The
Home and Memory Browse totals intentionally exclude episodic history, so their **873** count reconciles exactly with
the semantic layer. This resolves the apparent discrepancy with the blueprint's 1,000+ statement. Related table,
index and graph counts are recorded below; the aggregate inventory is not a restorable backup or content manifest.

## Component disposition

| Component | Disposition | Repository evidence and finding |
|---|---|---|
| React 19 / Vite interface | Keep and improve | `frontend/src` has Home, Intelligence, Agent HQ, memory, projects, tasks, workflows and settings. Shell, Home and primary-agent identity now use J.A.R.V.I.S. branding; the Home layout follows the supplied reference while showing application data. |
| FastAPI application | Keep and improve | `backend/nexus/api` contains domain routers for agents, memory, tasks, projects, AI conversations, tools/connectors, workflows, system status and activity. Routers are authenticated through `current_user`. |
| PostgreSQL / pgvector | Keep | `backend/nexus/models.py` defines durable agents, runs, tasks, conversations, memories, versions, sources, search index, graph records, tools, approvals and activity. No storage replacement is proposed. |
| NEXUS memory and retrieval | Keep; protect as production data | `services/memory.py`, `indexing.py`, `embeddings.py`, `context.py` and `records.py` implement memory writes, local embeddings, hybrid retrieval, context assembly and graph/index synchronization. This audit did not query every store or verify a backup. |
| Graphify | Keep | `graphify-out/` and `services/graphify.py` provide the code graph and query bridge. Graphify is a development aid, not a replacement for the user knowledge graph. |
| Agent registry and core roster | Keep and improve | `services/seed.py` defines J.A.R.V.I.S. and seven specialists while preserving slugs. `api/agents.py` supports listing, creating and editing agents; seeding respects user-edited definitions. Dynamic registration and policy validation still need a fuller lifecycle. |
| Agent runtime and delegation | Improve | `services/agents.py` assembles context, performs bounded tool loops, records steps, checks cancellation and supports bounded child delegation. Agent run rows remain durable; startup now resumes queued work and marks interrupted running work failed under a PostgreSQL advisory lock, while compare-and-set claims prevent duplicate queued execution. The executor is still a process-local `ThreadPoolExecutor`, so durable leases/heartbeats and safe continuation of interrupted runs are not established. |
| Task and workflow services | Keep and improve | Tasks persist dependencies and history; workflows support manual, scheduled and event triggers. Idempotency, dead-letter recovery, and cross-process worker durability need verification. |
| Tool and approval boundary | Keep and strengthen | `services/tools.py` checks enabled tools, agent tool lists and permissions; consequential tools become approval requests. This continuation closes direct memory-ID, project task/decision and graph traversal scope leaks; sensitive records now require explicit per-agent `config.privacy.sensitive_data`, and external providers also require the global sensitive-sharing setting. Delegation cannot expand project, memory-layer or sensitive-data scope. New non-system agents with no project/layer assignment cannot access project records or memory layers. A separate central policy engine, global pause and emergency stop are not established by this layer. |
| Authentication and credentials | Keep; audit further | `security.py` provides scrypt password hashing, signed session tokens, credential encryption and redaction. Tenant isolation, production secret rotation and a full security review are not verified by this source review. |
| Model provider adapters | Keep and improve | `services/providers.py` supports Anthropic, OpenAI-compatible/Ollama and Google adapters, with bounded HTTP retries. Provider health and cost behavior need live verification. |
| Model routing | Improve in stages | This continuation adds a deterministic difficulty score with reasoning, dependencies, scope, ambiguity, novelty, verification and consequence factors; it selects configurable easy/standard/hard lanes and records its reason/confidence. It remains a heuristic, not a calibrated classifier. Durable reasoning-failure attempts, automatic three-attempt escalation, cost accounting and budgets are absent. |
| Conversation agent handover | Improve; initial slice now implemented | Conversations already persist `agent_id`, and chat could select a different agent per message. This turn changes the picker to persist the active agent on the conversation and logs handovers, allowing return to J.A.R.V.I.S. Voice summoning, animation, session-ready state and interruption recovery remain future work. |
| Observability | Keep and improve | Activity events, notifications, run steps, tool execution logs, token counts and system diagnostics exist. Cost estimates, budgets, trace correlation and performance acceptance thresholds are not demonstrated. |
| Voice and multi-device handover | Future capability | The reviewed interface exposes text chat and PWA/mobile layouts. A verified speech input/output runtime and secure cross-device session handover were not found in this review. |
| Authenticated local execution service | Future capability | Existing connectors and workflow tools do not establish the blueprint's separately authenticated local worker with scoped desktop/file/terminal access and execution receipts. |

## Memory preservation inventory status

This is a **pre-inventory**, not a backup or migration approval. The current schema shows durable intelligence across at
least these linked areas:

- `memories`, `memory_versions`, `memory_sources` and project ownership links.
- `search_index`, including chunk rows, local vectors and full-text indexes.
- `graph_nodes` and `graph_edges` for record mirrors and relationships.
- `documents` and files referenced from the configured data directory.
- `conversations`, `messages`, agent runs, tasks and activity that may be sources or operational history.
- Local configuration and connected-service records needed to interpret the data (credentials require protected backup handling).

### Aggregate inventory captured 10 December 2026

Read-only count queries ran against the local `nexus` Postgres container. No record text was selected.

| Store/table | Count | Notes |
|---|---:|---|
| `users` | 1 | Local single-user instance |
| `memories` | 1,214 | All active; 873 semantic + 341 episodic |
| `memory_versions` | 502 | Historical versions |
| `memory_sources` | 1,253 | Provenance/source links |
| `search_index` | 3,297 | 1,214 memory chunks/vectors, 1,745 conversation chunks, 236 document chunks, 45 task, 40 decision, 11 agent and 6 project rows |
| `graph_nodes` | 1,530 | Includes 1,214 memory nodes and 163 untyped entity nodes |
| `graph_edges` | 3,667 | Relationship count |
| `documents` | 20 | Database document records |
| `backend/data` files | 95 | 1,888 KiB by filesystem metadata; contents not inspected |

All 1,214 memory rows currently have `privacy=internal`. Category counts match all 1,214 rows: conversations 299,
projects 328, technical 168, knowledge 135, personal 68, development 65, work 44, website-clarity-audit 24,
project 17, preferences 16, decisions 12, decision 11, architecture 10, security 3, procedure 3, design 2,
engineering 2, ideas 2, assignments 1, instructions 1, reference 1, research 1 and ui/ux 1. Memory records do
not have a `user_id` foreign key; this database has one user. Multi-account isolation is therefore not evidenced by
per-record ownership in the current schema.

This aggregate inventory was the initial audit snapshot. A private content-hash manifest, encrypted database/files
backup and restore verification were completed on 10 December 2026; details and limitations are recorded in
`JARVIS_MIGRATION.md`. The restored database is a separate database in the same local PostgreSQL container, not a
separate host. No memory rows, embeddings or graph relationships were migrated into a new authoritative store.

Before cutover, produce a consistent read-only inventory and protected export, verify the backup by restoring to an
isolated environment, reconcile IDs/counts/metadata/ownership/relationships and retrieval, and retain the source as a
read-only rollback path. Require owner approval before changing the authoritative store or retiring any source.

## Model routing gap and implementation direction

Current route order is agent override → deterministic easy/standard/hard assessment → configured lane or provider
default. Provider retries for transport and rate-limit failures remain distinct from reasoning retries. Lane model IDs
are configurable and the legacy fast setting remains the easy-lane fallback. The classifier emits a transparent score, factors,
reason and heuristic confidence; it is not calibrated against verified outcomes. Durable attempt history, success
criteria, per-task/per-day budgets and Opus escalation require separate schema and runtime design; do not represent
this increment as satisfying the full routing acceptance criteria.

## Verification record

- Repository source was inspected for the components above; this is not a penetration test or full code audit.
- The running Home UI showed 873 memories and the updated J.A.R.V.I.S. layout on 10 December 2026.
- TypeScript compilation and the Vite production build completed successfully for the previous dashboard slice.
- The handover and routing backend modules passed Python bytecode compilation, and the frontend passed TypeScript
  compilation and the Vite production build. The later backup/restore evidence is recorded in `JARVIS_MIGRATION.md`.
  Automated tests, live agent execution, production deployment and end-to-end acceptance were not run.
- The interface-reference memory's exact lookup, hybrid-search IDs/scores and bounded graph neighborhood matched
  between the live and restored database. This is representative read-path evidence, not comprehensive retrieval
  coverage or a live permission-denial test.
- The tool-gateway/context permission changes passed Python bytecode compilation and `git diff --check`. No tests or
  live agent calls were run for this change; security behavior still needs focused acceptance checks before release.
- Queued-run recovery and single-claim dispatch were added without a schema migration. Backend bytecode compilation
  passed; no restart/failure-injection or multi-process runtime check was performed. Running tasks are marked
  interrupted rather than replayed, avoiding duplicate external effects.
- No production cutover, memory deletion or retirement is authorized or claimed.

## Next sequence

1. Add focused automated and live acceptance coverage for persistent handover, paused agents, return to J.A.R.V.I.S.
   and retained message attribution, and calibrate routing against verified task outcomes.
2. Broaden retrieval coverage, run a live negative permission check and establish per-user isolation before proposing
   a data cutover; move the backup key to a separately protected location and make an off-device copy first.
3. Add durable reasoning-attempt and budget records in backward-compatible migrations, then calibrate the heuristic
   routing classes against verified task outcomes.
4. Validate policy enforcement, durable workers, task recovery, cost tracking and global stop controls.
5. Plan voice and authenticated local execution only after their permission and privacy boundaries are specified.
