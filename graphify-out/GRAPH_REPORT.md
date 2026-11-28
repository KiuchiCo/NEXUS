# Graph Report - NEXUS  (2026-11-27)

## Corpus Check
- 94 files · ~73,791 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 4, .ini 1, .mako 1)

## Summary
- 1237 nodes · 4425 edges · 59 communities (44 shown, 15 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 174 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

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
- extract
- .claude/CLAUDE.md
- get
- api/documents.py
- get_or_404
- providers.py
- sync
- get_or_404
- security.py
- integrations.py
- mcp_client.py
- system.py
- graphify.py
- Ctx
- db
- nexus
- Button
- package.json
- session
- run
- decisions.py
- security.py
- Session
- get_or_404
- sqlalchemy
- compilerOptions
- services/workflows.py
- Session
- models.py
- mcp_server.py
- unhandled
- conftest.py
- test_platform.py
- broadcast
- extract
- chat
- create
- nexus-start.sh

## God Nodes (most connected - your core abstractions)
1. `get_or_404()` - 80 edges
2. `row()` - 73 edges
3. `get()` - 72 edges
4. `log()` - 68 edges
5. `Button()` - 67 edges
6. `useToast()` - 53 edges
7. `Badge()` - 51 edges
8. `Loading()` - 51 edges
9. `cx()` - 50 edges
10. `Input()` - 48 edges

## Surprising Connections (you probably didn't know these)
- `Mandatory Graphify-first workflow` --references--> `log()`  [INFERRED]
  CLAUDE.md → backend/nexus/events.py
- `Claude Code workflow (mandatory, mirrored in CLAUDE.md)` --references--> `sync()`  [INFERRED]
  GRAPHIFY_GUIDE.md → backend/nexus/services/records.py
- `External agents (MCP)` --references--> `codebase_query()`  [INFERRED]
  README.md → backend/nexus/mcp_server.py
- `Workflows` --references--> `sync_integration()`  [INFERRED]
  docs/ARCHITECTURE.md → backend/nexus/api/connectors.py
- `Conventions and boundaries` --references--> `encrypt()`  [INFERRED]
  CLAUDE.md → backend/nexus/security.py

## Import Cycles
- None detected.

## Communities (59 total, 15 thin omitted)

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

### Community 12 - "extract"
Cohesion: 0.21
Nodes (8): context_preview(), Preview, download(), extract_memories(), summarize(), render(), is_external(), route()

### Community 14 - "get"
Cohesion: 0.06
Nodes (61): catalog(), kinds(), detail(), detail(), link(), codebase(), codebase_node(), create_edge() (+53 more)

### Community 15 - "api/documents.py"
Cohesion: 0.22
Nodes (7): page(), DocPatch, LinkIn, list_documents(), list_memories(), MemorySource, MemoryVersion

### Community 16 - "get_or_404"
Cohesion: 0.15
Nodes (34): chat_test(), ChatTest, create_integration(), create_mcp(), create_provider(), executions(), _i(), IntegrationIn (+26 more)

### Community 17 - "providers.py"
Cohesion: 0.25
Nodes (12): Provider, _anthropic_client(), base_url(), _chat_anthropic(), _chat_google(), _chat_openai(), check(), _http() (+4 more)

### Community 18 - "sync"
Cohesion: 0.06
Nodes (40): approve(), bulk(), Bulk, conflict(), create(), delete(), MemoryIn, MemoryPatch (+32 more)

### Community 19 - "get_or_404"
Cohesion: 0.21
Nodes (16): AgentIn, AgentPatch, cancel(), create(), delete(), detail(), list_agents(), meta() (+8 more)

### Community 20 - "security.py"
Cohesion: 0.09
Nodes (24): change_password(), Creds, login(), me(), PasswordChange, setup(), status(), add_client() (+16 more)

### Community 21 - "integrations.py"
Cohesion: 0.09
Nodes (25): upload(), extract(), store(), upload_dir(), upsert_text(), email_verify(), _files_root(), files_sync() (+17 more)

### Community 22 - "mcp_client.py"
Cohesion: 0.25
Nodes (11): delete_mcp(), McpServer, Tool, call(), _call(), discover(), _list(), remove_tools() (+3 more)

### Community 23 - "system.py"
Cohesion: 0.17
Nodes (13): router(), reindex(), suggest(), list_tasks(), _validate_refs(), get_db(), Agent, Conversation (+5 more)

### Community 24 - "graphify.py"
Cohesion: 0.07
Nodes (29): graphify_status(), binary(), changed_since_graph(), codebase_graph(), _kind(), _load(), node_detail(), query() (+21 more)

### Community 25 - "Ctx"
Cohesion: 0.07
Nodes (57): _run_brief(), send(), codebase_query(), AgentRun, Message, ToolExecution, redact(), cancel() (+49 more)

### Community 26 - "db"
Cohesion: 0.12
Nodes (16): environment, healthcheck, image, ports, restart, volumes, POSTGRES_DB, POSTGRES_PASSWORD (+8 more)

### Community 30 - "Button"
Cohesion: 0.06
Nodes (176): App(), Logo(), NAV, NewMenu(), Notifications(), Palette(), Shell(), UserMenu() (+168 more)

### Community 31 - "package.json"
Cohesion: 0.05
Nodes (48): dependencies, cytoscape@^3.35.0, @fontsource/playfair-display@^5.3.0, @fontsource-variable/inter@^5.3.0, lucide-react@^1.81.0, react@^19.3.1, react-dom@^19.3.1, react-router-dom@^7.18.7 (+40 more)

### Community 32 - "session"
Cohesion: 0.12
Nodes (17): actor(), create_memory(), create_task(), get_document(), get_memory(), graph_relationships(), list_decisions(), list_tasks() (+9 more)

### Community 34 - "decisions.py"
Cohesion: 0.28
Nodes (7): create(), DecisionIn, DecisionPatch, delete(), list_decisions(), update(), Decision

### Community 35 - "security.py"
Cohesion: 0.09
Nodes (10): search(), status(), Settings, SearchIndex, embed(), _hash_embed(), status(), chunk_text() (+2 more)

### Community 36 - "Session"
Cohesion: 0.24
Nodes (7): activity(), _agent_activity(), graphify_update(), notifications(), put_setting(), read_all(), read_one()

### Community 37 - "get_or_404"
Cohesion: 0.10
Nodes (19): delete_conversation(), get_or_404(), delete_provider(), disconnect(), delete(), update(), delete(), export() (+11 more)

### Community 38 - "sqlalchemy"
Cohesion: 0.17
Nodes (4): run_migrations_offline(), run_migrations_online(), upgrade(), upgrade()

### Community 39 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noUnusedLocals (+6 more)

### Community 42 - "services/workflows.py"
Cohesion: 0.08
Nodes (34): Action, approve(), create(), _decide(), delete(), detail(), list_approvals(), list_workflows() (+26 more)

### Community 45 - "Session"
Cohesion: 0.16
Nodes (11): Ask, conversation(), ConvIn, ConvPatch, create_conversation(), extract_from_conversation(), list_conversations(), purge_transient() (+3 more)

### Community 46 - "models.py"
Cohesion: 0.15
Nodes (9): Base, now(), bind_loop(), ActivityEvent, created(), Notification, Setting, updated() (+1 more)

### Community 47 - "mcp_server.py"
Cohesion: 0.16
Nodes (8): create(), hash_token(), list_tokens(), revoke(), TokenIn, verify(), main(), ApiToken

### Community 50 - "conftest.py"
Cohesion: 0.21
Nodes (6): client(), db(), fake_llm(), install(), FakeLLM, migrated()

### Community 52 - "broadcast"
Cohesion: 0.25
Nodes (5): broadcast(), _drop_events(), _flush_events(), _pending(), _wants()

### Community 53 - "extract"
Cohesion: 0.18
Nodes (7): after_run(), work(), extract(), parse(), test_extraction_creates_reviewable_deduplicated_memories(), test_extraction_parse_is_defensive(), test_extraction_uses_the_runs_own_provider()

### Community 55 - "chat"
Cohesion: 0.29
Nodes (6): chat(), _gemini_schema(), test_anthropic_message_conversion_groups_tool_results(), test_gemini_schema_strips_unsupported_keys(), test_missing_key_is_a_clear_error(), test_openai_adapter_parses_tool_calls()

### Community 57 - "create"
Cohesion: 0.29
Nodes (4): create(), ProjectIn, ProjectPatch, update()

## Knowledge Gaps
- **2 isolated node(s):** `PATH`, `nexus`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 375 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **15 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `log()` connect `get_or_404` to `extract`, `get`, `get_or_404`, `sync`, `get_or_404`, `security.py`, `integrations.py`, `system.py`, `graphify.py`, `Ctx`, `decisions.py`, `Session`, `services/workflows.py`, `Session`, `models.py`, `mcp_server.py`, `broadcast`, `extract`, `create`?**
  _High betweenness centrality (0.038) - this node is a cross-community bridge._
- **What connects `PATH`, `nexus` to the rest of the system?**
  _2 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `SPEC.md` be split into smaller, more focused modules?**
  _Cohesion score 0.11764705882352941 - nodes in this community are weakly interconnected._
- **Why does `get_or_404()` connect `get_or_404` to `decisions.py`, `services/workflows.py`, `extract`, `Session`, `get`, `api/documents.py`, `get_or_404`, `mcp_server.py`, `sync`, `get_or_404`, `integrations.py`, `mcp_client.py`, `system.py`, `Ctx`, `create`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `20. IMPLEMENTATION SEQUENCE` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `row()` connect `get_or_404` to `decisions.py`, `Session`, `get_or_404`, `services/workflows.py`, `Session`, `get`, `api/documents.py`, `get_or_404`, `mcp_server.py`, `sync`, `integrations.py`, `system.py`, `Ctx`, `create`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **Should `7.3 Specialised agents` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._