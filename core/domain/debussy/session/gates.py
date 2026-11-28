"""gates: may a run start now? Pure functions over declared facts, hard gates before soft ones.

A **hard** gate refuses (nothing is kept; the caller is told). A **soft** gate holds: the message is kept and the engine's pass
(`Sessions.sweep`) delivers it when the gate opens, so a caller never retries. An archived session is not refused: it can always be
woken."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from debussy.session.model import PERIODS


@dataclass(frozen=True)
class Facts:
    """What the machine says: PAUSE is set, how many runs are live, the cap on live runs, and the budget (none: no gate) with what the
    runs of its sliding `period` cost so far; `pace`, what the quota's pace holds back ("" nothing), said by a brick above."""

    paused: bool = False
    running: int = 0
    cap: int = 4
    budget: float | None = None
    period: str = "day"
    spent: float = 0.0
    pace: str = ""


@dataclass(frozen=True)
class Go:
    pass


@dataclass(frozen=True)
class Held:
    code: str
    why: str
    at: str = ""  # the verdict's own stamp, when its gate has one: empty for the capacity and the budget


@dataclass(frozen=True)
class Refused:
    code: str
    why: str


type Verdict = Go | Held | Refused


def _paused(f: Facts) -> Refused | None:
    return Refused("PAUSE", "Debussy est en pause (<runtime>/PAUSE)") if f.paused else None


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


CODES = ("CAPACITY", "BUDGET", "PACE")  # what a soft gate says it is, as a session keeps it (`Sessions` rows)
HARD: tuple[Callable[[Facts], Refused | None], ...] = (_paused,)
SOFT: tuple[Callable[[Facts], Held | None], ...] = (_capacity, _budget, _pace)


def admit(f: Facts) -> Verdict:
    """The first gate that objects wins: every hard gate before every soft one."""
    for gate in (*HARD, *SOFT):
        verdict = gate(f)
        if verdict is not None:
            return verdict
    return Go()
