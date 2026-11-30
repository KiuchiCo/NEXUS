"""Project prefixes on record titles: "AVEN. | …", "VANTIQ | …", "NEXUS | …". Enforced on every write by a
before_flush hook, so no write path (API, MCP, gateway, session import, agents, workflows) can skip it.

Which project a record belongs to, strongest signal first:
1. its project_id (the project's name or description names AVEN., VANTIQ or NEXUS);
2. a prefix already in the title (the canonical one, or a legacy form such as "AVEN: " or "NEXUS - ");
3. on an edit, the prefix the title had before;
4. its title and text (not for preferences and instructions, which stay neutral unless filed under a project).
Neutral records (no signal) and ambiguous ones (signals for more than one project) keep their title as written."""
import re

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from ..models import Conversation, Decision, Document, Memory, Project, Task

FAMILIES = ("AVEN.", "VANTIQ", "NEXUS")
PREFIX = {f: f"{f} | " for f in FAMILIES}
# A leading project name followed by a separator: "AVEN. | ", "AVEN: ", "[VANTIQ] ", "nexus - ".
_LEADING = re.compile(r"^\s*\[?(aven\.?|vantiq|nexus)(?:\]\s*|\s*[|:]\s*|\s+[-–—]\s+)", re.I)
_SIGNALS = {
    "AVEN.": [r"\baven\b", r"\bapps/(?:web|api)\b", r"@aven/", r"\bclerk\b", r"\bprisma\b", r"\bnestjs\b",
              r"website clarity", r"\bwca-\d{4}"],
    "VANTIQ": [r"\bvantiq\b", r"\bbacktest", r"\bsharpe\b", r"paper[- ]trad", r"\btribunal\b", r"\b(?:mnq|mes|btcusdt)\b",
               r"risk engine"],
    "NEXUS": [r"\bnexus\b", r"\bgraphify\b", r"\bpgvector\b", r"\bollama\b", r"\btailscale\b"],
}
_SIGNALS = {f: [re.compile(p, re.I) for p in ps] for f, ps in _SIGNALS.items()}
NEUTRAL_TYPES = ("preference", "instruction")


def _family_of_name(name: str) -> str | None:
    m = re.match(r"\s*(aven|vantiq|nexus)\b", name or "", re.I)
    return {"aven": "AVEN.", "vantiq": "VANTIQ", "nexus": "NEXUS"}[m.group(1).lower()] if m else None


def family_named(name: str | None) -> str | None:
    """"AVEN.", "aven", "VANTIQ", "nexus" -> the family; anything else -> None (no filter)."""
    return _family_of_name(name) if name else None


def split(title: str) -> tuple[str | None, str]:
    """(family named at the start of the title, the rest). ("AVEN.", "Roadmap") for "AVEN: Roadmap"."""
    m = _LEADING.match(title or "")
    if not m:
        return None, title or ""
    return _family_of_name(m.group(1)), title[m.end():]


def bare(title: str) -> str:
    return split(title)[1]


def family_of_title(title: str) -> str | None:
    """Only the canonical prefix counts here (used by retrieval)."""
    return next((f for f, p in PREFIX.items() if (title or "").startswith(p)), None)


def infer(text: str, title: str = "") -> tuple[str | None, str]:
    """Project named by the words of a record: (family, "neutral" | "ambiguous" | "inferred")."""
    scores = {f: sum(1 for p in ps if p.search(text or "")) + 2 * sum(1 for p in ps if p.search(title or ""))
              for f, ps in _SIGNALS.items()}
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (best, s1), (_, s2) = ranked[0], ranked[1]
    if s1 == 0:
        return None, "neutral"
    if s2 == 0 or (s1 >= 2 * s2 and s1 - s2 >= 2):
        return best, "inferred"
    return None, "ambiguous"


def project_families(db: Session) -> dict[int, str]:
    """project id -> family, from the project's name, else its description."""
    out = {}
    with db.no_autoflush:
        for p in db.scalars(select(Project)):
            fam = _family_of_name(p.name) or next((f for f in FAMILIES if re.search(rf"\b{re.escape(f.rstrip('.'))}\b", p.description or "")), None)
            if fam:
                out[p.id] = fam
    return out


def _text(obj) -> str:
    if isinstance(obj, Memory):
        return obj.content or ""
    if isinstance(obj, Task):
        return "\n".join([obj.description or "", obj.notes or "", obj.context or ""])
    if isinstance(obj, Decision):
        return "\n".join([obj.decision or "", obj.context or "", obj.rationale or ""])
    if isinstance(obj, Document):
        return (obj.summary or "") + "\n" + (obj.text or "")[:3000]
    return ""


def classify(title: str, *, text: str = "", project_family: str | None = None, previous_title: str | None = None,
             neutral_type: bool = False) -> tuple[str | None, str]:
    """(family or None, why). The single decision used by the write hook and by the tests."""
    named, _ = split(title)
    if project_family:
        return project_family, "project"
    if named:
        return named, "title prefix"
    prev = family_of_title(previous_title) if previous_title else None
    if prev:
        return prev, "kept on edit"
    if neutral_type:
        return None, "neutral"
    return infer(text, title)


def apply(title: str, family: str | None) -> str:
    """Title with the family's canonical prefix (replacing any other leading project name); unchanged without a family."""
    if not family:
        return title
    return (PREFIX[family] + bare(title).lstrip())[:300]


def normalise(db: Session, obj, families: dict[int, str], *, previous_title: str | None = None) -> str | None:
    """Fix obj.title in place (and, when the project is inferred and unique, its project_id). Returns the family."""
    pid = getattr(obj, "project_id", None)
    fam, _why = classify(obj.title or "", text=_text(obj), project_family=families.get(pid) if pid else None,
                         previous_title=previous_title,
                         neutral_type=isinstance(obj, Memory) and (obj.type in NEUTRAL_TYPES or obj.category == "preferences"))
    if fam:
        obj.title = apply(obj.title or "", fam)
        owners = [p for p, f in families.items() if f == fam]
        if pid is None and len(owners) == 1:
            obj.project_id = owners[0]
    return fam


@event.listens_for(Session, "before_flush")
def _enforce(db: Session, _ctx, _instances) -> None:
    from sqlalchemy import inspect
    todo = []
    for obj in db.new:
        if isinstance(obj, (Memory, Task, Decision, Document, Conversation)) and obj.title:
            todo.append((obj, None))
    for obj in db.dirty:
        if isinstance(obj, (Memory, Task, Decision, Document, Conversation)):
            st = inspect(obj)
            th, ph = st.attrs.title.history, st.attrs.project_id.history
            if th.has_changes() or ph.has_changes():
                todo.append((obj, (th.deleted or [None])[0]))
    if todo:
        families = project_families(db)
        for obj, prev in todo:
            normalise(db, obj, families, previous_title=prev)


def prefer(hits: list[dict], family: str | None, families: dict[int, str], *, only: bool = False) -> list[dict]:
    """Retrieval: rank the requested project's records first, push other projects' records down (or drop them when
    `only`), leave neutral records alone. A hit's project is its title prefix, else its project_id."""
    if not family:
        return hits
    out = []
    for h in hits:
        fam = family_of_title(h.get("title", "")) or families.get(h.get("project_id"))
        if fam and fam != family:
            if only:
                continue
            h = {**h, "score": round(h["score"] * 0.5, 4)}
        elif fam == family:
            h = {**h, "score": round(h["score"] * 1.2, 4)}
        out.append(h)
    return sorted(out, key=lambda h: h["score"], reverse=True)
