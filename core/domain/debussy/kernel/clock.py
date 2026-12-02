"""clock: the ledger's time stamps (UTC, to the second) and its ids. Bricks take them as arguments, so a test can read them.

A stamp is read and written here only (`test_a_stamp_is_read_and_written_by_the_clock_alone`): `instant` reads one, `stamp` writes
one, `seconds` and `shifted` count on them."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

STAMP = "%Y-%m-%dT%H:%M:%SZ"


def now() -> str:
    return datetime.now(UTC).strftime(STAMP)


def new_id() -> str:
    return str(uuid.uuid4())


def instant(at: str) -> datetime:
    """The instant a stamp says: one of the ledger's, or any ISO 8601 time (UTC when it gives no offset). ValueError when it is none."""
    t = datetime.fromisoformat(at)
    return t.replace(tzinfo=UTC) if t.tzinfo is None else t.astimezone(UTC)


def stamp(t: datetime | float) -> str:
    """An instant as the ledger stamps it: a datetime (UTC when it gives no zone), or the seconds since the epoch."""
    if isinstance(t, int | float):
        t = datetime.fromtimestamp(t, UTC)
    return (t.replace(tzinfo=UTC) if t.tzinfo is None else t.astimezone(UTC)).strftime(STAMP)


def restamped(iso: str) -> str:
    """An ISO 8601 instant from outside (any zone, fractions of a second) as the ledger stamps it; ValueError when it is not one."""
    return stamp(datetime.fromisoformat(iso))


def seconds(since: str, until: str) -> float:
    """The seconds from one stamp to another (negative when `until` is earlier)."""
    return (instant(until) - instant(since)).total_seconds()


def shifted(at: str, seconds: float) -> str:
    """The stamp `seconds` after `at` (before it, when negative)."""
    return stamp(instant(at) + timedelta(seconds=seconds))
