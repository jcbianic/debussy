"""model: the Queue brick's words and rules, pure: the states a job goes through, the bounds of the instance's cap, and whether a job
may start now (ADR 0052).

    STATES           queued → running → done, or cancelled (by a party) or expired (past its timeout); a job that `done` with no
                     return code is a lost one: its supervisor vanished without writing it, or its start never ended (START_GRACE)
    CAP_*            how many jobs run at once, instance-wide: 1 by default, 1 to 8 (`env_cap`: `DEBUSSY_QUEUE_CAP`)
    TIMEOUT_DEFAULT  how long a job may run, in seconds: 30 minutes (the job's own `timeout_s`)
    START_GRACE      how long a claimed job may wait for its pid before it is lost, in seconds
    admit(facts)     Go, Held (kept, the pass starts it when a place is free) or Refused (the pause)"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from debussy.kernel.errors import invalid

type State = Literal["queued", "running", "done", "cancelled", "expired"]

STATES: tuple[State, ...] = ("queued", "running", "done", "cancelled", "expired")
ENDED: tuple[State, ...] = ("done", "cancelled", "expired")
CAP_DEFAULT, CAP_MIN, CAP_MAX = 1, 1, 8
TIMEOUT_DEFAULT = 30 * 60
START_GRACE = 60


def env_cap(raw: str | None) -> int:
    """The cap `DEBUSSY_QUEUE_CAP` says (its value, None when unset), the default when unset; refused when it is not within the bounds."""
    if raw is None:
        return CAP_DEFAULT
    if raw.isdecimal() and CAP_MIN <= int(raw) <= CAP_MAX:
        return int(raw)
    raise invalid("QUEUE_CAP", f"DEBUSSY_QUEUE_CAP doit être un entier de {CAP_MIN} à {CAP_MAX} : « {raw} »")


@dataclass(frozen=True)
class Facts:
    """What decides a start: PAUSE is set, how many jobs run, the instance's cap."""

    paused: bool = False
    running: int = 0
    cap: int = CAP_DEFAULT


@dataclass(frozen=True)
class Go:
    pass


@dataclass(frozen=True)
class Held:
    code: str
    why: str


@dataclass(frozen=True)
class Refused:
    code: str
    why: str


type Verdict = Go | Held | Refused


def admit(f: Facts) -> Verdict:
    """The first gate that objects wins: the pause refuses, a full queue holds."""
    if f.paused:
        return Refused("PAUSE", "Debussy est en pause (<runtime>/PAUSE)")
    if f.running >= f.cap:
        return Held("CAPACITY", f"{f.running} job{'s' if f.running > 1 else ''} en cours sur {f.cap} : en attente d'une place")
    return Go()
