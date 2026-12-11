"""Session import: bring structured knowledge from an AI session (e.g. a Claude Code transcript) into NEXUS without
duplicating what is already there. The caller extracts the items; this module reconciles each one against existing
records, previews or applies the result, links related records, and records provenance and an import history entry.

Session content is data only: text is stored (redacted), never interpreted as instructions or executed. Memories and
new tasks follow the usual review rules (agent writes are 'proposed' until the owner approves them)."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..models import Conversation, Decision, Document, Memory, Project, Task, TaskVerification
from ..security import redact
from . import documents, graph, memory, naming, records, settings_svc

KINDS = ("memory", "decision", "task", "document", "project", "link")
DSTATUS = ("proposed", "active", "superseded", "reversed")
TSTATUS = ("proposed", "backlog", "todo", "in_progress", "blocked", "done", "cancelled")


def _overlap(a: str, b: str) -> float:
    return memory._overlap(a, b)


def _source_note(src: dict) -> str:
    bits = [src.get("platform") or "Claude Code", "session import"]
    if src.get("session_id"):
        bits.append(f"session {src['session_id']}")
    if src.get("date"):
        bits.append(str(src["date"]))
    return " · ".join(bits)


def _find(db: Session, item: dict, project_id: int | None):
    """The existing record this item corresponds to, if any: (record, how it matched)."""
    k, title = item["type"], item.get("title", "")
    naming.policies(db)  # refresh the known project prefixes that bare() strips
    if k == "memory":
        hit = memory.find_similar(db, f"{title}\n{item.get('content', '')}", threshold=settings_svc.get(db, "memory")["duplicate_threshold"], limit=1)
        return (hit[0][0], f"similar memory ({hit[0][1]:.2f})") if hit else (None, None)
    if k == "decision":
        for d in db.scalars(select(Decision)):
            if naming.bare(d.title).lower() == naming.bare(title).lower() or _overlap(naming.bare(d.title), naming.bare(title)) >= 0.6:
                return d, "same or similar decision title"
        return None, None
    if k == "task":
        if item.get("id"):
            t = db.get(Task, int(item["id"]))
            return (t, "task id") if t else (None, None)
        for t in db.scalars(select(Task).where(Task.status != "rejected")):
            if naming.bare(t.title).lower() == naming.bare(title).lower() or _overlap(naming.bare(t.title), naming.bare(title)) >= 0.6:
                return t, "same or similar task title"
        return None, None
    if k == "document":
        d = db.scalar(select(Document).where(Document.source == item["key"])) if item.get("key") else None
        if not d:
            d = db.scalar(select(Document).where(Document.title == title))
        return (d, "same document key or title") if d else (None, None)
    if k == "project":
        p = db.scalar(select(Project).where(Project.name == item.get("name", title)))
        return (p, "project name") if p else (None, None)
    return None, None


def _validate(item: dict) -> str | None:
    if item.get("type") not in KINDS:
        return f"unknown type {item.get('type')!r}"
    if item["type"] == "link":
        return None if item.get("from") and item.get("to") and item.get("rel") else "links need from, to and rel"
    if item["type"] == "project":
        return None if item.get("name") else "project items need a name"
    if not str(item.get("title", "")).strip():
        return "missing title"
    if item["type"] == "memory" and not str(item.get("content", "")).strip():
        return "memory without content"
    if item["type"] == "decision" and not str(item.get("decision", "")).strip():
        return "decision without the decision text"
    if item["type"] == "document" and not str(item.get("text", "")).strip():
        return "document without text"
    return None


def plan(db: Session, payload: dict) -> list[dict]:
    """Reconciliation preview: what each item would do. Nothing is written."""
    pid = _project_id(db, payload)
    out = []
    for i, item in enumerate(payload.get("items", [])):
        err = _validate(item)
        if err:
            out.append({"index": i, "type": item.get("type"), "title": item.get("title"), "action": "skip", "reason": err})
            continue
        if item["type"] == "link":
            out.append({"index": i, "type": "link", "title": f"{item['from']} -{item['rel']}-> {item['to']}", "action": "link"})
            continue
        rec, how = _find(db, item, pid)
        if not rec:
            action = "create"
        elif item["type"] == "memory":
            action = "reinforce"
        elif item["type"] in ("task", "project", "document") or (item["type"] == "decision" and item.get("update")):
            action = "update"
        else:
            action = "exists"
        out.append({"index": i, "type": item["type"], "title": item.get("title") or item.get("name"), "action": action,
                    "existing_id": getattr(rec, "id", None), "matched_by": how,
                    **({"naming_preview": naming.check(db, item["title"], pid)} if pid and item.get("title") else {})})  # what the write would store
    return out


def _project_id(db: Session, payload: dict) -> int | None:
    name = payload.get("project")
    p = db.scalar(select(Project).where(Project.name == name)) if name else None
    return p.id if p else None


def apply(db: Session, payload: dict, *, actor: str) -> dict:
    """Write the import. Returns the plan with the resulting record ids, plus counts."""
    src = payload.get("source") or {}
    note = _source_note(src)
    detail = redact(" · ".join(x for x in [note, src.get("path") or ""] if x))[:300]
    pid = _project_id(db, payload)
    stamp = datetime.now(timezone.utc).isoformat()
    steps = plan(db, payload)
    made: dict[str, tuple[str, int]] = {}  # title (lower) -> (ref_type, id), for links inside the payload
    db.info["nexus_bulk_import"] = True  # events logged during the import do not trigger automations
    try:
        return _apply(db, payload, steps, made, actor=actor, note=note, detail=detail, pid=pid, stamp=stamp, src=src)
    finally:
        db.info.pop("nexus_bulk_import", None)


def _apply(db, payload, steps, made, *, actor, note, detail, pid, stamp, src) -> dict:

    for step in steps:
        item = payload["items"][step["index"]]
        k, act = step["type"], step["action"]
        if act in ("skip", "link"):
            continue
        title = str(item.get("title") or item.get("name"))
        if k == "memory":
            m = memory.create(db, {"title": item["title"], "content": item["content"], "type": item.get("memory_type", "knowledge"),
                                   "category": item.get("category", "knowledge"), "tags": item.get("tags", []), "project_id": pid,
                                   "importance": int(item.get("importance", 3)), "confidence": float(item.get("confidence", 0.8)),
                                   "source": note[:300]},
                              actor=actor, sources=[{"source_type": "import", "detail": detail}], dedupe=True)
            step["id"], step["naming"] = m.id, naming.result_for(m)
            made[title.lower()] = ("memory", m.id)
        elif k == "decision":
            if act == "exists":
                step["id"] = step["existing_id"]
            else:
                d = db.get(Decision, step["existing_id"]) if act == "update" else Decision(title=redact(title)[:300], decision="")
                prev = {f: getattr(d, f) for f in ("decision", "rationale", "status")} if act == "update" else None
                d.decision, d.context = redact(item["decision"]), redact(item.get("context", d.context or ""))
                d.rationale, d.alternatives = redact(item.get("rationale", d.rationale or "")), item.get("alternatives", d.alternatives or [])
                d.consequences, d.outcome = redact(item.get("consequences", d.consequences or "")), redact(item.get("outcome", d.outcome or ""))
                d.status = item.get("status") if item.get("status") in DSTATUS else (d.status or "active")
                d.source, d.project_id = note[:300], d.project_id or pid
                if item.get("decided_at"):
                    d.decided_at = datetime.fromisoformat(item["decided_at"])
                if prev:  # decisions are never overwritten silently
                    d.history = [*d.history, {"at": stamp, "by": actor, "previous": prev, "note": "session import"}]
                db.add(d)
                db.flush()
                records.sync(db, d)
                events.log(db, "decision.recorded" if act == "create" else "decision.updated", f"Decision {'imported' if act == 'create' else 'updated'}: {d.title}",
                           entity_type="decision", entity_id=d.id, actor=actor)
                step["id"] = d.id
            step["naming"] = naming.result_for(d if act != "exists" else db.get(Decision, step["id"]))
            made[title.lower()] = ("decision", step["id"])
        elif k == "task":
            status = item.get("status") if item.get("status") in TSTATUS else "proposed"
            if act == "update":
                from ..api.tasks import apply_task_update
                t = db.get(Task, step["existing_id"])
                changes = {"status": status} if item.get("status") else {}
                if item.get("notes"):
                    changes["notes"] = f"{t.notes}\n{redact(item['notes'])}".strip()
                importing_done = status == "done" and t.status != "done"
                if importing_done:
                    db.add(TaskVerification(task_id=t.id, outcome="unverified",
                        evidence=f"Historical 'done' state imported from session: {note}. The source state was retained without treating it as independently verified.",
                        criteria_snapshot=t.criteria or ""))
                    db.flush()
                apply_task_update(db, t, changes, actor, allow_unverified_import=importing_done)
            else:
                t = Task(title=redact(title)[:300], description=redact(item.get("description", "")), status=status,
                         priority=item.get("priority", "medium"), project_id=pid, created_by=actor, criteria=redact(item.get("criteria", "")),
                         context=f"From {note}", history=[{"at": stamp, "by": actor, "event": f"imported ({note})"}])
                if status == "done":
                    t.completed_at, t.progress = datetime.now(timezone.utc), 100
                db.add(t)
                db.flush()
                if status == "done":
                    db.add(TaskVerification(task_id=t.id, outcome="unverified",
                        evidence=f"Historical 'done' state imported from session: {note}. The source state was retained without treating it as independently verified.",
                        criteria_snapshot=t.criteria or ""))
                records.sync(db, t)
                events.log(db, "task.created", f"Task imported: {t.title}", entity_type="task", entity_id=t.id, actor=actor)
            step["id"], step["naming"] = t.id, naming.result_for(t)
            made[title.lower()] = ("task", t.id)
        elif k == "document":
            d = documents.upsert_text(db, source=item.get("key") or f"import:{title}", title=title, text=redact(item["text"]),
                                      category=item.get("category", "session-import"), mime="text/markdown", project_id=pid)
            d.allow_ai = bool(item.get("allow_ai", True))
            if item.get("tags"):
                d.tags = item["tags"]
            db.flush()
            records.sync(db, d)
            events.log(db, "document.created" if act == "create" else "document.updated", f"Document {'imported' if act == 'create' else 'updated'}: {d.title}",
                       entity_type="document", entity_id=d.id, actor=actor)
            step["id"], step["naming"] = d.id, naming.result_for(d)
            made[title.lower()] = ("document", d.id)
        elif k == "project":
            p = db.get(Project, step["existing_id"]) if step.get("existing_id") else Project(name=item["name"][:200])
            for f in ("description", "status", "notes"):
                if item.get(f):
                    setattr(p, f, redact(item[f]))
            if item.get("objectives"):
                p.objectives = list(dict.fromkeys([*(p.objectives or []), *item["objectives"]]))
            if item.get("milestones"):
                have = {m.get("title") for m in p.milestones or []}
                p.milestones = [*(p.milestones or []), *(m for m in item["milestones"] if m.get("title") not in have)]
            db.add(p)
            db.flush()
            records.sync(db, p)
            events.log(db, "project.updated", f"Project updated from session import: {p.name}", entity_type="project", entity_id=p.id, actor=actor)
            step["id"] = p.id
            made[item["name"].lower()] = ("project", p.id)

    for step in steps:  # links last, so they can point at records created above
        if step["action"] != "link":
            continue
        item = payload["items"][step["index"]]
        a, b = _ref(db, item["from"], made), _ref(db, item["to"], made)
        e = graph.link_refs(db, a, b, str(item["rel"]).upper()[:40], created_by=actor) if a and b else None
        step["id"] = getattr(e, "id", None)
        if not e:
            step["action"], step["reason"] = "skip", "could not resolve both ends"

    counts: dict[str, int] = {}
    for s in steps:
        counts[s["action"]] = counts.get(s["action"], 0) + 1
    events.log(db, "import.completed", f"Session import ({note}): " + ", ".join(f"{n} {a}" for a, n in sorted(counts.items())),
               actor=actor, data={"source": {k: str(v)[:200] for k, v in src.items()}, "counts": counts,
                                  "records": [{"type": s["type"], "id": s.get("id"), "action": s["action"]} for s in steps][:500]})
    return {"steps": steps, "counts": counts}


def _ref(db: Session, spec, made: dict) -> tuple[str, int] | None:
    """A link end: {"type": "memory", "id": 5} or a title of something in this import (or an existing record)."""
    if isinstance(spec, dict) and spec.get("type") and spec.get("id"):
        return (spec["type"], int(spec["id"]))
    title = str(spec).lower()
    naming.policies(db)
    if title in made:
        return made[title]
    for ref_type, model, col in (("decision", Decision, Decision.title), ("task", Task, Task.title), ("document", Document, Document.title),
                                 ("project", Project, Project.name), ("memory", Memory, Memory.title), ("conversation", Conversation, Conversation.title)):
        rec = db.scalar(select(model).where(col.ilike(str(spec))).limit(1)) \
            or db.scalar(select(model).where(col.ilike(f"% | {naming.bare(str(spec))}")).limit(1))  # stored titles carry a project prefix
        if rec:
            return (ref_type, rec.id)
    return None
