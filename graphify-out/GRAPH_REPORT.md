# Graph Report - NEXUS  (2026-12-10)

## Corpus Check
- 135 files · ~122,245 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 4, .ini 1, .mako 1)

## Summary
- 1743 nodes · 6298 edges · 86 communities (58 shown, 28 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 456 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `7f48d811`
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
- services/memory.py
- get_or_404
- api/memory.py
- providers.py
- hub.py
- integrations.py
- services/agents.py
- mcp_client.py
- get
- intelligence.py
- db
- indexing.py
- nexus
- Button
- package.json
- mcp_server.py
- create_memory
- services/documents.py
- test_platform.py
- connectors.py
- Project
- services/push.py
- compilerOptions
- Agent
- split
- test_intelligence.py
- test_phase2.py
- test_memory_and_search.py
- J.A.R.V.I.S. — Personal AI Operating System
- 700df606cab8_initial_schema.py
- api/workflows.py
- codebase_query
- Project
- Session
- test_agents.py
- nexus-start.sh
- test_naming.py
- J.A.R.V.I.S. migration status
- run_migrations_offline
- decisions.py
- nexus-remote.sh
- run_migrations_online
- models.py
- conftest.py
- import_session_knowledge
- NEXUS architecture
- NEXUS on your iPhone
- log
- J.A.R.V.I.S. interface references
- naming.py

## God Nodes (most connected - your core abstractions)
1. `get_or_404()` - 102 edges
2. `log()` - 98 edges
3. `get()` - 91 edges
4. `row()` - 86 edges
5. `post()` - 83 edges
6. `Agent` - 82 edges
7. `Button()` - 81 edges
8. `useToast()` - 67 edges
9. `Project` - 64 edges
10. `Memory` - 63 edges

## Surprising Connections (you probably didn't know these)
- `Mobile access and cross-device use` --references--> `Notification`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/models.py
- `Component disposition` --references--> `current_user()`  [INFERRED]
  docs/JARVIS_TRANSITION_AUDIT.md → backend/nexus/security.py
- `Querying` --references--> `codebase_query()`  [INFERRED]
  GRAPHIFY_GUIDE.md → backend/nexus/mcp_server.py
- `Database (Alembic migrations in `backend/migrations`)` --references--> `sync()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/records.py
- `Repository capability audit` --references--> `sync()`  [INFERRED]
  docs/JARVIS_MIGRATION.md → backend/nexus/services/records.py

## Import Cycles
- 2-file cycle: `backend/nexus/models.py -> backend/nexus/services/colors.py -> backend/nexus/models.py`
- 2-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/models.py`
- 3-file cycle: `backend/nexus/events.py -> backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/events.py`
- 3-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/models.py`
- 3-file cycle: `backend/nexus/services/indexing.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py`
- 4-file cycle: `backend/nexus/events.py -> backend/nexus/security.py -> backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/events.py`
- 4-file cycle: `backend/nexus/events.py -> backend/nexus/services/settings_svc.py -> backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/events.py`
- 4-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/graph.py -> backend/nexus/models.py`
- 4-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py -> backend/nexus/models.py`
- 5-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py -> backend/nexus/security.py -> backend/nexus/models.py`
- 5-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py -> backend/nexus/services/settings_svc.py -> backend/nexus/models.py`

## Communities (86 total, 28 thin omitted)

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
Cohesion: 0.05
Nodes (40): change_password(), Creds, login(), me(), PasswordChange, setup(), sign_out_everywhere(), status() (+32 more)

### Community 14 - "api/graph.py"
Cohesion: 0.08
Nodes (47): detail(), detail(), codebase(), codebase_node(), create_edge(), create_entity(), delete_edge(), delete_entity() (+39 more)

### Community 15 - "tools.py"
Cohesion: 0.09
Nodes (35): unhandled(), codebase_query(), delegate(), _delegation_scope_fits(), _allowed_project(), _sensitive_access_allowed(), _can_read_ref(), Ctx (+27 more)

### Community 16 - "services/memory.py"
Cohesion: 0.09
Nodes (23): recall(), RecallIn, Conversation, MemorySource, Message, redact(), _exchange_memory(), _extract() (+15 more)

### Community 17 - "get_or_404"
Cohesion: 0.10
Nodes (21): delete_conversation(), get_or_404(), delete(), delete(), delete(), apply_task_update(), approve(), breakdown() (+13 more)

### Community 18 - "api/memory.py"
Cohesion: 0.09
Nodes (29): check_fresh(), approve(), bulk(), Bulk, conflict(), consolidation(), create(), delete() (+21 more)

### Community 19 - "providers.py"
Cohesion: 0.15
Nodes (22): chat_test(), Provider, _anthropic_client(), base_url(), chat(), _chat_anthropic(), _chat_google(), _chat_openai() (+14 more)

### Community 20 - "hub.py"
Cohesion: 0.17
Nodes (14): actions(), _ai(), apply_plan(), ApplyIn, briefing(), BriefingIn, briefings(), plan() (+6 more)

### Community 21 - "integrations.py"
Cohesion: 0.14
Nodes (22): extract(), upsert_text(), email_verify(), _files_root(), files_sync(), files_verify(), gcal_sync(), gcal_verify() (+14 more)

### Community 22 - "services/agents.py"
Cohesion: 0.15
Nodes (20): AgentRun, ModelAttempt, cancel(), _cancelled(), execute(), _execute_background(), _finish(), _history() (+12 more)

### Community 23 - "mcp_client.py"
Cohesion: 0.20
Nodes (15): create_mcp(), delete_mcp(), list_mcp(), _m(), test_mcp(), McpServer, Tool, call() (+7 more)

### Community 24 - "get"
Cohesion: 0.07
Nodes (27): context_preview(), conversation(), extract_from_conversation(), list_conversations(), Preview, remember(), Remember, _run_brief() (+19 more)

### Community 25 - "intelligence.py"
Cohesion: 0.14
Nodes (22): list_tasks(), ActionState, actions(), analyse_decision(), apply_plan(), ask(), breakdown(), briefing() (+14 more)

### Community 26 - "db"
Cohesion: 0.12
Nodes (16): environment, healthcheck, image, ports, restart, volumes, POSTGRES_DB, POSTGRES_PASSWORD (+8 more)

### Community 28 - "indexing.py"
Cohesion: 0.16
Nodes (10): SearchIndex, embed(), _hash_embed(), chunk_text(), index(), _recency(), search(), similar_pairs() (+2 more)

### Community 30 - "Button"
Cohesion: 0.05
Nodes (213): App(), ActionCentre(), BRIEF_KINDS, BriefingPanel(), BriefingView(), BriefKind, KIND_LABEL, KIND_TONE (+205 more)

### Community 31 - "package.json"
Cohesion: 0.05
Nodes (47): dependencies, cytoscape@^3.35.0, @fontsource/playfair-display@^5.3.0, @fontsource-variable/inter@^5.3.0, lucide-react@^1.81.0, react@^19.3.1, react-dom@^19.3.1, react-router-dom@^7.18.7 (+39 more)

### Community 32 - "mcp_server.py"
Cohesion: 0.14
Nodes (13): get_document(), get_memory(), graph_relationships(), list_decisions(), list_tasks(), project_context(), recall(), search_documents() (+5 more)

### Community 33 - "create_memory"
Cohesion: 0.19
Nodes (8): actor(), create_memory(), create_task(), update_memory(), update_task(), result_for(), Memory system, Workflows

### Community 34 - "services/documents.py"
Cohesion: 0.23
Nodes (3): Settings, store(), upload_dir()

### Community 36 - "connectors.py"
Cohesion: 0.15
Nodes (31): ChatTest, create_integration(), create_provider(), delete_provider(), disconnect(), executions(), _i(), IntegrationIn (+23 more)

### Community 37 - "Project"
Cohesion: 0.15
Nodes (11): _check_prefix(), check_title(), create(), naming_repair(), naming_resync(), ProjectIn, ProjectPatch, Repair (+3 more)

### Community 38 - "services/push.py"
Cohesion: 0.07
Nodes (21): devices(), key(), SubIn, subscribe(), test(), UnsubIn, unsubscribe(), broadcast() (+13 more)

### Community 39 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noUnusedLocals (+6 more)

### Community 40 - "Agent"
Cohesion: 0.13
Nodes (34): activate_lifecycle(), AgentIn, AgentPatch, approve_lifecycle(), cancel(), create(), delete(), detail() (+26 more)

### Community 41 - "split"
Cohesion: 0.18
Nodes (6): apply(), family_of_title(), _leading(), prefer(), split(), test_retrieval_prefers_the_requested_project()

### Community 42 - "test_intelligence.py"
Cohesion: 0.07
Nodes (26): bind_loop(), lifespan(), parse_import(), advance(), archive_expired(), _do(), _field(), matches() (+18 more)

### Community 44 - "test_phase2.py"
Cohesion: 0.05
Nodes (27): exchange(), ExchangeIn, token(), check(), create(), hash_token(), list_tokens(), revoke() (+19 more)

### Community 46 - "test_memory_and_search.py"
Cohesion: 0.43
Nodes (6): mk(), test_conflict_flagging(), test_consolidation_detects_duplicates_and_merge_supersedes(), test_hybrid_search_ranks_relevant_memory_first(), test_memory_crud_versions_and_provenance(), test_secrets_are_redacted_before_storage()

### Community 50 - "J.A.R.V.I.S. — Personal AI Operating System"
Cohesion: 0.15
Nodes (12): log_exchange(), Claude gateway, Claude gateway: Claude thinks, NEXUS remembers, Documentation, Environment variables (`.env`, prefix `NEXUS_`), J.A.R.V.I.S. migration, J.A.R.V.I.S. — Personal AI Operating System, NEXUS on your iPhone (+4 more)

### Community 52 - "700df606cab8_initial_schema.py"
Cohesion: 0.09
Nodes (14): upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+6 more)

### Community 53 - "api/workflows.py"
Cohesion: 0.19
Nodes (19): Action, approve(), create(), _decide(), delete(), detail(), draft(), DraftIn (+11 more)

### Community 54 - "codebase_query"
Cohesion: 0.17
Nodes (8): Claude Code workflow (mandatory, mirrored in CLAUDE.md), Exclusion rules and security, Graph location and structure, Graphify in NEXUS, Installation (done; verify with the commands below), Querying, Troubleshooting, Updating, and how staleness is detected

### Community 55 - "Project"
Cohesion: 0.09
Nodes (31): ImportIn, session_import(), overview(), insights(), _ref(), detail(), list_projects(), progress() (+23 more)

### Community 56 - "Session"
Cohesion: 0.40
Nodes (4): _drop_events(), _flush_events(), _pending(), _wants()

### Community 57 - "test_agents.py"
Cohesion: 0.35
Nodes (10): ToolExecution, _run(), test_agent_created_tasks_are_proposed(), test_agent_uses_context_and_tools(), test_cancellation_stops_before_next_model_call(), test_consequential_tool_requires_approval(), test_custom_agent_requires_isolated_lifecycle_before_activation(), test_delegation_and_depth_limit() (+2 more)

### Community 59 - "test_naming.py"
Cohesion: 0.10
Nodes (23): _assign(), next_color(), valid(), create(), _project(), _projects(), test_check_endpoint_reports_what_was_wrong(), test_corrections_are_logged() (+15 more)

### Community 60 - "J.A.R.V.I.S. migration status"
Cohesion: 0.08
Nodes (21): Backup and restore evidence (10 December 2026), First migration slice delivered, J.A.R.V.I.S. migration status, Memory preservation gate, Remaining foundation work, Repository capability audit, Target relationship, Verification status (+13 more)

### Community 63 - "decisions.py"
Cohesion: 0.20
Nodes (8): analyse(), create(), DecisionIn, DecisionPatch, follow_up(), FollowUpIn, list_decisions(), update()

### Community 66 - "models.py"
Cohesion: 0.12
Nodes (12): router(), search(), Base, get_db(), now(), ActivityEvent, created(), Notification (+4 more)

### Community 67 - "conftest.py"
Cohesion: 0.19
Nodes (6): client(), db(), fake_llm(), install(), FakeLLM, migrated()

### Community 69 - "import_session_knowledge"
Cohesion: 0.25
Nodes (6): import_session_knowledge(), Conventions and boundaries, graphify, J.A.R.V.I.S. / NEXUS — instructions for AI coding sessions, Mandatory Graphify-first workflow, Session import

### Community 71 - "NEXUS architecture"
Cohesion: 0.18
Nodes (11): Database (Alembic migrations in `backend/migrations`), Diagnostics, Integrations, Known limitations, Memory import and controls, Mobile access and cross-device use, Model providers, NEXUS architecture (+3 more)

### Community 72 - "NEXUS on your iPhone"
Cohesion: 0.20
Nodes (10): How it works, Install it on your Home Screen, NEXUS on your iPhone, Notifications, Offline, One-time setup, Same data on both devices, Security summary (+2 more)

### Community 73 - "log"
Cohesion: 0.08
Nodes (26): purge_transient(), DocPatch, download(), extract_memories(), extract_tasks(), link(), LinkIn, list_documents() (+18 more)

### Community 85 - "naming.py"
Cohesion: 0.13
Nodes (15): naming_state(), MemoryVersion, bare(), check(), diagnose(), _enforce(), graph_stale(), normalise() (+7 more)

## Knowledge Gaps
- **2 isolated node(s):** `nexus`, `PATH`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 554 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **28 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `J.A.R.V.I.S. — Personal AI Operating System` connect `J.A.R.V.I.S. — Personal AI Operating System` to `mcp_server.py`, `codebase_query`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **What connects `nexus`, `PATH` to the rest of the system?**
  _2 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `SPEC.md` be split into smaller, more focused modules?**
  _Cohesion score 0.11764705882352941 - nodes in this community are weakly interconnected._
- **Why does `External agents (MCP)` connect `mcp_server.py` to `create_memory`, `J.A.R.V.I.S. — Personal AI Operating System`, `import_session_knowledge`, `tools.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Should `20. IMPLEMENTATION SEQUENCE` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `log()` connect `log` to `security.py`, `api/graph.py`, `tools.py`, `services/memory.py`, `get_or_404`, `api/memory.py`, `hub.py`, `services/agents.py`, `mcp_client.py`, `intelligence.py`, `connectors.py`, `Project`, `services/push.py`, `Agent`, `test_intelligence.py`, `test_phase2.py`, `api/workflows.py`, `Project`, `Session`, `test_naming.py`, `decisions.py`, `models.py`, `import_session_knowledge`, `naming.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Should `7.3 Specialised agents` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._