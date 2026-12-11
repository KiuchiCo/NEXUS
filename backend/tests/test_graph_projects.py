def test_project_task_decision_graph(client):
    p = client.post("/api/projects", json={"name": "Atlas", "objectives": ["Ship v1"]}).json()
    t1 = client.post("/api/tasks", json={"title": "Design schema", "project_id": p["id"]}).json()
    t2 = client.post("/api/tasks", json={"title": "Build API", "project_id": p["id"], "depends_on": [t1["id"]]}).json()
    client.post("/api/decisions", json={"title": "Use FastAPI", "decision": "FastAPI for the API", "project_id": p["id"]})

    detail = client.get(f"/api/projects/{p['id']}").json()
    assert {t["title"] for t in detail["tasks"]} == {"Design schema", "Build API"}
    rels = {(e["rel"]) for e in detail["graph"]["edges"]}
    assert {"BELONGS_TO", "DECIDED_IN"} <= rels

    g = client.get("/api/graph", params={"kinds": "task,project"}).json()
    ids = {n["id"]: n for n in g["nodes"]}
    dep = [e for e in g["edges"] if e["rel"] == "DEPENDS_ON"]
    assert any(ids[e["source"]]["ref_id"] == t2["id"] and ids[e["target"]]["ref_id"] == t1["id"] for e in dep)

    # completing a task updates progress and writes an episodic memory
    assert client.patch(f"/api/tasks/{t1['id']}", json={"status": "done"}).status_code == 400
    verified = client.post(f"/api/tasks/{t1['id']}/verify", json={
        "outcome": "passed", "evidence": "Schema design matches the reviewed scope and project acceptance criteria.",
    })
    assert verified.status_code == 200 and verified.json()["task_status"] == "done"
    assert client.get(f"/api/projects/{p['id']}").json()["stats"]["progress"] == 50
    assert client.get("/api/memory", params={"layer": "episodic", "q": "Design schema"}).json()["total"] >= 1


def test_task_validation(client):
    t = client.post("/api/tasks", json={"title": "Self"}).json()
    assert client.patch(f"/api/tasks/{t['id']}", json={"depends_on": [t["id"]]}).status_code == 400
    assert client.post("/api/tasks", json={"title": "x", "priority": "urgent"}).status_code == 422
    assert client.post(f"/api/tasks/{t['id']}/approve").status_code == 400  # not proposed
    assert client.patch(f"/api/tasks/{t['id']}", json={"status": "done"}).status_code == 400
    assert client.post(f"/api/tasks/{t['id']}/verify", json={
        "outcome": "passed", "evidence": "Acceptance criteria reviewed and confirmed against the delivered result.",
    }).json()["task_status"] == "done"
    # A verification is consumed once, and changed completion criteria require reopening first.
    assert client.patch(f"/api/tasks/{t['id']}", json={"status": "in_progress"}).status_code == 200
    assert client.patch(f"/api/tasks/{t['id']}", json={"status": "done"}).status_code == 400


def test_graph_entities_edges_path_and_navigation(client):
    a = client.post("/api/graph/entities", json={"kind": "concept", "label": "Retrieval"}).json()
    b = client.post("/api/graph/entities", json={"kind": "concept", "label": "Embeddings"}).json()
    c = client.post("/api/graph/entities", json={"kind": "topic", "label": "Vectors"}).json()
    assert client.post("/api/graph/edges", json={"source_id": a["id"], "target_id": b["id"], "rel": "DEPENDS_ON"}).status_code == 200
    client.post("/api/graph/edges", json={"source_id": b["id"], "target_id": c["id"], "rel": "RELATED_TO"})
    assert client.post("/api/graph/edges", json={"source_id": a["id"], "target_id": b["id"], "rel": "bad rel"}).status_code == 400

    path = client.get("/api/graph/path", params={"source": a["id"], "target": c["id"]}).json()
    assert path["found"] and [n["label"] for n in path["nodes"]] == ["Retrieval", "Embeddings", "Vectors"]

    node = client.get(f"/api/graph/nodes/{b['id']}").json()
    assert {r["node"]["label"] for r in node["relationships"]} == {"Retrieval", "Vectors"}
    hood = client.get(f"/api/graph/neighborhood/{a['id']}", params={"depth": 2}).json()
    assert len(hood["nodes"]) == 3
    assert client.get("/api/graph/search", params={"q": "embed"}).json()[0]["label"] == "Embeddings"
    meta = client.get("/api/graph/meta").json()
    assert meta["relations"]["DEPENDS_ON"] >= 1 and "SUPERSEDES" in meta["relations"]


def test_overview_keeps_every_project_when_newer_records_pile_up(client):
    old = client.post("/api/projects", json={"name": "Oldest project in view"}).json()
    for i in range(30):  # a burst of newer, unrelated records
        client.post("/api/memory", json={"title": f"Burst note {i}", "content": f"Unrelated burst note number {i}."})
    g = client.get("/api/graph", params={"limit": 20, "kinds": "project,memory"}).json()
    assert old["id"] in [n["ref_id"] for n in g["nodes"] if n["kind"] == "project"]
