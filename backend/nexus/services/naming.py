"""Per-project naming policy. Every project owns its title prefix (`projects.naming_prefix`, e.g. "SYNTH" -> "SYNTH | …").
A before_flush hook enforces it on every write path (API, MCP, gateway, session import, agents, workflows).

Rules (nothing is guessed from words, descriptions or other projects' history):
1. A record with a project_id gets exactly that project's prefix. Any other leading prefix (another project's, a legacy
   form like "AVEN: ", or a stack such as "AVEN. | SYNTH | x") is removed and the correction is logged (naming.corrected).
2. A record without a project whose title already starts with one project's prefix is filed under that project.
3. Otherwise the title is left as written. A project with no prefix (policy missing) never adds one.
A project's prefix is set explicitly (API `naming_prefix`); a project without one (policy missing) adds no prefix."""
import logging
import re

from sqlalchemy import event, inspect, select
from sqlalchemy.orm import Session

from ..models import Conversation, Decision, Document, GraphNode, Memory, Project, SearchIndex, Task

log = logging.getLogger("nexus.naming")
TYPES = (Memory, Task, Decision, Document, Conversation)
_SEP = r"(?:\]\s*|\s*[|:]\s*|\s+[-–—]\s+)"
_known: list[str] = []  # every project's prefix, refreshed on each load; lets bare() work without a project lookup


def policies(db: Session) -> dict[int, str]:
    """project id -> its prefix (projects without one are absent). Also refreshes `_known`: every active and retired
    prefix, which is what gets stripped from titles."""
    with db.no_autoflush:
        rows = list(db.scalars(select(Project)))
    out = {p.id: p.naming_prefix.strip() for p in rows if (p.naming_prefix or "").strip()}
    _known[:] = sorted({*out.values(), *(r for p in rows for r in p.retired_prefixes or [])}, key=len, reverse=True)
    return out


def _leading(title: str, prefixes) -> re.Match | None:
    if not prefixes:
        return None
    alt = "|".join(re.escape(p) for p in sorted(set(prefixes), key=len, reverse=True))
    return re.match(rf"^\s*\[?({alt}){_SEP}", title or "", re.I)


def split(title: str, prefixes=None) -> tuple[list[str], str]:
    """(every leading project prefix, the rest): "AVEN. | SYNTH | Roadmap" -> (["AVEN.", "SYNTH"], "Roadmap")."""
    prefixes, found = prefixes if prefixes is not None else _known, []
    while m := _leading(title, prefixes):
        found.append(m.group(1))
        title = title[m.end():]
    return found, title


def bare(title: str, db: Session | None = None) -> str:
    if db is not None:
        policies(db)
    return split(title)[1]


def prefix_for(db: Session, ref: str | None) -> str | None:
    """A project's prefix from its name, its prefix or its id as text ("synth", "SYNTH | …"); None when unknown."""
    if not ref:
        return None
    key = ref.strip().lower()
    with db.no_autoflush:
        for p in db.scalars(select(Project)):
            if (p.naming_prefix or "").strip() and key in (p.name.lower(), p.naming_prefix.strip().lower(), str(p.id)):
                return p.naming_prefix.strip()
    return None


def family_of_title(title: str) -> str | None:
    """The prefix the title starts with, if it is a registered project's."""
    found, _ = split(title)
    return found[0] if found else None


def validate_prefix(db: Session, prefix: str, project_id: int | None = None) -> str | None:
    """Why a prefix cannot be saved, or None. "" is allowed (the project adds no prefix)."""
    prefix = prefix.strip()
    if not prefix:
        return None
    if len(prefix) > 60 or re.search(r"[|\x00-\x1f]", prefix):
        return "A prefix is at most 60 characters, on one line, without the | separator."
    if re.search(r"[:\]\[]$|^[\[\-–—]", prefix) or not re.search(r"\w", prefix):
        return "A prefix is a plain name such as SYNTH, without brackets, a trailing colon or a leading dash."
    for p in db.scalars(select(Project)):
        if p.id != project_id and prefix.lower() in [(p.naming_prefix or "").strip().lower(), *[r.lower() for r in p.retired_prefixes or []]]:
            return f"“{prefix}” already belongs to project “{p.name}”."
    return None


def diagnose(title: str, project_id: int | None, pol: dict[int, str], known=None) -> dict:
    """What the policy does to a title, and why: {"title": stored title, "project_id", "issues": [...]}.
    Issues: stacked (two or more prefixes), duplicate (the same one twice), cross-project (another project's prefix),
    format (not written "<prefix> | …"), empty (nothing after the prefix; left untouched)."""
    known = known if known is not None else [*pol.values()]
    found, rest = split(title or "", known)
    pid, issues = project_id, []
    if pid is None and len(found) == 1:  # titled with a project's prefix but not filed: file it
        owners = [p for p, x in pol.items() if x.lower() == found[0].lower()]
        pid = owners[0] if len(owners) == 1 else None
    want = pol.get(pid) if pid else None
    if found and not rest.strip():
        return {"title": title, "project_id": pid, "issues": ["empty"]}
    if want:
        new = f"{want} | {rest.lstrip()}"[:300]
    elif pid and found:  # a project without a policy never carries another project's prefix
        new = rest.lstrip()
    else:
        return {"title": title, "project_id": pid, "issues": []}
    low = [f.lower() for f in found]
    if len(found) > 1:
        issues.append("stacked")
    if len(low) != len(set(low)):
        issues.append("duplicate")
    if any(f != (want or "").lower() for f in low):
        issues.append("cross-project")
    if new != title and not issues:
        issues.append("format")
    return {"title": new, "project_id": pid, "issues": issues}


def apply(title: str, prefix: str | None, prefixes=None) -> str:
    """Title with exactly one `prefix`, replacing any leading project prefixes; unchanged without one."""
    if not prefix:
        return title
    _, rest = split(title, [*(prefixes if prefixes is not None else _known), prefix])
    return f"{prefix} | {rest.lstrip()}"[:300]


def check(db: Session, title: str, project_id: int | None) -> dict:
    """Pre-flight for API callers: what would be stored for this title in this project, and what was wrong with it."""
    pol = policies(db)
    d = diagnose(title, project_id, pol, _known)
    return {**d, "input": title, "corrected": d["title"] != title, "prefix": pol.get(d["project_id"]) if d["project_id"] else None}


def result_for(obj) -> dict:
    """What the policy did to this record's title during this request. The same shape on every write path (REST rows, MCP
    results, session-import steps): corrected, original_title, corrected_title, project_id, reason(s)."""
    return getattr(obj, "naming_result", None) or {"corrected": False, "original_title": obj.title, "corrected_title": obj.title,
                                                   "project_id": getattr(obj, "project_id", None), "reason": "", "reasons": []}


def normalise(obj, pol: dict[int, str]) -> tuple[str, str, list[str]] | None:
    """Enforce the policy on obj in place. Returns (old, new, issues) when the title was contaminated and corrected."""
    d = diagnose(obj.title or "", getattr(obj, "project_id", None), pol, _known)
    if d["project_id"] != getattr(obj, "project_id", None):
        obj.project_id = d["project_id"]
    if d["title"] == obj.title:
        return None
    old, obj.title = obj.title, d["title"]
    obj.naming_result = {"corrected": True, "original_title": old, "corrected_title": d["title"], "project_id": obj.project_id,
                         "reason": ", ".join(d["issues"]), "reasons": d["issues"]}  # read by result_for() and returned to the caller
    return (old, d["title"], d["issues"]) if set(d["issues"]) - {"format"} else None  # a reformat ("AVEN: x") is not contamination


@event.listens_for(Session, "before_flush")
def _enforce(db: Session, _ctx, _instances) -> None:
    todo = [o for o in db.new if isinstance(o, TYPES) and o.title]
    for obj in db.dirty:
        if isinstance(obj, TYPES):
            st = inspect(obj)
            if st.attrs.title.history.has_changes() or st.attrs.project_id.history.has_changes():
                todo.append(obj)
    if not todo:
        return
    pol = policies(db)
    for obj in todo:
        fix = normalise(obj, pol)
        if fix:
            log.warning("naming: corrected %r -> %r (%s)", fix[0], fix[1], ", ".join(fix[2]))
            db.info.setdefault("naming_corrections", []).append((obj, *fix))


@event.listens_for(Session, "before_commit")
def _report(db: Session) -> None:
    items = db.info.pop("naming_corrections", [])
    if items:
        from .. import events
        from . import records
        db.flush()
        for obj, old, new, issues in items:
            records.sync(db, obj)  # the graph node and search index carry the corrected title
            events.log(db, "naming.corrected", f"Title corrected: {old} → {new}", level="warning", entity_type=type(obj).__name__.lower(),
                       entity_id=obj.id, actor="system", data={"old": old, "new": new, "issues": issues})


def _records(db: Session, project_id: int):
    for M in TYPES:
        yield from db.scalars(select(M).where(M.project_id == project_id))


def preview(db: Session, project_id: int, old_prefix: str | None = None) -> list[dict]:
    """Records of the project whose stored title differs from the current policy (nothing is written)."""
    pol = policies(db)
    known = [*_known, *([old_prefix] if old_prefix else [])]
    out = []
    for o in _records(db, project_id):
        d = diagnose(o.title, project_id, pol, known)
        if d["title"] != o.title:
            out.append({"type": type(o).__name__.lower(), "id": o.id, "old": o.title, "new": d["title"], "issues": d["issues"]})
    return out


def graph_stale(db: Session, project_id: int) -> list[dict]:
    """Records of the project whose graph node label or search-index title differs from the record's title (read-only)."""
    proj = db.get(Project, project_id)
    out = []
    for o in _records(db, project_id):
        kind = type(o).__name__.lower()
        label = db.scalar(select(GraphNode.label).where(GraphNode.ref_type == kind, GraphNode.ref_id == o.id))
        idx = sorted({t for t in db.scalars(select(SearchIndex.title).where(SearchIndex.ref_type == kind, SearchIndex.ref_id == o.id))})
        if label not in (None, o.title) or any(t != o.title for t in idx):
            out.append({"type": kind, "id": o.id, "project_id": project_id, "project": proj.name if proj else None,
                        "record_title": o.title, "graph_label": label, "search_titles": idx, "proposed_label": o.title})
    return out


def resync(db: Session, project_id: int, ids: list[tuple[str, int]], *, actor: str) -> list[dict]:
    """Make the graph node and search index of the approved records carry the record's own title. Records and nodes are
    never deleted or retitled; every record is logged and read back."""
    from .. import events
    from . import records
    want, models = set(map(tuple, ids)), {m.__name__.lower(): m for m in TYPES}
    plan = [x for x in graph_stale(db, project_id) if (x["type"], x["id"]) in want]
    db.info["nexus_bulk_import"] = True
    try:
        for x in plan:
            records.sync(db, db.get(models[x["type"]], x["id"]))
            events.log(db, "naming.resynced", f"Graph label refreshed: {x['graph_label']} → {x['proposed_label']}", entity_type=x["type"],
                       entity_id=x["id"], actor=actor, data={"old": x["graph_label"], "new": x["proposed_label"], "project_id": project_id})
        db.flush()
        left = {(x["type"], x["id"]) for x in graph_stale(db, project_id)}
        for x in plan:
            x["verified"] = (x["type"], x["id"]) not in left
    finally:
        db.info.pop("nexus_bulk_import", None)
    return plan


def repair(db: Session, project_id: int, ids: list[tuple[str, int]], *, actor: str, old_prefix: str | None = None) -> list[dict]:
    """Retitle the approved records, keeping the previous title (memory version / history entry), logging each change,
    resyncing graph and search, and reading every title back. Returns one result per record."""
    from datetime import datetime, timezone
    from .. import events
    from . import records
    from ..models import MemoryVersion
    want = {(t, i) for t, i in ids}
    plan = [x for x in preview(db, project_id, old_prefix) if (x["type"], x["id"]) in want]
    models = {m.__name__.lower(): m for m in TYPES}
    db.info["nexus_bulk_import"] = True  # a repair does not fan out into automations
    try:
        for x in plan:
            o = db.get(models[x["type"]], x["id"])
            if isinstance(o, Memory):
                db.add(MemoryVersion(memory_id=o.id, title=o.title, content=o.content, changed_by=actor))
            elif hasattr(o, "history") and isinstance(o.history, list):
                o.history = [*o.history, {"at": datetime.now(timezone.utc).isoformat(), "by": actor, "previous": {"title": o.title}, "note": "naming repair"}]
            o.title = x["new"]
            db.flush()
            records.sync(db, o)
            events.log(db, "naming.repaired", f"Title repaired: {x['old']} → {x['new']}", entity_type=x["type"], entity_id=o.id, actor=actor,
                       data={"old": x["old"], "new": x["new"], "issues": x["issues"]})
        db.flush()
        for x in plan:
            x["verified"] = db.get(models[x["type"]], x["id"]).title == x["new"]
    finally:
        db.info.pop("nexus_bulk_import", None)
    return plan


def prefer(hits: list[dict], prefix: str | None, pol: dict[int, str], *, only: bool = False) -> list[dict]:
    """Retrieval: rank the requested project's records first, push other projects' records down (or drop them when
    `only`), leave records of no project alone. A hit's project is its title prefix, else its project_id."""
    if not prefix:
        return hits
    out = []
    for h in hits:
        fam = family_of_title(h.get("title", "")) or pol.get(h.get("project_id"))
        if fam and fam.lower() != prefix.lower():
            if only:
                continue
            h = {**h, "score": round(h["score"] * 0.5, 4)}
        elif fam:
            h = {**h, "score": round(h["score"] * 1.2, 4)}
        out.append(h)
    return sorted(out, key=lambda h: h["score"], reverse=True)
