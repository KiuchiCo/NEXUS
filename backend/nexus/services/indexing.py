"""search_index maintenance and hybrid retrieval (pgvector cosine + Postgres full-text +
recency + importance)."""
import math
from datetime import datetime, timezone

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from ..models import Memory, SearchIndex
from ..security import redact
from . import embeddings, settings_svc

CHUNK = 1200
OVERLAP = 150


def chunk_text(content: str) -> list[str]:
    content = content.strip()
    if len(content) <= CHUNK:
        return [content]
    out, i = [], 0
    while i < len(content):
        end = min(len(content), i + CHUNK)
        if end < len(content):  # prefer to break on a paragraph or sentence
            cut = max(content.rfind("\n\n", i, end), content.rfind(". ", i, end))
            end = cut + 1 if cut > i + CHUNK // 2 else end
        out.append(content[i:end].strip())
        i = end - OVERLAP if end < len(content) else end
    return [c for c in out if c]


def index(db: Session, ref_type: str, ref_id: int, title: str, content: str, *,
          project_id: int | None = None, privacy: str = "internal", chunked: bool = False) -> None:
    content = redact(content or "")  # never embed secrets
    title = redact(title or "")
    parts = chunk_text(content) if chunked else [content[:20000]]
    old = list(db.scalars(select(SearchIndex).where(SearchIndex.ref_type == ref_type, SearchIndex.ref_id == ref_id)
                          .order_by(SearchIndex.chunk)))
    if old and [r.content for r in old] == parts and old[0].title == title[:300] and all(r.embedding is not None for r in old):
        for r in old:  # metadata-only change: no need to re-embed (expensive for big documents)
            r.project_id, r.privacy = project_id, privacy
        return
    vecs = [v for i in range(0, len(parts), 64)  # batches keep each embedding request under its timeout
            for v in embeddings.embed([f"{title}\n{p}" for p in parts[i:i + 64]])]
    db.execute(delete(SearchIndex).where(SearchIndex.ref_type == ref_type, SearchIndex.ref_id == ref_id))
    for i, (p, v) in enumerate(zip(parts, vecs)):
        db.add(SearchIndex(ref_type=ref_type, ref_id=ref_id, chunk=i, project_id=project_id, title=title[:300],
                           content=p, privacy=privacy, embedding=v))


def unindex(db: Session, ref_type: str, ref_id: int) -> None:
    db.execute(delete(SearchIndex).where(SearchIndex.ref_type == ref_type, SearchIndex.ref_id == ref_id))


def _recency(ts: datetime | None) -> float:
    if not ts:
        return 0.0
    days = (datetime.now(timezone.utc) - ts).total_seconds() / 86400
    return math.exp(-days / 60)


def search(db: Session, query: str, *, types: list[str] | None = None, project_id: int | None = None,
           limit: int | None = None, exclude_privacy: list[str] | None = None,
           include_inactive_memories: bool = False, exclude_refs: list[tuple[str, int]] | None = None,
           prefer_project_id: int | None = None, project_family: str | None = None) -> list[dict]:
    """Hybrid search returning one hit per record with its best-matching chunk. prefer_project_id ranks that project's
    records (by project prefix or project_id) above other projects'; project_family ("AVEN.", "VANTIQ", "NEXUS")
    keeps only that project's records plus neutral ones."""
    cfg = settings_svc.get(db, "retrieval")
    limit = limit or cfg["limit"]
    pool = max(limit * 5, 40)
    base = select(SearchIndex.id)
    if types:
        base = base.where(SearchIndex.ref_type.in_(types))
    if project_id:
        base = base.where(SearchIndex.project_id == project_id)
    if exclude_privacy:
        base = base.where(SearchIndex.privacy.not_in(exclude_privacy))
    for t, i in exclude_refs or []:  # e.g. the conversation the question was just asked in
        base = base.where(~((SearchIndex.ref_type == t) & (SearchIndex.ref_id == i)))

    scores: dict[int, dict] = {}
    tsq = func.websearch_to_tsquery("english", query)
    rank = func.ts_rank_cd(SearchIndex.tsv, tsq)
    for sid, r in db.execute(select(SearchIndex.id, rank).where(SearchIndex.id.in_(base), SearchIndex.tsv.op("@@")(tsq))
                             .order_by(rank.desc()).limit(pool)):
        scores.setdefault(sid, {})["fts"] = float(r)

    qvec = embeddings.embed([query], kind="query")[0]
    if qvec is not None:
        dist = SearchIndex.embedding.cosine_distance(qvec)
        db.execute(text("SET LOCAL hnsw.ef_search = 100"))
        for sid, d in db.execute(select(SearchIndex.id, dist).where(SearchIndex.id.in_(base), SearchIndex.embedding.is_not(None))
                                 .order_by(dist).limit(pool)):
            sim = 1 - float(d)
            if sim >= cfg["min_similarity"]:
                scores.setdefault(sid, {})["sim"] = sim
        # Embedding models have a high similarity floor; keep only vector matches close to the best one.
        # Past conversations often just repeat the question, so they never set the bar.
        kinds = dict(db.execute(select(SearchIndex.id, SearchIndex.ref_type).where(SearchIndex.id.in_(list(scores)))).all())
        top = max((s["sim"] for sid, s in scores.items() if "sim" in s and kinds.get(sid) != "conversation"), default=0) \
            or max((s["sim"] for s in scores.values() if "sim" in s), default=0)
        for sid in [k for k, s in scores.items() if "sim" in s and s["sim"] < top - cfg["similarity_window"]]:
            del scores[sid]["sim"]
            if not scores[sid]:
                del scores[sid]
    if not scores:
        return []

    rows = {r.id: r for r in db.scalars(select(SearchIndex).where(SearchIndex.id.in_(scores)))}
    max_fts = max((s.get("fts", 0) for s in scores.values()), default=0) or 1
    mem_ids = {r.ref_id for r in rows.values() if r.ref_type == "memory"}
    mems = {m.id: m for m in db.scalars(select(Memory).where(Memory.id.in_(mem_ids)))} if mem_ids else {}

    best: dict[tuple, dict] = {}
    for sid, s in scores.items():
        r = rows[sid]
        score = 0.6 * s.get("sim", 0) + 0.3 * (s.get("fts", 0) / max_fts) + 0.1 * _recency(r.updated_at)
        if r.ref_type == "conversation":
            score *= 0.7  # transcripts are working memory, below curated knowledge
        if r.ref_type == "memory":
            m = mems.get(r.ref_id)
            if not m or (not include_inactive_memories and m.status not in ("active",)):
                continue
            score *= 0.8 + 0.08 * m.importance + (0.15 if m.pinned else 0)
        key = (r.ref_type, r.ref_id)
        if key not in best or score > best[key]["score"]:
            best[key] = {"ref_type": r.ref_type, "ref_id": r.ref_id, "title": r.title, "snippet": r.content[:400],
                         "chunk": r.chunk, "project_id": r.project_id, "privacy": r.privacy, "score": round(score, 4),
                         "similarity": round(s.get("sim", 0), 4), "fts": round(s.get("fts", 0), 4),
                         "match": "+".join(k for k in ("sim", "fts") if k in s)}
    hits = sorted(best.values(), key=lambda h: h["score"], reverse=True)
    if prefer_project_id or project_family:
        from . import naming
        families = naming.project_families(db)
        hits = naming.prefer(hits, project_family or families.get(prefer_project_id), families, only=bool(project_family))
    return hits[:limit]


def similar_pairs(db: Session, ref_type: str, threshold: float, limit: int = 50) -> list[tuple[int, int, float]]:
    """Near-duplicate pairs within one record type (first chunk only)."""
    # Each record's 5 nearest neighbours via the HNSW index: n index lookups instead of n^2 comparisons.
    db.execute(text("SET LOCAL hnsw.ef_search = 100"))
    rows = db.execute(text("""
        SELECT DISTINCT LEAST(a.ref_id, nb.ref_id), GREATEST(a.ref_id, nb.ref_id), nb.sim FROM search_index a
        CROSS JOIN LATERAL (
          SELECT s.ref_id, 1 - (s.embedding <=> a.embedding) AS sim FROM search_index s
          WHERE s.ref_type = a.ref_type AND s.chunk = 0 AND s.ref_id <> a.ref_id AND s.embedding IS NOT NULL
          ORDER BY s.embedding <=> a.embedding LIMIT 5) nb
        WHERE a.ref_type = :t AND a.chunk = 0 AND a.embedding IS NOT NULL AND nb.sim >= :th
        ORDER BY nb.sim DESC LIMIT :lim"""), {"t": ref_type, "th": threshold, "lim": limit})
    return [(a, b, float(s)) for a, b, s in rows]
