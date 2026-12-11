import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier, Event, Lock
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from nexus import events
from nexus.db import SessionLocal
from nexus.api.common import row
from nexus.models import ActivityEvent, Agent, AgentRun, Approval, McpServer, Message, Notification, Project, Task, Tool, ToolExecution, User, Workflow, WorkflowRun
from nexus.security import action_secrets, decrypt, encrypt, redact_action
from nexus.services import agents, approvals, mcp_client, tools, workflows


class SimulatedProcessExit(BaseException):
    pass


def test_action_redaction_handles_mixed_case_https_and_secret_echoes():
    action = {"url": "HTTPS://fixture:synthetic-pass@example.invalid/submit?API_KEY=synthetic-key"}
    secrets = action_secrets(action)
    cleaned = redact_action(action, secrets)
    trace = redact_action("Failed synthetic-pass; key synthetic-key", secrets)
    combined = json.dumps([cleaned, trace])
    assert "synthetic-pass" not in combined
    assert "synthetic-key" not in combined
    assert "redacted@example.invalid" in combined


def test_action_redaction_collects_username_only_url_credentials():
    token = "synthetic-user-token"
    action = {"url": f"HtTpS://{token}@example.invalid/path", "description": f"echo {token}"}
    safe = redact_action(action, action_secrets(action))
    assert token not in json.dumps(safe)


def test_activity_event_redacts_credentials_before_queueing_and_logging():
    from nexus import events
    from unittest.mock import MagicMock, patch
    db = MagicMock()
    db.info = {}
    token = "synthetic-activity-pass"
    with patch.object(events.logger, "info") as log_info:
        event = events.log(db, "task.created", f"Task: HTTPS://fixture:{token}@example.invalid/item", notify=f"Review {token}")
    assert token not in event.summary
    assert token not in db.info["nexus_events"][0]["summary"]
    assert token not in str(log_info.call_args)
    notification = next(call.args[0] for call in db.add.call_args_list if isinstance(call.args[0], Notification))
    assert token not in notification.title
    assert token not in notification.body


def test_activity_redaction_does_not_reparse_serialized_json():
    from nexus import events
    from unittest.mock import MagicMock
    db = MagicMock()
    db.info = {}
    event = events.log(db, "fixture", "Fixture", data={"text": 'api_key=synthetic-key"'})
    assert event.data["text"] == "api_key=[REDACTED]"
    assert db.info["nexus_events"][0]["data"] == event.data


def test_workflow_task_event_redacts_credential_copied_from_trigger(monkeypatch):
    from unittest.mock import MagicMock
    db = MagicMock()
    db.info = {}
    token = "synthetic-workflow-credential"
    payload = {"type": "fixture", "data": {"credential": token}}
    run = WorkflowRun(id=71, workflow_id=41, trigger_payload=redact_action(payload, action_secrets(payload)),
                      trigger_payload_enc=encrypt(json.dumps(payload)))
    action = {"type": "create_task", "params": {
        "title": f"Review HtTpS://{token}@example.invalid/item", "description": f"Context {token}"}}
    monkeypatch.setattr(workflows.records, "sync", lambda _db, task: setattr(task, "id", 72))
    workflows._do(db, run, action)
    task = next(call.args[0] for call in db.add.call_args_list if isinstance(call.args[0], Task))
    assert token not in task.title
    assert token not in task.description
    assert token not in db.info["nexus_events"][0]["summary"]


def test_workflow_project_note_redacts_credentials_from_trigger(monkeypatch):
    from unittest.mock import MagicMock
    token = "synthetic-project-token"
    payload = {"type": "fixture", "data": {"credential": token}}
    run = WorkflowRun(id=73, workflow_id=41, trigger_payload=redact_action(payload, action_secrets(payload)),
                      trigger_payload_enc=encrypt(json.dumps(payload)))
    project = Project(id=74, name="Synthetic project", notes="")
    db = MagicMock()
    db.info = {}
    db.get.return_value = project
    monkeypatch.setattr(workflows.records, "sync", lambda *_args: None)
    workflows._do(db, run, {"type": "update_project", "params": {"project_id": 74, "note": f"Keep {token}"}})
    assert token not in project.notes


def test_workflow_content_redaction_preserves_approved_control_values(monkeypatch):
    from unittest.mock import MagicMock
    payload = {"type": "fixture", "data": {"credential": "active"}}
    run = WorkflowRun(id=75, workflow_id=41, trigger_payload=redact_action(payload, action_secrets(payload)),
                      trigger_payload_enc=encrypt(json.dumps(payload)))
    project = Project(id=76, name="Synthetic project", status="planned", notes="")
    db = MagicMock()
    db.info = {}
    db.get.return_value = project
    monkeypatch.setattr(workflows.records, "sync", lambda *_args: None)
    workflows._do(db, run, {"type": "update_project", "params": {"project_id": 76, "status": "active", "note": "credential active"}})
    assert project.status == "active"
    assert project.notes == "credential [REDACTED]"

    agent = Agent(id=77, name="Active agent", slug="active", status="active")
    db.scalar.return_value = agent
    started = []
    monkeypatch.setattr("nexus.services.agents.start", lambda _db, target, prompt: started.append((target.id, prompt)) or SimpleNamespace(id=78))
    workflows._do(db, run, {"type": "run_agent", "params": {"agent": "active", "prompt": "Keep credential active"}})
    assert started == [(77, "Keep credential [REDACTED]")]


def test_workflow_trigger_payload_keeps_secret_source_encrypted():
    payload = {"type": "fixture", "data": {"url": "HTTPS://fixture:trigger-pass@example.invalid/?API_KEY=trigger-key"}}
    run = WorkflowRun(trigger_payload=redact_action(payload, action_secrets(payload)),
                      trigger_payload_enc=encrypt(json.dumps(payload)))
    public_row = row(run)
    assert "trigger_payload_enc" not in public_row
    assert "trigger-pass" not in json.dumps(public_row)
    assert "trigger-key" not in json.dumps(public_row)
    assert workflows._payload(run) == payload
    assert workflows._event_selects_scope({"type": "sync_integration", "params": {"integration_id": "{{data.id}}"}})


def test_unreadable_workflow_trigger_fails_without_retrying_decryption(monkeypatch):
    from unittest.mock import MagicMock
    workflow = Workflow(id=41, name="Synthetic", enabled=True, revision=1,
                        trigger={"type": "event"}, actions=[{"type": "notify", "params": {"title": "Fixture"}}])
    run = WorkflowRun(id=52, workflow_id=41, workflow_revision=1, next_action=0,
                      status="running", log=[], trigger_payload={}, trigger_payload_enc="unreadable-fixture")
    db = MagicMock()
    db.info = {}
    monkeypatch.setattr(approvals, "dispatch_policy", lambda _db: {})
    monkeypatch.setattr(approvals, "lock_row", lambda _db, model, _id: workflow if model is Workflow else run)
    execute = MagicMock()
    monkeypatch.setattr(workflows, "execute_step", execute)
    result = workflows.advance(db, run)
    assert result.status == "failed"
    assert result.error == "The stored workflow trigger payload cannot be decrypted"
    execute.assert_not_called()


def test_workflow_failure_redacts_values_from_decrypted_trigger(monkeypatch):
    from unittest.mock import MagicMock
    token = "synthetic-source-token"
    payload = {"type": "fixture", "data": {"token": token}}
    workflow = Workflow(id=81, name="Synthetic", enabled=True, revision=1,
                        trigger={"type": "event"}, actions=[{"type": "notify", "params": {"title": "Fixture"}}])
    run = WorkflowRun(id=82, workflow_id=81, workflow_revision=1, next_action=0,
                      status="running", log=[], trigger_payload=redact_action(payload, action_secrets(payload)),
                      trigger_payload_enc=encrypt(json.dumps(payload)))
    db = MagicMock()
    db.info = {}
    monkeypatch.setattr(approvals, "dispatch_policy", lambda _db: {})
    monkeypatch.setattr(approvals, "lock_row", lambda _db, model, _id: workflow if model is Workflow else run)
    monkeypatch.setattr(workflows, "_resolve_action", lambda *_args: (_ for _ in ()).throw(ValueError(f"Invalid token {token}")))
    result = workflows.advance(db, run)
    assert result.status == "failed"
    assert token not in result.error
    assert token not in db.info["nexus_events"][0]["summary"]


@pytest.fixture
def tool_calls(monkeypatch):
    calls = []
    lock = Lock()

    def record(ctx, args):
        with lock:
            calls.append((ctx.actor, args))
        return {"status": "recorded"}

    monkeypatch.setattr(tools, "_t_fetch_url", record)
    return calls


def _tool_request(db, *, url="https://example.test/approved", name="fetch_url"):
    agent = Agent(name="Approval test agent", slug=f"approval-fixture-{datetime.now(timezone.utc).timestamp()}",
                  status="active", lifecycle_state="active", tools=[name], permissions=["tools.external"])
    db.add(agent)
    db.flush()
    run = AgentRun(agent_id=agent.id, input="Request a recorded action", status="completed",
                   finished_at=datetime.now(timezone.utc))
    db.add(run)
    db.flush()
    request = tools.execute(tools.Ctx(db, agent, run), name, {"url": url})
    assert request["status"] == "pending_approval", request
    db.commit()
    return request["approval_id"], agent, run


def _approve(client, approval_id):
    response = client.post(f"/api/approvals/{approval_id}/approve")
    assert response.status_code == 200, response.text
    return response.json()


def _interrupt_approval(approval_id):
    # Model process loss in an independent database session. Raising BaseException
    # through ASGI tears down the shared TestClient portal, which is not the worker.
    with pytest.raises(SimulatedProcessExit), SessionLocal() as db:
        user_id = db.scalar(select(User.id))
        ap = approvals.lock_row(db, Approval, approval_id)
        approvals.decide(db, ap, "approved", user_id)


def _workflow_request(client, *, action=None):
    body = {"name": "Approval fixture", "actions": [action or {
        "type": "notify", "params": {"title": "Approved workflow notification"}, "requires_approval": True}]}
    created = client.post("/api/workflows", json=body)
    assert created.status_code == 200, created.text
    workflow_id = created.json()["id"]
    run = client.post(f"/api/workflows/{workflow_id}/run").json()
    assert run["status"] == "waiting_approval", run
    return workflow_id, run["log"][-1]["approval_id"], body


@pytest.mark.parametrize("decisions", [("approve", "approve"), ("approve", "reject")])
def test_parallel_decisions_claim_once(client, db, tool_calls, decisions):
    approval_id, agent, _ = _tool_request(db)
    gate = Barrier(2)

    def decide(decision):
        gate.wait(5)
        return decision, client.post(f"/api/approvals/{approval_id}/{decision}")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(decide, decisions))
    assert sorted(r.status_code for _, r in results) == [200, 409]
    winning_decision, response = next((decision, r) for decision, r in results if r.status_code == 200)
    receipt = response.json()
    assert receipt["decided_by_user_id"]
    if winning_decision == "approve":
        assert receipt["dispatch_state"] == "succeeded"
        assert receipt["dispatch_started_at"] and receipt["dispatch_finished_at"]
        assert tool_calls == [(f"agent:{agent.slug}", {"url": "https://example.test/approved"})]
    else:
        assert receipt["status"] == "rejected"
        assert not tool_calls


@pytest.mark.parametrize("change", ["grant", "agent_status", "run_status", "run_deleted"])
def test_dispatch_reauthorizes_current_source_and_grants(client, db, tool_calls, change):
    approval_id, agent, run = _tool_request(db)
    if change == "grant":
        agent.permissions = []
    elif change == "agent_status":
        agent.status = "paused"
    elif change == "run_status":
        run.status = "cancelled"
    else:
        db.delete(run)
    db.commit()
    assert _approve(client, approval_id)["dispatch_state"] == "blocked"
    assert not tool_calls


def test_workflow_revision_is_monotonic_and_approval_does_not_follow_edits(client, db):
    workflow_id, approval_id, body = _workflow_request(client)
    changed = client.put(f"/api/workflows/{workflow_id}", json={**body, "name": "Changed fixture"})
    restored = client.put(f"/api/workflows/{workflow_id}", json=body)
    assert restored.json()["revision"] > changed.json()["revision"]

    receipt = _approve(client, approval_id)

    assert receipt["dispatch_state"] == "blocked"
    assert "definition has changed" in receipt["result"]["error"]
    assert client.get(f"/api/workflows/{workflow_id}").json()["runs"][0]["status"] == "blocked"
    assert db.scalar(select(Notification).where(Notification.title == "Approved workflow notification")) is None


def test_dynamic_workflow_tool_is_resolved_before_the_gate(client, db, tool_calls):
    created = client.post("/api/workflows", json={
        "name": "Resolved action fixture", "trigger": {"type": "event", "event": "approval-fixture.recorded"},
        "actions": [{"type": "run_tool", "params": {"tool": "{{data.tool_name}}", "args": {"url": "{{data.url}}"}}}],
    }).json()
    workflows._event_worker({"type": "approval-fixture.recorded", "data": {
        "tool_name": "fetch_url", "url": "https://example.test/resolved"},
    })
    url = f"/api/workflows/{created['id']}"
    run = client.get(url).json()["runs"][0]
    assert run["status"] == "waiting_approval"
    assert not tool_calls
    approval_id = run["log"][-1]["approval_id"]
    approval = client.get(f"/api/approvals/{approval_id}").json()
    assert approval["payload"]["action"] == {"type": "run_tool", "params": {
        "tool": "fetch_url", "args": {"url": "https://example.test/resolved"}}}
    assert approval["payload"]["principal"] == {"type": "workflow", "id": created["id"]}
    assert approval["payload"]["workflow_revision"] == created["revision"]
    assert "binding_enc" not in approval

    assert _approve(client, approval_id)["dispatch_state"] == "succeeded"
    assert tool_calls == [(f"workflow:{created['id']}", {"url": "https://example.test/resolved"})]
    assert client.get(url).json()["runs"][0]["status"] == "completed"


def test_workflow_target_change_invalidates_prior_request(client, db, tool_calls):
    tool = db.scalar(select(Tool).where(Tool.name == "fetch_url"))
    original_schema = tool.schema
    _, approval_id, _ = _workflow_request(client, action={"type": "run_tool", "params": {
        "tool": tool.name, "args": {"url": "https://example.test/approval-target"}}})
    try:
        tool.schema = {**original_schema, "description": "changed registration"}
        db.commit()
        assert _approve(client, approval_id)["dispatch_state"] == "blocked"
        assert not tool_calls
    finally:
        tool.schema = original_schema
        db.commit()


@pytest.mark.parametrize("trigger", ["manual", "event", "schedule"])
def test_occurrence_keeps_the_selected_workflow_revision(client, db, monkeypatch, trigger):
    original_title = f"Original {trigger} action"
    replacement_title = f"Replacement {trigger} action"
    trigger_options = {"type": trigger, "event": "approval-fixture.revision", "every_minutes": 1}
    body = {"name": f"Revision race fixture {trigger}", "trigger": trigger_options,
            "actions": [{"type": "notify", "params": {"title": original_title}}]}
    workflow = client.post("/api/workflows", json=body).json()
    workflow_id = workflow["id"]
    url = f"/api/workflows/{workflow_id}"
    dispatch = workflows.trigger

    def edit_after_selection(session, selected, payload):
        if selected.id == workflow_id:
            assert selected.revision == workflow["revision"]
            edited = client.put(url, json={**body, "actions": [{"type": "notify", "params": {"title": replacement_title}}]})
            assert edited.status_code == 200
            assert edited.json()["revision"] > selected.revision
        return dispatch(session, selected, payload)

    monkeypatch.setattr(workflows, "trigger", edit_after_selection)
    try:
        if trigger == "manual":
            client.post(f"{url}/run")
        elif trigger == "event":
            workflows._event_worker({"type": trigger_options["event"]})
        else:
            workflows.run_due()
        run = client.get(url).json()["runs"][0]
        assert run["status"] == "blocked"
        assert run["workflow_revision"] == workflow["revision"]
        assert "changed before dispatch" in run["error"]
        assert db.scalar(select(Notification).where(Notification.title.in_([original_title, replacement_title]))) is None
    finally:
        client.put(url, json={**body, "enabled": False})


@pytest.mark.parametrize("source", ["agent", "approved_workflow", "autonomous_workflow"])
def test_reported_mcp_failure_stops_the_action(client, db, monkeypatch, source):
    server = McpServer(name=f"Test MCP receipt {source}", transport="http", url="https://example.test/mcp", enabled=True)
    db.add(server)
    db.flush()
    tool_name = f"receipt-mcp-{source}"
    tool = Tool(name=tool_name, description="Inert receipt test tool", schema={"type": "object"},
                permission="tools.external", provider=f"mcp:{server.id}", consequential=source != "autonomous_workflow")
    db.add(tool)
    db.commit()
    calls = []

    def fail(db, server_id, operation, args):
        calls.append((server_id, operation, args))
        return {"is_error": True, "content": ['{"api_key":"synthetic-private-return","reason":"rejected"}']}

    monkeypatch.setattr(mcp_client, "call", fail)
    args = {"url": "https://example.test/mcp-operation"}
    if source == "agent":
        approval_id, _, _ = _tool_request(db, url=args["url"], name=tool_name)
        receipt = _approve(client, approval_id)
    else:
        followup = f"MCP workflow must not send {source}"
        made = client.post("/api/workflows", json={"name": f"MCP receipt {source}", "actions": [
            {"type": "run_tool", "params": {"tool": tool_name, "args": args}},
            {"type": "notify", "params": {"title": followup}},
        ]}).json()
        url = f"/api/workflows/{made['id']}"
        run = client.post(f"{url}/run").json()
        receipt = _approve(client, run["log"][-1]["approval_id"]) if source == "approved_workflow" else None
        assert client.get(url).json()["runs"][0]["status"] == "failed"
        assert db.scalar(select(Notification).where(Notification.title == followup)) is None
    if receipt:
        assert receipt["dispatch_state"] == "failed"
        assert not receipt["result"]["ok"]
        assert "synthetic-private-return" not in json.dumps(receipt)
        assert client.post(f"/api/approvals/{receipt['id']}/dispatch").json()["dispatch_state"] == "failed"
    assert calls == [(server.id, tool_name, args)]


def test_stop_blocks_dispatch_and_invalidates_old_approvals_after_resume(client, db, tool_calls):
    older, _, _ = _tool_request(db)
    while_stopped, _, _ = _tool_request(db)
    _, workflow_approval, _ = _workflow_request(client)
    stop_result = client.post("/api/system/emergency-stop")
    assert stop_result.status_code == 200
    try:
        assert _approve(client, while_stopped)["dispatch_state"] == "blocked"
    finally:
        assert client.post("/api/system/resume-execution").status_code == 200

    for approval_id in (older, workflow_approval):
        receipt = _approve(client, approval_id)
        assert receipt["dispatch_state"] == "blocked"
        assert "predates an emergency stop" in receipt["result"]["error"]
    assert not tool_calls


def test_stop_reauthorizes_between_durable_claim_and_handoff(client, db, monkeypatch, tool_calls):
    approval_id, _, _ = _tool_request(db)
    claimed, release = Event(), Event()
    current_policy = approvals.dispatch_policy

    def pause(db):
        claimed.set()
        assert release.wait(10)
        return current_policy(db)

    monkeypatch.setattr(approvals, "dispatch_policy", pause)
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(_approve, client, approval_id)
        try:
            assert claimed.wait(10)
            assert client.get(f"/api/approvals/{approval_id}").json()["dispatch_state"] == "dispatching"
            assert client.post("/api/system/emergency-stop").status_code == 200
            assert client.post("/api/system/resume-execution").status_code == 200
        finally:
            release.set()
        assert result.result(timeout=10)["dispatch_state"] == "blocked"
    assert not tool_calls


def test_stopped_scheduler_and_manual_workflows_do_not_handoff(client, db, tool_calls):
    action = {"type": "run_tool", "params": {"tool": "fetch_url", "args": {"url": "https://example.test/stop"}}}
    schedule = client.post("/api/workflows", json={
        "name": "Scheduled approval fixture", "trigger": {"type": "schedule", "every_minutes": 1}, "actions": [action],
    }).json()
    manual = client.post("/api/workflows", json={"name": "Manual approval fixture", "actions": [action]}).json()
    assert client.post("/api/system/emergency-stop").status_code == 200
    try:
        workflows.run_due()
        assert client.get(f"/api/workflows/{schedule['id']}").json()["runs"] == []
        assert client.post(f"/api/workflows/{manual['id']}/run").json()["status"] == "blocked"
        assert not tool_calls
    finally:
        client.post("/api/system/resume-execution")
        db.get(Workflow, schedule["id"]).enabled = False
        db.commit()


def test_approved_unclaimed_receipt_can_resume_once(client, db, monkeypatch, tool_calls):
    approval_id, _, _ = _tool_request(db)

    def exit_before_claim(*args):
        raise SimulatedProcessExit()

    with monkeypatch.context() as patch:
        patch.setattr(approvals, "dispatch_ready", exit_before_claim)
        _interrupt_approval(approval_id)
    assert client.get(f"/api/approvals/{approval_id}").json()["dispatch_state"] == "ready"
    assert not tool_calls
    for _ in range(2):
        resumed = client.post(f"/api/approvals/{approval_id}/dispatch")
        assert resumed.status_code == 200
        assert resumed.json()["dispatch_state"] == "succeeded"
    assert len(tool_calls) == 1


@pytest.mark.parametrize("after_effect", [False, True])
def test_interrupted_claim_is_inspectable_and_never_redispatched(client, db, monkeypatch, tool_calls, after_effect):
    approval_id, _, _ = _tool_request(db)
    record = tools._t_fetch_url

    def exit_after_possible_effect(ctx, args):
        if after_effect:
            record(ctx, args)
        raise SimulatedProcessExit()

    with monkeypatch.context() as patch:
        patch.setattr(tools, "_t_fetch_url", exit_after_possible_effect)
        _interrupt_approval(approval_id)

    receipt = client.get(f"/api/approvals/{approval_id}").json()
    assert receipt["dispatch_state"] == "dispatching"
    assert receipt["dispatch_started_at"]
    assert receipt["dispatch_finished_at"] is None
    retry = client.post(f"/api/approvals/{approval_id}/dispatch")
    assert retry.json()["dispatch_state"] == "dispatching"
    assert len(tool_calls) == int(after_effect)


def test_adapter_exception_leaves_reconciliation_receipt(client, db, monkeypatch, tool_calls):
    approval_id, _, _ = _tool_request(db)
    record = tools._t_fetch_url

    def lose_result(ctx, args):
        record(ctx, args)
        raise RuntimeError("simulated interruption after dispatch")

    monkeypatch.setattr(tools, "_t_fetch_url", lose_result)
    receipt = _approve(client, approval_id)
    assert receipt["dispatch_state"] == "needs_reconciliation"
    assert not receipt["result"]["ok"]
    assert receipt["dispatch_finished_at"]
    assert client.post(f"/api/approvals/{approval_id}/dispatch").json()["dispatch_state"] == "needs_reconciliation"
    assert len(tool_calls) == 1


def test_workflow_adapter_uncertainty_stops_following_steps(client, db, monkeypatch, tool_calls):
    action = {"type": "run_tool", "params": {"tool": "fetch_url", "args": {"url": "https://example.test/unknown"}}}
    title = "Approval test deferred workflow notification"
    wf = client.post("/api/workflows", json={"name": "Uncertain workflow fixture", "actions": [
        action, {"type": "notify", "params": {"title": title}},
    ]}).json()
    url = f"/api/workflows/{wf['id']}"
    run = client.post(f"{url}/run").json()
    approval_id = run["log"][-1]["approval_id"]
    record = tools._t_fetch_url

    def lose_result(ctx, args):
        record(ctx, args)
        raise RuntimeError("simulated workflow handoff uncertainty")

    monkeypatch.setattr(tools, "_t_fetch_url", lose_result)
    assert _approve(client, approval_id)["dispatch_state"] == "needs_reconciliation"
    assert client.get(url).json()["runs"][0]["status"] == "needs_reconciliation"
    assert db.scalar(select(Notification).where(Notification.title == title)) is None
    client.post(f"/api/approvals/{approval_id}/dispatch")
    assert len(tool_calls) == 1


def test_legacy_request_has_no_executable_binding(client, db, tool_calls):
    ap = Approval(kind="tool_call", title="Legacy test action", requested_by="agent:legacy",
                  payload={"tool": "fetch_url", "args": {"token": "synthetic-private-input"}})
    db.add(ap)
    db.commit()
    pending = client.get(f"/api/approvals/{ap.id}")
    assert "synthetic-private-input" not in pending.text
    assert _approve(client, ap.id)["dispatch_state"] == "blocked"
    assert not tool_calls


def test_review_redacts_url_credentials_and_dispatch_uses_bound_args(client, db, tool_calls):
    url = "https://user:synthetic-private-input@example.test/resource?token=synthetic-secret&mode=test"
    approval_id, _, _ = _tool_request(db, url=url)
    pending = client.get(f"/api/approvals/{approval_id}")
    assert "/resource?token=[REDACTED]&mode=test" in pending.json()["payload"]["args"]["url"]
    assert "synthetic-private-input" not in pending.text
    assert "synthetic-secret" not in pending.text
    assert _approve(client, approval_id)["dispatch_state"] == "succeeded"
    assert tool_calls[0][1] == {"url": url}


def test_approval_args_and_echoes_stay_out_of_persisted_agent_trace(client, db, fake_llm, monkeypatch):
    request_secret = "synthetic-request-password"
    tool_secret = "synthetic-action-password"
    key_secret = "synthetic-secret-field"
    tool_url = f"https://test:{tool_secret}@example.test/trace?token={key_secret}&view=visible"
    args = {"url": tool_url, "api_key": key_secret}
    fake_llm([{"text": f"Requesting tool with {key_secret}.", "tools": [("fetch_url", args)]},
              {"text": f"Waiting for approval. Values {tool_secret} and {key_secret} were supplied."}])
    broadcast = []
    monkeypatch.setattr(agents, "_dispatch_queued", lambda run_id: True)
    monkeypatch.setattr(events, "broadcast", broadcast.append)
    agent = db.scalar(select(Agent).where(Agent.slug == "research"))
    conversation = client.post("/api/ai/conversations", json={"agent_id": agent.id}).json()
    url = f"/api/ai/conversations/{conversation['id']}"
    sent = client.post(f"{url}/messages", json={
        "content": f"Review the source https://test:{request_secret}@example.test/trace and request approval."})
    run_id = sent.json()["run_id"]
    run = agents.execute(db, db.get(AgentRun, run_id))
    approval = db.scalar(select(Approval).where(Approval.run_id == run_id))
    execution = db.scalar(select(ToolExecution).where(ToolExecution.run_id == run_id))
    messages = list(db.scalars(select(Message).where(Message.conversation_id == conversation["id"])))
    summaries = list(db.scalars(select(ActivityEvent.summary).where(
        ActivityEvent.entity_type == "agent_run", ActivityEvent.entity_id == run_id,
    )))

    traces = {"input": run.input, "output": run.output, "steps": run.steps, "approval": approval.payload,
              "execution": execution.args, "messages": [message.content for message in messages],
              "summaries": summaries, "broadcast": broadcast, "run_api": client.get(f"/api/agents/runs/{run.id}").json(),
              "conversation_api": client.get(url).json()}
    for name, trace in traces.items():
        serialized = json.dumps(trace, default=str)
        assert all(secret not in serialized for secret in (request_secret, tool_secret, key_secret)), name
    captured = json.dumps(traces, default=str)
    assert "view=visible" in captured and "[REDACTED]" in captured
    assert run.tokens_in > 0
    assert any(isinstance(step.get("tokens_in"), int) for step in run.steps)
    assert json.loads(decrypt(approval.binding_enc))["args"] == args
