# Graph Report - NEXUS  (2026-11-29)

## Corpus Check
- 105 files · ~92,375 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 4, .ini 1, .mako 1)

## Summary
- 1438 nodes · 5436 edges · 73 communities (57 shown, 16 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 512 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `cfcfdb77`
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
- services/workflows.py
- .claude/CLAUDE.md
- get
- codebase_query
- connectors.py
- get
- sync
- indexing.py
- auth.py
- integrations.py
- providers.py
- models.py
- NEXUS — Intelligence & Memory OS
- ai.py
- db
- nexus
- Button
- package.json
- mcp_server.py
- intelligence.py
- get_or_404
- AgentRun
- Project
- tasks.py
- sync
- compilerOptions
- row
- ws
- tools.py
- sync
- test_intelligence.py
- hub.py
- security.py
- api/gateway.py
- unhandled
- graphify.py
- mcp_client.py
- test_platform.py
- 700df606cab8_initial_schema.py
- conftest.py
- json
- record
- detail
- nexus-start.sh
- context_preview
- NEXUS architecture
- services/documents.py
- test_gateway.py
- test_security.py
- re
- upsert_text
- DocPatch
- run_migrations_offline

## God Nodes (most connected - your core abstractions)
1. `get_or_404()` - 93 edges
2. `Agent` - 79 edges
3. `log()` - 79 edges
4. `get()` - 79 edges
5. `row()` - 79 edges
6. `Button()` - 77 edges
7. `Memory` - 62 edges
8. `useToast()` - 62 edges
9. `Task` - 60 edges
10. `Badge()` - 60 edges

## Surprising Connections (you probably didn't know these)
- `Querying` --references--> `codebase_query()`  [INFERRED]
  GRAPHIFY_GUIDE.md → backend/nexus/mcp_server.py
- `Database (Alembic migrations in `backend/migrations`)` --references--> `sync()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/records.py
- `Claude Code workflow (mandatory, mirrored in CLAUDE.md)` --references--> `sync()`  [INFERRED]
  GRAPHIFY_GUIDE.md → backend/nexus/services/records.py
- `Memory system` --references--> `find_similar()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/memory.py
- `Graphify in NEXUS` --references--> `search_graph()`  [INFERRED]
  GRAPHIFY_GUIDE.md → backend/nexus/mcp_server.py

## Import Cycles
- None detected.

## Communities (73 total, 16 thin omitted)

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

### Community 12 - "services/workflows.py"
Cohesion: 0.19
Nodes (11): bind_loop(), lifespan(), Notification, WorkflowRun, _detect_ollama(), run(), _do(), _field() (+3 more)

### Community 14 - "get"
Cohesion: 0.23
Nodes (11): create_edge(), create_entity(), delete_edge(), delete_entity(), EdgeIn, EntityIn, link_records(), meta() (+3 more)

### Community 15 - "codebase_query"
Cohesion: 0.25
Nodes (8): Claude Code workflow (mandatory, mirrored in CLAUDE.md), Exclusion rules and security, Graph location and structure, Graphify in NEXUS, Installation (done; verify with the commands below), Querying, Troubleshooting, Updating, and how staleness is detected

### Community 16 - "connectors.py"
Cohesion: 0.15
Nodes (34): chat_test(), ChatTest, create_integration(), create_mcp(), create_provider(), executions(), _i(), IntegrationIn (+26 more)

### Community 17 - "get"
Cohesion: 0.12
Nodes (20): catalog(), kinds(), codebase_node(), search(), diagnostics(), get_settings(), graphify_status(), graphify_update() (+12 more)

### Community 18 - "sync"
Cohesion: 0.05
Nodes (51): approve(), bulk(), Bulk, conflict(), consolidation(), create(), delete(), detail() (+43 more)

### Community 19 - "indexing.py"
Cohesion: 0.16
Nodes (11): SearchIndex, assemble(), chunk_text(), index(), _recency(), search(), similar_pairs(), unindex() (+3 more)

### Community 20 - "auth.py"
Cohesion: 0.32
Nodes (12): change_password(), Creds, login(), me(), PasswordChange, setup(), status(), User (+4 more)

### Community 21 - "integrations.py"
Cohesion: 0.20
Nodes (17): email_verify(), gcal_sync(), gcal_verify(), gdrive_sync(), gdrive_verify(), _get(), _gh_h(), gh_sync() (+9 more)

### Community 22 - "providers.py"
Cohesion: 0.17
Nodes (19): Provider, _anthropic_client(), base_url(), chat(), _chat_anthropic(), _chat_google(), _chat_openai(), check() (+11 more)

### Community 23 - "models.py"
Cohesion: 0.10
Nodes (14): run_migrations_online(), page(), router(), list_decisions(), list_documents(), activity(), Settings, get_db() (+6 more)

### Community 24 - "NEXUS — Intelligence & Memory OS"
Cohesion: 0.18
Nodes (7): Documentation, Environment variables (`.env`, prefix `NEXUS_`), NEXUS — Intelligence & Memory OS, Quick start, Run NEXUS as an app (no dev servers), Tests, What's inside

### Community 25 - "ai.py"
Cohesion: 0.20
Nodes (16): Ask, conversation(), ConvIn, ConvPatch, create_conversation(), delete_conversation(), extract_from_conversation(), list_conversations() (+8 more)

### Community 26 - "db"
Cohesion: 0.12
Nodes (16): environment, healthcheck, image, ports, restart, volumes, POSTGRES_DB, POSTGRES_PASSWORD (+8 more)

### Community 30 - "Button"
Cohesion: 0.06
Nodes (196): App(), ActionCentre(), BRIEF_KINDS, BriefingPanel(), BriefingView(), BriefKind, KIND_LABEL, KIND_TONE (+188 more)

### Community 31 - "package.json"
Cohesion: 0.05
Nodes (48): dependencies, cytoscape@^3.35.0, @fontsource/playfair-display@^5.3.0, @fontsource-variable/inter@^5.3.0, lucide-react@^1.81.0, react@^19.3.1, react-dom@^19.3.1, react-router-dom@^7.18.7 (+40 more)

### Community 32 - "mcp_server.py"
Cohesion: 0.12
Nodes (17): actor(), codebase_query(), create_memory(), create_task(), get_document(), get_memory(), graph_relationships(), list_decisions() (+9 more)

### Community 33 - "intelligence.py"
Cohesion: 0.14
Nodes (23): ActionState, actions(), analyse_decision(), apply_plan(), ask(), breakdown(), briefing(), _bullets() (+15 more)

### Community 34 - "get_or_404"
Cohesion: 0.07
Nodes (28): delete(), get_or_404(), delete_mcp(), delete_provider(), disconnect(), delete(), delete(), download() (+20 more)

### Community 35 - "AgentRun"
Cohesion: 0.13
Nodes (30): retry(), run_detail(), runs(), _agent_activity(), Agent, AgentRun, ToolExecution, cancel() (+22 more)

### Community 36 - "Project"
Cohesion: 0.12
Nodes (16): create(), list_projects(), progress(), ProjectIn, ProjectPatch, update(), reindex(), suggest() (+8 more)

### Community 37 - "tasks.py"
Cohesion: 0.21
Nodes (15): apply_task_update(), approve(), breakdown(), create(), detail(), list_tasks(), reject(), run_task() (+7 more)

### Community 38 - "sync"
Cohesion: 0.30
Nodes (14): link(), GraphEdge, GraphNode, edges_of(), ensure_node(), entity(), link(), link_refs() (+6 more)

### Community 39 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noUnusedLocals (+6 more)

### Community 40 - "row"
Cohesion: 0.07
Nodes (44): AgentIn, AgentPatch, cancel(), create(), detail(), list_agents(), meta(), _performance() (+36 more)

### Community 41 - "ws"
Cohesion: 0.50
Nodes (3): add_client(), remove_client(), ws()

### Community 42 - "tools.py"
Cohesion: 0.13
Nodes (28): Tool, delegate(), _allowed_project(), Ctx, execute(), _node(), run_tool(), specs_for() (+20 more)

### Community 43 - "sync"
Cohesion: 0.23
Nodes (7): analyse(), create(), DecisionIn, DecisionPatch, follow_up(), FollowUpIn, update()

### Community 44 - "test_intelligence.py"
Cohesion: 0.14
Nodes (13): parse_import(), iso(), _project(), test_action_centre_ranks_dismisses_snoozes_and_restores(), test_activity_feed_filters_by_project_and_date(), test_briefing_is_grounded_saved_and_survives_a_provider_failure(), down(), test_decision_history_analysis_follow_up_and_review() (+5 more)

### Community 45 - "hub.py"
Cohesion: 0.17
Nodes (15): actions(), _ai(), apply_plan(), ApplyIn, briefing(), BriefingIn, briefings(), overview() (+7 more)

### Community 46 - "security.py"
Cohesion: 0.22
Nodes (6): current_user(), limiter(), dep(), rate_limit(), read_token(), _sign()

### Community 47 - "api/gateway.py"
Cohesion: 0.15
Nodes (12): exchange(), ExchangeIn, recall(), RecallIn, token(), check(), create(), hash_token() (+4 more)

### Community 49 - "graphify.py"
Cohesion: 0.20
Nodes (11): codebase(), binary(), changed_since_graph(), codebase_graph(), _kind(), _load(), node_detail(), query() (+3 more)

### Community 50 - "mcp_client.py"
Cohesion: 0.30
Nodes (9): McpServer, call(), _call(), discover(), _list(), remove_tools(), _run(), _session() (+1 more)

### Community 52 - "700df606cab8_initial_schema.py"
Cohesion: 0.18
Nodes (4): upgrade(), upgrade(), upgrade(), upgrade()

### Community 54 - "conftest.py"
Cohesion: 0.17
Nodes (6): client(), db(), fake_llm(), install(), FakeLLM, migrated()

### Community 55 - "json"
Cohesion: 0.23
Nodes (6): main(), _clip(), last_exchange(), main(), post(), _text()

### Community 56 - "record"
Cohesion: 0.20
Nodes (8): log_exchange(), _extract(), record(), record_later(), work(), _session(), Claude gateway, Claude gateway: Claude thinks, NEXUS remembers

### Community 57 - "detail"
Cohesion: 0.17
Nodes (14): detail(), detail(), export(), neighborhood(), node(), overview(), _split(), insights() (+6 more)

### Community 59 - "context_preview"
Cohesion: 0.18
Nodes (7): context_preview(), Preview, render(), match_project(), _norm(), recall(), test_project_matching_by_folder()

### Community 60 - "NEXUS architecture"
Cohesion: 0.18
Nodes (11): Database (Alembic migrations in `backend/migrations`), Diagnostics, Integrations, Known limitations, Memory import and controls, Memory system, Model providers, NEXUS architecture (+3 more)

### Community 61 - "services/documents.py"
Cohesion: 0.29
Nodes (3): extract(), store(), upload_dir()

### Community 62 - "test_gateway.py"
Cohesion: 0.24
Nodes (5): wait(), test_exchanges_become_a_searchable_project_session(), test_gateway_needs_a_scoped_token(), test_hook_reads_the_last_exchange_only(), _token()

### Community 63 - "test_security.py"
Cohesion: 0.25
Nodes (3): test_rate_limit(), test_redact_key_value_pairs(), test_redact_known_secret_formats()

### Community 65 - "upsert_text"
Cohesion: 0.33
Nodes (4): upsert_text(), _files_root(), files_sync(), files_verify()

## Knowledge Gaps
- **2 isolated node(s):** `PATH`, `nexus`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 443 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Agent` connect `AgentRun` to `intelligence.py`, `get_or_404`, `Project`, `tasks.py`, `row`, `tools.py`, `services/workflows.py`, `hub.py`, `test_intelligence.py`, `sync`, `indexing.py`, `providers.py`, `models.py`, `record`, `ai.py`, `context_preview`, `detail`?**
  _High betweenness centrality (0.038) - this node is a cross-community bridge._
- **Are the 53 inferred relationships involving `Agent` (e.g. with `delete()` and `detail()`) actually correct?**
  _`Agent` has 53 INFERRED edges - model-reasoned connections that need verification._
- **What connects `PATH`, `nexus` to the rest of the system?**
  _2 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `SPEC.md` be split into smaller, more focused modules?**
  _Cohesion score 0.11764705882352941 - nodes in this community are weakly interconnected._
- **Why does `log()` connect `get_or_404` to `services/workflows.py`, `get`, `connectors.py`, `get`, `sync`, `auth.py`, `models.py`, `ai.py`, `intelligence.py`, `AgentRun`, `Project`, `tasks.py`, `sync`, `row`, `tools.py`, `sync`, `hub.py`, `api/gateway.py`, `record`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Should `20. IMPLEMENTATION SEQUENCE` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `Memory` connect `sync` to `mcp_server.py`, `intelligence.py`, `AgentRun`, `Project`, `tools.py`, `services/workflows.py`, `hub.py`, `get`, `indexing.py`, `models.py`, `detail`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._