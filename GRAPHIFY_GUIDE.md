# Graphify in NEXUS

NEXUS has **two graphs** with different jobs. Do not confuse them.

| | Graphify codebase graph | NEXUS runtime knowledge graph |
|---|---|---|
| Represents | The NEXUS source: files, modules, classes, functions, docs, imports, calls | The owner's knowledge: memories, projects, tasks, decisions, documents, agents, concepts |
| Stored in | `graphify-out/graph.json` (+ `GRAPH_REPORT.md`, `graph.html`) | PostgreSQL tables `graph_nodes`, `graph_edges` |
| Built by | `graphify update .` (tree-sitter AST, no LLM, no network) | `nexus/services/records.py` on every write |
| Used by | Development sessions (Claude Code), the Coding Agent (`codebase_query`), the Codebase view in the UI | All agents through context assembly, the Knowledge Graph UI, MCP `search_graph` |

## Installation (done; verify with the commands below)

Graphify comes from the official repository [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify)
as the PyPI package `graphifyy`. The PyPI metadata links back to that repository.

```bash
brew install uv
```

```bash
uv tool install --python 3.12 graphifyy      # CLI: ~/.local/bin/graphify (requires Python < 3.15)
```

```bash
graphify install --project                    # project-scoped Claude Code integration
```

```bash
graphify hook install                         # post-commit / post-checkout / post-merge / post-rewrite hooks
```

`graphify install --project` created `.claude/skills/graphify/` (the skill), `.claude/CLAUDE.md`, the
`## graphify` rules in `CLAUDE.md`, and `PreToolUse` hooks in `.claude/settings.json` (`graphify hook-guard`)
that nudge Read/Grep toward graph queries first.

## Graph location and structure

- `graphify-out/graph.json`: node-link JSON. Nodes have `id`, `label`, `source_file`, `source_location`,
  `community_name`, `file_type` (`code`, `document`, `concept`, `rationale`) and callable flags. Links have
  `relation` (`calls`, `contains`, `imports_from`, `imports`, `uses`, `references`, `inherits`, …) and a confidence
  (`EXTRACTED` or `INFERRED`).
- NEXUS groups nodes for the UI as `file`, `class`, `function`, `module`, `doc`, `concept`, `rationale` and
  `dependency` (`nexus/services/graphify.py::_kind`).
- `graphify-out/GRAPH_REPORT.md`: god nodes, communities and the audit trail. `graph.html` is a standalone viewer.

## Querying

```bash
graphify query "how does an agent run retrieve context and call tools" --budget 1500
```

```bash
graphify explain "find_similar()"
```

```bash
graphify path "AgentRun" "search_index"
```

```bash
graphify god-nodes --top 10
```

Inside NEXUS, the Coding Agent's `codebase_query` tool and the MCP `codebase_query` tool run `graphify query`.
The UI's **Knowledge Graph → Codebase** view renders `graph.json` with category filters, search and node
inspection (file and line).

## Updating, and how staleness is detected

1. **Git hooks (automatic):** after each commit, checkout, merge or rebase, Graphify re-extracts the changed
   code files incrementally. Hooks only fire on git operations, so uncommitted edits are covered by 2–4.
2. **In the app:** Settings → Graphify → *Update now*, the Home System Status "Update now" link, or the Codebase
   view button. These call `POST /api/system/graphify/update`, which runs `graphify update .` and logs
   `graphify.updated` to Activity.
3. **Workflows:** the `update_graphify` action, for example on a schedule.
4. **Manual:** `graphify update .`. Use `graphify update . --force` after large deletions, because by default
   Graphify refuses to shrink the graph.

**Staleness:** `nexus/services/graphify.py::changed_since_graph()` compares the modification time of tracked
sources (`backend/nexus`, `backend/migrations`, `backend/tests`, `frontend/src`, Markdown docs) with
`graph.json`. Any newer file marks the graph stale. The UI shows the changed files and the sidebar shows
"Graphify stale". The Claude Code hook-guard applies the same idea to file reads.

**Full rebuild:** `graphify update . --force`. For semantic (LLM) extraction of Markdown docs, run `/graphify .`
in Claude Code; the CLI `update` only re-extracts code.

## Exclusion rules and security

`.graphifyignore` excludes `.env*`, keys and secrets, `backend/data/` (uploaded files), virtualenvs,
`node_modules`, build output and databases. Graphify also skips files it classifies as sensitive. **Never add
secrets to the graph.** The graph contains source code structure only. User data never enters Graphify.

## Claude Code workflow (mandatory, mirrored in CLAUDE.md)

Before coding: run `graphify query` for the feature, then identify the relevant nodes, relationships and
dependencies. Read only the source files the graph points to, check them against the graph, then plan.
During coding: follow the existing patterns the graph shows, such as `services/` versus `api/` and `records.sync`.
After coding: run the tests, verify, run `graphify update .`, check the change appears (`graphify explain
"<new symbol>"`), update docs, and record significant decisions in the NEXUS decision log.

## Troubleshooting

- `graphify: command not found`: run `uv tool update-shell` or add `~/.local/bin` to `PATH`. The NEXUS backend
  also looks in `~/.local/bin` automatically.
- Python 3.15: `graphifyy` requires Python below 3.15, so install with `--python 3.12`.
- Update refuses to shrink the graph: use `--force` after deleting code.
- The UI says "not built": run `graphify update .` once at the repository root.
