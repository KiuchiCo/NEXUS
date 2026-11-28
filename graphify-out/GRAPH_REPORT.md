# Graph Report - NEXUS  (2026-11-29)

## Corpus Check
- 100 files · ~89,672 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 4, .ini 1, .mako 1)

## Summary
- 1386 nodes · 5220 edges · 63 communities (46 shown, 17 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 403 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `58c462c2`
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
- get_or_404
- specs_for
- sync
- Agent
- security.py
- integrations.py
- test_agents.py
- ai.py
- NEXUS — Intelligence & Memory OS
- test_phase2.py
- db
- nexus
- Button
- package.json
- session
- intelligence.py
- get_or_404
- AgentRun
- get
- tasks.py
- sqlalchemy
- compilerOptions
- row
- events.py
- tools.py
- sync
- test_intelligence.py
- conftest.py
- models.py
- tokens.py
- unhandled
- sync
- nexus-start.sh
- services/documents.py
- NEXUS architecture
- config.py
- _files_root

## God Nodes (most connected - your core abstractions)
1. `get_or_404()` - 93 edges
2. `row()` - 79 edges
3. `log()` - 78 edges
4. `Button()` - 77 edges
5. `get()` - 77 edges
6. `Agent` - 71 edges
7. `useToast()` - 62 edges
8. `Badge()` - 60 edges
9. `Memory` - 57 edges
10. `Loading()` - 57 edges

## Surprising Connections (you probably didn't know these)
- `Mandatory Graphify-first workflow` --references--> `log()`  [INFERRED]
  CLAUDE.md → backend/nexus/events.py
- `Memory system` --references--> `find_similar()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/memory.py
- `Database (Alembic migrations in `backend/migrations`)` --references--> `sync()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/records.py
- `Claude Code workflow (mandatory, mirrored in CLAUDE.md)` --references--> `sync()`  [INFERRED]
  GRAPHIFY_GUIDE.md → backend/nexus/services/records.py
- `Conventions and boundaries` --references--> `encrypt()`  [INFERRED]
  CLAUDE.md → backend/nexus/security.py

## Import Cycles
- None detected.

## Communities (63 total, 17 thin omitted)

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
Cohesion: 0.18
Nodes (19): lifespan(), Approval, Workflow, WorkflowRun, advance(), archive_expired(), _do(), _event_worker() (+11 more)

### Community 14 - "get"
Cohesion: 0.08
Nodes (47): codebase(), codebase_node(), create_edge(), create_entity(), delete_edge(), delete_entity(), EdgeIn, EntityIn (+39 more)

### Community 15 - "codebase_query"
Cohesion: 0.20
Nodes (10): codebase_query(), Agents and orchestration, Claude Code workflow (mandatory, mirrored in CLAUDE.md), Exclusion rules and security, Graph location and structure, Graphify in NEXUS, Installation (done; verify with the commands below), Querying (+2 more)

### Community 16 - "get_or_404"
Cohesion: 0.05
Nodes (71): catalog(), chat_test(), ChatTest, create_integration(), create_mcp(), create_provider(), delete_mcp(), delete_provider() (+63 more)

### Community 18 - "sync"
Cohesion: 0.09
Nodes (36): approve(), bulk(), Bulk, conflict(), consolidation(), create(), delete(), detail() (+28 more)

### Community 19 - "Agent"
Cohesion: 0.12
Nodes (26): AgentIn, AgentPatch, cancel(), create(), delete(), detail(), list_agents(), meta() (+18 more)

### Community 20 - "security.py"
Cohesion: 0.06
Nodes (36): change_password(), Creds, login(), me(), PasswordChange, setup(), status(), User (+28 more)

### Community 21 - "integrations.py"
Cohesion: 0.20
Nodes (17): email_verify(), gcal_sync(), gcal_verify(), gdrive_sync(), gdrive_verify(), _get(), _gh_h(), gh_sync() (+9 more)

### Community 22 - "test_agents.py"
Cohesion: 0.23
Nodes (11): ToolExecution, assemble(), _run(), test_agent_created_tasks_are_proposed(), test_agent_uses_context_and_tools(), test_cancellation_stops_before_next_model_call(), test_consequential_tool_requires_approval(), test_context_respects_privacy_and_project_access() (+3 more)

### Community 23 - "ai.py"
Cohesion: 0.10
Nodes (17): Ask, context_preview(), conversation(), ConvIn, ConvPatch, delete_conversation(), extract_from_conversation(), list_conversations() (+9 more)

### Community 24 - "NEXUS — Intelligence & Memory OS"
Cohesion: 0.13
Nodes (11): Conventions and boundaries, graphify, Mandatory Graphify-first workflow, NEXUS — instructions for AI coding sessions, Documentation, Environment variables (`.env`, prefix `NEXUS_`), NEXUS — Intelligence & Memory OS, Quick start (+3 more)

### Community 25 - "test_phase2.py"
Cohesion: 0.08
Nodes (10): verify(), after_run(), work(), extract(), parse(), test_agent_duplicate_reinforces_instead_of_duplicating(), test_extraction_creates_reviewable_deduplicated_memories(), test_extraction_parse_is_defensive() (+2 more)

### Community 26 - "db"
Cohesion: 0.12
Nodes (16): environment, healthcheck, image, ports, restart, volumes, POSTGRES_DB, POSTGRES_PASSWORD (+8 more)

### Community 30 - "Button"
Cohesion: 0.06
Nodes (196): App(), ActionCentre(), BRIEF_KINDS, BriefingPanel(), BriefingView(), BriefKind, KIND_LABEL, KIND_TONE (+188 more)

### Community 31 - "package.json"
Cohesion: 0.05
Nodes (48): dependencies, cytoscape@^3.35.0, @fontsource/playfair-display@^5.3.0, @fontsource-variable/inter@^5.3.0, lucide-react@^1.81.0, react@^19.3.1, react-dom@^19.3.1, react-router-dom@^7.18.7 (+40 more)

### Community 32 - "session"
Cohesion: 0.12
Nodes (18): actor(), create_memory(), create_task(), get_document(), get_memory(), graph_relationships(), list_decisions(), list_tasks() (+10 more)

### Community 33 - "intelligence.py"
Cohesion: 0.08
Nodes (39): actions(), _ai(), apply_plan(), ApplyIn, briefing(), BriefingIn, briefings(), overview() (+31 more)

### Community 34 - "get_or_404"
Cohesion: 0.14
Nodes (12): detail(), DocPatch, download(), extract_memories(), extract_tasks(), link(), LinkIn, list_documents() (+4 more)

### Community 35 - "AgentRun"
Cohesion: 0.25
Nodes (17): AgentRun, Message, redact(), cancel(), _cancelled(), _clip(), execute(), _execute_background() (+9 more)

### Community 36 - "get"
Cohesion: 0.17
Nodes (15): activity(), _agent_activity(), dashboard(), diagnostics(), get_settings(), graphify_update(), notifications(), put_setting() (+7 more)

### Community 37 - "tasks.py"
Cohesion: 0.21
Nodes (15): apply_task_update(), approve(), breakdown(), create(), delete(), detail(), list_tasks(), reject() (+7 more)

### Community 38 - "sqlalchemy"
Cohesion: 0.14
Nodes (5): run_migrations_offline(), run_migrations_online(), upgrade(), upgrade(), upgrade()

### Community 39 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noUnusedLocals (+6 more)

### Community 40 - "row"
Cohesion: 0.18
Nodes (18): row(), Action, approve(), create(), _decide(), delete(), detail(), draft() (+10 more)

### Community 41 - "events.py"
Cohesion: 0.15
Nodes (8): add_client(), bind_loop(), broadcast(), _drop_events(), _flush_events(), _pending(), remove_client(), ws()

### Community 42 - "tools.py"
Cohesion: 0.16
Nodes (25): delegate(), _allowed_project(), Ctx, execute(), _node(), run_tool(), _t_codebase_query(), _t_create_task() (+17 more)

### Community 43 - "sync"
Cohesion: 0.23
Nodes (13): get_or_404(), page(), analyse(), create(), DecisionIn, DecisionPatch, delete(), detail() (+5 more)

### Community 44 - "test_intelligence.py"
Cohesion: 0.13
Nodes (14): render(), parse_import(), iso(), _project(), test_action_centre_ranks_dismisses_snoozes_and_restores(), test_activity_feed_filters_by_project_and_date(), test_briefing_is_grounded_saved_and_survives_a_provider_failure(), down() (+6 more)

### Community 45 - "conftest.py"
Cohesion: 0.19
Nodes (6): client(), db(), fake_llm(), install(), FakeLLM, migrated()

### Community 46 - "models.py"
Cohesion: 0.21
Nodes (6): now(), created(), Setting, updated(), all_settings(), put()

### Community 47 - "tokens.py"
Cohesion: 0.22
Nodes (6): create(), hash_token(), list_tokens(), revoke(), TokenIn, ApiToken

### Community 57 - "sync"
Cohesion: 0.11
Nodes (21): create_conversation(), delete(), create(), delete(), detail(), list_projects(), progress(), ProjectIn (+13 more)

### Community 59 - "services/documents.py"
Cohesion: 0.22
Nodes (5): extract(), store(), upload_dir(), upsert_text(), files_sync()

### Community 60 - "NEXUS architecture"
Cohesion: 0.18
Nodes (11): Database (Alembic migrations in `backend/migrations`), Diagnostics, Integrations, Known limitations, Memory import and controls, Memory system, Model providers, NEXUS architecture (+3 more)

## Knowledge Gaps
- **2 isolated node(s):** `nexus`, `PATH`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 424 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **17 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_or_404()` connect `sync` to `intelligence.py`, `get_or_404`, `tasks.py`, `row`, `get`, `tokens.py`, `get_or_404`, `sync`, `Agent`, `ai.py`, `sync`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **What connects `nexus`, `PATH` to the rest of the system?**
  _2 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `SPEC.md` be split into smaller, more focused modules?**
  _Cohesion score 0.11764705882352941 - nodes in this community are weakly interconnected._
- **Why does `Agent` connect `intelligence.py` to `get_or_404`, `AgentRun`, `get`, `tasks.py`, `row`, `tools.py`, `services/workflows.py`, `test_intelligence.py`, `models.py`, `get_or_404`, `specs_for`, `Agent`, `test_agents.py`, `ai.py`, `sync`, `test_phase2.py`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **Should `20. IMPLEMENTATION SEQUENCE` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `log()` connect `Agent` to `services/workflows.py`, `get`, `get_or_404`, `sync`, `security.py`, `ai.py`, `NEXUS — Intelligence & Memory OS`, `test_phase2.py`, `intelligence.py`, `get_or_404`, `AgentRun`, `get`, `tasks.py`, `row`, `events.py`, `tools.py`, `sync`, `tokens.py`, `sync`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Should `7.3 Specialised agents` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._