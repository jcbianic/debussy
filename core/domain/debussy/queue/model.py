"""model: the Queue brick's words and rules, pure: the states a job goes through, the bounds of the instance's cap, and whether a job
may start now (ADR 0052).

    ending(...)      how a job ended, in one word: ok, failed, expired, memory, lost, cancelled ("" while it lives)
    STATES           queued → running → done, or cancelled (by a party) or expired (past its timeout); a job that `done` with no
                     return code is a lost one: its supervisor vanished without writing it, or its start never ended (START_GRACE)
    CAP_*            how many jobs run at once, instance-wide: 1 by default, 1 to 8
    TIMEOUT_*        how long a job that asks for no timeout may run, in seconds: 30 minutes by default, 1 minute to 24 hours (the job's own
                     `timeout_s` is what it was born with)
    HOLD_AT          the level of the machine from which the line holds: `warn` or `bad` (`bad` by default); `never`, the environment's alone
    JOB_ENV          the variable the supervisor sets in a job's environment (its id): `inside_a_job(env)` tells a command that it runs under one
    Named            who the owner is (a name, the places to show): read once, at the deposit
    Terms            what the owner's group asks of its jobs, as the composition root reads it: a group (a board's id) and its share
    Pressure         how loaded the machine is, as the composition root reads it for the queue: a level and, in words, what is loaded
    MEM_*            the memory a job's whole tree may weigh, in MiB: 0 (no limit) or 64 MiB to 1 TiB; a quarter of the RAM by default (ADR 0052, D9)
    size(text)       a size in MiB, from `512M`, `8G`, `1T` or a bare number of MiB
    baseline(env, ram)  the ceilings the code and the environment give (`DEBUSSY_QUEUE_CAP`, `_TIMEOUT`, `_HOLD_AT`, `_MEM`; `ram` in bytes gives the
                     memory default), the ledger's come over them
    utf8_cut(data, head, tail)  a window of a file's bytes cut on character boundaries, and what it dropped at each end
    START_GRACE      how long a claimed job may wait for its pid before it is lost, in seconds
    admit(facts)     Go, Held (kept, the pass starts it when a place is free and the machine allows; the Director's pause of the line holds
                     it too, `PAUSED`) or Refused (the pause of Debussy, `<runtime>/PAUSE`)"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal

from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, refused

type State = Literal["queued", "running", "done", "cancelled", "expired"]

STATES: tuple[State, ...] = ("queued", "running", "done", "cancelled", "expired")
ENDED: tuple[State, ...] = ("done", "cancelled", "expired")
type Ending = Literal["", "ok", "failed", "expired", "memory", "lost", "cancelled"]
type Source = Literal["ledger", "env", "default"]
type Level = Literal["ok", "warn", "bad"]
LEVELS: tuple[Level, ...] = ("ok", "warn", "bad")

CAP_DEFAULT, CAP_MIN, CAP_MAX = 1, 1, 8
TIMEOUT_DEFAULT, TIMEOUT_MIN, TIMEOUT_MAX = 30 * 60, 60, 24 * 3600
HOLD_LEVELS = ("warn", "bad")
HOLD_DEFAULT = "bad"
HOLD_NEVER = "never"  # the environment's alone, for a machine the line has to itself (the CI): what loads it is the step that just ended
CEILINGS = ("cap", "timeout", "hold_at", "mem")
MEM_MIN_MIB, MEM_MAX_MIB = 64, 1 << 20
PAUSED_WHY = "file en pause"
START_GRACE = 60
JOB_ENV = "DEBUSSY_JOB_ID"


def ending(state: State, returncode: int | None, lost: bool, stopped_by: str) -> Ending:
    """How a job ended, the one rule: the memory the queue killed it for, then lost, then its code (0 `ok`, else `failed`), then
    `expired`, then `cancelled`; `""` while it lives."""
    if stopped_by == "memory":
        return "memory"
    if lost:
        return "lost"
    if state == "done":
        return "ok" if returncode == 0 else "failed"
    if state == "expired":
        return "expired"
    return "cancelled" if state == "cancelled" else ""


def inside_a_job(env: Mapping[str, str]) -> bool:
    """Whether a process runs under a job of the queue: a command it asks to run goes in line, since the job holds the place it would wait for."""
    return bool(env.get(JOB_ENV))


def duration(text: str) -> int:
    """A duration in seconds: a number of seconds, or with a unit (`90s`, `5m`, `2h`); an invalid request otherwise."""
    if not (found := re.fullmatch(r"(\d+)([smh]?)", text)):
        raise invalid("DURATION", f"durée illisible : « {text} » (90, 90s, 5m, 2h)")
    return int(found[1]) * {"": 1, "s": 1, "m": 60, "h": 3600}[found[2]]


def size(text: str) -> int:
    """A size in MiB: a number of MiB, or with a unit (`512M`, `8G`, `1T`); an invalid request otherwise. `0` is no limit."""
    if not (found := re.fullmatch(r"(\d+)([MGT]?)", text)):
        raise invalid("SIZE", f"taille illisible : « {text} » (512M, 8G, ou un nombre de Mio)")
    return int(found[1]) * {"": 1, "M": 1, "G": 1 << 10, "T": 1 << 20}[found[2]]


def utf8_cut(data: bytes, head: bool, tail: bool) -> tuple[bytes, int, int]:
    """A window of a file's bytes cut on UTF-8 boundaries: `head` when it starts inside the file, `tail` when it stops before its end.
    Drops at most 3 continuation bytes at the start (the end of a character begun before) and, at the end, a sequence its lead byte
    announces longer than what is left; bytes that no lead byte explains are kept, they are invalid, not unfinished. Gives the
    window and how many bytes it dropped at the start and at the end, so that the next read begins on a boundary."""
    lost_head = 0
    if head:
        while lost_head < min(3, len(data)) and data[lost_head] & 0xC0 == 0x80:
            lost_head += 1
    lost_tail = 0
    if tail:
        for back in range(1, min(3, len(data) - lost_head) + 1):
            byte = data[-back]
            if byte & 0xC0 == 0x80:
                continue
            need = 4 if byte >= 0xF0 else 3 if byte >= 0xE0 else 2 if byte >= 0xC0 else 1
            lost_tail = back if need > back else 0
            break
    return data[lost_head : len(data) - lost_tail], lost_head, lost_tail


def checked_mem(mib: int) -> int:
    if mib != 0 and not MEM_MIN_MIB <= mib <= MEM_MAX_MIB:
        raise invalid("MEM", f"le plafond mémoire d'un job est 0 (sans limite) ou va de {MEM_MIN_MIB} Mio à 1 Tio, pas {mib} Mio")
    return mib


def mem_default(ram_bytes: int) -> int:
    """A quarter of the machine's RAM, in MiB."""
    return ram_bytes // 4 >> 20


def checked_cap(cap: int) -> int:
    if not CAP_MIN <= cap <= CAP_MAX:
        raise invalid("CAP", f"le plafond de la file va de {CAP_MIN} à {CAP_MAX}, pas {cap}")
    return cap


def checked_timeout(seconds: int) -> int:
    if not TIMEOUT_MIN <= seconds <= TIMEOUT_MAX:
        raise invalid("TIMEOUT", f"le délai par défaut va d'une minute à 24 heures, pas {seconds} s")
    return seconds


def checked_hold_at(level: str, levels: tuple[str, ...] = HOLD_LEVELS) -> str:
    if level not in levels:
        raise invalid("HOLD_AT", f"le niveau qui retient est {', '.join(levels[:-1])} ou {levels[-1]}, pas « {level} »")
    return level


def ceilings_director_only(caller: Caller) -> None:
    """The ceilings are the Director's (ADR 0049, D3, as Session's): a session that sets one is refused. A right against a mistake,
    never a boundary (ADR 0018)."""
    if caller.kind == "session":
        raise refused("DIRECTOR_ONLY", "seul le Directeur règle la file")


@dataclass(frozen=True)
class Baseline:
    """What the code and the environment say of the ceilings, and from which of the two each comes."""

    cap: int = CAP_DEFAULT
    timeout_s: int = TIMEOUT_DEFAULT
    hold_at: str = HOLD_DEFAULT
    mem_mib: int = 0
    sources: Mapping[str, Source] | None = None

    def source(self, name: str) -> Source:
        return (self.sources or {}).get(name, "default")


def baseline(env: Mapping[str, str], ram: int) -> Baseline:
    """The ceilings of the code, the environment's over them: `DEBUSSY_QUEUE_CAP`, `_TIMEOUT` (seconds, or `45m`), `_HOLD_AT` (or `never`), `_MEM` (`8G`,
    `512M`, or MiB; the code's is a quarter of `ram`, in bytes). A value
    outside its bounds is refused, and names its variable: Debussy does not start on it."""

    def read[T](var: str, parse: Callable[[str], T]) -> T | None:
        if var not in env:
            return None
        try:
            return parse(env[var])
        except DomainError as e:
            raise invalid(e.code, f"{var} : {e.why}") from None

    cap = read("DEBUSSY_QUEUE_CAP", lambda raw: checked_cap(int(raw) if raw.isdecimal() else CAP_MIN - 1))
    timeout = read("DEBUSSY_QUEUE_TIMEOUT", lambda raw: checked_timeout(duration(raw)))
    hold_at = read("DEBUSSY_QUEUE_HOLD_AT", lambda raw: checked_hold_at(raw, (*HOLD_LEVELS, HOLD_NEVER)))
    mem = read("DEBUSSY_QUEUE_MEM", lambda raw: checked_mem(size(raw)))
    return Baseline(
        cap=CAP_DEFAULT if cap is None else cap,
        timeout_s=TIMEOUT_DEFAULT if timeout is None else timeout,
        hold_at=HOLD_DEFAULT if hold_at is None else hold_at,
        mem_mib=mem_default(ram) if mem is None else mem,
        sources={
            name: "env" for name, value in (("cap", cap), ("timeout", timeout), ("hold_at", hold_at), ("mem", mem)) if value is not None
        },
    )


@dataclass(frozen=True)
class Pressure:
    """How loaded the machine is: its level, and what is loaded (`cpu 91 %`, empty when nothing is)."""

    level: Level = "ok"
    why: str = ""


@dataclass(frozen=True)
class Terms:
    """What an owner's group asks of its jobs: the `group` it belongs to (a board's id; empty: none) and the `share` of the jobs running at
    once that the group may have (0: none, only the instance's cap). Copied on each job when it is queued."""

    group: str = ""
    share: int = 0


@dataclass(frozen=True)
class Named:
    """Who an owner is, as a person reads it, from the composition root: its `name` and `where`, the places to show beside it, each an
    opaque `(key, name)` pair, the agent first when there is one. Copied on each job when it is queued."""

    name: str
    where: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Facts:
    """What decides a start: PAUSE is set, how many jobs run, the instance's cap, the machine's pressure and the level the line holds at,
    how many jobs this pass has started already, and for a job of a group: how many of the group run and the share the job was born with."""

    paused: bool = False
    running: int = 0
    cap: int = CAP_DEFAULT
    machine: Pressure = Pressure()
    hold_at: str = HOLD_DEFAULT
    started: int = 0
    group: str = ""
    group_running: int = 0
    group_share: int = 0
    queue_paused: bool = False  # the Director paused the line: what is asked waits (last, the calls are positional)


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


def admit(f: Facts) -> Admission:
    """The first barrier that objects wins: the pause refuses; the Director's pause of the line holds; a full queue holds; a group at its share holds (and only its own jobs: the
    ones behind may pass); a machine as loaded as the line holds at holds; a machine at
    `warn` (the line holding at `bad`) lets one job start per pass, its reading being no fresher than the Host's last sample."""
    if f.paused:
        return Refused("PAUSE", "Debussy est en pause (<runtime>/PAUSE)")
    if f.queue_paused:
        return Held("PAUSED", PAUSED_WHY)
    if f.running >= f.cap:
        return Held("CAPACITY", f"{f.running} job{'s' if f.running > 1 else ''} en cours sur {f.cap} : en attente d'une place")
    if f.group and f.group_share and f.group_running >= f.group_share:
        return Held(
            "GROUP",
            f"{f.group_running} job{'s' if f.group_running > 1 else ''} du groupe « {f.group} » en cours sur {f.group_share} : en attente d'une place",
        )
    level = LEVELS.index(f.machine.level) if f.hold_at != HOLD_NEVER else 0
    if level and level >= LEVELS.index("warn" if f.hold_at == "warn" else "bad"):
        return Held("MACHINE", f"machine saturée : {f.machine.why} : en attente")
    if level and f.started:
        return Held("MACHINE_STEP", f"machine chargée : {f.machine.why} : un job par passe")
    return Go()
