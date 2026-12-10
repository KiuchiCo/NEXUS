"""Durable memory: creation with provenance, versioned edits, user-controlled persistence
(agent writes land as `proposed`), and consolidation (duplicates / related / conflicts / stale)."""
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .. import events
from ..models import Memory, MemorySource, MemoryVersion
from ..security import redact
from . import embeddings, graph, indexing, naming, records, settings_svc

TYPES = ["preference", "context", "knowledge", "project", "goal", "decision", "fact", "task", "relationship",
         "document", "event", "conversation", "observation", "research", "lesson", "workflow", "instruction"]
CATEGORIES = ["personal", "projects", "technical", "research", "decisions", "preferences", "work", "development",
              "conversations", "tasks", "knowledge"]  # defaults only; any category string is accepted
EDITABLE = ["layer", "type", "category", "title", "content", "source", "tags", "project_id", "confidence", "privacy",
            "importance", "status", "pinned", "verified", "expires_at"]


def find_similar(db: Session, text_: str | None, *, threshold: float, exclude_id: int | None = None, limit: int = 5) -> list[tuple[Memory, float]]:
    """Live (non-archived) memories close to `text_`, or, with text_=None, to memory `exclude_id`'s stored vector."""
    if text_ is None:  # reuse the stored embedding: no model call
        vec = db.scalar(text("SELECT embedding::text FROM search_index WHERE ref_type='memory' AND ref_id=:i AND chunk=0"), {"i": exclude_id})
    else:
        vec = embeddings.embed([text_], kind="document")[0]
    if vec is None:
        return []
    rows = db.execute(text("""
        SELECT si.ref_id, 1 - (si.embedding <=> CAST(:v AS vector)) AS sim FROM search_index si
        JOIN memories m ON m.id = si.ref_id
        WHERE si.ref_type = 'memory' AND si.chunk = 0 AND si.embedding IS NOT NULL AND m.status <> 'archived'
          AND (CAST(:ex AS integer) IS NULL OR si.ref_id <> CAST(:ex AS integer))
        ORDER BY si.embedding <=> CAST(:v AS vector) LIMIT :lim"""), {"v": str(vec), "ex": exclude_id, "lim": limit})
    hits = [(i, float(sim)) for i, sim in rows if sim >= threshold]
    mems = {m.id: m for m in db.scalars(select(Memory).where(Memory.id.in_([i for i, _ in hits])))}
    return [(mems[i], sim) for i, sim in hits if i in mems]


def reinforce(db: Session, m: Memory, *, actor: str, sources: list[dict] | None, tags: list[str] | None = None) -> Memory:
    """A repeated observation strengthens the existing memory instead of duplicating it."""
    m.confidence = min(1.0, round(m.confidence + 0.05, 3))
    m.tags = sorted(set(m.tags) | set(tags or []))
    for s in sources or []:
        db.add(MemorySource(memory_id=m.id, source_type=s.get("source_type", "agent"), source_id=s.get("source_id"),
                            detail=redact(s.get("detail", "")) + " (repeat observation)"))
    records.sync(db, m)
    events.log(db, "memory.reinforced", f"Memory reinforced (duplicate avoided): {m.title}", entity_type="memory", entity_id=m.id, actor=actor)
    return m


def create(db: Session, data: dict, *, actor: str = "user", sources: list[dict] | None = None, dedupe: bool | None = None) -> Memory:
    """Create a durable memory. Non-user writes are deduplicated against existing memories by default."""
    data = {k: v for k, v in data.items() if k in EDITABLE and v is not None}
    data["title"], data["content"] = redact(data["title"]), redact(data["content"])
    if dedupe if dedupe is not None else actor != "user":
        dup = find_similar(db, f"{data['title']}\n{data['content']}", threshold=settings_svc.get(db, "memory")["duplicate_threshold"], limit=1)
        if dup:
            m = reinforce(db, dup[0][0], actor=actor, sources=sources, tags=data.get("tags"))
            m.deduplicated = True  # transient flag for callers
            return m
    if actor.startswith("agent:") and settings_svc.get(db, "memory")["agent_writes_require_approval"]:
        data["status"] = "proposed"
    m = Memory(created_by=actor, **data)
    db.add(m)
    db.flush()
    for s in sources or [{"source_type": "user" if actor == "user" else "agent", "detail": actor}]:
        db.add(MemorySource(memory_id=m.id, source_type=s.get("source_type", "user"), source_id=s.get("source_id"),
                            detail=redact(s.get("detail", ""))))
        # Provenance is also a graph edge so "why do we know this" is traversable.
        if s.get("source_id") and s.get("source_type") in records.MODELS:
            records.sync(db, m)
            graph.link_refs(db, ("memory", m.id), (s["source_type"], s["source_id"]), "DERIVED_FROM", created_by=actor)
    records.sync(db, m)
    verb = "proposed" if m.status == "proposed" else "created"
    events.log(db, f"memory.{verb}", f"Memory {verb}: {m.title}", entity_type="memory", entity_id=m.id, actor=actor,
               notify="Memory awaiting your review" if m.status == "proposed" else None)
    return m


def update(db: Session, m: Memory, data: dict, *, actor: str = "user") -> Memory:
    data = {k: v for k, v in data.items() if k in EDITABLE}
    # A title that differs only by its project prefix is the same title (the write hook re-adds the prefix).
    if ("title" in data and naming.bare(data["title"], db) != naming.bare(m.title)) or ("content" in data and data["content"] != m.content):
        db.add(MemoryVersion(memory_id=m.id, title=m.title, content=m.content, changed_by=actor))
    for k, v in data.items():
        setattr(m, k, redact(v) if k in ("title", "content") else v)
    records.sync(db, m)
    events.log(db, "memory.updated", f"Memory updated: {m.title}", entity_type="memory", entity_id=m.id, actor=actor)
    return m


def delete(db: Session, m: Memory, *, actor: str = "user") -> None:
    records.drop(db, "memory", m.id)
    events.log(db, "memory.deleted", f"Memory deleted: {m.title}", entity_type="memory", entity_id=m.id, actor=actor)
    db.delete(m)


def record_episode(db: Session, title: str, content: str, *, project_id: int | None = None,
                   source_type: str = "event", source_id: int | None = None, actor: str = "system") -> Memory | None:
    """Episodic memory: what happened. System-recorded, low importance, no approval needed."""
    if not settings_svc.get(db, "memory")["auto_episodic"]:
        return None
    m = Memory(layer="episodic", type="event", title=redact(title)[:300], content=redact(content)[:4000],
               source=source_type, project_id=project_id, importance=2, created_by=actor)
    db.add(m)
    db.flush()
    db.add(MemorySource(memory_id=m.id, source_type=source_type, source_id=source_id, detail=actor))
    records.sync(db, m)
    if source_id and source_type in records.MODELS:
        graph.link_refs(db, ("memory", m.id), (source_type, source_id), "DERIVED_FROM")
    return m


def consolidate(db: Session) -> dict:
    """Find candidates; never mutates. The user (or Memory Agent via approval) acts on them."""
    cfg = settings_svc.get(db, "memory")
    mems = {m.id: m for m in db.scalars(select(Memory).where(Memory.status.in_(["active", "needs_review", "proposed"])))}
    pairs = indexing.similar_pairs(db, "memory", cfg["related_threshold"], limit=100)

    def brief(i):
        m = mems[i]
        return {"id": m.id, "title": m.title, "content": m.content[:300], "updated_at": m.updated_at, "status": m.status}

    duplicates, related, conflicts = [], [], []
    for a, b, sim in pairs:
        if a not in mems or b not in mems:
            continue
        item = {"a": brief(a), "b": brief(b), "similarity": round(sim, 3)}
        same_type = mems[a].type == mems[b].type
        if sim >= cfg["duplicate_threshold"]:
            # near-identical text is a duplicate; same subject with materially different wording may conflict
            (duplicates if _overlap(mems[a].content, mems[b].content) > 0.6 else conflicts).append(item)
        elif same_type and mems[a].type in ("preference", "fact", "decision") and _overlap(mems[a].content, mems[b].content) < 0.35:
            conflicts.append(item)
        else:
            related.append(item)
    stale_before = datetime.now(timezone.utc) - timedelta(days=cfg["stale_days"])
    outdated = [brief(m.id) for m in mems.values()
                if (m.expires_at and m.expires_at < datetime.now(timezone.utc))
                or (m.updated_at < stale_before and not m.pinned and m.importance <= 2)]
    review = [brief(m.id) for m in mems.values() if m.status in ("proposed", "needs_review") or m.confidence < 0.5]
    return {"duplicates": duplicates, "related": related, "conflicts": conflicts, "outdated": outdated,
            "needs_confirmation": review}


def _overlap(a: str, b: str) -> float:
    wa, wb = set(a.lower().split()), set(b.lower().split())
    return len(wa & wb) / max(1, len(wa | wb))


def merge(db: Session, keep: Memory, drop_: Memory, *, actor: str = "user") -> Memory:
    """Keep one, archive the other with a SUPERSEDES edge so the history stays inspectable."""
    keep.tags = sorted(set(keep.tags) | set(drop_.tags))
    keep.importance = max(keep.importance, drop_.importance)
    drop_.status = "archived"
    records.sync(db, keep)
    records.sync(db, drop_)
    graph.link_refs(db, ("memory", keep.id), ("memory", drop_.id), "SUPERSEDES", created_by=actor)
    events.log(db, "memory.merged", f"Merged '{drop_.title}' into '{keep.title}'", entity_type="memory",
               entity_id=keep.id, actor=actor)
    return keep


def flag_conflict(db: Session, a: Memory, b: Memory, *, actor: str = "user") -> None:
    a.status = b.status = "needs_review"
    records.sync(db, a)
    records.sync(db, b)
    graph.link_refs(db, ("memory", a.id), ("memory", b.id), "CONFLICTS_WITH", created_by=actor)
    events.log(db, "memory.conflict", f"Conflict flagged: '{a.title}' vs '{b.title}'", entity_type="memory",
               entity_id=a.id, actor=actor, level="warn", notify="Conflicting memories need review")


# ---------------- Import ----------------

CONTENT_KEYS = ("content", "text", "body", "note", "description", "value")


def parse_import(fmt: str, data: str) -> list[dict]:
    """Turn exported notes into memory drafts. Nothing is stored here; the user previews and picks."""
    import csv
    import io
    import json as json_
    items: list[dict] = []

    def add(title, content, category=None, tags=None):
        content = str(content or "").strip()
        title = str(title or "").strip() or content.split("\n", 1)[0][:80]
        if len(content) >= 3:
            items.append({"title": title[:300], "content": content[:50000], "category": str(category or "knowledge")[:60].lower(),
                          "tags": [str(t)[:40] for t in (tags if isinstance(tags, list) else str(tags or "").split(",")) if str(t).strip()][:10]})

    if fmt == "json":
        raw = json_.loads(data)
        rows = raw.get("memories") or raw.get("items") or [] if isinstance(raw, dict) else raw
        if not isinstance(rows, list):
            raise ValueError("Expected a JSON list of objects, or {\"memories\": [...]}")
        for r in rows:
            if isinstance(r, str):
                add(None, r)
            elif isinstance(r, dict):
                add(r.get("title") or r.get("name"), next((r[k] for k in CONTENT_KEYS if r.get(k)), ""), r.get("category"), r.get("tags"))
    elif fmt == "csv":
        reader = csv.DictReader(io.StringIO(data))
        cols = {c.lower().strip(): c for c in reader.fieldnames or []}
        body = next((cols[k] for k in CONTENT_KEYS if k in cols), None)
        if not body:
            raise ValueError(f"The CSV needs a column named one of: {', '.join(CONTENT_KEYS)}")
        for r in reader:
            add(r.get(cols.get("title", ""), ""), r.get(body), r.get(cols.get("category", "")), r.get(cols.get("tags", "")))
    elif fmt == "markdown" and re.search(r"^#{1,3} ", data, re.M):
        for block in re.split(r"(?m)^(?=#{1,3} )", data):
            head, _, rest = block.partition("\n")
            if head.startswith("#"):
                add(head.lstrip("# ").strip(), rest)
    else:  # plain text or markdown without headings: one memory per paragraph
        for para in re.split(r"\n\s*\n", data):
            add(None, para)
    return items[:500]
