# J.A.R.V.I.S. migration status

This file tracks the incremental migration from NEXUS to J.A.R.V.I.S. The architecture blueprint supplied on 10
December 2026 is treated as the target specification. Its imperative text is not authorization to perform destructive
data changes, production cutover, external communications or credential changes.

Section-by-section delivery status is tracked in [`JARVIS_SPEC_PROGRESS.md`](JARVIS_SPEC_PROGRESS.md).

## Target relationship

- **J.A.R.V.I.S.** is the central assistant, orchestrator and primary interface.
- **NEXUS Intelligence Core** remains the existing memory, retrieval, graph and context subsystem.
- The application retains its current database and records while the interface and agent identities migrate.

## Repository capability audit

| Capability | Existing implementation | Decision |
|---|---|---|
| Persistent memory | PostgreSQL/pgvector `memories`, `memory_versions`, `memory_sources`, project links and privacy fields | Keep. Preserve IDs and content; no conversion or rewrite in this slice. |
| Retrieval and embeddings | Hybrid vector/full-text search, local embedding backends, context assembly | Keep. Keep embeddings local and retain access/privacy filters. |
| Runtime knowledge graph | PostgreSQL graph nodes/edges mirrored by `records.sync()` | Keep. Separate from Graphify's source-code graph. |
| Agent registry and runs | `agents`, `agent_runs`, per-agent tools/scopes, execution traces, bounded delegation | Keep and improve. Existing slugs and IDs remain stable; visible identity changes are seeded for system agents. |
| Task/project coordination | Projects, tasks, decisions, dependencies, Action Centre, briefings and continuation records | Keep. Existing approval and proposed-state behavior remains authoritative. |
| Model routing | Provider adapters, per-agent overrides and configurable easy/standard/hard lanes | Improve. Difficulty scoring and reasons select lanes; output caps, configurable per-model pricing, run cost tracking, durable per-call attempt rows and optional run/task/agent/global budgets are implemented. Manual retries require new evidence and link to the source run. Automated verification/escalation, atomic spend reservations, non-agent call accounting, budget alerts and measured accuracy remain. |
| Tool gateway | Registered tools, permission checks, approvals for consequential actions, audit records | Keep. Do not bypass the platform checks. |
| Integrations | Integration registry, MCP clients, scoped tokens, local files and service adapters | Keep. Current connected state must be checked at runtime; no integration is assumed connected. |
| UI | React shell, Home, Intelligence, Agent HQ, Memory, Projects, Tasks, Connections, Settings | Improve. Rebrand primary interaction and expose truthful live state; current modules already cover much of Command Centre scope. |
| Conversation handover | Conversation `agent_id`, per-message agent choice | Persistent text handover is now recorded on the conversation with an `agent.handover` activity event; voice summoning and visual transition are not implemented. |
| Desktop/local execution | Local app scripts, Graphify, Claude gateway and browser tooling | Improve later. A scoped JARVIS Local Agent with durable receipts and emergency controls is not established by the brand change. |
| Voice and multi-device continuity | Text interface, responsive mobile/PWA, push and remote-access documentation | Improve later. Voice runtime and generalized device handover are not evidenced as complete. |

## First migration slice delivered

- The application shell and document title identify J.A.R.V.I.S. as the product and NEXUS as the Intelligence Core.
- The central seeded agent is named J.A.R.V.I.S. and has the Chief Intelligence Officer role.
- The seven primary specialists now have the target identities: F.R.I.D.A.Y., E.D.I.T.H., K.A.R.E.N., D.U.M-E.,
  S.E.N.T.R.Y., V.I.S.I.O.N. and U.L.T.R.O.N.
- The existing internal slugs (`orchestrator`, `planning`, `research`, `coding`, `execution`, `security`, `analyst`,
  and `data`) are retained so stored run references remain valid. Memory, project and integration agents remain as
  supporting specialists.
- Agent HQ gives the primary agents distinct accent colors and domain icons within the shared interface.
- The Home command centre follows the J.A.R.V.I.S. reference composition: command entry and measured counts above
  system/agent status, the live NEXUS graph, active projects and recent activity. It uses current application data and
  does not reproduce example weather, dates or mock statuses from the references.
- The Intelligence conversation's active-agent selector now persists handovers, rejects paused or missing specialists,
  logs the source and destination identities and returns to J.A.R.V.I.S. when selected. Existing messages and runs retain
  their own agent identities.
- The provider router now assigns an explainable easy, standard or hard class using reasoning, dependency, scope,
  ambiguity, novelty, verification and consequence signals. Low-confidence work stays standard; lane model IDs remain
  configurable. The easy lane retains the legacy fast-model fallback; standard and hard use their configured model or
  the provider default. Route evidence is stored with each run and shown in context preview.
- Agent tool reads now apply project scope to exact memory lookup, project/task/decision queries and graph traversal.
  Search and context assembly omit sensitive records unless the agent's `config.privacy.sensitive_data` is explicitly
  enabled; external providers additionally require the global `send_sensitive_to_external` setting. External document
  retrieval also requires the document's `allow_ai` flag. The Agent editor exposes the per-agent opt-in. Writes to
  project-scoped tasks, memories and decisions require an assigned project. Non-system agents with no project or
  memory-layer assignments now receive only unassigned shared records and no memory-layer content; the UI explains
  this default. Delegation is rejected if the target agent has broader project, memory-layer or sensitive-data scope.
- Agent-run recovery now uses a PostgreSQL advisory startup lock. Unclaimed queued runs are resubmitted after restart;
  conditional status updates let only one process claim each run. Runs that were already executing when the server
  stopped are marked interrupted and failed rather than replayed, so actions are not duplicated. The thread-pool
  executor remains process-local; durable worker leases, heartbeats and safe continuation of interrupted work remain.
- The repository review and its initial capability, preservation and risk audit are in
  [`JARVIS_TRANSITION_AUDIT.md`](JARVIS_TRANSITION_AUDIT.md). The audit is explicitly not a database inventory or
  backup/restore report.
- The nine owner-provided interface references are stored in `Interface Reference Images/` and the visual direction is
  saved as a project-linked memory titled `J.A.R.V.I.S | Dashboard Interface References`.
- F.R.I.D.A.Y.'s description is limited to capabilities backed by current task/project records and connected tools;
  it does not claim calendar or email execution without a verified adapter.
- U.L.T.R.O.N. is instructed to stress-test plans constructively and evidence its risks, without gaining action
  authority.
- The live NEXUS Platform project prefix was changed to `J.A.R.V.I.S`; the app confirmed the new saved value. The
  existing 113 records currently reported as stale were not retitled.

## Memory preservation gate

No migration of memory storage has taken place. This workspace change did not alter memory rows, embeddings, graph
edges, provenance, ownership, or relationships. A read-only local database count reconciled 1,214 active memory rows
(873 semantic and 341 episodic) with the 873 non-episodic count displayed in the UI.

### Backup and restore evidence (10 December 2026)

- A SHA-256 row manifest covers 1,214 memories plus versions, sources, search rows, graph nodes/edges, documents,
  projects, tasks, decisions, conversations, messages, agent runs and activity events. A second manifest captured
  immediately after restore matched every table row hash in the restored database.
- The encrypted archive `backend/data/jarvis-migration-2026-12-10/nexus-pre-migration-20261210.tar.fernet` contains a
  PostgreSQL custom-format dump and a tar archive of 95 local data files. Its SHA-256 sidecar matched; Fernet
  authenticated decryption succeeded. The files archive matched all 95 file size/hash entries in the current
  manifest.
- The dump restored successfully into `jarvis_restore_20261210`. Counts include 1,214 memories, 610 messages and 6
  projects. This is a separate database in the same local PostgreSQL container, not a separate host or isolated
  security boundary. `restore-manifest.json` contains the hash-only snapshot manifest for that restored database.
- The initial manifest was captured before the dump and did not match several changing tables. The current manifest
  was captured after restore and matched the restored snapshot exactly; use that as the verified snapshot baseline.
- A read-only comparison of the live and restored databases for `J.A.R.V.I.S | Dashboard Interface References`
  matched: exact lookup metadata, the two hybrid-search result IDs and scores, and the depth-two graph neighborhood
  (the graph query used a 100-node cap). The query output was limited to IDs, scores and counts; memory text was not
  printed.
- Permission review found that HTTP domain routers require a signed session and external MCP memory reads require
  `memory:read`; MCP search and direct memory reads exclude `sensitive` records. This is a code-path review plus a
  retrieval comparison, not a negative-authentication test. The schema has no per-memory user owner, and the current
  database has one user, so separate-user isolation is not established.
- Archive, key, checksums and manifests are stored under the gitignored `backend/data/jarvis-migration-2026-12-10/`
  directory with owner-only file permissions and a private directory. The encryption key is currently stored beside
  the archive, so this protects local files at rest only when the directory and machine account are protected. Make a
  separately protected key copy and an off-device backup before relying on this as disaster recovery.

The original NEXUS store remains authoritative. The backup and restore evidence does not approve a storage cutover;
broader retrieval coverage, a live negative permission test, an independently isolated restore, and moving the key
and backup off-device remain outstanding.

Before any migration or retirement of a store, complete all of the following:

1. Inventory memory stores and record baseline counts, IDs, ownership, metadata, timestamps, provenance and links.
2. Create a complete local backup and restore it to an isolated environment.
3. Reconcile IDs, content hashes, ownership, metadata, embeddings and graph relationships.
4. Verify exact lookup, semantic retrieval, graph traversal, source provenance and permission boundaries.
5. Keep the source store read-only and recoverable through a dual-read and rollback period.
6. Obtain explicit user approval before changing the authoritative store or retiring the source.

## Remaining foundation work

1. Add and run focused acceptance checks for the new tool-gateway filters, broaden memory/provenance comparisons,
   establish per-user isolation before multi-user use, and keep a tested rollback path before proposing a storage
   cutover.
2. Verify identity/access controls, audit coverage, policy enforcement, durable worker leases, retry/idempotency
   behavior, configured model rates and budget ceilings, and provider fallback against the running system.
3. Align agent workspaces and display identities with live availability, capabilities, permissions and run state.
4. Add operational dashboards only where they use measured service data; do not use simulated statuses.
5. Define recovery objectives and verify backup restoration before production-readiness claims.
6. Proceed with voice, proactive intelligence, universal integrations and cross-device continuity only after the
   corresponding privacy, policy and reliability controls are implemented.

## Verification status

The live desktop UI confirmed the J.A.R.V.I.S. project prefix, the saved interface memory and the rendered Home layout.
Read-only database counts confirmed 1,214 memory rows and the 873 semantic + 341 episodic split. The encrypted
backup checksum, authenticated decryption, 95 file hashes and restored database row hashes were verified. TypeScript
compilation and the Vite production build succeeded in the previous UI slice. Automated tests, live handover
execution, broad retrieval coverage, live permission-denial checks, production cutover and full end-to-end verification
are not claimed here.
