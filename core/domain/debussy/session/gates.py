"""gates: may a run start now? Pure functions over declared facts, hard gates before soft ones.

A **hard** gate refuses (nothing is kept; the caller is told). A **soft** gate holds: the message is kept and the engine's pass
(`Sessions.sweep`) delivers it when the gate opens, so a caller never retries. An archived session is not refused: it can always be
woken."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Facts:
    """What the machine says: PAUSE is set, how many runs are live, the cap on live runs."""

    paused: bool = False
    running: int = 0
    cap: int = 4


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


def _paused(f: Facts) -> Refused | None:
    return Refused("PAUSE", "Debussy est en pause (operating/PAUSE)") if f.paused else None


def _capacity(f: Facts) -> Held | None:
    return Held("CAPACITY", f"{f.running} sessions en cours sur {f.cap} : en attente d'une place") if f.running >= f.cap else None


HARD: tuple[Callable[[Facts], Refused | None], ...] = (_paused,)
SOFT: tuple[Callable[[Facts], Held | None], ...] = (_capacity,)


def admit(f: Facts) -> Verdict:
    """The first gate that objects wins: every hard gate before every soft one."""
    for gate in (*HARD, *SOFT):
        verdict = gate(f)
        if verdict is not None:
            return verdict
    return Go()
