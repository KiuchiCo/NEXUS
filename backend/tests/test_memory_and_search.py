from nexus.models import Memory
from nexus.services import memory


def mk(client, **kw):
    body = {"title": "t", "content": "c", **kw}
    r = client.post("/api/memory", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_memory_crud_versions_and_provenance(client):
    m = mk(client, title="Favourite editor", content="The user writes code in Neovim.", type="preference", tags=["tools"])
    d = client.get(f"/api/memory/{m['id']}").json()
    assert d["sources"][0]["source_type"] == "user"
    assert any(x["node"]["label"] == "tools" and x["rel"] == "TAGGED_WITH" for x in d["related"])

    client.patch(f"/api/memory/{m['id']}", json={"content": "The user writes code in Helix now."})
    d = client.get(f"/api/memory/{m['id']}").json()
    assert d["content"].endswith("Helix now.")
    assert d["versions"][0]["content"] == "The user writes code in Neovim."

    assert client.delete(f"/api/memory/{m['id']}").status_code == 200
    assert client.get(f"/api/memory/{m['id']}").status_code == 404
    assert all(h["ref_id"] != m["id"] for h in client.get("/api/search", params={"q": "Helix"}).json()["hits"]
               if h["ref_type"] == "memory")


def test_secrets_are_redacted_before_storage(client):
    m = mk(client, title="Deploy notes", content="Use token ghp_abcdefghijklmnopqrstuvwxyz0123 to deploy")
    assert "ghp_" not in m["content"]


def test_hybrid_search_ranks_relevant_memory_first(client):
    mk(client, title="Coffee order", content="Oat flat white, no sugar, every morning.")
    target = mk(client, title="Kubernetes cluster", content="Production runs on a three node Kubernetes cluster in Frankfurt.")
    hits = client.get("/api/search", params={"q": "kubernetes cluster frankfurt", "types": "memory"}).json()["hits"]
    assert hits[0]["ref_id"] == target["id"]
    assert "fts" in hits[0]["match"]


def test_validation_errors(client):
    assert client.post("/api/memory", json={"title": "", "content": "x"}).status_code == 422
    assert client.post("/api/memory", json={"title": "x", "content": "y", "importance": 9}).status_code == 422
    assert client.post("/api/memory", json={"title": "x", "content": "y", "project_id": 99999}).status_code == 404


def test_agent_writes_are_proposed_and_need_approval(client, db):
    m = memory.create(db, {"title": "Agent observation", "content": "Build times doubled this week."}, actor="agent:memory")
    db.commit()
    assert m.status == "proposed"
    from nexus.services import indexing
    retrieved = lambda: [h["ref_id"] for h in indexing.search(db, "build times doubled", types=["memory"])]  # noqa: E731
    assert m.id not in retrieved()  # unapproved memories are never retrieved into agent context
    r = client.post(f"/api/memory/{m.id}/approve")
    assert r.json()["status"] == "active"
    db.expire_all()  # approval happened in another session
    assert m.id in retrieved()


def test_consolidation_detects_duplicates_and_merge_supersedes(client, db):
    a = mk(client, title="Standup time", content="Team standup happens at 9:30 every weekday in the main room.")
    b = mk(client, title="Standup time", content="Team standup happens at 9:30 every weekday in the main room!")
    report = client.get("/api/memory/consolidation").json()
    pair = next(p for p in report["duplicates"] if {p["a"]["id"], p["b"]["id"]} == {a["id"], b["id"]})
    assert pair["similarity"] > 0.9
    client.post("/api/memory/merge", json={"a_id": a["id"], "b_id": b["id"]})
    assert db.get(Memory, b["id"]).status == "archived"
    rels = client.get(f"/api/memory/{a['id']}").json()["related"]
    assert any(r["rel"] == "SUPERSEDES" for r in rels)


def test_conflict_flagging(client):
    a = mk(client, title="Deadline A", content="Launch is in March", type="fact")
    b = mk(client, title="Deadline B", content="Launch is in June", type="fact")
    client.post("/api/memory/conflict", json={"a_id": a["id"], "b_id": b["id"]})
    assert client.get(f"/api/memory/{a['id']}").json()["status"] == "needs_review"
