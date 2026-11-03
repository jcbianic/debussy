"""Les instants de la v1 en ISO UTC « Z » (le contrat ne parle que cela)."""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")


def iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse(s) -> datetime | None:
    """Un instant ISO (avec ou sans fuseau ; sans, heure de Paris), ou None : `parse_ts` de la v1."""
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=PARIS)


def utc(s) -> str | None:
    """Un instant v1 (ISO avec ou sans fuseau ; sans, heure de Paris) en ISO UTC « Z »."""
    d = parse(s) if s else None
    return iso(d) if d else None


def now_iso() -> str:
    return iso(datetime.now(timezone.utc))
