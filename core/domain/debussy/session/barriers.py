"""barriers: may a run start now? Pure functions over declared facts, hard barriers before soft ones.

A **hard** barrier refuses (nothing is kept; the caller is told). A **soft** barrier holds: the message is kept and the engine's pass
(`Sessions.sweep`) delivers it when the barrier opens, so a caller never retries. An archived session is not refused: it can always be
woken."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from debussy.session.model import PERIODS


@dataclass(frozen=True)
class Facts:
    """What the machine says: PAUSE is set, how many runs are live, the cap on live runs, and the budget (none: no barrier) with what the
    runs of its sliding `period` cost so far; `pace`, what the quota's pace holds back ("" nothing), said by a brick above; `absent`, why
    the runner the run is for takes no work now ("" it does: the hub's always), said by the register of runners."""

    paused: bool = False
    running: int = 0
    cap: int = 4
    budget: float | None = None
    period: str = "day"
    spent: float = 0.0
    pace: str = ""
    absent: str = ""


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


type Admission = Go | Held | Refused


def _paused(f: Facts) -> Refused | None:
    return Refused("PAUSE", "Debussy est en pause (<runtime>/PAUSE)") if f.paused else None


def _absent(f: Facts) -> Held | None:
    return Held("ABSENT", f.absent) if f.absent else None


def _capacity(f: Facts) -> Held | None:
    return Held("CAPACITY", f"{f.running} sessions en cours sur {f.cap} : en attente d'une place") if f.running >= f.cap else None


def budget_reached(budget: float | None, spent: float) -> bool:
    return budget is not None and spent >= budget


def _dollars(x: float) -> str:
    return f"{x:.2f}".replace(".", ",").removesuffix(",00") + " $"


def _budget(f: Facts) -> Held | None:
    if f.budget is None or not budget_reached(f.budget, f.spent):  # the first test only narrows the type
        return None
    return Held(
        "BUDGET", f"budget atteint : {_dollars(f.spent)} dépensés sur {PERIODS[f.period][1]} pour {_dollars(f.budget)} : en attente"
    )


def _pace(f: Facts) -> Held | None:
    return Held("PACE", f.pace) if f.pace else None


CODES = ("ABSENT", "CAPACITY", "BUDGET", "PACE")  # what a soft barrier says it is, as a session keeps it (`Sessions` rows)
HARD: tuple[Callable[[Facts], Refused | None], ...] = (_paused,)
SOFT: tuple[Callable[[Facts], Held | None], ...] = (_absent, _capacity, _budget, _pace)


def admit(f: Facts) -> Admission:
    """The first barrier that objects wins: every hard barrier before every soft one."""
    for barrier in (*HARD, *SOFT):
        admission = barrier(f)
        if admission is not None:
            return admission
    return Go()
