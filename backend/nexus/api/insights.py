"""Grounded insights: every item is computed from stored records and carries the refs it rests on."""
import hashlib
from datetime import datetime, timedelta, timezone

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ActionState, Decision, Document, GraphEdge, GraphNode, Memory, Project, Task
from ..services import graph, memory
from .common import router

r = router("intelligence", "intelligence")


def _ref(t: str, obj) -> dict:
    return {"ref_type": t, "ref_id": obj.id, "title": getattr(obj, "title", None) or getattr(obj, "name", "")}


@r.get("/insights")
def insights(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    out: list[dict] = []
    add = lambda kind, sev, title, detail, refs: out.append({"kind": kind, "severity": sev, "title": title, "detail": detail, "refs": refs})  # noqa: E731

    open_ = ["todo", "in_progress", "blocked"]
    overdue = list(db.scalars(select(Task).where(Task.status.in_(open_), Task.due_date < now)))
    if overdue:
        add("risk", "high", f"{len(overdue)} overdue task(s)", "These tasks are past their due date.", [_ref("task", t) for t in overdue[:8]])
    blocked = list(db.scalars(select(Task).where(Task.status == "blocked")))
    if blocked:
        add("risk", "medium", f"{len(blocked)} blocked task(s)", "Blocked work holds up dependent tasks.", [_ref("task", t) for t in blocked[:8]])

    for p in db.scalars(select(Project).where(Project.status.in_(["active", "planning"]))):
        n_open = db.scalar(select(func.count(Task.id)).where(Task.project_id == p.id, Task.status.in_(open_)))
        n_mem = db.scalar(select(func.count(Memory.id)).where(Memory.project_id == p.id, Memory.status == "active"))
        n_dec = db.scalar(select(func.count(Decision.id)).where(Decision.project_id == p.id))
        if not n_open:
            add("missing", "medium", f"No open tasks in “{p.name}”", "An active project with nothing scheduled may be stalled or finished.", [_ref("project", p)])
        if n_mem < 2 and n_dec == 0:
            add("gap", "low", f"Little knowledge recorded for “{p.name}”", f"{n_mem} memories and no decisions; agents will have thin context.", [_ref("project", p)])

    conflicts = list(db.scalars(select(Memory).where(Memory.status == "needs_review")))
    if conflicts:
        add("conflict", "high", f"{len(conflicts)} memories flagged as conflicting", "Resolve these so agents do not act on contradictory facts.", [_ref("memory", m) for m in conflicts[:8]])
    cons = memory.consolidate(db)
    if cons["duplicates"]:
        add("pattern", "low", f"{len(cons['duplicates'])} likely duplicate memory pair(s)", "Merging keeps retrieval sharp.",
            [{"ref_type": "memory", "ref_id": d["a"]["id"], "title": d["a"]["title"]} for d in cons["duplicates"][:6]])
    if cons["outdated"]:
        add("stale", "low", f"{len(cons['outdated'])} possibly outdated memories", "Expired or long-unchanged low-importance memories.",
            [{"ref_type": "memory", "ref_id": m["id"], "title": m["title"]} for m in cons["outdated"][:6]])

    # recurring topics: tags used across 3+ records
    topics = db.execute(select(GraphNode.label, func.count(GraphEdge.id)).join(GraphEdge, GraphEdge.target_id == GraphNode.id)
                        .where(GraphNode.kind == "topic").group_by(GraphNode.label).having(func.count(GraphEdge.id) >= 3)
                        .order_by(func.count(GraphEdge.id).desc()).limit(5)).all()
    for label, n in topics:
        add("pattern", "info", f"Recurring topic: {label}", f"Tagged on {n} records across NEXUS.", [{"ref_type": "topic", "ref_id": None, "title": label}])

    # related projects: projects sharing topics in the graph
    proj_nodes = {n.ref_id: n for n in db.scalars(select(GraphNode).where(GraphNode.ref_type == "project"))}
    tops: dict[int, set] = {}
    for pid, pn in proj_nodes.items():
        nodes, _ = graph.neighborhood(db, [pn.id], depth=2, limit=150)
        tops[pid] = {n.label for n in nodes if n.kind in ("topic", "concept")}
    pids = list(tops)
    for i, a in enumerate(pids):
        for b in pids[i + 1:]:
            shared = tops[a] & tops[b]
            if shared:
                pa, pb = db.get(Project, a), db.get(Project, b)
                add("related", "info", f"“{pa.name}” and “{pb.name}” share {len(shared)} topic(s)", ", ".join(sorted(shared)[:6]),
                    [_ref("project", pa), _ref("project", pb)])

    unlinked = list(db.scalars(select(Document).where(Document.project_id.is_(None)).limit(20)))
    if len(unlinked) >= 3:
        add("gap", "low", f"{len(unlinked)} documents not linked to a project", "Linking them makes them available as project context.", [_ref("document", d) for d in unlinked[:6]])

    recent_dec = list(db.scalars(select(Decision).where(Decision.decided_at >= now - timedelta(days=14)).order_by(Decision.decided_at.desc()).limit(5)))
    if recent_dec:
        add("decision", "info", f"{len(recent_dec)} decision(s) in the last two weeks", "Recent direction agents will respect.", [_ref("decision", d) for d in recent_dec])
    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    # A stable key per recommendation: dismissing or snoozing it hides it until its wording (its numbers) changes.
    for x in out:
        x["key"] = "insight:" + hashlib.sha1(f"{x['kind']}|{x['title']}".encode()).hexdigest()[:16]
    hidden = {s.key for s in db.scalars(select(ActionState).where(ActionState.key.in_([x["key"] for x in out])))
              if s.state in ("dismissed", "accepted") or (s.until and s.until > now)}
    return sorted([x for x in out if x["key"] not in hidden], key=lambda x: order[x["severity"]])
