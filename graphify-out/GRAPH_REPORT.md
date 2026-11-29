# Graph Report - NEXUS  (2026-11-29)

## Corpus Check
- 113 files · ~98,102 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 4, .ini 1, .mako 1)

## Summary
- 1516 nodes · 5655 edges · 77 communities (55 shown, 22 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 527 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `c6051f74`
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
- run
- .claude/CLAUDE.md
- get
- codebase_query
- connectors.py
- get_or_404
- api/memory.py
- models.py
- security.py
- integrations.py
- providers.py
- main.py
- NEXUS — Intelligence & Memory OS
- ai.py
- db
- nexus
- Button
- package.json
- mcp_server.py
- intelligence.py
- drop
- AgentRun
- Agent
- row
- sync
- compilerOptions
- api/agents.py
- route
- search
- test_intelligence.py
- hub.py
- services/push.py
- test_phase2.py
- unhandled
- graphify.py
- NEXUS on your iPhone
- test_platform.py
- 700df606cab8_initial_schema.py
- conftest.py
- json
- log
- README.md
- nexus-start.sh
- test_memory_and_search.py
- NEXUS architecture
- Workflow
- test_gateway.py
- test_security.py
- nexus-remote.sh
- upload
- env.py

## God Nodes (most connected - your core abstractions)
1. `get_or_404()` - 93 edges
2. `log()` - 84 edges
3. `get()` - 82 edges
4. `row()` - 79 edges
5. `Agent` - 79 edges
6. `Button()` - 79 edges
7. `Memory` - 66 edges
8. `useToast()` - 65 edges
9. `Task` - 60 edges
10. `Badge()` - 60 edges

## Surprising Connections (you probably didn't know these)
- `Mobile access and cross-device use` --references--> `Notification`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/models.py
- `Database (Alembic migrations in `backend/migrations`)` --references--> `sync()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/records.py
- `Memory system` --references--> `find_similar()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/memory.py
- `Mandatory Graphify-first workflow` --references--> `log()`  [INFERRED]
  CLAUDE.md → backend/nexus/events.py
- `Claude Code workflow (mandatory, mirrored in CLAUDE.md)` --references--> `sync()`  [INFERRED]
  GRAPHIFY_GUIDE.md → backend/nexus/services/records.py

## Import Cycles
- None detected.

## Communities (77 total, 22 thin omitted)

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

### Community 14 - "get"
Cohesion: 0.10
Nodes (35): detail(), detail(), codebase_node(), create_edge(), create_entity(), delete_edge(), delete_entity(), EdgeIn (+27 more)

### Community 15 - "codebase_query"
Cohesion: 0.20
Nodes (10): codebase_query(), Agents and orchestration, Claude Code workflow (mandatory, mirrored in CLAUDE.md), Exclusion rules and security, Graph location and structure, Graphify in NEXUS, Installation (done; verify with the commands below), Querying (+2 more)

### Community 16 - "connectors.py"
Cohesion: 0.06
Nodes (68): catalog(), chat_test(), ChatTest, create_integration(), create_mcp(), create_provider(), delete_mcp(), delete_provider() (+60 more)

### Community 17 - "get_or_404"
Cohesion: 0.14
Nodes (17): get_or_404(), revoke(), Action, approve(), create(), _decide(), delete(), detail() (+9 more)

### Community 18 - "api/memory.py"
Cohesion: 0.11
Nodes (25): bulk(), Bulk, conflict(), consolidation(), create(), delete(), detail(), import_memories() (+17 more)

### Community 19 - "models.py"
Cohesion: 0.15
Nodes (7): Message, SearchIndex, Setting, redact(), chunk_text(), index(), _recency()

### Community 20 - "security.py"
Cohesion: 0.11
Nodes (18): change_password(), Creds, login(), me(), PasswordChange, setup(), status(), Settings (+10 more)

### Community 21 - "integrations.py"
Cohesion: 0.11
Nodes (24): extract(), store(), upload_dir(), upsert_text(), email_verify(), _files_root(), files_sync(), files_verify() (+16 more)

### Community 22 - "providers.py"
Cohesion: 0.19
Nodes (18): Provider, _anthropic_client(), base_url(), chat(), _chat_anthropic(), _chat_google(), _chat_openai(), check() (+10 more)

### Community 23 - "main.py"
Cohesion: 0.12
Nodes (11): check_fresh(), router(), RunTaskIn, TaskIn, TaskPatch, TokenIn, get_db(), now() (+3 more)

### Community 24 - "NEXUS — Intelligence & Memory OS"
Cohesion: 0.17
Nodes (11): log_exchange(), Claude gateway, Claude gateway: Claude thinks, NEXUS remembers, Documentation, Environment variables (`.env`, prefix `NEXUS_`), NEXUS — Intelligence & Memory OS, NEXUS on your iPhone, Quick start (+3 more)

### Community 25 - "ai.py"
Cohesion: 0.14
Nodes (14): Ask, context_preview(), conversation(), ConvIn, ConvPatch, create_conversation(), extract_from_conversation(), list_conversations() (+6 more)

### Community 26 - "db"
Cohesion: 0.12
Nodes (16): environment, healthcheck, image, ports, restart, volumes, POSTGRES_DB, POSTGRES_PASSWORD (+8 more)

### Community 30 - "Button"
Cohesion: 0.05
Nodes (202): App(), ActionCentre(), BRIEF_KINDS, BriefingPanel(), BriefingView(), BriefKind, KIND_LABEL, KIND_TONE (+194 more)

### Community 31 - "package.json"
Cohesion: 0.05
Nodes (48): dependencies, cytoscape@^3.35.0, @fontsource/playfair-display@^5.3.0, @fontsource-variable/inter@^5.3.0, lucide-react@^1.81.0, react@^19.3.1, react-dom@^19.3.1, react-router-dom@^7.18.7 (+40 more)

### Community 32 - "mcp_server.py"
Cohesion: 0.12
Nodes (16): actor(), create_memory(), create_task(), get_document(), get_memory(), graph_relationships(), list_decisions(), list_tasks() (+8 more)

### Community 33 - "intelligence.py"
Cohesion: 0.15
Nodes (21): ActionState, WorkflowRun, actions(), analyse_decision(), apply_plan(), ask(), breakdown(), briefing() (+13 more)

### Community 34 - "drop"
Cohesion: 0.11
Nodes (11): delete_conversation(), delete(), delete(), delete(), list_projects(), ProjectIn, ProjectPatch, update() (+3 more)

### Community 35 - "AgentRun"
Cohesion: 0.08
Nodes (42): _run_brief(), AgentRun, ToolExecution, cancel(), _cancelled(), _clip(), delegate(), execute() (+34 more)

### Community 36 - "Agent"
Cohesion: 0.09
Nodes (40): overview(), progress(), reindex(), search(), suggest(), activity(), _agent_activity(), dashboard() (+32 more)

### Community 37 - "row"
Cohesion: 0.10
Nodes (24): sign_out_everywhere(), page(), row(), executions(), analyse(), create(), DecisionIn, DecisionPatch (+16 more)

### Community 38 - "sync"
Cohesion: 0.27
Nodes (12): insights(), _ref(), GraphEdge, GraphNode, edges_of(), ensure_node(), entity(), link() (+4 more)

### Community 39 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noUnusedLocals (+6 more)

### Community 40 - "api/agents.py"
Cohesion: 0.15
Nodes (19): AgentIn, AgentPatch, cancel(), create(), delete(), detail(), list_agents(), meta() (+11 more)

### Community 41 - "route"
Cohesion: 0.29
Nodes (5): extract_memories(), extract_tasks(), summarize(), is_external(), route()

### Community 42 - "search"
Cohesion: 0.17
Nodes (7): search(), similar_pairs(), consolidate(), _t_memory_review(), _t_search_knowledge(), test_agent_writes_are_proposed_and_need_approval(), Retrieval and context assembly

### Community 44 - "test_intelligence.py"
Cohesion: 0.06
Nodes (24): exchange(), ExchangeIn, recall(), RecallIn, render(), match_project(), _norm(), recall() (+16 more)

### Community 45 - "hub.py"
Cohesion: 0.16
Nodes (15): actions(), _ai(), apply_plan(), ApplyIn, briefing(), BriefingIn, briefings(), plan() (+7 more)

### Community 46 - "services/push.py"
Cohesion: 0.06
Nodes (22): devices(), key(), SubIn, subscribe(), test(), UnsubIn, broadcast(), push() (+14 more)

### Community 47 - "test_phase2.py"
Cohesion: 0.09
Nodes (11): token(), check(), hash_token(), verify(), main(), extract(), parse(), test_extraction_creates_reviewable_deduplicated_memories() (+3 more)

### Community 49 - "graphify.py"
Cohesion: 0.16
Nodes (13): codebase(), graphify_status(), binary(), changed_since_graph(), codebase_graph(), _kind(), _load(), node_detail() (+5 more)

### Community 50 - "NEXUS on your iPhone"
Cohesion: 0.20
Nodes (10): How it works, Install it on your Home Screen, NEXUS on your iPhone, Notifications, Offline, One-time setup, Same data on both devices, Security summary (+2 more)

### Community 52 - "700df606cab8_initial_schema.py"
Cohesion: 0.13
Nodes (6): upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade()

### Community 54 - "conftest.py"
Cohesion: 0.21
Nodes (6): client(), db(), fake_llm(), install(), FakeLLM, migrated()

### Community 55 - "json"
Cohesion: 0.22
Nodes (5): test_hook_reads_the_last_exchange_only(), last_exchange(), main(), _prompt(), _text()

### Community 56 - "log"
Cohesion: 0.12
Nodes (22): follow_up(), split(), unsubscribe(), log(), _pending(), _wants(), MemorySource, _exchange_memory() (+14 more)

### Community 57 - "README.md"
Cohesion: 0.22
Nodes (4): Conventions and boundaries, graphify, Mandatory Graphify-first workflow, NEXUS — instructions for AI coding sessions

### Community 59 - "test_memory_and_search.py"
Cohesion: 0.43
Nodes (6): mk(), test_conflict_flagging(), test_consolidation_detects_duplicates_and_merge_supersedes(), test_hybrid_search_ranks_relevant_memory_first(), test_memory_crud_versions_and_provenance(), test_secrets_are_redacted_before_storage()

### Community 60 - "NEXUS architecture"
Cohesion: 0.17
Nodes (12): Database (Alembic migrations in `backend/migrations`), Diagnostics, Integrations, Known limitations, Memory import and controls, Memory system, Mobile access and cross-device use, Model providers (+4 more)

### Community 61 - "Workflow"
Cohesion: 0.67
Nodes (4): Workflow, _event_worker(), on_event(), test_agent_events_cannot_loop_workflows()

### Community 62 - "test_gateway.py"
Cohesion: 0.33
Nodes (5): wait(), test_each_exchange_is_one_memory_updated_by_turn(), test_exchanges_become_a_searchable_project_session(), test_gateway_needs_a_scoped_token(), _token()

### Community 63 - "test_security.py"
Cohesion: 0.17
Nodes (6): dep(), make_token(), rate_limit(), test_rate_limit(), test_redact_key_value_pairs(), test_redact_known_secret_formats()

### Community 66 - "upload"
Cohesion: 0.18
Nodes (7): DocPatch, download(), link(), LinkIn, list_documents(), update(), upload()

## Knowledge Gaps
- **2 isolated node(s):** `nexus`, `PATH`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 481 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **22 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `log()` connect `log` to `get`, `connectors.py`, `get_or_404`, `api/memory.py`, `models.py`, `security.py`, `ai.py`, `intelligence.py`, `drop`, `AgentRun`, `Agent`, `row`, `api/agents.py`, `route`, `hub.py`, `services/push.py`, `test_phase2.py`, `README.md`, `upload`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 53 inferred relationships involving `Agent` (e.g. with `delete()` and `detail()`) actually correct?**
  _`Agent` has 53 INFERRED edges - model-reasoned connections that need verification._
- **What connects `nexus`, `PATH` to the rest of the system?**
  _2 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `SPEC.md` be split into smaller, more focused modules?**
  _Cohesion score 0.11764705882352941 - nodes in this community are weakly interconnected._
- **Why does `External agents (MCP)` connect `mcp_server.py` to `NEXUS — Intelligence & Memory OS`, `Agent`, `codebase_query`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._
- **Should `20. IMPLEMENTATION SEQUENCE` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `Agent` connect `Agent` to `intelligence.py`, `AgentRun`, `row`, `api/agents.py`, `route`, `run`, `hub.py`, `get`, `test_phase2.py`, `connectors.py`, `get_or_404`, `test_intelligence.py`, `models.py`, `providers.py`, `main.py`, `log`, `ai.py`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._