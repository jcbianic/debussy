"""session_gates: may this session run now? Pure functions over declared facts, hard gates before soft ones.

A **hard** gate refuses (nothing starts; the caller is told). A **soft** gate holds: the message is kept and the engine's pass
(`Sessions.sweep`) delivers it when the gate opens, so a caller never retries."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Ask:
    """What is being asked: to run a session (`closed`: it is closed)."""
    closed: bool = False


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


def _closed(a: Ask, f: Facts):
    return Refused("CLOSED", "la session est fermée") if a.closed else None


def _paused(a: Ask, f: Facts):
    return Refused("PAUSE", "le Guildery est en pause (operating/PAUSE)") if f.paused else None


def _capacity(a: Ask, f: Facts):
    return Held("CAPACITY", f"{f.running} sessions en cours sur {f.cap} : en attente d'une place") if f.running >= f.cap else None


HARD = (_closed, _paused)
SOFT = (_capacity,)


def admit(a: Ask, f: Facts) -> Go | Held | Refused:
    """The first gate that objects wins: every hard gate before every soft one."""
    for gate in (*HARD, *SOFT):
        verdict = gate(a, f)
        if verdict is not None:
            return verdict
    return Go()
