"""Instants: the one place a time is read from a string or an epoch and written as an ISO string.

Pure: it is given the instants, it never reads the clock (the caller does and passes `datetime.now(...)`).
Two output formats exist and stay apart, each under its own name: Paris offset (`+02:00`/`+01:00`, what
the Guildery's own files write) and UTC « Z » (what the console contract speaks). A time with no zone is
read as Paris time.
"""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")


def parse(s) -> datetime | None:
    """An ISO instant (« Z » or an offset; no zone = Paris) as an aware datetime, None when it is not one."""
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=PARIS)


def paris_epoch(ts: float) -> str:
    """Epoch seconds as ISO in Paris time, to the second (`2026-11-03T10:00:00+01:00`)."""
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(PARIS).isoformat(timespec="seconds")


def z(d: datetime) -> str:
    """An aware datetime as ISO UTC « Z », to the second (`2026-11-03T09:00:00Z`)."""
    return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def z_epoch(ts: float) -> str:
    """Epoch seconds as ISO UTC « Z », to the second."""
    return z(datetime.fromtimestamp(ts, timezone.utc))


def z_of(s) -> str | None:
    """An ISO instant (see `parse`) as ISO UTC « Z »; None when `s` is empty or not an instant."""
    d = parse(s) if s else None
    return z(d) if d else None
