"""Per-project naming policy: each project owns its prefix; no write path can add another project's (esp. AVEN.)."""
import pytest
from sqlalchemy import select

from nexus.models import Decision, Memory, MemoryVersion, Project, Task
from nexus.services import gateway, memory, naming, session_import

# SYNTH's description deliberately names AVEN. and NEXUS: the old hook read descriptions and filed SYNTH under AVEN.
SPEC = {"AVEN.": ("AVEN is a productivity workspace", "AVEN."), "SYNTH": ("SYNTH central project. Independent of AVEN., NEXORA and NEXUS.", "SYNTH"),
        "Zebra Labs": ("Uses Clerk and Prisma like AVEN", "Zebra Labs"),
        "NEXUS Platform": ("", "NEXUS"), "NoPolicy": ("", "")}


def _projects(db):
    out = {}
    for name, (desc, prefix) in SPEC.items():
        p = db.scalar(select(Project).where(Project.name == name))
        if not p:
            p = Project(name=name, description=desc, naming_prefix=prefix)
            db.add(p)
        out[name] = p
    db.flush()
    return {n: p.id for n, p in out.items()}


def test_prefix_is_stored_per_project(db):
    pid = _projects(db)
    pre = {p.name: p.naming_prefix for p in db.scalars(select(Project).where(Project.id.in_(pid.values())))}
    assert pre == {"AVEN.": "AVEN.", "SYNTH": "SYNTH", "Zebra Labs": "Zebra Labs", "NoPolicy": "", "NEXUS Platform": "NEXUS"}
    db.rollback()


@pytest.mark.parametrize("bad", ["Architecture Decisions", "AVEN. | SYNTH | Architecture Decisions", "NEXUS | SYNTH | Architecture Decisions",
                                 "SYNTH: Architecture Decisions", "AVEN. | Architecture Decisions"])
def test_synth_never_gets_another_projects_prefix(db, bad):
    pid = _projects(db)
    m = memory.create(db, {"title": bad, "content": "Mentions AVEN., Clerk, Prisma, graphify and NEXUS a lot.", "project_id": pid["SYNTH"]})
    assert m.title == "SYNTH | Architecture Decisions"
    db.rollback()


def test_projects_are_isolated_in_one_session(db):
    pid = _projects(db)
    t = [memory.create(db, {"title": "Roadmap", "content": "x", "project_id": pid[n]}).title for n in ("SYNTH", "AVEN.", "Zebra Labs", "SYNTH")]
    assert t == ["SYNTH | Roadmap", "AVEN. | Roadmap", "Zebra Labs | Roadmap", "SYNTH | Roadmap"]
    db.rollback()


def test_nothing_is_guessed_without_a_project(db):
    pid = _projects(db)
    m = memory.create(db, {"title": "Billing", "content": "Stripe prices for apps/api and the Clerk sign-in, AVEN, graphify"})
    assert m.title == "Billing" and m.project_id is None  # words never pick a project
    s = memory.create(db, {"title": "SYNTH | Billing", "content": "x"})  # its own prefix files it under that project
    assert s.title == "SYNTH | Billing" and s.project_id == pid["SYNTH"]
    unknown = memory.create(db, {"title": "Foo: bar", "content": "x"})
    assert unknown.title == "Foo: bar"
    db.rollback()


def test_missing_policy_adds_no_prefix_and_strips_foreign_ones(db):
    pid = _projects(db)
    m = memory.create(db, {"title": "AVEN. | Plain note", "content": "x", "project_id": pid["NoPolicy"]})
    assert m.title == "Plain note"
    db.rollback()


def test_updates_and_moves_follow_the_project(db):
    pid = _projects(db)
    m = memory.create(db, {"title": "Pricing", "content": "x", "project_id": pid["AVEN."]})
    memory.update(db, m, {"title": "Pricing, second pass"})
    db.flush()
    assert m.title == "AVEN. | Pricing, second pass"
    memory.update(db, m, {"title": "SYNTH | Pricing, third pass"})  # a wrong prefix typed on an edit is corrected, not saved
    db.flush()
    assert m.title == "AVEN. | Pricing, third pass"
    m.project_id = pid["SYNTH"]
    db.flush()
    assert m.title == "SYNTH | Pricing, third pass"
    db.rollback()


def test_unchanged_prefixed_title_is_not_versioned(db):
    pid = _projects(db)
    m = memory.create(db, {"title": "Dock setting", "content": "x", "project_id": pid["AVEN."]})
    memory.update(db, m, {"title": "Dock setting", "content": "x"})
    db.flush()
    assert db.scalar(select(MemoryVersion).where(MemoryVersion.memory_id == m.id)) is None
    db.rollback()


def test_tasks_decisions_and_conversations(db):
    pid = _projects(db)
    t, d = Task(title="AVEN. | Ship it", project_id=pid["SYNTH"]), Decision(title="NEXUS | Use X", decision="x", project_id=pid["SYNTH"])
    db.add_all([t, d])
    db.flush()
    assert (t.title, d.title) == ("SYNTH | Ship it", "SYNTH | Use X")
    db.rollback()


def test_corrections_are_logged(db):
    from nexus.models import ActivityEvent
    pid = _projects(db)
    memory.create(db, {"title": "AVEN. | SYNTH | Logged", "content": "x", "project_id": pid["SYNTH"]})
    db.commit()
    ev = db.scalars(select(ActivityEvent).where(ActivityEvent.type == "naming.corrected").order_by(ActivityEvent.id.desc())).first()
    assert ev and ev.data["new"] == "SYNTH | Logged" and ev.data["old"] == "AVEN. | SYNTH | Logged"
    for m in db.scalars(select(Memory).where(Memory.title == "SYNTH | Logged")):
        db.delete(m)
    db.commit()


def test_gateway_and_session_import_use_the_project_policy(db):
    pid = _projects(db)
    c = gateway.record(db, source="claude-code", session_id="naming-test", user_text="Fix the hero spacing", assistant_text="Done.",
                       cwd="/Users/someone/AVEN./AVEN.")
    db.flush()
    assert c.project_id == pid["AVEN."] and c.title == "AVEN. | Claude Code · Fix the hero spacing"
    payload = {"source": {"platform": "Claude Code", "session_id": "naming-import"}, "project": "SYNTH",
               "items": [{"type": "task", "title": "AVEN. | Check pricing", "description": "x"},
                         {"type": "decision", "title": "Keep the headline", "decision": "Keep it."},
                         {"type": "link", "from": "Check pricing", "to": "Keep the headline", "rel": "RELATED_TO"}]}
    out = session_import.apply(db, payload, actor="agent:test")
    titles = {s["type"]: db.get({"task": Task, "decision": Decision}[s["type"]], s["id"]).title for s in out["steps"] if s["type"] != "link"}
    assert titles == {"task": "SYNTH | Check pricing", "decision": "SYNTH | Keep the headline"}
    assert [s["action"] for s in out["steps"]][-1] == "link"
    assert [s["action"] for s in session_import.plan(db, payload)[:2]] == ["update", "exists"]  # no duplicates on a re-run
    db.rollback()


def test_api_and_mcp_paths(client):
    p = client.post("/api/projects", json={"name": "Quokka | Research", "description": "Compare with AVEN. and NEXUS", "naming_prefix": "Quokka"}).json()
    assert p["naming_prefix"] == "Quokka"
    m = client.post("/api/memory", json={"title": "AVEN. | Quokka | Findings", "content": "x", "project_id": p["id"]}).json()
    assert m["title"] == "Quokka | Findings"
    got = client.get(f"/api/memory/{m['id']}").json()  # read back
    assert got["title"] == "Quokka | Findings" and got["project_id"] == p["id"]


def test_retrieval_prefers_the_requested_project():
    pol = {1: "AVEN.", 2: "SYNTH"}
    naming.policies  # noqa: B018  (the registry feeds split(); here titles carry the prefixes explicitly)
    hits = [{"title": "SYNTH | budget", "project_id": 2, "score": 1.0}, {"title": "AVEN. | budget", "project_id": 1, "score": 0.7},
            {"title": "Owner prefers brevity", "project_id": None, "score": 0.6}]
    naming._known[:] = ["AVEN.", "SYNTH"]
    ranked = naming.prefer(hits, "AVEN.", pol)
    assert [h["title"] for h in ranked] == ["AVEN. | budget", "Owner prefers brevity", "SYNTH | budget"]
    assert [h["title"] for h in naming.prefer(hits, "AVEN.", pol, only=True)] == ["AVEN. | budget", "Owner prefers brevity"]
    assert naming.prefer(hits, None, pol) == hits


def test_no_source_adds_a_hardcoded_prefix():
    import ast, pathlib
    for f in pathlib.Path(naming.__file__).parents[1].rglob("*.py"):  # AVEN. is data in the projects table, never code
        for n in ast.walk(ast.parse(f.read_text())):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 40:
                assert n.value.strip() not in ("AVEN.", "AVEN. |", "AVEN. | "), f"{f.name}: {n.value!r}"


def _project(client, name, prefix, **kw):
    return client.post("/api/projects", json={"name": name, "naming_prefix": prefix, **kw}).json()


def test_prefix_validation(client):
    a = _project(client, "Alpha Co", "Alpha")
    for bad in ("A | B", "x" * 61, "[Alpha]", "Alpha:", "---", "alpha"):  # also: another project's prefix, any case
        assert client.post("/api/projects", json={"name": "Bad", "naming_prefix": bad}).status_code == 422, bad
    assert client.patch(f"/api/projects/{a['id']}", json={"naming_prefix": "Alpha"}).status_code == 200  # its own is fine
    assert client.patch(f"/api/projects/{a['id']}", json={"naming_prefix": ""}).json()["naming_prefix"] == ""  # opt-out allowed


def test_check_endpoint_reports_what_was_wrong(client):
    p = _project(client, "Beta Co", "Beta")
    q = _project(client, "Gamma Co", "Gamma")
    chk = lambda t, pid=None: client.post("/api/projects/naming/check", json={"title": t, "project_id": pid}).json()  # noqa: E731
    r = chk("Gamma | Beta | Plan", p["id"])
    assert r["title"] == "Beta | Plan" and r["corrected"] and {"stacked", "cross-project"} <= set(r["issues"])
    assert "duplicate" in chk("Beta | Beta | Plan", p["id"])["issues"]
    assert chk("Beta: Plan", p["id"])["issues"] == ["format"]
    assert chk("Beta | Plan", p["id"]) == {"title": "Beta | Plan", "project_id": p["id"], "issues": [], "input": "Beta | Plan", "corrected": False, "prefix": "Beta"}
    assert chk("Beta | ", p["id"])["issues"] == ["empty"]  # malformed: reported, not rewritten
    r = chk("Gamma | Idea")  # no project given: its own prefix files it
    assert r["project_id"] == q["id"] and not r["corrected"]
    assert chk("Idea", None)["title"] == "Idea" and chk("Idea", None)["issues"] == []


def test_prefix_change_never_rewrites_until_approved(client):
    p = _project(client, "Delta Co", "Delta")
    ids = [client.post("/api/memory", json={"title": f"Note {i}", "content": "x", "project_id": p["id"]}).json()["id"] for i in range(2)]
    d = client.post("/api/decisions", json={"title": "Pick DB", "decision": "pg", "project_id": p["id"]}).json()["id"]
    assert client.get(f"/api/memory/{ids[0]}").json()["title"] == "Delta | Note 0"
    out = client.patch(f"/api/projects/{p['id']}", json={"naming_prefix": "DLT"}).json()
    assert out["naming_prefix"] == "DLT" and out["retired_prefixes"] == ["Delta"] and out["naming_stale"] == 3
    assert client.get(f"/api/memory/{ids[0]}").json()["title"] == "Delta | Note 0"  # untouched by the setting change
    prev = client.get(f"/api/projects/{p['id']}/naming").json()
    assert {x["new"] for x in prev["stale"]} == {"DLT | Note 0", "DLT | Note 1", "DLT | Pick DB"}
    assert client.post(f"/api/projects/{p['id']}/naming/repair", json={"records": [["memory", ids[0]]]}).status_code == 422  # needs approve
    res = client.post(f"/api/projects/{p['id']}/naming/repair", json={"approve": True, "records": [["memory", ids[0]], ["decision", d]]}).json()
    assert res["all_verified"] and len(res["repaired"]) == 2
    assert client.get(f"/api/memory/{ids[0]}").json()["title"] == "DLT | Note 0"  # read back
    assert client.get(f"/api/memory/{ids[1]}").json()["title"] == "Delta | Note 1"  # not approved: unchanged
    dec = client.get(f"/api/decisions/{d}").json()
    assert dec["title"] == "DLT | Pick DB" and dec["history"][-1]["previous"]["title"] == "Delta | Pick DB"
    ev = client.get("/api/activity", params={"type": "naming.repaired"}).json()["items"]
    assert {e["data"]["new"] for e in ev} >= {"DLT | Note 0", "DLT | Pick DB"}
    # a later edit of an unrepaired record does not stack: the retired prefix is still stripped
    client.patch(f"/api/memory/{ids[1]}", json={"title": "Delta | Note 1b"})
    assert client.get(f"/api/memory/{ids[1]}").json()["title"] == "DLT | Note 1b"
    assert client.get(f"/api/projects/{p['id']}/naming").json()["stale"] == [] or all(x["id"] != ids[0] for x in client.get(f"/api/projects/{p['id']}/naming").json()["stale"])


def test_corrections_resync_the_graph_and_mcp_reads_back(client, db):
    import nexus.mcp_server as srv
    from nexus.models import GraphNode
    p = _project(client, "Epsilon Co", "Epsilon")
    _project(client, "Zeta Co", "Zeta")
    r = client.post("/api/memory", json={"title": "Zeta | Epsilon | Plan", "content": "Mentions Zeta.", "project_id": p["id"]}).json()
    assert r["title"] == "Epsilon | Plan"  # API read-back shows the stored title
    db.expire_all()
    assert db.scalar(select(GraphNode.label).where(GraphNode.ref_type == "memory", GraphNode.ref_id == r["id"])) == "Epsilon | Plan"
    tok = client.post("/api/tokens", json={"name": "mcp-naming", "scopes": ["memory:write", "memory:read"]}).json()["token"]
    srv._TOKEN.update(name="mcp-naming", raw=tok)
    out = srv.create_memory("Zeta | Epsilon | From MCP", "Distinct content about epsilon mcp.", project_id=p["id"])
    assert out["title"] == "Epsilon | From MCP" and out["title_corrected"] and out["project_id"] == p["id"]
    assert client.get(f"/api/memory/{out['memory_id']}").json()["title"] == "Epsilon | From MCP"


def test_project_without_prefix_adds_nothing_via_api(client):
    p = client.post("/api/projects", json={"name": "Eta Co"}).json()
    assert p["naming_prefix"] is None
    m = client.post("/api/memory", json={"title": "Plain", "content": "x", "project_id": p["id"]}).json()
    assert m["title"] == "Plain"


def test_every_write_path_reports_the_correction_the_same_way(client, db):
    import nexus.mcp_server as srv
    keys = {"corrected", "original_title", "corrected_title", "project_id", "reason", "reasons"}
    p = _project(client, "Theta Co", "Theta")
    _project(client, "Iota Co", "Iota")
    rest = client.post("/api/memory", json={"title": "Iota | Theta | Plan", "content": "rest path content", "project_id": p["id"]}).json()["naming"]
    assert set(rest) == keys and rest["corrected"] and rest["original_title"] == "Iota | Theta | Plan"
    assert rest["corrected_title"] == "Theta | Plan" and rest["project_id"] == p["id"] and "cross-project" in rest["reason"]
    tok = client.post("/api/tokens", json={"name": "t-naming", "scopes": ["memory:write", "tasks:write", "memory:read"]}).json()["token"]
    srv._TOKEN.update(name="t-naming", raw=tok)
    mcp = srv.create_memory("Iota | Theta | Mcp plan", "mcp path content, distinct", project_id=p["id"])["naming"]
    assert set(mcp) == keys and mcp["corrected"] and mcp["corrected_title"] == "Theta | Mcp plan" and mcp["project_id"] == p["id"]
    imp = client.post("/api/gateway/import", headers={"Authorization": f"Bearer {tok}"}, json={"project": "Theta Co", "dry_run": False, "source": {"session_id": "n-1"},
          "items": [{"type": "task", "title": "Iota | Import plan", "description": "x"}]}).json()["steps"][0]["naming"]
    assert set(imp) == keys and imp["corrected"] and imp["corrected_title"] == "Theta | Import plan" and "cross-project" in imp["reason"]
    mid = client.post("/api/memory", json={"title": "Theta | Edit me", "content": "edit path content", "project_id": p["id"]}).json()
    upd = client.patch(f"/api/memory/{mid['id']}", json={"title": "Iota | Edit me"}).json()["naming"]
    assert set(upd) == keys and upd["corrected"] and upd["corrected_title"] == "Theta | Edit me"
    clean = client.get(f"/api/memory/{mid['id']}").json()["naming"]
    assert clean["corrected"] is False and set(clean) == keys  # same shape when nothing was corrected


def test_graph_resync_needs_approval_stays_in_the_project_and_verifies(client, db):
    from nexus.models import GraphNode
    from nexus.services import naming as n
    a, b = _project(client, "Kappa Co", "Kappa"), _project(client, "Lambda Co", "Lambda")
    ma = client.post("/api/memory", json={"title": "Plan", "content": "kappa content", "project_id": a["id"]}).json()["id"]
    mb = client.post("/api/memory", json={"title": "Plan", "content": "lambda content", "project_id": b["id"]}).json()["id"]
    db.expire_all()
    for i in (ma, mb):  # simulate the stale label seen in the audit
        node = db.scalar(select(GraphNode).where(GraphNode.ref_type == "memory", GraphNode.ref_id == i))
        node.label = "AVEN. | stale"
    db.commit()
    st = client.get(f"/api/projects/{a['id']}/naming").json()["graph_stale"]
    assert [(x["id"], x["graph_label"], x["proposed_label"], x["project"]) for x in st] == [(ma, "AVEN. | stale", "Kappa | Plan", "Kappa Co")]
    body = {"records": [["memory", ma], ["memory", mb]]}
    assert client.post(f"/api/projects/{a['id']}/naming/resync", json=body).status_code == 422  # no approval
    res = client.post(f"/api/projects/{a['id']}/naming/resync", json={**body, "approve": True}).json()
    assert [x["id"] for x in res["resynced"]] == [ma] and res["all_verified"]  # the other project's record is ignored
    db.expire_all()
    assert db.scalar(select(GraphNode.label).where(GraphNode.ref_type == "memory", GraphNode.ref_id == ma)) == "Kappa | Plan"
    assert db.scalar(select(GraphNode.label).where(GraphNode.ref_type == "memory", GraphNode.ref_id == mb)) == "AVEN. | stale"
    assert n.graph_stale(db, a["id"]) == [] and client.get(f"/api/projects/{b['id']}/naming").json()["graph_stale"]


def test_repair_security(client):
    a, b = _project(client, "Mu Co", "Mu"), _project(client, "Nu Co", "Nu")
    mb = client.post("/api/memory", json={"title": "Keep", "content": "nu content", "project_id": b["id"]}).json()["id"]
    client.patch(f"/api/projects/{b['id']}", json={"naming_prefix": "NU2"})  # stale titles now exist in b
    body = {"approve": True, "records": [["memory", mb]]}
    assert client.post(f"/api/projects/{a['id']}/naming/repair", json=body).json()["repaired"] == []  # another project's record: refused
    assert client.get(f"/api/memory/{mb}").json()["title"] == "Nu | Keep"
    assert client.post(f"/api/projects/{b['id']}/naming/repair", json={"records": [["memory", mb]]}).status_code == 422
    assert client.post(f"/api/projects/{b['id']}/naming/repair", json={"approve": True, "records": [["memory", mb], ["nonsense", 1]]}).json()["repaired"][0]["new"] == "NU2 | Keep"
    tok = client.post("/api/tokens", json={"name": "scoped", "scopes": ["memory:write", "tasks:write"]}).json()["token"]
    for url in (f"/api/projects/{b['id']}/naming/repair", f"/api/projects/{b['id']}/naming/resync"):  # API tokens cannot repair
        assert client.post(url, json=body, headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_projects_get_distinct_colours_automatically(client, db):
    from nexus.models import GraphNode
    from nexus.services import colors
    made = [client.post("/api/projects", json={"name": f"Colour {i}"}).json() for i in range(4)]
    cols = [m["color"] for m in made]
    assert all(colors.valid(c) for c in cols) and len(set(cols)) == 4  # each project its own, none chosen by the caller
    picked = client.post("/api/projects", json={"name": "Chosen", "color": "#123456"}).json()
    assert picked["color"] == "#123456"
    assert client.post("/api/projects", json={"name": "Bad", "color": "red"}).status_code == 422
    assert client.patch(f"/api/projects/{picked['id']}", json={"color": "#12345"}).status_code == 422
    assert client.patch(f"/api/projects/{picked['id']}", json={"color": "#abcdef"}).json()["color"] == "#abcdef"
    db.expire_all()
    node = db.scalar(select(GraphNode).where(GraphNode.ref_type == "project", GraphNode.ref_id == picked["id"]))
    assert node.props["color"] == "#abcdef"  # the graph carries it
    from nexus.models import Project
    p = Project(name="Direct")  # any creation path, not only the API
    db.add(p)
    db.flush()
    assert colors.valid(p.color)
    assert colors.next_color(colors.PALETTE[:-1]) == colors.PALETTE[-1] and colors.next_color(colors.PALETTE * 2) == colors.PALETTE[0]
    db.rollback()
