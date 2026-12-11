# Graph Report - NEXUS  (2026-12-12)

## Corpus Check
- 161 files · ~142,155 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 12 file(s) not represented in the graph (top: (none) 4, .css 2, .ini 1)

## Summary
- 1957 nodes · 6992 edges · 101 communities (76 shown, 25 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 598 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `bc5628ae`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- SPEC.md
- 20. IMPLEMENTATION SEQUENCE
- 7.3 Specialised agents
- 8.1 Memory architecture
- 23. FINAL ACCEPTANCE CRITERIA
- 6. MAIN NEXUS MODULES
- 3. GRAPHIFY IS THE FOUNDATION OF NEXUS DEVELOPMENT
- 2. DEVELOPMENT PRINCIPLES
- 5. NEXUS INTERFACE AND DESIGN SYSTEM
- 9. KNOWLEDGE GRAPH
- 10. AI PROVIDER SYSTEM
- 11. MCP AND TOOL INFRASTRUCTURE
- security.py
- .claude/CLAUDE.md
- api/graph.py
- tools.py
- test_gateway.py
- get_or_404
- api/memory.py
- providers.py
- ui.tsx
- integrations.py
- services/agents.py
- mcp_client.py
- sync
- intelligence.py
- db
- indexing.py
- nexus
- Home.tsx
- package.json
- mcp_server.py
- Input
- json
- Badge
- connectors.py
- Project
- services/push.py
- compilerOptions
- Agent
- split
- test_intelligence.py
- tokens.py
- test_memory_and_search.py
- services/workflows.py
- Button
- J.A.R.V.I.S. — Personal AI Operating System
- 700df606cab8_initial_schema.py
- api/workflows.py
- codebase_query
- _find
- _assign
- cx
- Session Handover
- test_naming.py
- J.A.R.V.I.S. migration status
- ErrorState
- assemble
- decisions.py
- nexus-remote.sh
- Session 05 — Reliability & Integrations
- models.py
- conftest.py
- models.py
- claude_nexus_hook.py
- NEXUS architecture
- NEXUS on your iPhone
- log
- _RequestFence
- Session 01 — Backend & Orchestration
- J.A.R.V.I.S. interface references
- Session 04 — Security & Governance
- NEXUS Memory Integrity and Migration Safety
- BackupVerifierCLI
- Session 03 Frontend & HUD
- Architecture Decisions
- J.A.R.V.I.S. Hologram Motion Reference
- naming.py
- BaseModel
- Session 02 — NEXUS & Database
- DecisionIn
- Tool
- test_provider_cannot_write_request_headers_when_admission_is_denied
- DocPatch
- SubIn
- unhandled
- run
- DEPENDENCY_REGISTER.md
- INTEGRATION_QUEUE.md
- TEAM_REGISTRY.md

## God Nodes (most connected - your core abstractions)
1. `get_or_404()` - 102 edges
2. `Agent` - 97 edges
3. `log()` - 97 edges
4. `get()` - 93 edges
5. `row()` - 86 edges
6. `Button()` - 84 edges
7. `post()` - 83 edges
8. `AgentRun` - 79 edges
9. `Memory` - 70 edges
10. `Project` - 69 edges

## Surprising Connections (you probably didn't know these)
- `Mobile access and cross-device use` --references--> `Notification`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/models.py
- `Database (Alembic migrations in `backend/migrations`)` --references--> `sync()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/records.py
- `Repository capability audit` --references--> `sync()`  [INFERRED]
  docs/JARVIS_MIGRATION.md → backend/nexus/services/records.py
- `Component disposition` --references--> `current_user()`  [INFERRED]
  docs/JARVIS_TRANSITION_AUDIT.md → backend/nexus/security.py
- `Current implementation status` --references--> `Hologram()`  [INFERRED]
  docs/development/JARVIS_HOLOGRAM_MOTION.md → frontend/src/components/Hud.tsx

## Import Cycles
- 2-file cycle: `backend/nexus/models.py -> backend/nexus/services/colors.py -> backend/nexus/models.py`
- 2-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/models.py`
- 3-file cycle: `backend/nexus/events.py -> backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/events.py`
- 3-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/models.py`
- 3-file cycle: `backend/nexus/services/indexing.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py`
- 4-file cycle: `backend/nexus/events.py -> backend/nexus/services/settings_svc.py -> backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/events.py`
- 4-file cycle: `backend/nexus/events.py -> backend/nexus/security.py -> backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/events.py`
- 4-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/graph.py -> backend/nexus/models.py`
- 4-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py -> backend/nexus/models.py`
- 5-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py -> backend/nexus/services/settings_svc.py -> backend/nexus/models.py`
- 5-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py -> backend/nexus/security.py -> backend/nexus/models.py`

## Communities (101 total, 25 thin omitted)

### Community 0 - "SPEC.md"
Cohesion: 0.12
Nodes (16): 12. INTEGRATIONS, 13. ACTIVITY AND EXECUTION HISTORY, 14. AUTOMATIONS, 15. DATABASE DESIGN, 16. API DESIGN, 17. SECURITY, 18. SETTINGS, 19. TESTING (+8 more)

### Community 1 - "20. IMPLEMENTATION SEQUENCE"
Cohesion: 0.14
Nodes (14): 20. IMPLEMENTATION SEQUENCE, PHASE A: ENVIRONMENT AND GRAPHIFY, PHASE B: ARCHITECTURE, PHASE C: PROJECT FOUNDATION, PHASE D: DESIGN SYSTEM, PHASE E: CORE PLATFORM, PHASE F: AI INFRASTRUCTURE, PHASE G: MEMORY INFRASTRUCTURE (+6 more)

### Community 2 - "7.3 Specialised agents"
Cohesion: 0.14
Nodes (14): 7.1 Agent registry, 7.2 Agent creation, 7.3 Specialised agents, 7.4 Agent execution, 7.5 Agent collaboration, 7.6 Agent permissions, 7. MULTI-AGENT SYSTEM, Analyst Agent (+6 more)

### Community 3 - "8.1 Memory architecture"
Cohesion: 0.17
Nodes (12): 8.1 Memory architecture, 8.2 Memory retrieval, 8.3 Context assembly, 8.4 Memory consolidation, 8.5 Memory provenance, 8. THE NEXUS SHARED BRAIN, Layer 1: Working memory, Layer 2: Episodic memory (+4 more)

### Community 4 - "23. FINAL ACCEPTANCE CRITERIA"
Cohesion: 0.18
Nodes (11): 23. FINAL ACCEPTANCE CRITERIA, Graphify, Integrations, Intelligence, Knowledge graph, Memory, Orchestration, Platform (+3 more)

### Community 5 - "6. MAIN NEXUS MODULES"
Cohesion: 0.22
Nodes (9): 6.1 NEXUS Home, 6.2 Intelligence, 6.3 Memory, 6.4 Projects, 6.5 Tasks, 6.6 Decisions, 6.7 Documents, 6.8 Search (+1 more)

### Community 6 - "3. GRAPHIFY IS THE FOUNDATION OF NEXUS DEVELOPMENT"
Cohesion: 0.25
Nodes (8): 3.1 Install Graphify before building NEXUS, 3.2 Install Graphify into the NEXUS development workflow, 3.3 Graphify must be the first source of architectural context, 3.4 Build the initial graph, 3.5 Mandatory graph update policy, 3.6 Graphify workflow for every future development session, 3.7 Graphify documentation, 3. GRAPHIFY IS THE FOUNDATION OF NEXUS DEVELOPMENT

### Community 7 - "2. DEVELOPMENT PRINCIPLES"
Cohesion: 0.40
Nodes (5): 2.1 Build the real application, 2.2 Prioritise architecture and functionality, 2.3 Autonomous execution, 2.4 Quality, 2. DEVELOPMENT PRINCIPLES

### Community 8 - "5. NEXUS INTERFACE AND DESIGN SYSTEM"
Cohesion: 0.40
Nodes (5): 5.1 Visual direction, 5.2 Typography, 5.3 Layout, 5.4 Design system, 5. NEXUS INTERFACE AND DESIGN SYSTEM

### Community 9 - "9. KNOWLEDGE GRAPH"
Cohesion: 0.40
Nodes (5): 9.1 Graph entities, 9.2 Relationships, 9.3 Interactive visualisation, 9.4 Graph navigation, 9. KNOWLEDGE GRAPH

### Community 10 - "10. AI PROVIDER SYSTEM"
Cohesion: 0.50
Nodes (4): 10.1 Provider configuration, 10.2 Model routing, 10.3 Provider error handling, 10. AI PROVIDER SYSTEM

### Community 11 - "11. MCP AND TOOL INFRASTRUCTURE"
Cohesion: 0.50
Nodes (4): 11.1 Tool registry, 11.2 Tool permissions, 11.3 MCP management, 11. MCP AND TOOL INFRASTRUCTURE

### Community 12 - "security.py"
Cohesion: 0.16
Nodes (19): change_password(), Creds, login(), me(), PasswordChange, setup(), sign_out_everywhere(), status() (+11 more)

### Community 14 - "api/graph.py"
Cohesion: 0.09
Nodes (41): codebase(), codebase_node(), create_edge(), create_entity(), delete_edge(), delete_entity(), EdgeIn, EntityIn (+33 more)

### Community 15 - "tools.py"
Cohesion: 0.14
Nodes (29): delegate(), _allowed_project(), _sensitive_access_allowed(), _can_read_ref(), Ctx, execute(), _external_run(), _node() (+21 more)

### Community 16 - "test_gateway.py"
Cohesion: 0.17
Nodes (9): match_project(), _norm(), wait(), test_each_exchange_is_one_memory_updated_by_turn(), test_exchanges_become_a_searchable_project_session(), test_gateway_needs_a_scoped_token(), test_hook_reads_the_last_exchange_only(), test_project_matching_by_folder() (+1 more)

### Community 17 - "get_or_404"
Cohesion: 0.12
Nodes (21): devices(), subscribe(), unsubscribe(), apply_task_update(), approve(), breakdown(), create(), delete() (+13 more)

### Community 18 - "api/memory.py"
Cohesion: 0.10
Nodes (33): insights(), approve(), bulk(), Bulk, conflict(), consolidation(), create(), delete() (+25 more)

### Community 19 - "providers.py"
Cohesion: 0.13
Nodes (23): chat_test(), ChatTest, create_provider(), list_providers(), _make_default(), _p(), test_provider(), update_provider() (+15 more)

### Community 20 - "ui.tsx"
Cohesion: 0.11
Nodes (29): App(), BTN, BtnVariant, PRIORITY_TONE, STATUS_LABEL, STATUS_TONE, Tabs(), Toast (+21 more)

### Community 21 - "integrations.py"
Cohesion: 0.18
Nodes (19): upsert_text(), email_verify(), _files_root(), files_sync(), files_verify(), gcal_sync(), gcal_verify(), gdrive_sync() (+11 more)

### Community 22 - "services/agents.py"
Cohesion: 0.06
Nodes (70): _run_brief(), AgentRun, ModelAttempt, ToolExecution, _append_step(), cancel(), _cancel_descendants(), _cancel_tree() (+62 more)

### Community 23 - "mcp_client.py"
Cohesion: 0.23
Nodes (13): create_mcp(), list_mcp(), _m(), test_mcp(), McpServer, call(), _call(), discover() (+5 more)

### Community 24 - "sync"
Cohesion: 0.14
Nodes (19): conversation(), create_conversation(), delete_conversation(), extract_from_conversation(), list_conversations(), purge_transient(), remember(), send() (+11 more)

### Community 25 - "intelligence.py"
Cohesion: 0.08
Nodes (36): actions(), _ai(), apply_plan(), ApplyIn, briefing(), BriefingIn, plan(), PlanIn (+28 more)

### Community 26 - "db"
Cohesion: 0.12
Nodes (16): environment, healthcheck, image, ports, restart, volumes, POSTGRES_DB, POSTGRES_PASSWORD (+8 more)

### Community 28 - "indexing.py"
Cohesion: 0.18
Nodes (9): SearchIndex, embed(), chunk_text(), index(), _recency(), search(), similar_pairs(), unindex() (+1 more)

### Community 30 - "Home.tsx"
Cohesion: 0.07
Nodes (68): DomainLinks(), drawCore(), HandoverNotice(), Hologram(), VoiceStatus(), NewMenu(), PageHeader(), Skeleton() (+60 more)

### Community 31 - "package.json"
Cohesion: 0.05
Nodes (47): dependencies, cytoscape@^3.35.0, @fontsource/playfair-display@^5.3.0, @fontsource-variable/inter@^5.3.0, lucide-react@^1.81.0, react@^19.3.1, react-dom@^19.3.1, react-router-dom@^7.18.7 (+39 more)

### Community 32 - "mcp_server.py"
Cohesion: 0.09
Nodes (24): actor(), create_memory(), create_task(), get_document(), get_memory(), graph_relationships(), import_session_knowledge(), list_decisions() (+16 more)

### Community 33 - "Input"
Cohesion: 0.17
Nodes (35): PlannerDialog(), Dialog(), Field(), Input(), MoreOptions(), Progress(), Select(), Textarea() (+27 more)

### Community 34 - "json"
Cohesion: 0.07
Nodes (18): run_migrations_offline(), run_migrations_online(), Settings, extract(), store(), upload_dir(), main(), private_key() (+10 more)

### Community 35 - "Badge"
Cohesion: 0.16
Nodes (29): ActionCentre(), BRIEF_KINDS, BriefingPanel(), BriefingView(), BriefKind, KIND_LABEL, KIND_TONE, ResumeDialog() (+21 more)

### Community 36 - "connectors.py"
Cohesion: 0.14
Nodes (28): catalog(), create_integration(), delete_mcp(), delete_provider(), disconnect(), _i(), IntegrationIn, IntegrationPatch (+20 more)

### Community 37 - "Project"
Cohesion: 0.15
Nodes (18): check_fresh(), resume_candidates(), _check_prefix(), check_title(), create(), delete(), detail(), list_projects() (+10 more)

### Community 38 - "services/push.py"
Cohesion: 0.09
Nodes (17): key(), test(), broadcast(), push(), Notification, PushSubscription, _drop(), _flush() (+9 more)

### Community 39 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noUnusedLocals (+6 more)

### Community 40 - "Agent"
Cohesion: 0.14
Nodes (32): activate_lifecycle(), AgentIn, AgentPatch, approve_lifecycle(), cancel(), create(), delete(), detail() (+24 more)

### Community 41 - "split"
Cohesion: 0.17
Nodes (7): apply(), bare(), family_of_title(), _leading(), prefer(), split(), test_retrieval_prefers_the_requested_project()

### Community 42 - "test_intelligence.py"
Cohesion: 0.12
Nodes (15): render(), parse_import(), archive_expired(), iso(), _project(), test_action_centre_ranks_dismisses_snoozes_and_restores(), test_activity_feed_filters_by_project_and_date(), test_briefing_is_grounded_saved_and_survives_a_provider_failure() (+7 more)

### Community 44 - "tokens.py"
Cohesion: 0.11
Nodes (17): exchange(), ExchangeIn, ImportIn, recall(), RecallIn, session_import(), token(), check() (+9 more)

### Community 46 - "test_memory_and_search.py"
Cohesion: 0.43
Nodes (6): mk(), test_conflict_flagging(), test_consolidation_detects_duplicates_and_merge_supersedes(), test_hybrid_search_ranks_relevant_memory_first(), test_memory_crud_versions_and_provenance(), test_secrets_are_redacted_before_storage()

### Community 47 - "services/workflows.py"
Cohesion: 0.08
Nodes (13): add_client(), bind_loop(), remove_client(), lifespan(), ws(), _field(), matches(), notify_deadlines() (+5 more)

### Community 48 - "Button"
Cohesion: 0.26
Nodes (30): Button(), Card(), Confirm(), SectionTitle(), useToast(), ConnectDialog(), Integrations(), BulkBar() (+22 more)

### Community 50 - "J.A.R.V.I.S. — Personal AI Operating System"
Cohesion: 0.11
Nodes (13): Conventions and boundaries, graphify, J.A.R.V.I.S. / NEXUS — instructions for AI coding sessions, Mandatory Graphify-first workflow, Documentation, Environment variables (`.env`, prefix `NEXUS_`), J.A.R.V.I.S. migration, J.A.R.V.I.S. — Personal AI Operating System (+5 more)

### Community 52 - "700df606cab8_initial_schema.py"
Cohesion: 0.08
Nodes (15): upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+7 more)

### Community 53 - "api/workflows.py"
Cohesion: 0.10
Nodes (34): Action, approve(), create(), _decide(), delete(), detail(), draft(), DraftIn (+26 more)

### Community 54 - "codebase_query"
Cohesion: 0.22
Nodes (9): codebase_query(), Claude Code workflow (mandatory, mirrored in CLAUDE.md), Exclusion rules and security, Graph location and structure, Graphify in NEXUS, Installation (done; verify with the commands below), Querying, Troubleshooting (+1 more)

### Community 55 - "_find"
Cohesion: 0.24
Nodes (8): apply(), _find(), _overlap(), plan(), _project_id(), _source_note(), _validate(), test_gateway_and_session_import_use_the_project_policy()

### Community 56 - "_assign"
Cohesion: 0.20
Nodes (8): _drop_events(), _flush_events(), _pending(), _assign(), next_color(), valid(), _report(), test_projects_get_distinct_colours_automatically()

### Community 57 - "cx"
Cohesion: 0.17
Nodes (28): Logo(), NAV, Notifications(), Offline(), Palette(), Shell(), TabBar(), TABS (+20 more)

### Community 58 - "Session Handover"
Cohesion: 0.07
Nodes (24): Backend and frontend baselines, Remaining emergency-stop race, Session 02 backup verifier review, Session 05 candidate retest, Session 05 emergency-stop gate retest, Session 05 handover, Session 05 transport retry update, Session 06 — Testing & Quality Assurance (+16 more)

### Community 59 - "test_naming.py"
Cohesion: 0.10
Nodes (26): MemorySource, redact(), link_refs(), create(), record_episode(), reinforce(), _project(), _projects() (+18 more)

### Community 60 - "J.A.R.V.I.S. migration status"
Cohesion: 0.08
Nodes (21): Backup and restore evidence (10 December 2026), First migration slice delivered, J.A.R.V.I.S. migration status, Memory preservation gate, Remaining foundation work, Repository capability audit, Target relationship, Verification status (+13 more)

### Community 61 - "ErrorState"
Cohesion: 0.19
Nodes (24): Drawer(), ErrorState(), Meta(), StatusBadge(), TagInput(), Toggle(), datetime(), Mcp() (+16 more)

### Community 62 - "assemble"
Cohesion: 0.10
Nodes (16): context_preview(), extract_memories(), extract_tasks(), summarize(), assemble(), work(), extract(), _extract() (+8 more)

### Community 63 - "decisions.py"
Cohesion: 0.26
Nodes (8): analyse(), create(), delete(), detail(), follow_up(), list_decisions(), update(), Decision

### Community 65 - "Session 05 — Reliability & Integrations"
Cohesion: 0.14
Nodes (11): Future voice runtime, Migration and review, Recovery procedure, Session 05 — Reliability & Integrations, Verification, Wave 1 candidate, Requirements Matrix, Voice configuration input (+3 more)

### Community 66 - "models.py"
Cohesion: 0.10
Nodes (13): Ask, ConvIn, ConvPatch, Preview, Remember, router(), _ref(), get_db() (+5 more)

### Community 67 - "conftest.py"
Cohesion: 0.09
Nodes (7): client(), db(), fake_llm(), install(), FakeLLM, migrated(), test_summary_blocked_for_external_provider_without_consent()

### Community 68 - "models.py"
Cohesion: 0.08
Nodes (12): now(), created(), Setting, updated(), _gemini_schema(), _to_anthropic(), test_agent_settings_snapshot_is_serialized_with_emergency_stop(), test_agent_settings_write_preserves_stop_with_a_cached_snapshot() (+4 more)

### Community 69 - "claude_nexus_hook.py"
Cohesion: 0.27
Nodes (4): last_exchange(), main(), _prompt(), _text()

### Community 71 - "NEXUS architecture"
Cohesion: 0.12
Nodes (15): log_exchange(), Agents and orchestration, Claude gateway, Database (Alembic migrations in `backend/migrations`), Diagnostics, Integrations, Known limitations, Memory import and controls (+7 more)

### Community 72 - "NEXUS on your iPhone"
Cohesion: 0.20
Nodes (10): How it works, Install it on your Home Screen, NEXUS on your iPhone, Notifications, Offline, One-time setup, Same data on both devices, Security summary (+2 more)

### Community 73 - "log"
Cohesion: 0.09
Nodes (33): delete(), detail(), download(), link(), update(), upload(), briefings(), overview() (+25 more)

### Community 76 - "Session 01 — Backend & Orchestration"
Cohesion: 0.29
Nodes (6): Already addressed in source, Handover, High-severity findings, Medium-severity coverage gaps, Scope and evidence, Session 01 — Backend & Orchestration

### Community 78 - "Session 04 — Security & Governance"
Cohesion: 0.29
Nodes (6): Acceptance contract and checks, Approval-integrity acceptance contract for the next slice, Evidence reviewed, Final worker-only scope check, Findings by severity, Session 04 — Security & Governance

### Community 79 - "NEXUS Memory Integrity and Migration Safety"
Cohesion: 0.29
Nodes (6): Authority, Current evidence, NEXUS Memory Integrity and Migration Safety, Safety gates, Session 02 review (11 December 2026), Verifier fix integrated (11 December 2026)

### Community 81 - "Session 03 Frontend & HUD"
Cohesion: 0.33
Nodes (5): Exact changed files, Frontend audit and implementation, Integration boundaries, Session 03 Frontend & HUD, Verification

### Community 82 - "Architecture Decisions"
Cohesion: 0.33
Nodes (5): ADR-001: Original NEXUS memory remains authoritative, ADR-002: Specialist isolation and integration, ADR-003: Worker failures are uncertain, not replayable by default, ADR-004: Emergency-stop acceptance remains on hold during external dispatch handoff, Architecture Decisions

### Community 84 - "J.A.R.V.I.S. Hologram Motion Reference"
Cohesion: 0.33
Nodes (5): Current implementation status, Dashboard behavior to build, J.A.R.V.I.S. Hologram Motion Reference, Visual target, What the film language supports

### Community 85 - "naming.py"
Cohesion: 0.15
Nodes (12): check(), diagnose(), _enforce(), graph_stale(), normalise(), policies(), prefix_for(), preview() (+4 more)

### Community 86 - "BaseModel"
Cohesion: 0.40
Nodes (4): RunTaskIn, TaskIn, TaskPatch, TaskVerificationIn

### Community 87 - "Session 02 — NEXUS & Database"
Cohesion: 0.40
Nodes (5): Approval dispatch receipts · constraints for Session 00, Backup verifier fix · 11 December 2026, Session 02 — NEXUS & Database, Session 05 candidate and migration prerequisites, Wave 1 findings · 11 December 2026

### Community 88 - "DecisionIn"
Cohesion: 0.50
Nodes (3): DecisionIn, DecisionPatch, FollowUpIn

### Community 89 - "Tool"
Cohesion: 0.67
Nodes (3): Tool, specs_for(), sync_registry()

## Knowledge Gaps
- **2 isolated node(s):** `nexus`, `PATH`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 651 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **25 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Agent` connect `Agent` to `Tool`, `models.py`, `models.py`, `Project`, `log`, `test_intelligence.py`, `tools.py`, `services/workflows.py`, `get_or_404`, `api/workflows.py`, `services/agents.py`, `run`, `sync`, `intelligence.py`, `assemble`?**
  _High betweenness centrality (0.039) - this node is a cross-community bridge._
- **Are the 68 inferred relationships involving `Agent` (e.g. with `activate_lifecycle()` and `approve_lifecycle()`) actually correct?**
  _`Agent` has 68 INFERRED edges - model-reasoned connections that need verification._
- **What connects `nexus`, `PATH` to the rest of the system?**
  _2 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `SPEC.md` be split into smaller, more focused modules?**
  _Cohesion score 0.11764705882352941 - nodes in this community are weakly interconnected._
- **Why does `log()` connect `log` to `security.py`, `api/graph.py`, `tools.py`, `get_or_404`, `api/memory.py`, `providers.py`, `services/agents.py`, `mcp_client.py`, `sync`, `intelligence.py`, `connectors.py`, `Project`, `services/push.py`, `Agent`, `tokens.py`, `services/workflows.py`, `J.A.R.V.I.S. — Personal AI Operating System`, `api/workflows.py`, `_assign`, `test_naming.py`, `assemble`, `decisions.py`, `models.py`, `naming.py`, `run`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Should `20. IMPLEMENTATION SEQUENCE` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `post()` connect `get_or_404` to `json`, `connectors.py`, `Project`, `services/push.py`, `claude_nexus_hook.py`, `Agent`, `log`, `security.py`, `tokens.py`, `api/graph.py`, `api/memory.py`, `providers.py`, `api/workflows.py`, `mcp_client.py`, `sync`, `intelligence.py`, `assemble`, `decisions.py`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._