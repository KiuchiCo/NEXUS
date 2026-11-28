"""Automatic memory extraction: ask the routed model which facts in a piece of text are worth
keeping, then store them through memory.create (deduplicated, and 'proposed' for review unless
the user turned approval off). Transient chatter yields nothing."""
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from .. import events
from ..db import SessionLocal
from ..models import Agent, AgentRun
from ..security import redact
from . import memory, providers, settings_svc

log = logging.getLogger("nexus.extraction")
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="extract")

PROMPT = """You extract durable knowledge for a personal memory system.
From the text, list only information worth remembering long-term: user preferences, decisions and their reasons,
facts about projects or systems, technical choices, lessons learned, commitments, important events.
Ignore greetings, transient questions, speculation, and anything already phrased as uncertain.
Never include secrets (passwords, keys, tokens).
Return ONLY a JSON array (no prose) of at most 5 objects:
[{"title": "short title", "content": "one or two self-contained sentences", "type": "fact|preference|decision|lesson|research|knowledge|event",
  "category": "personal|projects|technical|research|decisions|preferences|work|development|knowledge", "importance": 1-5}]
Return [] if nothing qualifies."""


def parse(text: str) -> list[dict]:
    m = re.search(r"\[[\s\S]*\]", text)
    if not m:
        return []
    try:
        items = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        title, content = str(it.get("title", "")).strip(), str(it.get("content", "")).strip()
        if len(title) < 3 or len(content) < 15:  # quality floor
            continue
        imp = it.get("importance", 3)
        out.append({"title": title[:300], "content": content[:2000],
                    "type": it.get("type") if it.get("type") in memory.TYPES else "knowledge",
                    "category": str(it.get("category") or "knowledge")[:60].lower(),
                    "importance": min(5, max(1, int(imp))) if isinstance(imp, (int, float)) else 3})
    return out[:5]


def extract(db: Session, text: str, *, source: dict, project_id: int | None = None, actor: str = "agent:memory",
            agent: Agent | None = None) -> list[dict]:
    """Returns [{id, title, status, deduplicated}] for every memory written or reinforced.
    Pass the agent whose output this is, so the text never goes to a different (e.g. cloud) provider."""
    provider, model = providers.route(db, agent, "extract memories")
    resp = providers.chat(provider, model, PROMPT, [{"role": "user", "content": redact(text)[:12000]}])
    results = []
    for item in parse(resp["text"]):
        m = memory.create(db, {**item, "layer": "semantic", "project_id": project_id, "source": source.get("detail", actor), "confidence": 0.7},
                          actor=actor, sources=[source], dedupe=True)
        results.append({"id": m.id, "title": m.title, "status": m.status, "deduplicated": getattr(m, "deduplicated", False)})
    if results:
        events.log(db, "memory.extracted", f"Extracted {len(results)} memories from {source.get('detail', source.get('source_type'))}",
                   actor=actor, data={"memories": [r["id"] for r in results]})
    return results


def after_run(run_id: int) -> None:
    """Background: extract from a completed top-level agent run."""
    def work():
        with SessionLocal() as db:
            run = db.get(AgentRun, run_id)
            if not run or run.status != "completed" or not settings_svc.get(db, "memory")["auto_extract"]:
                return
            try:
                extract(db, f"User request: {run.input}\n\nAgent answer: {run.output}",
                        source={"source_type": "agent", "source_id": run.agent_id, "detail": f"run #{run.id}"}, project_id=run.project_id,
                        agent=db.get(Agent, run.agent_id))
                db.commit()
            except Exception as e:  # extraction is best-effort; never affects the run
                db.rollback()
                log.warning("extraction for run %s failed: %s", run_id, e)
    try:
        _pool.submit(work)
    except RuntimeError:  # interpreter shutting down; extraction is best-effort
        log.info("skipped extraction for run %s: shutting down", run_id)
