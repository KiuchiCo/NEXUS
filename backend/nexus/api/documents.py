import json
from typing import Literal

from fastapi import Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import events
from ..config import settings
from ..db import get_db
from ..models import Document, Project
from ..security import redact
from ..services import documents as svc, graph, providers, records
from .common import get_or_404, page, router, row

r = router("documents", "documents")
Privacy = Literal["public", "internal", "sensitive"]


@r.get("")
def list_documents(q: str | None = None, category: str | None = None, project_id: int | None = None,
                   limit: int = 100, offset: int = 0, db: Session = Depends(get_db)):
    s = select(Document).order_by(Document.created_at.desc())
    if category:
        s = s.where(Document.category == category)
    if project_id:
        s = s.where(Document.project_id == project_id)
    if q:
        s = s.where(or_(Document.title.ilike(f"%{q}%"), Document.text.ilike(f"%{q}%")))
    items, total = page(db, s, limit, offset)
    return {"items": [row(d, text=None, excerpt=d.text[:240]) for d in items], "total": total,
            "categories": sorted({c for c in db.scalars(select(Document.category).distinct())})}


@r.post("")
async def upload(file: UploadFile = File(...), title: str = Form(""), category: str = Form("general"),
                 tags: str = Form("[]"), project_id: int | None = Form(None), privacy: Privacy = Form("internal"),
                 allow_ai: bool = Form(False), db: Session = Depends(get_db)):
    if file.size and file.size > settings.max_upload_mb * 1024 * 1024:  # refuse before reading it into memory
        raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB")
    try:
        tag_list = json.loads(tags or "[]")
    except json.JSONDecodeError:
        raise HTTPException(400, "tags must be a JSON array of strings")
    data = await file.read()
    name = file.filename or "upload.txt"
    try:
        path = svc.store(name, data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if project_id:
        get_or_404(db, Project, project_id)
    d = Document(title=(title or name)[:300], filename=name[:300], mime=file.content_type or "", size=len(data),
                 path=str(path), category=category or "general", tags=tag_list, project_id=project_id,
                 privacy=privacy, allow_ai=allow_ai, status="processing")
    db.add(d)
    db.flush()
    try:
        d.text = svc.extract(name, data)
        d.status = "ready" if d.text else "failed"
        d.error = None if d.text else "No extractable text (scanned PDFs need OCR, which is not built in)."
    except Exception as e:
        d.status, d.error = "failed", f"Extraction failed: {e}"[:500]
    records.sync(db, d)
    events.log(db, "document.uploaded", f"Document uploaded: {d.title} ({d.status})", entity_type="document", entity_id=d.id)
    db.commit()
    return row(d, text=None)


@r.get("/{did}")
def detail(did: int, db: Session = Depends(get_db)):
    d = get_or_404(db, Document, did)
    node = graph.node_for(db, "document", did)
    nodes, edges = graph.neighborhood(db, [node.id], depth=1, limit=60) if node else ([], [])
    by = {n.id: n for n in nodes}
    links = [{"edge_id": e.id, "rel": e.rel, "node": graph.node_json(by[e.target_id if e.source_id == node.id else e.source_id])}
             for e in edges]
    return row(d, links=links, node_id=node.id if node else None)


class DocPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=300)
    category: str | None = None
    tags: list[str] | None = None
    project_id: int | None = None
    privacy: Privacy | None = None
    allow_ai: bool | None = None


@r.patch("/{did}")
def update(did: int, body: DocPatch, db: Session = Depends(get_db)):
    d = get_or_404(db, Document, did)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(d, k, v)
    records.sync(db, d)
    events.log(db, "document.updated", f"Document updated: {d.title}", entity_type="document", entity_id=d.id)
    db.commit()
    return row(d, text=None)


@r.get("/{did}/download")
def download(did: int, db: Session = Depends(get_db)):
    d = get_or_404(db, Document, did)
    if not d.path:
        raise HTTPException(404, "This document has no stored file (synced text only)")
    return FileResponse(d.path, filename=d.filename, media_type=d.mime or "application/octet-stream")


@r.post("/{did}/summarize")
def summarize(did: int, db: Session = Depends(get_db)):
    d = get_or_404(db, Document, did)
    if not d.text:
        raise HTTPException(400, "Document has no text to summarise")
    try:
        p, model = providers.route(db, None, "summarise document")
    except providers.ProviderError as e:
        raise HTTPException(400, str(e))
    if providers.is_external(p) and (not d.allow_ai or d.privacy == "sensitive"):
        raise HTTPException(403, f"'{d.title}' is not cleared for external AI providers. Enable 'Allow AI processing' "
                                 "on the document (and lower its privacy from sensitive), or use a local provider.")
    limit = 60000
    text = redact(d.text[:limit])
    note = f"\n\n(Summary covers the first {limit:,} of {len(d.text):,} characters.)" if len(d.text) > limit else ""
    try:
        resp = providers.chat(p, model, "You write precise, well-structured document summaries: a 2-sentence overview, "
                              "then key points as bullets, then any decisions, risks or action items.",
                              [{"role": "user", "content": f"Summarise this document titled '{d.title}':\n\n{text}"}])
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    d.summary = resp["text"] + note
    events.log(db, "document.summarized", f"Summarised {d.title} with {p.name}/{model}", entity_type="document", entity_id=d.id)
    db.commit()
    return {"summary": d.summary}


@r.post("/{did}/extract-tasks")
def extract_tasks(did: int, db: Session = Depends(get_db)):
    """Suggest the document's action items as tasks (proposed, linked to the document)."""
    from ..models import Agent
    from ..services import intelligence
    d = get_or_404(db, Document, did)
    if not d.text:
        raise HTTPException(400, "Document has no text to read")
    try:
        p, _ = providers.route(db, db.scalar(select(Agent).where(Agent.slug == "project")), "extract tasks")
    except providers.ProviderError as e:
        raise HTTPException(400, str(e))
    if providers.is_external(p) and (not d.allow_ai or d.privacy == "sensitive"):
        raise HTTPException(403, f"'{d.title}' is not cleared for external AI providers. Enable 'Allow AI processing' "
                                 "on the document (and lower its privacy from sensitive), or use a local provider.")
    try:
        tasks = intelligence.document_tasks(db, d)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    db.commit()
    return [{"id": t.id, "title": t.title, "priority": t.priority} for t in tasks]


@r.post("/{did}/extract-memories")
def extract_memories(did: int, db: Session = Depends(get_db)):
    """Pull durable facts out of the document into memory (deduplicated, queued for review)."""
    from ..services import extraction
    d = get_or_404(db, Document, did)
    if not d.text:
        raise HTTPException(400, "Document has no text")
    try:
        p, _ = providers.route(db, None, "extract")
    except providers.ProviderError as e:
        raise HTTPException(400, str(e))
    if providers.is_external(p) and (not d.allow_ai or d.privacy == "sensitive"):
        raise HTTPException(403, f"'{d.title}' is not cleared for external AI providers.")
    try:
        out = extraction.extract(db, d.text, source={"source_type": "document", "source_id": d.id, "detail": f"document: {d.title}"},
                                 project_id=d.project_id)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    for m in out:  # provenance edge memory -> document
        graph.link_refs(db, ("memory", m["id"]), ("document", d.id), "DERIVED_FROM")
    db.commit()
    return {"memories": out}


class LinkIn(BaseModel):
    ref_type: str | None = None
    ref_id: int | None = None
    entity_label: str | None = None
    entity_kind: str = "concept"
    rel: str = "REFERENCES"


@r.post("/{did}/link")
def link(did: int, body: LinkIn, db: Session = Depends(get_db)):
    get_or_404(db, Document, did)
    src = graph.node_for(db, "document", did)
    if body.ref_type and body.ref_id:
        tgt = graph.node_for(db, body.ref_type, body.ref_id)
    elif body.entity_label:
        tgt = graph.entity(db, body.entity_kind, body.entity_label)
    else:
        raise HTTPException(400, "Give ref_type+ref_id or entity_label")
    if not tgt:
        raise HTTPException(404, "Target not found")
    try:
        graph.link(db, src, tgt, body.rel, created_by="user")
    except ValueError as e:
        raise HTTPException(400, str(e))
    events.log(db, "graph.linked", f"Linked document to {tgt.label} ({body.rel})", entity_type="document", entity_id=did)
    db.commit()
    return {"ok": True}


@r.delete("/{did}")
def delete(did: int, db: Session = Depends(get_db)):
    d = get_or_404(db, Document, did)
    records.drop(db, "document", did)
    events.log(db, "document.deleted", f"Document deleted: {d.title}", entity_type="document", entity_id=did)
    if d.path:
        from pathlib import Path
        Path(d.path).unlink(missing_ok=True)
    db.delete(d)
    db.commit()
    return {"ok": True}
