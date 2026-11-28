"""Document storage + text extraction. Files live under data/uploads with random names;
only allowlisted types are accepted."""
import io
import json
import uuid
from pathlib import Path

from docx import Document as Docx
from pypdf import PdfReader

from ..config import settings

TEXT_EXT = {".txt", ".md", ".markdown", ".csv", ".json", ".yaml", ".yml", ".html", ".htm", ".xml", ".py", ".ts",
            ".tsx", ".js", ".sql", ".log", ".rst", ".toml", ".ini"}
ALLOWED = TEXT_EXT | {".pdf", ".docx"}


def upload_dir() -> Path:
    d = settings.data_dir / "uploads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def store(filename: str, data: bytes) -> Path:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED:
        raise ValueError(f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED))}")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise ValueError(f"File exceeds {settings.max_upload_mb} MB")
    path = upload_dir() / f"{uuid.uuid4().hex}{ext}"
    path.write_bytes(data)
    return path


def extract(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join((p.extract_text() or "") for p in reader.pages).strip()
    if ext == ".docx":
        return "\n".join(p.text for p in Docx(io.BytesIO(data)).paragraphs).strip()
    text = data.decode("utf-8", errors="replace")
    if ext == ".json":
        try:
            text = json.dumps(json.loads(text), indent=2)[:500000]
        except json.JSONDecodeError:
            pass
    if ext in (".html", ".htm"):
        import re
        text = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", text, flags=re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def upsert_text(db, *, source: str, title: str, text: str, category: str = "integration", mime: str = "text/plain",
                project_id: int | None = None):
    """Create or refresh a document identified by `source` (used by integration sync)."""
    from sqlalchemy import select

    from ..models import Document
    from . import records
    d = db.scalar(select(Document).where(Document.source == source))
    if not d:
        d = Document(source=source, filename=title[:300], project_id=project_id)
        db.add(d)
    d.title, d.text, d.category, d.mime, d.size, d.status = title[:300], text, category, mime, len(text.encode()), "ready"
    records.sync(db, d)
    return d
