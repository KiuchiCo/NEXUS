"""Project prefixes on titles ("AVEN. | …", "VANTIQ | …", "NEXUS | …") are enforced on every write path."""
from sqlalchemy import select

from nexus.models import Conversation, Decision, Memory, Project, Task
from nexus.services import gateway, memory, naming, session_import


def _projects(db):
    want = {"AVEN.": "AVEN is a productivity workspace", "VANTIQ": "", "NEXUS Platform": "", "Agent Framework": "NEXUS multi-agent orchestration"}
    have = {p.name: p for p in db.scalars(select(Project).where(Project.name.in_(want)))}
    for name, desc in want.items():
        if name not in have:
            have[name] = Project(name=name, description=desc)
            db.add(have[name])
    db.flush()
    return {n: p.id for n, p in have.items()}


def test_classify_rules():
    assert naming.classify("Roadmap", project_family="AVEN.") == ("AVEN.", "project")
    assert naming.classify("AVEN: fix the calendar test") == ("AVEN.", "title prefix")
    assert naming.classify("Edited title", previous_title="VANTIQ | Old title") == ("VANTIQ", "kept on edit")
    assert naming.classify("Billing", text="Stripe prices for apps/api and the Clerk sign-in") == ("AVEN.", "inferred")
    assert naming.classify("Strategy result", text="Out-of-sample Sharpe 0.4 in the backtest") == ("VANTIQ", "inferred")
    assert naming.classify("Graph build", text="graphify update after pgvector change") == ("NEXUS", "inferred")
    assert naming.classify("Owner prefers short answers", text="Keep replies brief.") == (None, "neutral")
    assert naming.classify("Compare", text="AVEN billing next to the VANTIQ budget") == (None, "ambiguous")
    assert naming.classify("Prefers dark mode", text="NEXUS should be dark", neutral_type=True) == (None, "neutral")
    assert naming.apply("AVEN: fix x", "AVEN.") == "AVEN. | fix x"
    assert naming.apply("NEXUS - y", "VANTIQ") == "VANTIQ | y"  # the project's prefix replaces a wrong one
    assert naming.apply("AVEN. | z", "AVEN.") == "AVEN. | z"  # never doubled
    assert naming.split("NEXUS Orchestrator: why?") == (None, "NEXUS Orchestrator: why?")  # a name, not a prefix


def test_every_write_path_prefixes(db):
    pid = _projects(db)
    aven = memory.create(db, {"title": "Pricing page redesign", "content": "Monthly or yearly switch.", "project_id": pid["AVEN."]})
    vantiq = memory.create(db, {"title": "MA cross failed validation", "content": "Out-of-sample Sharpe below 0.5 in the backtest."})
    nexus = memory.create(db, {"title": "Delegation limit", "content": "Orchestrator depth 2.", "project_id": pid["Agent Framework"]})
    neutral = memory.create(db, {"title": "Owner prefers short answers", "content": "Keep replies brief.", "type": "preference"})
    ambiguous = memory.create(db, {"title": "Shared hosting idea", "content": "Run AVEN and VANTIQ on the same box."})
    task = Task(title="AVEN: verify Stripe in test mode", description="", project_id=None)
    dec = Decision(title="Use Tailscale serve", decision="Reach NEXUS privately over Tailscale.")
    db.add_all([task, dec])
    db.flush()
    assert aven.title == "AVEN. | Pricing page redesign"
    assert vantiq.title == "VANTIQ | MA cross failed validation" and vantiq.project_id == pid["VANTIQ"]  # inferred, single project
    assert nexus.title == "NEXUS | Delegation limit"
    assert neutral.title == "Owner prefers short answers" and neutral.project_id is None
    assert ambiguous.title == "Shared hosting idea" and ambiguous.project_id is None  # not guessed
    assert task.title == "AVEN. | verify Stripe in test mode" and task.project_id == pid["AVEN."]
    assert dec.title == "NEXUS | Use Tailscale serve" and dec.project_id is None  # NEXUS has several projects: none picked

    memory.update(db, aven, {"title": "Pricing page, second pass"})  # edit without the prefix: kept
    db.flush()
    assert aven.title == "AVEN. | Pricing page, second pass"
    nexus.project_id = pid["VANTIQ"]  # moved to another project: prefix follows the project
    db.flush()
    assert nexus.title == "VANTIQ | Delegation limit"
    db.rollback()


def test_update_does_not_version_an_unchanged_prefixed_title(db):
    pid = _projects(db)
    m = memory.create(db, {"title": "Dock setting", "content": "x", "project_id": pid["AVEN."]})
    from nexus.models import MemoryVersion
    memory.update(db, m, {"title": "Dock setting", "content": "x"})  # same turn reported again by the gateway
    db.flush()
    assert db.scalar(select(MemoryVersion).where(MemoryVersion.memory_id == m.id)) is None
    db.rollback()


def test_gateway_and_session_import_prefix(db):
    pid = _projects(db)
    c = gateway.record(db, source="claude-code", session_id="naming-test", user_text="Fix the hero spacing",
                       assistant_text="Done.", cwd="/Users/someone/AVEN./AVEN.")
    db.flush()
    assert c.project_id == pid["AVEN."] and c.title == "AVEN. | Claude Code · Fix the hero spacing"
    assert c.exchange_memory.title == "AVEN. | Claude Code: Fix the hero spacing"

    payload = {"source": {"platform": "Claude Code", "session_id": "naming-import"}, "project": "AVEN.",
               "items": [{"type": "task", "title": "Check yearly prices", "description": "Stripe test mode"},
                         {"type": "decision", "title": "Keep the headline", "decision": "Keep it."},
                         {"type": "link", "from": "Check yearly prices", "to": "Keep the headline", "rel": "RELATED_TO"}]}
    out = session_import.apply(db, payload, actor="agent:test")
    titles = {s["type"]: db.get({"task": Task, "decision": Decision}[s["type"]], s["id"]).title for s in out["steps"] if s["type"] != "link"}
    assert titles == {"task": "AVEN. | Check yearly prices", "decision": "AVEN. | Keep the headline"}
    assert [s["action"] for s in out["steps"]][-1] == "link"  # link resolved through the prefixed titles
    again = session_import.plan(db, payload)  # the bare titles still match the prefixed records: no duplicates
    assert [s["action"] for s in again[:2]] == ["update", "exists"]
    db.rollback()


def test_retrieval_prefers_the_requested_project(db):
    fam = {1: "AVEN.", 2: "VANTIQ"}
    hits = [{"title": "VANTIQ | budget", "project_id": 2, "score": 1.0},
            {"title": "AVEN. | budget", "project_id": 1, "score": 0.7},
            {"title": "Owner prefers brevity", "project_id": None, "score": 0.6}]
    ranked = naming.prefer(hits, "AVEN.", fam)
    assert [h["title"] for h in ranked] == ["AVEN. | budget", "Owner prefers brevity", "VANTIQ | budget"]
    assert [h["title"] for h in naming.prefer(hits, "AVEN.", fam, only=True)] == ["AVEN. | budget", "Owner prefers brevity"]
    assert naming.prefer(hits, None, fam) == hits
