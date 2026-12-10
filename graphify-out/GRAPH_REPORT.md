# Graph Report - NEXUS  (2026-12-02)

## Corpus Check
- 123 files · ~107,715 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 4, .ini 1, .mako 1)

## Summary
- 1639 nodes · 6056 edges · 74 communities (56 shown, 18 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 500 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `f38e5914`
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
- auth.py
- .claude/CLAUDE.md
- api/graph.py
- get
- tools.py
- mcp_client.py
- post
- naming.py
- projects.py
- integrations.py
- test_platform.py
- unhandled
- extract
- Conversation
- db
- nexus
- Button
- package.json
- mcp_server.py
- intelligence.py
- services/memory.py
- api/documents.py
- connectors.py
- subscribe
- sqlalchemy
- compilerOptions
- api/agents.py
- get_or_404
- session_import.py
- services/workflows.py
- security.py
- test_mobile.py
- Agent
- NEXUS architecture
- 700df606cab8_initial_schema.py
- _assign
- graphify.py
- codebase_query
- providers.py
- nexus-start.sh
- test_memory_and_search.py
- log
- test_gateway.py
- nexus-remote.sh
- system.py
- NEXUS architecture
- NEXUS on your iPhone
- indexing.py
- Provider
- split
- Settings

## God Nodes (most connected - your core abstractions)
1. `get_or_404()` - 96 edges
2. `log()` - 88 edges
3. `get()` - 84 edges
4. `Button()` - 81 edges
5. `row()` - 80 edges
6. `Agent` - 78 edges
7. `post()` - 75 edges
8. `Memory` - 67 edges
9. `useToast()` - 66 edges
10. `Project` - 64 edges

## Surprising Connections (you probably didn't know these)
- `Mobile access and cross-device use` --references--> `Notification`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/models.py
- `Database (Alembic migrations in `backend/migrations`)` --references--> `sync()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/records.py
- `Claude Code workflow (mandatory, mirrored in CLAUDE.md)` --references--> `sync()`  [INFERRED]
  GRAPHIFY_GUIDE.md → backend/nexus/services/records.py
- `Mandatory Graphify-first workflow` --references--> `log()`  [INFERRED]
  CLAUDE.md → backend/nexus/events.py
- `Agents and orchestration` --references--> `execute()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/agents.py

## Import Cycles
- 2-file cycle: `backend/nexus/models.py -> backend/nexus/services/colors.py -> backend/nexus/models.py`
- 2-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/models.py`
- 3-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/models.py`
- 3-file cycle: `backend/nexus/events.py -> backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/events.py`
- 3-file cycle: `backend/nexus/services/indexing.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py`
- 4-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/graph.py -> backend/nexus/models.py`
- 4-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py -> backend/nexus/models.py`
- 4-file cycle: `backend/nexus/events.py -> backend/nexus/security.py -> backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/events.py`
- 4-file cycle: `backend/nexus/events.py -> backend/nexus/services/settings_svc.py -> backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/events.py`
- 5-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py -> backend/nexus/security.py -> backend/nexus/models.py`
- 5-file cycle: `backend/nexus/models.py -> backend/nexus/services/naming.py -> backend/nexus/services/records.py -> backend/nexus/services/indexing.py -> backend/nexus/services/settings_svc.py -> backend/nexus/models.py`

## Communities (74 total, 18 thin omitted)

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

### Community 12 - "auth.py"
Cohesion: 0.10
Nodes (24): change_password(), Creds, login(), me(), PasswordChange, setup(), sign_out_everywhere(), status() (+16 more)

### Community 14 - "api/graph.py"
Cohesion: 0.13
Nodes (33): detail(), codebase(), create_edge(), create_entity(), delete_edge(), delete_entity(), EdgeIn, EntityIn (+25 more)

### Community 15 - "get"
Cohesion: 0.11
Nodes (13): meta(), runs(), catalog(), suggest(), create(), list_tokens(), revoke(), scopes() (+5 more)

### Community 16 - "tools.py"
Cohesion: 0.15
Nodes (25): Tool, _allowed_project(), Ctx, execute(), _node(), run_tool(), sync_registry(), _t_codebase_query() (+17 more)

### Community 17 - "mcp_client.py"
Cohesion: 0.23
Nodes (10): delete_mcp(), McpServer, call(), _call(), discover(), _list(), remove_tools(), _run() (+2 more)

### Community 18 - "post"
Cohesion: 0.08
Nodes (44): approve(), bulk(), Bulk, conflict(), consolidation(), create(), delete(), detail() (+36 more)

### Community 19 - "naming.py"
Cohesion: 0.13
Nodes (13): naming_state(), check(), diagnose(), _enforce(), graph_stale(), normalise(), prefix_for(), preview() (+5 more)

### Community 20 - "projects.py"
Cohesion: 0.18
Nodes (16): check_fresh(), _check_prefix(), check_title(), create(), delete(), detail(), list_projects(), naming_repair() (+8 more)

### Community 21 - "integrations.py"
Cohesion: 0.12
Nodes (22): extract(), store(), upload_dir(), upsert_text(), email_verify(), _files_root(), files_sync(), files_verify() (+14 more)

### Community 24 - "extract"
Cohesion: 0.15
Nodes (10): extract_memories(), extract_tasks(), summarize(), work(), extract(), parse(), _extract(), is_external() (+2 more)

### Community 25 - "Conversation"
Cohesion: 0.15
Nodes (12): conversation(), create_conversation(), delete_conversation(), extract_from_conversation(), list_conversations(), purge_transient(), remember(), _run_brief() (+4 more)

### Community 26 - "db"
Cohesion: 0.12
Nodes (16): environment, healthcheck, image, ports, restart, volumes, POSTGRES_DB, POSTGRES_PASSWORD (+8 more)

### Community 30 - "Button"
Cohesion: 0.05
Nodes (212): App(), ActionCentre(), BRIEF_KINDS, BriefingPanel(), BriefingView(), BriefKind, KIND_LABEL, KIND_TONE (+204 more)

### Community 31 - "package.json"
Cohesion: 0.05
Nodes (47): dependencies, cytoscape@^3.35.0, @fontsource/playfair-display@^5.3.0, @fontsource-variable/inter@^5.3.0, lucide-react@^1.81.0, react@^19.3.1, react-dom@^19.3.1, react-router-dom@^7.18.7 (+39 more)

### Community 32 - "mcp_server.py"
Cohesion: 0.09
Nodes (27): token(), check(), verify(), actor(), create_memory(), create_task(), get_document(), get_memory() (+19 more)

### Community 33 - "intelligence.py"
Cohesion: 0.08
Nodes (37): actions(), _ai(), apply_plan(), ApplyIn, briefing(), BriefingIn, briefings(), plan() (+29 more)

### Community 34 - "services/memory.py"
Cohesion: 0.20
Nodes (10): _project(), test_check_endpoint_reports_what_was_wrong(), test_corrections_resync_the_graph_and_mcp_reads_back(), test_every_write_path_reports_the_correction_the_same_way(), test_graph_resync_needs_approval_stays_in_the_project_and_verifies(), test_prefix_change_never_rewrites_until_approved(), test_prefix_is_stored_per_project(), test_prefix_validation() (+2 more)

### Community 35 - "api/documents.py"
Cohesion: 0.16
Nodes (12): page(), router(), detail(), DocPatch, download(), link(), LinkIn, list_documents() (+4 more)

### Community 36 - "connectors.py"
Cohesion: 0.14
Nodes (35): ChatTest, create_integration(), create_mcp(), create_provider(), disconnect(), executions(), _i(), IntegrationIn (+27 more)

### Community 37 - "subscribe"
Cohesion: 0.29
Nodes (5): SubIn, subscribe(), test(), UnsubIn, unsubscribe()

### Community 38 - "sqlalchemy"
Cohesion: 0.11
Nodes (5): search(), get_db(), now(), created(), updated()

### Community 39 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noUnusedLocals (+6 more)

### Community 40 - "api/agents.py"
Cohesion: 0.12
Nodes (22): AgentIn, AgentPatch, cancel(), create(), delete(), detail(), list_agents(), _performance() (+14 more)

### Community 41 - "get_or_404"
Cohesion: 0.13
Nodes (20): row(), update_tool(), overview(), export(), apply_task_update(), approve(), breakdown(), create() (+12 more)

### Community 42 - "session_import.py"
Cohesion: 0.18
Nodes (11): bare(), policies(), apply(), _find(), _overlap(), plan(), _project_id(), _ref() (+3 more)

### Community 44 - "services/workflows.py"
Cohesion: 0.06
Nodes (44): Action, approve(), create(), _decide(), delete(), detail(), draft(), DraftIn (+36 more)

### Community 46 - "security.py"
Cohesion: 0.12
Nodes (13): devices(), key(), Base, PushSubscription, Setting, _drop(), _flush(), _queue() (+5 more)

### Community 47 - "test_mobile.py"
Cohesion: 0.17
Nodes (6): broadcast(), push(), _flush_events(), test_in_app_notifications_are_pushed(), test_push_subscribe_deliver_and_prune(), __init__()

### Community 48 - "Agent"
Cohesion: 0.06
Nodes (53): Ask, context_preview(), ConvIn, ConvPatch, Preview, Remember, send(), Agent (+45 more)

### Community 50 - "NEXUS architecture"
Cohesion: 0.25
Nodes (8): Documentation, Environment variables (`.env`, prefix `NEXUS_`), NEXUS — Intelligence & Memory OS, NEXUS on your iPhone, Quick start, Run NEXUS as an app (no dev servers), Tests, What's inside

### Community 52 - "700df606cab8_initial_schema.py"
Cohesion: 0.10
Nodes (11): run_migrations_offline(), run_migrations_online(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+3 more)

### Community 53 - "_assign"
Cohesion: 0.33
Nodes (4): _assign(), next_color(), valid(), test_projects_get_distinct_colours_automatically()

### Community 54 - "graphify.py"
Cohesion: 0.07
Nodes (22): codebase_node(), graphify_status(), binary(), changed_since_graph(), codebase_graph(), _kind(), _load(), node_detail() (+14 more)

### Community 55 - "codebase_query"
Cohesion: 0.20
Nodes (10): codebase_query(), Agents and orchestration, Claude Code workflow (mandatory, mirrored in CLAUDE.md), Exclusion rules and security, Graph location and structure, Graphify in NEXUS, Installation (done; verify with the commands below), Querying (+2 more)

### Community 56 - "providers.py"
Cohesion: 0.19
Nodes (13): _anthropic_client(), base_url(), _chat_anthropic(), _chat_google(), _chat_openai(), check(), _gemini_schema(), _http() (+5 more)

### Community 60 - "test_memory_and_search.py"
Cohesion: 0.36
Nodes (7): mk(), test_agent_writes_are_proposed_and_need_approval(), test_conflict_flagging(), test_consolidation_detects_duplicates_and_merge_supersedes(), test_hybrid_search_ranks_relevant_memory_first(), test_memory_crud_versions_and_provenance(), test_secrets_are_redacted_before_storage()

### Community 61 - "log"
Cohesion: 0.11
Nodes (23): create(), DecisionIn, DecisionPatch, delete(), follow_up(), FollowUpIn, list_decisions(), update() (+15 more)

### Community 62 - "test_gateway.py"
Cohesion: 0.07
Nodes (22): exchange(), ExchangeIn, ImportIn, recall(), RecallIn, session_import(), ApiToken, match_project() (+14 more)

### Community 67 - "system.py"
Cohesion: 0.21
Nodes (14): activity(), _agent_activity(), dashboard(), get_settings(), graphify_update(), notifications(), put_setting(), read_all() (+6 more)

### Community 71 - "NEXUS architecture"
Cohesion: 0.14
Nodes (13): import_session_knowledge(), Database (Alembic migrations in `backend/migrations`), Diagnostics, Integrations, Known limitations, Memory import and controls, Mobile access and cross-device use, Model providers (+5 more)

### Community 72 - "NEXUS on your iPhone"
Cohesion: 0.11
Nodes (14): Conventions and boundaries, graphify, Mandatory Graphify-first workflow, NEXUS — instructions for AI coding sessions, How it works, Install it on your Home Screen, NEXUS on your iPhone, Notifications (+6 more)

### Community 73 - "indexing.py"
Cohesion: 0.14
Nodes (11): diagnostics(), SearchIndex, embed(), _hash_embed(), status(), chunk_text(), index(), _recency() (+3 more)

### Community 76 - "Provider"
Cohesion: 0.27
Nodes (9): chat_test(), Provider, chat(), _detect_ollama(), run(), test_anthropic_message_conversion_groups_tool_results(), test_gemini_schema_strips_unsupported_keys(), test_missing_key_is_a_clear_error() (+1 more)

### Community 77 - "split"
Cohesion: 0.18
Nodes (6): apply(), family_of_title(), _leading(), prefer(), split(), test_retrieval_prefers_the_requested_project()

## Knowledge Gaps
- **2 isolated node(s):** `nexus`, `PATH`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 516 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **18 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Agent` connect `Agent` to `intelligence.py`, `api/documents.py`, `system.py`, `sqlalchemy`, `api/agents.py`, `get_or_404`, `services/workflows.py`, `Provider`, `security.py`, `get`, `tools.py`, `projects.py`, `extract`, `Conversation`, `providers.py`, `log`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **What connects `nexus`, `PATH` to the rest of the system?**
  _2 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `SPEC.md` be split into smaller, more focused modules?**
  _Cohesion score 0.11764705882352941 - nodes in this community are weakly interconnected._
- **Why does `Memory` connect `post` to `get`, `tools.py`, `naming.py`, `projects.py`, `extract`, `mcp_server.py`, `intelligence.py`, `services/memory.py`, `api/documents.py`, `sqlalchemy`, `get_or_404`, `services/workflows.py`, `security.py`, `Agent`, `test_memory_and_search.py`, `log`, `test_gateway.py`, `system.py`, `indexing.py`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Should `20. IMPLEMENTATION SEQUENCE` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `log()` connect `log` to `auth.py`, `api/graph.py`, `get`, `tools.py`, `post`, `naming.py`, `projects.py`, `extract`, `Conversation`, `intelligence.py`, `api/documents.py`, `connectors.py`, `subscribe`, `sqlalchemy`, `api/agents.py`, `get_or_404`, `services/workflows.py`, `Agent`, `test_gateway.py`, `system.py`, `NEXUS on your iPhone`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Should `7.3 Specialised agents` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._