"""Project colours: every project has its own, assigned automatically when it is created (any path) and used for its
branches in the graph. The palette is spread around the colour wheel and skips the hues the dark UI cannot show well."""
import re

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from ..models import Project

PALETTE = ["#22d3ee", "#a78bfa", "#f472b6", "#fbbf24", "#34d399", "#fb7185", "#60a5fa", "#f97316", "#a3e635", "#e879f9", "#2dd4bf", "#facc15"]
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def valid(color: str | None) -> bool:
    return bool(color and _HEX.match(color))


def next_color(taken: list[str | None]) -> str:
    """The first palette colour no project uses; when all are used, the least used one."""
    used = [c.lower() for c in taken if c]
    return min(PALETTE, key=lambda c: (used.count(c), PALETTE.index(c)))


@event.listens_for(Session, "before_flush")
def _assign(db: Session, _ctx, _instances) -> None:
    new = [o for o in db.new if isinstance(o, Project) and not valid(o.color)]
    if new:
        with db.no_autoflush:
            taken = [c for c in db.scalars(select(Project.color)) if c]
        for p in new:
            p.color = next_color(taken)
            taken.append(p.color)
