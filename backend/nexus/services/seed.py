"""First-run setup: tool registry, the seven system agents, and a local Ollama provider if one
is running on this machine (local = no data leaves the machine)."""
import logging

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Agent, Provider
from . import records, tools

log = logging.getLogger("nexus.seed")

R = ["memory.read"]
SYSTEM_AGENTS = [
    dict(slug="orchestrator", name="NEXUS Orchestrator", role="Coordinator and planner",
         description="Interprets requests, plans, retrieves memory, delegates to specialists and synthesises the result.",
         instructions="Answer directly when the context already covers the request; use search_knowledge when it does not. "
                      "Delegate only when a specialist adds real value (research, memory, coding, project, planning, data, analyst, "
                      "integration, execution, security), give it a focused sub-task, then synthesise one answer. Never delegate trivially. "
                      "Check list_decisions before proposing anything that changes direction.",
         tools=["search_knowledge", "get_memory", "get_project_context", "list_projects", "list_tasks", "list_decisions", "graph_neighbors",
                "delegate_to_agent", "create_task", "record_decision", "notify_user"],
         permissions=R + ["projects.read", "documents.read", "agents.delegate", "tasks.create", "decisions.write"], max_steps=8),
    dict(slug="research", name="Research Agent", role="Researcher",
         description="Researches questions, evaluates sources, analyses documents and tracks evidence.",
         instructions="Gather evidence from stored documents and memories before concluding. Distinguish facts from inferences, "
                      "list sources, and save durable research findings with save_memory (type 'research').",
         tools=["search_knowledge", "get_memory", "graph_neighbors", "save_memory", "fetch_url"],
         permissions=R + ["memory.write", "documents.read", "tools.external"]),
    dict(slug="memory", name="Memory Agent", role="Memory curator",
         description="Retrieves, classifies, links and consolidates memories; keeps the shared brain accurate.",
         instructions="Keep memory precise and non-duplicated. Before saving, search for an existing memory on the same subject. "
                      "Link related records with link_entities. Flag contradictions instead of overwriting.",
         tools=["search_knowledge", "get_memory", "save_memory", "graph_neighbors", "link_entities", "memory_review"],
         permissions=R + ["memory.write", "documents.read", "graph.write"]),
    dict(slug="coding", name="Coding Agent", role="Software engineer",
         description="Analyses the NEXUS codebase through the Graphify graph: architecture, code review, debugging and refactoring advice.",
         instructions="Use codebase_query first to locate the relevant files, classes and functions, then reason about them. Cite files "
                      "with paths and line numbers from the graph. Check list_decisions before recommending architecture changes. "
                      "Save important technical findings with save_memory (category 'technical').",
         tools=["codebase_query", "search_knowledge", "list_decisions", "save_memory", "create_task"],
         permissions=R + ["code.read", "projects.read", "memory.write", "tasks.create"]),
    dict(slug="planning", name="Planning Agent", role="Planner",
         description="Decomposes goals into ordered tasks, prioritises work and coordinates dependencies.",
         instructions="Break goals into concrete, independently completable tasks with priorities. Check existing tasks and decisions "
                      "first to avoid duplicates and contradictions. Propose tasks with create_task.",
         tools=["search_knowledge", "get_project_context", "list_projects", "list_tasks", "list_decisions", "create_task"],
         permissions=R + ["projects.read", "tasks.create"]),
    dict(slug="data", name="Data Agent", role="Data analyst",
         description="Processes structured information in documents and records, finds patterns and produces insights.",
         instructions="Work from stored documents and records. Show numbers and comparisons in tables; state assumptions and gaps.",
         tools=["search_knowledge", "get_memory", "list_projects", "list_tasks", "list_decisions", "save_memory"],
         permissions=R + ["projects.read", "documents.read", "memory.write"]),
    dict(slug="integration", name="Integration Agent", role="Integrations steward",
         description="Monitors connected services and their health, and handles information arriving from them.",
         instructions="Report integration status precisely. Never claim an integration works unless list_integrations shows it connected.",
         tools=["list_integrations", "search_knowledge", "notify_user", "create_task"],
         permissions=R + ["integrations.use", "tasks.create"]),
    dict(slug="project", name="Project Agent", role="Project manager",
         description="Maintains project context, progress, tasks, milestones, dependencies and risks.",
         instructions="Ground answers in project context. Propose concrete tasks with create_task and record decisions with "
                      "record_decision. Report risks and blocked work explicitly.",
         tools=["get_project_context", "list_projects", "list_tasks", "create_task", "update_task", "record_decision", "search_knowledge"],
         permissions=R + ["projects.read", "tasks.create", "tasks.edit", "decisions.write"]),
    dict(slug="analyst", name="Analyst Agent", role="Analyst",
         description="Analyses data and structured information, finds patterns, compares options and writes reports.",
         instructions="Be quantitative where the data allows. Structure reports with headings and tables. State assumptions.",
         tools=["search_knowledge", "get_project_context", "list_projects", "list_tasks", "graph_neighbors"],
         permissions=R + ["projects.read", "documents.read"]),
    dict(slug="execution", name="Execution Agent", role="Executor",
         description="Executes approved tasks with permitted tools and records results and task state.",
         instructions="Only act on tasks that are approved (not 'proposed'). Update task status and progress as you work. "
                      "External actions require user approval; continue with what you can do meanwhile.",
         tools=["list_tasks", "update_task", "create_task", "notify_user", "fetch_url", "search_knowledge"],
         permissions=R + ["projects.read", "tasks.create", "tasks.edit", "tools.external"]),
    dict(slug="security", name="Security Agent", role="Security reviewer",
         description="Evaluates risky actions, permission boundaries and sensitive information handling.",
         instructions="When reviewing an action, state: what it does, what data leaves NEXUS, worst-case impact, and a clear "
                      "recommendation (approve / reject / approve with changes). Never request secrets.",
         tools=["search_knowledge", "list_tasks", "graph_neighbors", "notify_user"], permissions=R + ["projects.read"]),
]


def run(db: Session) -> None:
    tools.sync_registry(db)
    for spec in SYSTEM_AGENTS:
        existing = db.scalar(select(Agent).where(Agent.slug == spec["slug"]))
        if existing and not (existing.config or {}).get("user_edited"):
            for k in ("name", "role", "description", "instructions", "tools", "permissions"):  # keep code-defined agents current
                setattr(existing, k, spec[k])
        if not existing:
            a = Agent(is_system=True, system_prompt=f"You are {spec['name']}, the {spec['role']} of NEXUS.", **spec)
            db.add(a)
            db.flush()
            records.sync(db, a)
    if not db.scalar(select(Provider)):
        _detect_ollama(db)
    db.commit()


def _detect_ollama(db: Session) -> None:
    try:
        models = [m["name"] for m in httpx.get(f"{settings.ollama_url}/api/tags", timeout=3).json()["models"]]
    except Exception:
        return
    chat_models = [m for m in models if "embed" not in m]
    if not chat_models:
        return
    default = next((m for m in chat_models if m.startswith("qwen2.5:7b")), chat_models[0])
    db.add(Provider(name="Local Ollama", kind="ollama", base_url=f"{settings.ollama_url}/v1", default_model=default,
                    models=chat_models, is_local=True, is_default=True, status="connected"))
    log.info("registered local Ollama provider with %s", default)
