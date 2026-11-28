# Graph Report - NEXUS  (2026-11-29)

## Corpus Check
- 100 files · ~88,577 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 4, .ini 1, .mako 1)

## Summary
- 1383 nodes · 5215 edges · 59 communities (45 shown, 14 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 401 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `477f0a0e`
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
- graphify.py
- get_or_404
- seed.py
- sync
- Agent
- security.py
- integrations.py
- test_agents.py
- ai.py
- NEXUS architecture
- services/agents.py
- db
- nexus
- Button
- package.json
- session
- intelligence.py
- get_or_404
- indexing.py
- get
- tasks.py
- sqlalchemy
- compilerOptions
- row
- hub.py
- tools.py
- sync
- test_intelligence.py
- test_security.py
- models.py
- tokens.py
- unhandled
- detail
- nexus-start.sh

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
- `Memory system` --references--> `find_similar()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/memory.py
- `Database (Alembic migrations in `backend/migrations`)` --references--> `sync()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/records.py
- `Claude Code workflow (mandatory, mirrored in CLAUDE.md)` --references--> `sync()`  [INFERRED]
  GRAPHIFY_GUIDE.md → backend/nexus/services/records.py
- `Mandatory Graphify-first workflow` --references--> `log()`  [INFERRED]
  CLAUDE.md → backend/nexus/events.py
- `Agents and orchestration` --references--> `execute()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/services/agents.py

## Import Cycles
- None detected.

## Communities (59 total, 14 thin omitted)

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
Cohesion: 0.17
Nodes (18): Tool, run_tool(), advance(), archive_expired(), _do(), _event_worker(), _field(), matches() (+10 more)

### Community 14 - "get"
Cohesion: 0.12
Nodes (35): detail(), codebase(), codebase_node(), create_edge(), create_entity(), delete_edge(), delete_entity(), EdgeIn (+27 more)

### Community 15 - "graphify.py"
Cohesion: 0.16
Nodes (13): binary(), changed_since_graph(), codebase_graph(), _kind(), _load(), node_detail(), query(), _run() (+5 more)

### Community 16 - "get_or_404"
Cohesion: 0.06
Nodes (71): catalog(), chat_test(), ChatTest, create_integration(), create_mcp(), create_provider(), delete_mcp(), delete_provider() (+63 more)

### Community 17 - "seed.py"
Cohesion: 0.20
Nodes (6): bind_loop(), lifespan(), _detect_ollama(), run(), specs_for(), sync_registry()

### Community 18 - "sync"
Cohesion: 0.08
Nodes (44): approve(), bulk(), Bulk, conflict(), consolidation(), create(), delete(), detail() (+36 more)

### Community 19 - "Agent"
Cohesion: 0.14
Nodes (27): AgentIn, AgentPatch, cancel(), create(), delete(), detail(), list_agents(), meta() (+19 more)

### Community 20 - "security.py"
Cohesion: 0.16
Nodes (18): change_password(), Creds, login(), me(), PasswordChange, setup(), status(), User (+10 more)

### Community 21 - "integrations.py"
Cohesion: 0.05
Nodes (31): extract(), store(), upload_dir(), upsert_text(), email_verify(), _files_root(), files_sync(), files_verify() (+23 more)

### Community 22 - "test_agents.py"
Cohesion: 0.40
Nodes (9): ToolExecution, _run(), test_agent_created_tasks_are_proposed(), test_agent_uses_context_and_tools(), test_cancellation_stops_before_next_model_call(), test_consequential_tool_requires_approval(), test_delegation_and_depth_limit(), test_no_provider_fails_clearly() (+1 more)

### Community 23 - "ai.py"
Cohesion: 0.08
Nodes (20): Ask, context_preview(), conversation(), ConvIn, ConvPatch, create_conversation(), delete_conversation(), extract_from_conversation() (+12 more)

### Community 24 - "NEXUS architecture"
Cohesion: 0.07
Nodes (24): codebase_query(), Agents and orchestration, Database (Alembic migrations in `backend/migrations`), Integrations, Known limitations, Memory system, Model providers, NEXUS architecture (+16 more)

### Community 25 - "services/agents.py"
Cohesion: 0.05
Nodes (30): add_client(), broadcast(), _drop_events(), _flush_events(), _pending(), remove_client(), _wants(), ws() (+22 more)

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
Cohesion: 0.14
Nodes (22): ActionState, actions(), analyse_decision(), apply_plan(), ask(), breakdown(), briefing(), _bullets() (+14 more)

### Community 34 - "get_or_404"
Cohesion: 0.14
Nodes (17): get_or_404(), page(), executions(), delete(), DocPatch, download(), extract_memories(), extract_tasks() (+9 more)

### Community 35 - "indexing.py"
Cohesion: 0.17
Nodes (9): embed(), _hash_embed(), chunk_text(), index(), _recency(), search(), similar_pairs(), unindex() (+1 more)

### Community 36 - "get"
Cohesion: 0.11
Nodes (23): search(), suggest(), activity(), _agent_activity(), dashboard(), diagnostics(), export(), get_settings() (+15 more)

### Community 37 - "tasks.py"
Cohesion: 0.21
Nodes (15): apply_task_update(), approve(), breakdown(), create(), delete(), detail(), list_tasks(), reject() (+7 more)

### Community 38 - "sqlalchemy"
Cohesion: 0.27
Nodes (3): upgrade(), upgrade(), upgrade()

### Community 39 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noUnusedLocals (+6 more)

### Community 40 - "row"
Cohesion: 0.19
Nodes (21): row(), Action, approve(), create(), _decide(), delete(), detail(), draft() (+13 more)

### Community 41 - "hub.py"
Cohesion: 0.16
Nodes (17): actions(), _ai(), apply_plan(), ApplyIn, briefing(), BriefingIn, briefings(), overview() (+9 more)

### Community 42 - "tools.py"
Cohesion: 0.16
Nodes (24): Notification, delegate(), _allowed_project(), Ctx, execute(), _node(), _t_create_task(), _t_delegate_to_agent() (+16 more)

### Community 43 - "sync"
Cohesion: 0.21
Nodes (13): analyse(), create(), DecisionIn, DecisionPatch, delete(), detail(), follow_up(), FollowUpIn (+5 more)

### Community 44 - "test_intelligence.py"
Cohesion: 0.15
Nodes (11): parse_import(), iso(), _project(), test_action_centre_ranks_dismisses_snoozes_and_restores(), test_activity_feed_filters_by_project_and_date(), test_briefing_is_grounded_saved_and_survives_a_provider_failure(), down(), test_decision_history_analysis_follow_up_and_review() (+3 more)

### Community 45 - "test_security.py"
Cohesion: 0.25
Nodes (3): test_rate_limit(), test_redact_key_value_pairs(), test_redact_known_secret_formats()

### Community 46 - "models.py"
Cohesion: 0.13
Nodes (9): run_migrations_offline(), run_migrations_online(), Settings, Base, now(), created(), SearchIndex, Setting (+1 more)

### Community 47 - "tokens.py"
Cohesion: 0.21
Nodes (8): create(), hash_token(), list_tokens(), revoke(), scopes(), TokenIn, verify(), ApiToken

### Community 57 - "detail"
Cohesion: 0.19
Nodes (8): create(), delete(), detail(), list_projects(), progress(), ProjectIn, ProjectPatch, update()

## Knowledge Gaps
- **2 isolated node(s):** `nexus`, `PATH`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 422 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **14 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_or_404()` connect `get_or_404` to `tasks.py`, `row`, `hub.py`, `sync`, `get`, `tokens.py`, `get_or_404`, `sync`, `Agent`, `ai.py`, `detail`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **What connects `nexus`, `PATH` to the rest of the system?**
  _2 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `SPEC.md` be split into smaller, more focused modules?**
  _Cohesion score 0.11764705882352941 - nodes in this community are weakly interconnected._
- **Why does `log()` connect `get_or_404` to `intelligence.py`, `get_or_404`, `get`, `tasks.py`, `row`, `hub.py`, `tools.py`, `sync`, `services/workflows.py`, `get`, `tokens.py`, `sync`, `Agent`, `security.py`, `ai.py`, `detail`, `services/agents.py`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Should `20. IMPLEMENTATION SEQUENCE` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `Agent` connect `Agent` to `intelligence.py`, `get_or_404`, `get`, `tasks.py`, `row`, `hub.py`, `tools.py`, `sync`, `services/workflows.py`, `test_intelligence.py`, `models.py`, `get_or_404`, `seed.py`, `test_agents.py`, `ai.py`, `detail`, `services/agents.py`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Should `7.3 Specialised agents` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._