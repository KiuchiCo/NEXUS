"""Intelligence hub: the Action Centre, project health, briefings, work resumption and the planner.
Facts are always computed from stored records; a model only writes the narrative on top of them,
and every narrative ships with the facts it was given so the user can check it."""
import json
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import events
from ..models import (ActionState, Agent, AgentRun, Approval, Conversation, Decision, Document, Integration, Memory, Project,
                      Provider, Task, TaskVerification, WorkflowRun)
from ..security import redact
from . import documents, graphify, indexing, providers, records
from .memory import _overlap as memory_overlap

OPEN = ["todo", "in_progress", "blocked"]
PRIO = {"critical": 15, "high": 10, "medium": 0, "low": -5}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _days(d: datetime) -> int:
    return abs((_now() - d).days)


# ---------------- Action Centre ----------------

def waiting_on(db: Session, tasks: list[Task]) -> dict[int, list[Task]]:
    """Unfinished dependencies per task, in one query."""
    dep_ids = {d for t in tasks for d in (t.depends_on or [])}
    deps = {d.id: d for d in db.scalars(select(Task).where(Task.id.in_(dep_ids)))} if dep_ids else {}
    verified = verified_task_ids(db, [d for d in deps.values() if d.status == "done"])
    return {t.id: [deps[d] for d in t.depends_on or [] if d in deps and
                   (deps[d].status != "cancelled" and (deps[d].status != "done" or d not in verified))]
            for t in tasks}


def verified_task_ids(db: Session, tasks: list[Task]) -> set[int]:
    """Return tasks with an applied passing verification against their current criteria."""
    ids = [t.id for t in tasks]
    if not ids:
        return set()
    return set(db.scalars(select(TaskVerification.task_id).join(Task, Task.id == TaskVerification.task_id)
                          .where(TaskVerification.task_id.in_(ids), TaskVerification.outcome == "passed",
                                 TaskVerification.used_at.is_not(None),
                                 TaskVerification.criteria_snapshot == Task.criteria)).all())


def actions(db: Session, project_id: int | None = None, include_hidden: bool = False) -> list[dict]:
    now = _now()
    out: list[dict] = []

    def add(key, kind, priority, title, reason, link, *, project=None, ref=None, verbs=("open",)):
        out.append({"key": key, "kind": kind, "priority": max(0, min(100, priority)), "title": title, "reason": reason,
                    "link": link, "project_id": project, "ref": ref, "verbs": list(verbs)})

    for a in db.scalars(select(Approval).where(Approval.status == "pending").order_by(Approval.created_at)):
        add(f"approval:{a.id}", "approval", 90, a.title, f"Requested by {a.requested_by}; nothing runs until you decide.",
            "/", ref={"ref_type": "approval", "ref_id": a.id}, verbs=("approve", "reject"))

    n = db.scalar(select(func.count(Memory.id)).where(Memory.status == "proposed"))
    if n:
        add("memories:proposed", "review", 50, f"{n} memor{'y' if n == 1 else 'ies'} waiting for review",
            "Agents only rely on memories you approve.", "/memory?status=proposed")
    n = db.scalar(select(func.count(Memory.id)).where(Memory.status == "needs_review"))
    if n:
        add("memories:conflict", "review", 70, f"{n} memor{'y' if n == 1 else 'ies'} flagged as conflicting",
            "Contradictory facts can mislead agents until resolved.", "/memory?status=needs_review")
    q = select(Task).where(Task.status == "proposed")
    if project_id:
        q = q.where(Task.project_id == project_id)
    proposed = list(db.scalars(q))
    if proposed:
        add("tasks:proposed", "review", 50, f"{len(proposed)} suggested task(s) to approve",
            "Agents and plans suggest tasks; they stay out of your list until approved.", "/tasks")

    completed_q = select(Task).where(Task.status == "done")
    if project_id:
        completed_q = completed_q.where(Task.project_id == project_id)
    completed_candidates = list(db.scalars(completed_q))
    verified_done = verified_task_ids(db, completed_candidates)
    for t in completed_candidates:
        if t.id not in verified_done:
            add(f"task:unverified:{t.id}", "review", 74, f"Verify historical completion: {t.title}",
                "This task is marked done, but has no passing verification against its current criteria.",
                f"/tasks?open={t.id}", project=t.project_id, ref={"ref_type": "task", "ref_id": t.id}, verbs=("open",))

    q = select(Task).where(Task.status.in_(OPEN))
    if project_id:
        q = q.where(Task.project_id == project_id)
    open_tasks = list(db.scalars(q))
    waits = waiting_on(db, open_tasks)
    for t in open_tasks:  # one item per task: the most urgent reason leads, the others ride along
        reasons: list[tuple[str, str, int, str, list[str]]] = []
        bump = PRIO.get(t.priority, 0)
        if t.due_date and t.due_date < now:
            reasons.append(("overdue", "deadline", 75 + bump, f"Overdue by {_days(t.due_date)} day(s) · {t.priority} priority.", ["complete", "open"]))
        elif t.due_date and t.due_date < now + timedelta(days=3):
            when = "today" if t.due_date.date() == now.date() else t.due_date.strftime("%a %d %b")
            reasons.append(("due", "deadline", 55 + bump, f"Due {when} · {t.priority} priority.", ["complete", "open"]))
        pressing = t.status == "in_progress" or (t.due_date and t.due_date < now + timedelta(days=7))
        if waits.get(t.id) and pressing:  # a plan's normal sequence is not a problem until the work is due or started
            reasons.append(("waiting", "blocker", 60 + bump, "Waiting on: " + ", ".join(d.title for d in waits[t.id][:3]) + ".", ["open"]))
        elif t.status == "blocked":
            reasons.append(("blocked", "blocker", 60 + bump, "Marked blocked. Note what it needs or unblock it.", ["open"]))
        if reasons:
            reasons.sort(key=lambda r: -r[2])
            tag, kind, prio, _, verbs = reasons[0]
            add(f"task:{tag}:{t.id}", kind, prio + 5 * (len(reasons) - 1), t.title, " ".join(r[3] for r in reasons),
                f"/tasks?open={t.id}", project=t.project_id, ref={"ref_type": "task", "ref_id": t.id},
                verbs=verbs if not any(r[0] in ("waiting", "blocked") for r in reasons) else ["open"])

    week = now - timedelta(days=7)
    q = select(AgentRun).where(AgentRun.parent_run_id.is_(None), AgentRun.created_at >= week)
    if project_id:
        q = q.where(AgentRun.project_id == project_id)
    agents = {a.id: a for a in db.scalars(select(Agent))}
    task_ids = set()
    for run in db.scalars(q.order_by(AgentRun.created_at.desc())):
        name = agents[run.agent_id].name if run.agent_id in agents else "Agent"
        if run.status == "failed":
            add(f"run:failed:{run.id}", "failure", 70, f"{name} failed: {run.input[:80]}", (run.error or "No error text")[:160],
                f"/agents/{run.agent_id}?run={run.id}", project=run.project_id, ref={"ref_type": "agent_run", "ref_id": run.id},
                verbs=("retry", "open"))
        elif run.status == "completed" and run.task_id and run.task_id not in task_ids:
            task_ids.add(run.task_id)
            t = db.get(Task, run.task_id)
            if t and t.status not in ("done", "cancelled", "rejected"):
                add(f"run:review:{run.id}", "review", 72, f"Review {name}'s work on “{t.title}”",
                    "The agent finished. Check the result against the task before marking it done.",
                    f"/agents/{run.agent_id}?run={run.id}", project=t.project_id, ref={"ref_type": "task", "ref_id": t.id},
                    verbs=("complete", "open"))

    if not project_id:
        for wr in db.scalars(select(WorkflowRun).where(WorkflowRun.status == "failed", WorkflowRun.started_at >= week)):
            add(f"workflow:failed:{wr.id}", "failure", 65, f"Automation run #{wr.id} failed", (wr.error or "")[:160],
                f"/workflows?open={wr.workflow_id}", ref={"ref_type": "workflow", "ref_id": wr.workflow_id})
        for i in db.scalars(select(Integration).where(Integration.status == "error")):
            add(f"integration:error:{i.id}", "system", 55, f"{i.name} connection is failing", (i.last_error or "")[:160], "/connections")
        for p in db.scalars(select(Provider).where(Provider.enabled, Provider.status == "error")):
            add(f"provider:error:{p.id}", "system", 60, f"AI provider {p.name} is failing", (p.last_error or "")[:160], "/settings?tab=providers")

    q = select(Decision).where(Decision.status == "active", Decision.review_at.is_not(None), Decision.review_at <= now)
    if project_id:
        q = q.where(Decision.project_id == project_id)
    for d in db.scalars(q):
        add(f"decision:review:{d.id}", "decision", 55, f"Review decision: {d.title}",
            f"Review date was {d.review_at.strftime('%d %b')}. Compare the expected and actual outcome.",
            f"/decisions?open={d.id}", project=d.project_id, ref={"ref_type": "decision", "ref_id": d.id})
    q = select(Decision).where(Decision.status == "proposed")
    if project_id:
        q = q.where(Decision.project_id == project_id)
    for d in db.scalars(q):
        add(f"decision:open:{d.id}", "decision", 58, f"Decide: {d.title}", "Recorded as proposed and still open.",
            f"/decisions?open={d.id}", project=d.project_id, ref={"ref_type": "decision", "ref_id": d.id})

    if not include_hidden:
        hidden = {s.key for s in db.scalars(select(ActionState).where(ActionState.key.in_([a["key"] for a in out])))
                  if s.state == "dismissed" or (s.until and s.until > now)}
        out = [a for a in out if a["key"] not in hidden]
    return sorted(out, key=lambda a: -a["priority"])


def set_state(db: Session, key: str, state: str, hours: int | None = None) -> None:
    s = db.get(ActionState, key) or ActionState(key=key)
    s.state, s.until = state, (_now() + timedelta(hours=hours)) if hours else None
    db.merge(s)


# ---------------- Project health ----------------

def project_health(db: Session, p: Project) -> dict:
    """Transparent: a list of signals with the numbers behind them, and a status derived from simple rules."""
    now = _now()
    tasks = list(db.scalars(select(Task).where(Task.project_id == p.id, Task.status.not_in(["proposed", "rejected", "cancelled"]))))
    verified = verified_task_ids(db, [t for t in tasks if t.status == "done"])
    done = [t for t in tasks if t.status == "done" and t.id in verified]
    unverified_done = [t for t in tasks if t.status == "done" and t.id not in verified]
    open_ = [t for t in tasks if t.status in OPEN + ["backlog"]] + unverified_done
    overdue = [t for t in open_ if t.due_date and t.due_date < now]
    waits = waiting_on(db, open_)
    soon = now + timedelta(days=7)  # same rule as the Action Centre: queued plan steps are not blockers yet
    blocked = [t for t in open_ if t.status == "blocked" or (waits.get(t.id) and (t.status == "in_progress" or (t.due_date and t.due_date < soon)))]
    late_ms = [m for m in p.milestones or [] if not m.get("done") and m.get("due") and str(m["due"])[:10] < now.date().isoformat()]
    last = max([x for x in [p.updated_at, *(t.updated_at for t in tasks),
                            db.scalar(select(func.max(Memory.updated_at)).where(Memory.project_id == p.id)),
                            db.scalar(select(func.max(Decision.updated_at)).where(Decision.project_id == p.id)),
                            db.scalar(select(func.max(Document.created_at)).where(Document.project_id == p.id))] if x])
    idle = (now - last).days
    signals = [
        {"label": "Progress", "ok": not unverified_done,
         "detail": f"{len(done)} verified complete of {len(tasks)} tasks" +
                   (f"; {len(unverified_done)} marked done without current verification" if unverified_done else "")},
        {"label": "Deadlines", "ok": not overdue, "detail": f"{len(overdue)} overdue task(s)" if overdue else "Nothing overdue"},
        {"label": "Blockers", "ok": not blocked, "detail": f"{len(blocked)} blocked or waiting" if blocked else "No blockers"},
        {"label": "Milestones", "ok": not late_ms, "detail": f"{len(late_ms)} past due" if late_ms
         else f"{sum(1 for m in p.milestones or [] if m.get('done'))} of {len(p.milestones or [])} reached"},
        {"label": "Activity", "ok": idle <= 21, "detail": "Updated today" if idle == 0 else f"Last change {idle} day(s) ago"},
    ]
    if p.status in ("done", "archived"):
        status = p.status
    elif not tasks:
        status = "not_started"
    elif len(overdue) >= 3 or late_ms:
        status = "off_track"
    elif overdue or blocked or idle > 21 or unverified_done:
        status = "at_risk"
    else:
        status = "on_track"
    return {"status": status, "progress": round(100 * len(done) / len(tasks)) if tasks else 0, "signals": signals,
            "counts": {"tasks": len(tasks), "done": len(done), "open": len(open_), "overdue": len(overdue), "blocked": len(blocked)}}


# ---------------- Model helpers ----------------

def ask(db: Session, slug: str, system: str, user: str) -> tuple[str, str]:
    """Run one completion with the named system agent's provider/model (so its routing applies)."""
    agent = db.scalar(select(Agent).where(Agent.slug == slug))
    p, model = providers.route(db, agent, system[:300])
    resp = providers.chat(p, model, system, [{"role": "user", "content": redact(user)[:24000]}])
    return resp["text"], f"{p.name}/{model}"


def parse_json(text: str):
    m = re.search(r"\{[\s\S]*\}|\[[\s\S]*\]", text)
    if not m:
        raise ValueError("The model did not return JSON.")
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError as e:
        raise ValueError(f"The model returned malformed JSON: {e.msg}")


# ---------------- Briefings & resume ----------------

def _bullets(items: list[str], empty: str = "None.") -> str:
    return "\n".join(f"- {i}" for i in items) if items else empty


def gather(db: Session, kind: str, project_id: int | None = None, conversation_id: int | None = None) -> dict:
    """The fact sheet a briefing is written from. Sections hold short lines that cite [type#id]."""
    now = _now()
    since = now - {"daily": timedelta(days=1), "weekly": timedelta(days=7)}.get(kind, timedelta(days=14))
    scope = (lambda col: col == project_id) if project_id else (lambda col: True)  # noqa: E731
    f: dict = {"since": since.isoformat(), "project": None}
    if project_id:
        p = db.get(Project, project_id)
        h = project_health(db, p)
        f["project"] = {"id": p.id, "name": p.name, "status": p.status, "description": p.description[:600],
                        "objectives": p.objectives, "health": h["status"], "signals": [f"{s['label']}: {s['detail']}" for s in h["signals"]]}
    completed = list(db.scalars(select(Task).where(Task.status == "done", Task.completed_at >= since,
                                                  scope(Task.project_id)).limit(50)))
    verified = verified_task_ids(db, completed)
    f["completed"] = [f"[task#{t.id}] {t.title}" for t in completed if t.id in verified][:15]
    f["decisions"] = [f"[decision#{d.id}] {d.title}: {d.decision[:160]} ({d.status})" for d in db.scalars(
        select(Decision).where(Decision.created_at >= since, scope(Decision.project_id)).limit(10))]
    f["learned"] = [f"[memory#{m.id}] {m.title}" for m in db.scalars(
        select(Memory).where(Memory.status == "active", Memory.layer != "episodic", Memory.created_at >= since,
                             Memory.privacy != "sensitive", scope(Memory.project_id)).order_by(Memory.importance.desc()).limit(10))]
    f["documents"] = [f"[document#{d.id}] {d.title}" for d in db.scalars(
        select(Document).where(Document.created_at >= since, Document.category.not_in(["briefing", "continuation"]),
                               scope(Document.project_id)).limit(8))]
    acts = actions(db, project_id)
    f["attention"] = [f"{a['title']} — {a['reason']}" for a in acts[:10]]
    f["blocked"] = [f"{a['title']} — {a['reason']}" for a in acts if a["kind"] == "blocker" or "Waiting on" in a["reason"]][:8]
    f["open_decisions"] = [a["title"] for a in acts if a["kind"] == "decision"][:8]
    f["upcoming"] = [f"[task#{t.id}] {t.title} — due {t.due_date.strftime('%a %d %b')}" for t in db.scalars(
        select(Task).where(Task.status.in_(OPEN), Task.due_date >= now, Task.due_date < now + timedelta(days=7),
                           scope(Task.project_id)).order_by(Task.due_date).limit(10))]
    f["in_progress"] = [f"[task#{t.id}] {t.title}" for t in db.scalars(
        select(Task).where(Task.status == "in_progress", scope(Task.project_id)).limit(10))]
    if kind == "resume":
        q = select(AgentRun).where(AgentRun.parent_run_id.is_(None))
        q = q.where(AgentRun.conversation_id == conversation_id) if conversation_id else q.where(scope(AgentRun.project_id))
        names = {a.id: a for a in db.scalars(select(Agent))}
        runs = list(db.scalars(q.order_by(AgentRun.created_at.desc()).limit(6)))
        f["sessions"] = [f"[agent_run#{r.id}] {names[r.agent_id].name if r.agent_id in names else 'Agent'} ({r.status}, "
                         f"{r.created_at.strftime('%d %b %H:%M')}): asked “{r.input[:200]}” → "
                         + ((r.output or r.error or "")[:400].replace("\n", " ")) for r in runs]
        last_cont = db.scalar(select(Document).where(Document.category == "continuation", scope(Document.project_id))
                              .order_by(Document.created_at.desc()))
        f["last_continuation"] = f"[document#{last_cont.id}] {last_cont.text[:1500]}" if last_cont else None
        if any(names.get(r.agent_id) and names[r.agent_id].slug == "coding" for r in runs):
            g = graphify.status()
            f["codebase"] = f"Graphify graph: {g.get('nodes', '?')} nodes; {g.get('changed_count', 0)} file(s) changed since the last update."
    return f


def render_facts(kind: str, f: dict) -> str:
    parts = []
    if f.get("project"):
        p = f["project"]
        parts.append(f"## {p['name']} · {p['health'].replace('_', ' ')}\n" + _bullets(p["signals"]))
    if kind == "resume":
        if f.get("last_continuation"):
            parts.append("## Last continuation record\n" + f["last_continuation"])
        parts.append("## Recent sessions\n" + _bullets(f.get("sessions", []), "No earlier sessions found."))
        if f.get("codebase"):
            parts.append("## Codebase\n" + f["codebase"])
    parts += ["## What changed\n" + _bullets(f["completed"] + f["decisions"] + f["learned"] + f["documents"], "Nothing recorded in this period."),
              "## Needs attention\n" + _bullets(f["attention"], "Nothing waiting on you."),
              "## Blocked\n" + _bullets(f["blocked"], "Nothing blocked."),
              "## Open decisions\n" + _bullets(f["open_decisions"], "No open decisions."),
              "## In progress\n" + _bullets(f["in_progress"], "Nothing in progress."),
              "## Coming up (7 days)\n" + _bullets(f["upcoming"], "No deadlines this week.")]
    return "\n\n".join(parts)


BRIEF_PROMPT = """You write short, factual work briefings for the owner of a personal knowledge system.
Use ONLY the facts given. Never invent tasks, numbers, people or events. Keep the [type#id] citations.
Address the owner as "you". Write Markdown using exactly these headings, skipping any section that would be empty:
## Summary
## Needs attention
## Blocked
## Decisions remaining
## Next logical action
Under Summary write 2-3 sentences on what changed and what matters. Under Next logical action give one to three
concrete steps, each tied to a cited record. Keep each bullet to one line."""

RESUME_PROMPT = """You write a continuation record so work can resume without repeating context.
Use ONLY the facts given; keep the [type#id] citations; never invent progress. Address the owner as "you".
Write Markdown using exactly these headings, skipping any section that would be empty:
## Objective
## Current status
## Work completed
## Decisions made
## Problems and blockers
## Pending actions
## Next recommended steps"""

TITLES = {"daily": "Daily briefing", "weekly": "Weekly briefing", "project": "Project briefing", "resume": "Resume work"}


def briefing(db: Session, kind: str, *, project_id: int | None = None, conversation_id: int | None = None,
             save: bool = False) -> dict:
    if kind not in TITLES:
        raise ValueError(f"Unknown briefing kind: {kind}")
    if kind == "project" and not project_id:
        raise ValueError("A project briefing needs a project.")
    if conversation_id and not project_id:
        conv = db.get(Conversation, conversation_id)
        project_id = conv.project_id if conv else None
    f = gather(db, kind, project_id, conversation_id)
    facts = render_facts(kind, f)
    title = TITLES[kind] + (f" · {f['project']['name']}" if f.get("project") else "") + f" · {_now().strftime('%d %b %Y')}"
    try:
        text, model = ask(db, "planning" if kind != "resume" else "project", RESUME_PROMPT if kind == "resume" else BRIEF_PROMPT,
                          f"Facts for the {TITLES[kind].lower()}:\n\n{facts}")
        error = None
    except (providers.ProviderError, ValueError) as e:
        text, model, error = "", None, f"AI summary unavailable: {e}. The facts below are complete."
    out = {"kind": kind, "title": title, "text": text, "facts": facts, "model": model, "error": error, "project_id": project_id,
           "document_id": None}
    if save:
        out["document_id"] = save_briefing(db, out).id
    return out


def save_briefing(db: Session, b: dict) -> Document:
    """Briefings and continuation records are stored as documents: searchable, linkable, retrievable as context."""
    category = "continuation" if b["kind"] == "resume" else "briefing"
    body = (b["text"] + "\n\n---\n### Facts this was written from\n" if b["text"] else "") + b["facts"]
    d = documents.upsert_text(db, source=f"nexus:{category}:{b['kind']}:{b.get('project_id') or 'all'}:{_now().isoformat()}",
                              title=b["title"], text=body, category=category, mime="text/markdown", project_id=b.get("project_id"))
    d.allow_ai = True  # generated from NEXUS records the user already let agents read
    events.log(db, f"{category}.saved", f"Saved {b['title']}", entity_type="document", entity_id=d.id)
    return d


# ---------------- Planner ----------------

PLAN_PROMPT = """You are a planning assistant. Turn the objective into a realistic, compact plan.
Return ONLY JSON:
{"objective": "...", "summary": "one or two sentences",
 "phases": [{"name": "...", "milestone": "what is true when the phase is done",
   "tasks": [{"title": "...", "description": "...", "priority": "low|medium|high|critical",
              "depends_on": ["exact title of an earlier task in this plan"], "agent": "agent slug or null",
              "criteria": "how to tell it is done"}]}],
 "risks": ["..."], "resources": ["..."], "outcomes": ["..."]}
Use at most 5 phases and 20 tasks in total. Do not repeat tasks that already exist. Only use agent slugs from the list given."""


def validate_plan(db: Session, raw) -> dict:
    if not isinstance(raw, dict) or not isinstance(raw.get("phases"), list):
        raise ValueError("The plan has no phases.")
    slugs = set(db.scalars(select(Agent.slug)))
    seen: set[str] = set()
    phases = []
    for ph in raw["phases"][:5]:
        if not isinstance(ph, dict):
            continue
        tasks = []
        for t in (ph.get("tasks") or [])[:8]:
            title = str((t or {}).get("title", "")).strip()[:300] if isinstance(t, dict) else ""
            if not title or title.lower() in seen or len(seen) >= 20:
                continue
            seen.add(title.lower())
            tasks.append({"title": title, "description": str(t.get("description", ""))[:2000],
                          "priority": t.get("priority") if t.get("priority") in PRIO else "medium",
                          "depends_on": [str(d) for d in t.get("depends_on") or [] if str(d).lower() in seen and str(d).lower() != title.lower()],
                          "agent": t.get("agent") if t.get("agent") in slugs else None,
                          "criteria": str(t.get("criteria", ""))[:1000]})
        if tasks:
            phases.append({"name": str(ph.get("name", "Phase"))[:200], "milestone": str(ph.get("milestone", ""))[:300], "tasks": tasks})
    if not phases:
        raise ValueError("The plan contained no usable tasks.")
    lst = lambda k: [str(x)[:300] for x in (raw.get(k) or [])[:8] if x]  # noqa: E731
    return {"objective": str(raw.get("objective", ""))[:500], "summary": str(raw.get("summary", ""))[:600], "phases": phases,
            "risks": lst("risks"), "resources": lst("resources"), "outcomes": lst("outcomes")}


def plan(db: Session, objective: str, *, constraints: str = "", project_id: int | None = None) -> dict:
    ctx = [f"Objective: {objective}"]
    existing: list[str] = []
    if constraints:
        ctx.append(f"Constraints: {constraints}")
    if project_id:
        p = db.get(Project, project_id)
        existing = list(db.scalars(select(Task.title).where(Task.project_id == project_id, Task.status.not_in(["rejected", "cancelled"])).limit(60)))
        ctx.append(f"Project: {p.name} — {p.description[:500]}")
        ctx.append("Existing tasks (do not repeat):\n" + _bullets(existing))
    hits = indexing.search(db, objective, types=["memory", "decision", "document"], project_id=project_id, limit=6,
                           exclude_privacy=["sensitive"])
    if hits:
        ctx.append("Relevant knowledge:\n" + _bullets([f"[{h['ref_type']}#{h['ref_id']}] {h['title']}: {h['snippet'][:200]}" for h in hits]))
    ctx.append("Agents: " + "; ".join(f"{a.slug} ({a.role})" for a in db.scalars(select(Agent).where(Agent.status == "active"))))
    text, model = ask(db, "planning", PLAN_PROMPT, "\n\n".join(ctx))
    out = validate_plan(db, parse_json(text))
    # Models sometimes re-propose work that exists under another wording; drop those, and say so.
    dup = lambda title: next((e for e in existing if memory_overlap(title, e) >= 0.5), None)  # noqa: E731
    skipped = [f"{t['title']} (you have “{dup(t['title'])}”)" for ph in out["phases"] for t in ph["tasks"] if dup(t["title"])]
    if skipped:
        kept = [{**ph, "tasks": [t for t in ph["tasks"] if not dup(t["title"])]} for ph in out["phases"]]
        out = {**out, **validate_plan(db, {**out, "phases": [ph for ph in kept if ph["tasks"]]})} if any(ph["tasks"] for ph in kept) else out
    out["objective"] = out["objective"] or objective
    return {**out, "model": model, "project_id": project_id, "skipped": skipped,
            "context": [f"[{h['ref_type']}#{h['ref_id']}] {h['title']}" for h in hits]}


def apply_plan(db: Session, p: dict, *, project_id: int | None = None, new_project: str | None = None) -> dict:
    """The user reviewed the plan and pressed Apply: create the tasks (and project/milestones) it describes."""
    p = validate_plan(db, p)
    if new_project:
        proj = Project(name=new_project[:200], description=p["summary"] or p["objective"], status="planning",
                       objectives=[p["objective"]] + p["outcomes"][:4])
        db.add(proj)
        db.flush()
        records.sync(db, proj)
        events.log(db, "project.created", f"Project created from plan: {proj.name}", entity_type="project", entity_id=proj.id)
    else:
        proj = db.get(Project, project_id) if project_id else None
    if proj:
        proj.milestones = [*(proj.milestones or []), *({"title": ph["milestone"] or ph["name"], "due": None, "done": False} for ph in p["phases"])]
    slug_ids = dict(db.execute(select(Agent.slug, Agent.id)).all())
    by_title: dict[str, Task] = {}
    stamp = _now().isoformat()
    for ph in p["phases"]:
        for t in ph["tasks"]:
            task = Task(title=t["title"], description=t["description"], priority=t["priority"], criteria=t["criteria"],
                        project_id=proj.id if proj else None, assigned_agent_id=slug_ids.get(t["agent"]), status="todo",
                        context=f"Plan: {p['objective']} · Phase: {ph['name']}", created_by="user",
                        history=[{"at": stamp, "by": "user", "event": "created from plan"}])
            db.add(task)
            by_title[t["title"].lower()] = task
    db.flush()
    for ph in p["phases"]:
        for t in ph["tasks"]:
            by_title[t["title"].lower()].depends_on = [by_title[d.lower()].id for d in t["depends_on"] if d.lower() in by_title]
    for task in by_title.values():
        records.sync(db, task)
    events.log(db, "plan.applied", f"Plan applied: {len(by_title)} task(s) for “{p['objective'][:80]}”",
               entity_type="project" if proj else None, entity_id=proj.id if proj else None)
    return {"project_id": proj.id if proj else None, "task_ids": [t.id for t in by_title.values()]}


# ---------------- Task breakdown, decision analysis, document tasks, workflow drafts ----------------

BREAKDOWN_PROMPT = """Break the task into the smallest useful set of subtasks (2 to 6). Do not pad.
Return ONLY JSON: {"subtasks": [{"title": "...", "description": "...", "priority": "low|medium|high|critical",
"depends_on": ["exact title of an earlier subtask"], "agent": "agent slug or null", "criteria": "how to tell it is done"}],
"criteria": "completion criteria for the parent task"}
Only use agent slugs from the list given. Do not repeat existing tasks."""


def breakdown(db: Session, t: Task) -> list[Task]:
    """Suggested subtasks are created as 'proposed': they join the list only when the user approves them."""
    ctx = [f"Task: {t.title}\n{t.description}", f"Priority: {t.priority}; due: {t.due_date or 'none'}"]
    if t.project_id:
        p = db.get(Project, t.project_id)
        ctx.append(f"Project: {p.name} — {p.description[:400]}")
        ctx.append("Existing tasks:\n" + _bullets([x.title for x in db.scalars(select(Task).where(
            Task.project_id == t.project_id, Task.status.not_in(["rejected", "cancelled"])).limit(30))]))
    ctx.append("Agents: " + "; ".join(f"{a.slug} ({a.role})" for a in db.scalars(select(Agent).where(Agent.status == "active"))))
    text, _ = ask(db, "planning", BREAKDOWN_PROMPT, "\n\n".join(ctx))
    raw = parse_json(text)
    plan_ = validate_plan(db, {"phases": [{"name": "subtasks", "tasks": raw.get("subtasks") if isinstance(raw, dict) else raw}]})
    slug_ids = dict(db.execute(select(Agent.slug, Agent.id)).all())
    stamp, made = _now().isoformat(), {}
    for s in plan_["phases"][0]["tasks"][:6]:
        sub = Task(title=s["title"], description=s["description"], priority=s["priority"], criteria=s["criteria"], status="proposed",
                   parent_id=t.id, project_id=t.project_id, assigned_agent_id=slug_ids.get(s["agent"]),
                   due_date=t.due_date if t.due_date and t.due_date > _now() else None,  # never born overdue
                   created_by="agent:planning", history=[{"at": stamp, "by": "agent:planning", "event": "suggested as subtask"}])
        db.add(sub)
        made[s["title"].lower()] = (sub, s["depends_on"])
    db.flush()
    for sub, deps in made.values():
        sub.depends_on = [made[d.lower()][0].id for d in deps if d.lower() in made]
        records.sync(db, sub)
    if isinstance(raw, dict) and raw.get("criteria") and not t.criteria:
        t.criteria = str(raw["criteria"])[:1000]
    events.log(db, "task.proposed", f"{len(made)} subtask(s) suggested for {t.title}", entity_type="task", entity_id=t.id, actor="agent:planning")
    return [s for s, _ in made.values()]


ANALYSE_PROMPT = """You review a decision record. Be concrete and brief. Use only the information given; say when
information is missing rather than guessing. Markdown sections:
## Alternatives compared
## Assumptions
## Risks
## Missing information
## Conflicts with other decisions (cite [decision#id]; say "None found" if none)
## Recommendation (keep, revisit, or reverse — and why)"""


def analyse_decision(db: Session, d: Decision) -> dict:
    related = indexing.search(db, f"{d.title} {d.decision}", types=["decision", "memory", "document"], project_id=d.project_id,
                              limit=8, exclude_privacy=["sensitive"], exclude_refs=[("decision", d.id)])
    body = (f"Decision: {d.title}\nWhat was decided: {d.decision}\nContext: {d.context}\nRationale: {d.rationale}\n"
            f"Alternatives: {'; '.join(d.alternatives) or 'none recorded'}\nRisks noted: {d.risks or 'none'}\n"
            f"Expected outcome: {d.outcome or 'not recorded'}\nConsequences so far: {d.consequences or 'not recorded'}\n"
            f"Status: {d.status}; decided {d.decided_at:%d %b %Y}\n\nRelated records:\n"
            + _bullets([f"[{h['ref_type']}#{h['ref_id']}] {h['title']}: {h['snippet'][:240]}" for h in related]))
    text, model = ask(db, "analyst", ANALYSE_PROMPT, body)
    events.log(db, "decision.analysed", f"Decision analysed: {d.title}", entity_type="decision", entity_id=d.id, actor="agent:analyst")
    return {"analysis": text, "model": model, "related": [{"ref_type": h["ref_type"], "ref_id": h["ref_id"], "title": h["title"]} for h in related]}


DOC_TASKS_PROMPT = """List the concrete action items in this document (at most 8). Ignore vague intentions.
Return ONLY JSON: [{"title": "...", "description": "quote or paraphrase the source line", "priority": "low|medium|high|critical"}]
Return [] if there are none."""


def document_tasks(db: Session, doc: Document) -> list[Task]:
    text, _ = ask(db, "project", DOC_TASKS_PROMPT, f"Document “{doc.title}”:\n\n{doc.text[:20000]}")
    raw = parse_json(text)
    items = validate_plan(db, {"phases": [{"name": "doc", "tasks": raw if isinstance(raw, list) else raw.get("tasks", [])}]})["phases"][0]["tasks"]
    stamp, out = _now().isoformat(), []
    for it in items[:8]:
        t = Task(title=it["title"], description=it["description"], priority=it["priority"], status="proposed", project_id=doc.project_id,
                 context=f"From document #{doc.id}: {doc.title}", created_by="agent:project",
                 history=[{"at": stamp, "by": "agent:project", "event": f"extracted from document #{doc.id}"}])
        db.add(t)
        db.flush()
        records.sync(db, t)
        from . import graph
        graph.link_refs(db, ("task", t.id), ("document", doc.id), "DERIVED_FROM", created_by="agent:project")
        out.append(t)
    events.log(db, "task.proposed", f"{len(out)} task(s) suggested from {doc.title}", entity_type="document", entity_id=doc.id, actor="agent:project")
    return out


WORKFLOW_PROMPT = """Turn the request into an automation for NEXUS. Return ONLY JSON:
{"name": "...", "description": "...", "trigger": {"type": "manual|schedule|event", "every_minutes": 60, "event": "event name"},
 "conditions": [{"field": "payload field e.g. entity_type or summary", "op": "one of OPS", "value": "..."}],
 "actions": [{"type": "one of ACTIONS", "params": {...}, "requires_approval": false}]}
Action params: create_task {title, description, priority}; create_memory {title, content}; notify {title, body};
run_agent {agent: slug, prompt}; update_project {project_id, status, note}; update_graphify {}.
Event fields available to conditions and templates: type, summary, entity_type, entity_id, actor, level, data.<key>.
A task's new status appears in summary as "→ <status>" (e.g. summary contains "→ blocked").
Templates like {{summary}} insert event fields. Use only the listed events, ops, actions and agent slugs."""


def draft_workflow(db: Session, request: str, *, actions_: list[str], ops: list[str], events_: list[str]) -> dict:
    """Draft only: the result is validated by the workflows API when the user saves it."""
    agents_ = ", ".join(db.scalars(select(Agent.slug)))
    text, model = ask(db, "planning", WORKFLOW_PROMPT.replace("one of OPS", f"one of {ops}").replace("one of ACTIONS", f"one of {actions_}"),
                      f"Request: {request}\nEvents: {', '.join(events_)}\nAgents: {agents_}")
    wf = parse_json(text)
    if not isinstance(wf, dict):
        raise ValueError("The model did not return a workflow.")
    trig = wf.get("trigger") if isinstance(wf.get("trigger"), dict) else {}
    if trig.get("type") not in ("manual", "schedule", "event"):
        trig = {"type": "manual"}
    problems = []
    if trig["type"] == "event" and trig.get("event") not in events_:
        problems.append(f"Unknown event “{trig.get('event')}”; pick one from the list.")
    acts = [a for a in wf.get("actions") or [] if isinstance(a, dict)]
    for a in acts:
        if a.get("type") not in actions_:
            problems.append(f"Unknown action “{a.get('type')}” was removed.")
        a["requires_approval"] = bool(a.get("requires_approval")) or a.get("type") in ("run_tool", "sync_integration", "update_project")
    from .workflows import PAYLOAD_FIELDS
    conds = []
    for c in wf.get("conditions") or []:
        if not (isinstance(c, dict) and c.get("field") and c.get("op") in ops):
            continue
        if str(c["field"]).split(".")[0] in PAYLOAD_FIELDS:
            conds.append(c)
        else:
            problems.append(f"Removed a condition on “{c['field']}”: events do not carry that field. Filter on summary instead.")
    return {"name": str(wf.get("name") or request)[:200], "description": str(wf.get("description", ""))[:1000], "enabled": False,
            "trigger": trig, "conditions": conds, "actions": [a for a in acts if a.get("type") in actions_], "problems": problems, "model": model}
