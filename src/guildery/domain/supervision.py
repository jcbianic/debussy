"""supervision: the deterministic class of a live orchestrated card (SUP-1, design § 3, § 5.1-5.2), pure.

The tick sees, an LLM judges: what a card is doing is one class among CLASSES, computed from signals the service gathers
(file mtimes, one transcript tail, the engine and land state, the Director's presence), never from a journal line's time.
No I/O, no clock: the caller passes the signals and `now`.

  classify(sig, th, now) -> CardClass   the first row of the ladder that matches (CLASSES, in that order)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from .card_log import Journal

CLASSES = ("closed", "budget", "blocked", "restarts-spent", "stopped", "run-silent", "land-stuck", "director-overdue",
           "awaiting-director", "held", "landing", "later", "restarting", "moving")
JUDGMENT = ("budget", "blocked", "restarts-spent", "run-silent", "land-stuck", "director-overdue")


@dataclass(frozen=True)
class Thresholds:
    """Seconds: silent run, tool in flight, held start, land refusal unchanged, Director wait (SUP_*_MIN of guildery.conf)."""
    silent_s: float = 1200
    tool_s: float = 2700
    held_s: float = 3600
    land_s: float = 1800
    wait_s: float = 1800

    @classmethod
    def of(cls, number: Callable[[str, float], float]) -> "Thresholds":
        """From a `number(key, default)` reader (Settings.number): the SUP_*_MIN keys, in minutes."""
        d = cls()
        return cls(*(number(k, getattr(d, f) / 60) * 60 for k, f in _KEYS))


_KEYS = (("SUP_SILENT_MIN", "silent_s"), ("SUP_TOOL_MIN", "tool_s"), ("SUP_HELD_MIN", "held_s"), ("SUP_LAND_MIN", "land_s"),
         ("SUP_WAIT_MIN", "wait_s"))


@dataclass(frozen=True)
class InFlight:
    """A tool call with no result yet: its tool's name, when it was made, its tool_use id."""
    name: str
    since: datetime
    tool_use_id: str = ""


@dataclass(frozen=True)
class Signals:
    """What the service gathered about one card. `activity_at`: the latest mtime of the run's files (stream, transcript,
    sub-agents), never a journal line; `in_flight`: the newest unanswered leaf tool call."""
    card: str
    journal: Journal
    run_id: str = ""
    run_status: str = ""
    run_started_at: datetime | None = None
    activity_at: datetime | None = None
    in_flight: InFlight | None = None
    subagents_live: int = 0
    respawns: int = 0
    budget_said: bool = False
    landed: bool = False
    land_refusal: tuple[int, int] | None = None
    land_since: datetime | None = None
    wait_since: datetime | None = None
    wait_item: str = ""
    director_active: bool = False
    held_since: datetime | None = None


@dataclass(frozen=True)
class CardClass:
    """One card's class, the item that identifies its episode (`key`), since when, and whether it needs an LLM's judgment."""
    card: str
    cls: str
    key: str
    since: datetime | None
    judgment: bool


def _silent(sig: Signals, th: Thresholds, now: datetime) -> bool:
    at = sig.activity_at or sig.run_started_at
    if sig.run_status != "running" or at is None or (now - at).total_seconds() < th.silent_s:
        return False
    return sig.in_flight is None or (now - sig.in_flight.since).total_seconds() >= th.tool_s


def _class(sig: Signals, cls: str, key: str, since: datetime | None) -> CardClass:
    return CardClass(sig.card, cls, key, since, cls in JUDGMENT)


def classify(sig: Signals, th: Thresholds, now: datetime) -> CardClass:
    """The card's class: the first row of the ladder (CLASSES' order) that matches."""
    if _silent(sig, th, now):
        return _class(sig, "run-silent", sig.run_id, sig.activity_at or sig.run_started_at)
    return _class(sig, "moving", sig.run_id, sig.run_started_at)
