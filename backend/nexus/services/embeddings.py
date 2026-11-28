"""Local embeddings. `ollama` = real semantic vectors (nomic-embed-text, 768d) from the local
Ollama server; `hash` = deterministic lexical feature hashing, used in tests and as an
explicit offline mode. Vectors from the two backends are not comparable, so a backend
switch needs POST /api/search/reindex."""
import hashlib
import logging
import math
import re

import httpx

from ..config import settings

log = logging.getLogger("nexus.embeddings")
_status = {"ok": None, "error": None}


def _hash_embed(text: str) -> list[float]:
    dim = settings.embedding_dim
    v = [0.0] * dim
    words = re.findall(r"[a-z0-9]+", text.lower())
    feats = words + [w[i:i + 3] for w in words for i in range(max(1, len(w) - 2))]
    for f in feats:
        h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
        v[h % dim] += 1.0 if (h >> 63) else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def embed(texts: list[str], kind: str = "document") -> list[list[float] | None]:
    """kind: 'document' when indexing, 'query' when searching. Returns None entries if unavailable."""
    if not texts:
        return []
    if settings.embedding_backend == "hash":
        return [_hash_embed(t) for t in texts]
    prefix = "search_query: " if kind == "query" else "search_document: "
    try:
        r = httpx.post(f"{settings.ollama_url}/api/embed", timeout=60,
                       json={"model": settings.ollama_embed_model, "input": [prefix + t[:8000] for t in texts]})
        r.raise_for_status()
        vecs = r.json()["embeddings"]
        if len(vecs[0]) != settings.embedding_dim:
            raise ValueError(f"model returned {len(vecs[0])} dims, expected {settings.embedding_dim}")
        _status.update(ok=True, error=None)
        return vecs
    except Exception as e:  # search degrades to full-text only; reindex once the embedder is back
        _status.update(ok=False, error=str(e)[:300])
        log.warning("embedding unavailable: %s", e)
        return [None] * len(texts)


def status() -> dict:
    return {"backend": settings.embedding_backend, "model": settings.ollama_embed_model
            if settings.embedding_backend == "ollama" else "feature-hash", "dim": settings.embedding_dim, **_status}
