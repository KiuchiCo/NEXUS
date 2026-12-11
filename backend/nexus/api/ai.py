from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete as sa_delete, select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import Agent, AgentRun, Conversation, Message
from ..security import action_secrets, redact_action
from ..services import agents, context, memory, providers, records, settings_svc
from .common import get_or_404, router, row

r = router("ai", "ai")


class ConvIn(BaseModel):
    title: str = "New session"
    project_id: int | None = None
    agent_id: int | None = None
    retain: bool = True


class ConvPatch(BaseModel):
    title: str | None = None
    project_id: int | None = None
    agent_id: int | None = None
    retain: bool | None = None


@r.get("/conversations")
def list_conversations(db: Session = Depends(get_db)):
    return [row(c) for c in db.scalars(select(Conversation).order_by(Conversation.updated_at.desc()).limit(100))]


@r.post("/conversations")
def create_conversation(body: ConvIn, db: Session = Depends(get_db)):
    c = Conversation(**body.model_dump())
    db.add(c)
    records.sync(db, c)
    db.commit()
    return row(c)


@r.get("/conversations/{cid}")
def conversation(cid: int, db: Session = Depends(get_db)):
    c = get_or_404(db, Conversation, cid)
    msgs = list(db.scalars(select(Message).where(Message.conversation_id == cid).order_by(Message.id)))
    run_ids = [m.run_id for m in msgs if m.run_id]
    runs = {x.id: x for x in db.scalars(select(AgentRun).where(AgentRun.id.in_(run_ids)))} if run_ids else {}
    active = db.scalars(select(AgentRun).where(AgentRun.conversation_id == cid, AgentRun.parent_run_id.is_(None),
                                               AgentRun.status.in_(["queued", "running"]))).all()
    messages = []
    for message in msgs:
        run = runs.get(message.run_id)
        secrets = action_secrets(run.steps) if run else action_secrets(message.content)
        messages.append(row(message, content=redact_action(message.content, secrets), run=_run_brief(run)))
    return row(c, messages=messages, active_runs=[_run_brief(x) for x in active])


def _run_brief(run: AgentRun | None):
    if not run:
        return None
    secrets = action_secrets(run.steps)
    return {"id": run.id, "status": run.status, "model": run.model, "provider": run.provider_name,
            "tokens_in": run.tokens_in, "tokens_out": run.tokens_out, "steps": redact_action(run.steps, secrets),
            "context": run.context, "agent_id": run.agent_id, "error": redact_action(run.error, secrets)}


@r.patch("/conversations/{cid}")
def update_conversation(cid: int, body: ConvPatch, db: Session = Depends(get_db)):
    c = get_or_404(db, Conversation, cid)
    changes = body.model_dump(exclude_unset=True)
    if "agent_id" in changes:
        previous = db.get(Agent, c.agent_id) if c.agent_id else db.scalar(select(Agent).where(Agent.slug == "orchestrator"))
        target_id = changes["agent_id"]
        target = db.get(Agent, target_id) if target_id is not None else db.scalar(select(Agent).where(Agent.slug == "orchestrator"))
        if target_id is not None and not target:
            raise HTTPException(404, "Agent not found")
        if target and target.status != "active":
            raise HTTPException(409, f"Agent '{target.name}' is paused")
        changes["agent_id"] = target_id if target_id is not None else None
        if previous and target and previous.id != target.id:
            events.log(db, "agent.handover", f"Conversation handed over from {previous.name} to {target.name}",
                       entity_type="conversation", entity_id=cid,
                       data={"from_agent_id": previous.id, "to_agent_id": target.id})
    for k, v in changes.items():
        setattr(c, k, v)
    records.sync(db, c)
    db.commit()
    return row(c)


@r.delete("/conversations/{cid}")
def delete_conversation(cid: int, db: Session = Depends(get_db)):
    c = get_or_404(db, Conversation, cid)
    records.drop(db, "conversation", cid)
    db.delete(c)
    db.commit()
    return {"ok": True}


class Ask(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
    agent_id: int | None = None
    project_id: int | None = None


@r.post("/conversations/{cid}/messages")
def send(cid: int, body: Ask, db: Session = Depends(get_db)):
    c = get_or_404(db, Conversation, cid)
    agent = db.get(Agent, body.agent_id or c.agent_id) if (body.agent_id or c.agent_id) else \
        db.scalar(select(Agent).where(Agent.slug == "orchestrator"))
    if not agent:
        raise HTTPException(400, "No agent available")
    safe_content = redact_action(body.content, action_secrets(body.content))
    if c.title == "New session":
        c.title = safe_content[:80]
    if body.project_id is not None:
        c.project_id = body.project_id or None
    db.add(Message(conversation_id=c.id, role="user", content=safe_content))
    db.flush()
    records.sync(db, c)
    try:
        run = agents.start(db, agent, body.content, conversation_id=c.id, project_id=c.project_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"run_id": run.id, "conversation": row(c)}


class Remember(BaseModel):
    message_id: int
    title: str = Field(min_length=1, max_length=300)
    type: str = "knowledge"
    layer: str = "semantic"


@r.post("/conversations/{cid}/remember")
def remember(cid: int, body: Remember, db: Session = Depends(get_db)):
    """Promote a conversation message to durable memory (user-controlled persistence)."""
    m = get_or_404(db, Message, body.message_id)
    if m.conversation_id != cid:
        raise HTTPException(400, "Message does not belong to this conversation")
    c = get_or_404(db, Conversation, cid)
    mem = memory.create(db, {"title": body.title, "content": m.content, "type": body.type, "layer": body.layer,
                             "project_id": c.project_id, "source": f"conversation #{cid}"},
                        sources=[{"source_type": "conversation", "source_id": cid, "detail": f"message #{m.id}"}])
    db.commit()
    return row(mem)


@r.post("/conversations/{cid}/extract")
def extract_from_conversation(cid: int, db: Session = Depends(get_db)):
    from ..services import extraction
    c = get_or_404(db, Conversation, cid)
    msgs = db.scalars(select(Message).where(Message.conversation_id == cid).order_by(Message.id))
    text = "\n".join(f"{m.role}: {m.content}" for m in msgs)
    if not text:
        raise HTTPException(400, "Session is empty")
    try:
        out = extraction.extract(db, text, source={"source_type": "conversation", "source_id": cid, "detail": f"session: {c.title}"},
                                 project_id=c.project_id, agent=db.get(Agent, c.agent_id) if c.agent_id else None)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    db.commit()
    return {"memories": out}


class Preview(BaseModel):
    query: str = Field(min_length=1)
    agent_id: int | None = None
    project_id: int | None = None


@r.post("/context-preview")
def context_preview(body: Preview, db: Session = Depends(get_db)):
    """Show exactly what context an agent would receive, without calling a model."""
    agent = db.get(Agent, body.agent_id) if body.agent_id else None
    try:
        p, model = providers.route(db, agent, body.query)
        threshold = settings_svc.get(db, "routing")["complex_threshold_chars"]
        external, route = providers.is_external(p), providers.route_details(agent, body.query, p, model, threshold=threshold)
    except providers.ProviderError as e:
        external, route = True, {"error": str(e)}
    pkg = context.assemble(db, body.query, agent=agent, project_id=body.project_id, external=external)
    return {**pkg, "route": route, "rendered": context.render(pkg, 12000)}


@r.post("/purge-transient")
def purge_transient(db: Session = Depends(get_db)):
    """Delete conversations marked as not retained (transient working memory)."""
    ids = list(db.scalars(select(Conversation.id).where(Conversation.retain.is_(False))))
    for cid in ids:
        records.drop(db, "conversation", cid)
    db.execute(sa_delete(Conversation).where(Conversation.id.in_(ids)))
    events.log(db, "data.purged", f"Purged {len(ids)} transient sessions", actor="user")
    db.commit()
    return {"purged": len(ids)}
