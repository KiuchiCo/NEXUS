"""Bridge to Graphify, the development-time codebase graph (graphify-out/graph.json).
NEXUS reads it for status, staleness, the codebase view in the graph UI, and the Coding
Agent's `codebase_query` tool; it never writes to it except through `graphify update`."""
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from ..config import ROOT

GRAPH = ROOT / "graphify-out" / "graph.json"
SOURCE_GLOBS = ["backend/nexus/**/*.py", "backend/migrations/**/*.py", "backend/tests/**/*.py", "frontend/src/**/*.ts",
                "frontend/src/**/*.tsx", "*.md", "docs/**/*.md"]
_cache: dict = {"mtime": None, "data": None}


def binary() -> str | None:
    return shutil.which("graphify") or next((str(p) for p in [Path.home() / ".local/bin/graphify"] if p.exists()), None)


def _load() -> dict | None:
    if not GRAPH.exists():
        return None
    m = GRAPH.stat().st_mtime
    if _cache["mtime"] != m:
        _cache.update(mtime=m, data=json.loads(GRAPH.read_text()))
    return _cache["data"]


def changed_since_graph() -> list[str]:
    if not GRAPH.exists():
        return []
    t = GRAPH.stat().st_mtime
    out = []
    for pat in SOURCE_GLOBS:
        for f in ROOT.glob(pat):
            if f.is_file() and f.stat().st_mtime > t + 1 and "node_modules" not in f.parts:
                out.append(str(f.relative_to(ROOT)))
    return sorted(set(out))


def status() -> dict:
    g = _load()
    hooks = (ROOT / ".git" / "hooks" / "post-commit")
    changed = changed_since_graph()
    return {
        "available": bool(binary()), "graph_exists": g is not None,
        "nodes": len(g["nodes"]) if g else 0, "edges": len(g["links"]) if g else 0,
        "updated_at": datetime.fromtimestamp(GRAPH.stat().st_mtime, timezone.utc).isoformat() if g else None,
        "stale": bool(changed), "changed_files": changed[:25], "changed_count": len(changed),
        "git_hooks": hooks.exists() and "graphify" in hooks.read_text(errors="ignore"),
        "path": str(GRAPH.relative_to(ROOT)),
    }


def _run(args: list[str], timeout: int = 300) -> subprocess.CompletedProcess:
    exe = binary()
    if not exe:
        raise RuntimeError("graphify CLI not found; install with `uv tool install graphifyy`")
    env = {**os.environ, "PATH": f"{Path(exe).parent}:{os.environ.get('PATH', '')}"}
    return subprocess.run([exe, *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout, env=env)


def update() -> dict:
    """Incremental AST re-extraction of changed code (no LLM, no network)."""
    before = status()
    r = _run(["update", "."])
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout)[-800:])
    after = status()
    return {"before": {"nodes": before["nodes"], "edges": before["edges"]}, "after": after,
            "output": [ln for ln in r.stdout.splitlines() if ln.strip()][-6:]}


def query(question: str, budget: int = 1500) -> str:
    r = _run(["query", question, "--budget", str(budget)], timeout=60)
    return (r.stdout or r.stderr)[-12000:]


def _kind(n: dict) -> str:
    label = n.get("label", "")
    if n.get("file_type") == "document":
        return "doc"
    if n.get("file_type") in ("concept", "rationale"):
        return n["file_type"]
    if n.get("_callable_class"):
        return "class"
    if n.get("_callable"):
        return "function"
    if Path(label).suffix in (".py", ".ts", ".tsx", ".md", ".json", ".css", ".toml"):
        return "file"
    return "module" if n.get("source_file") else "dependency"


def codebase_graph(kinds: list[str] | None = None, q: str | None = None, limit: int = 500) -> dict:
    g = _load()
    if not g:
        return {"nodes": [], "edges": []}
    deg: dict[str, int] = {}
    for e in g["links"]:
        deg[e["source"]] = deg.get(e["source"], 0) + 1
        deg[e["target"]] = deg.get(e["target"], 0) + 1
    nodes = []
    for n in g["nodes"]:
        k = _kind(n)
        if kinds and k not in kinds:
            continue
        if q and q.lower() not in n.get("label", "").lower() and q.lower() not in (n.get("source_file") or "").lower():
            continue
        nodes.append({"id": n["id"], "label": n.get("label", n["id"]), "kind": k, "source_file": n.get("source_file"),
                      "location": n.get("source_location"), "community": n.get("community_name"), "degree": deg.get(n["id"], 0)})
    nodes = sorted(nodes, key=lambda x: -x["degree"])[:limit]
    ids = {n["id"] for n in nodes}
    edges = [{"id": i, "source": e["source"], "target": e["target"], "rel": e.get("relation", "related").upper(),
              "confidence": e.get("confidence_score", 1)} for i, e in enumerate(g["links"]) if e["source"] in ids and e["target"] in ids]
    return {"nodes": nodes, "edges": edges}


def node_detail(node_id: str) -> dict | None:
    g = _load()
    if not g:
        return None
    by = {n["id"]: n for n in g["nodes"]}
    n = by.get(node_id)
    if not n:
        return None
    rels = []
    for e in g["links"]:
        if node_id in (e["source"], e["target"]):
            other = by.get(e["target"] if e["source"] == node_id else e["source"])
            if other:
                rels.append({"rel": e.get("relation", "").upper(), "direction": "out" if e["source"] == node_id else "in",
                             "node": {"id": other["id"], "label": other.get("label"), "kind": _kind(other), "source_file": other.get("source_file")}})
    return {"node": {"id": n["id"], "label": n.get("label"), "kind": _kind(n), "source_file": n.get("source_file"),
                     "location": n.get("source_location"), "community": n.get("community_name")}, "relationships": rels[:150]}
