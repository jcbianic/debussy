"""session_gates — may this run of a session start now? (ADR 0013 D2, D10). Pure: no file, no clock, no process.

The caller (the session module's `tell` and the engine's pass) fills an `Ask` (what is asked) and `Facts` (the world as data:
the limits' snapshot, the operating flags, the pool, the queue, the machine) and asks:

  admit(ask, facts) -> Go | Held(cause, reason) | Refused(cause, reason)
      the gates of GATES, in their declared order; the first that answers wins.
      HARD gates refuse (exit 3, nothing kept but an event): a closed session, a disabled role, NO_BUILD, NO_IMPROVE, PAUSE,
      the hard stop, the weekly hard cap, an unknown quota (unless force_unknown), a release put on hold.
      SOFT gates hold (the message is kept, the engine's pass delivers it): the 5-hour window, the weekly pace (unless
      force), a supervisor's frugal window, a full pool, the queue's depth, SPAWN_GAP_S, the machine's load.
      Every hard gate comes before every soft one: a held start must not be refused when it is delivered.
  capacity(facts) -> Capacity(workers, cap, waiting, saturation)
      what `list` shows of the pool (replaces Sessions.saturation and Sessions.pool).

`reason` is the « why » alone; the service phrases the refusal around it (« refusing to spawn <role>: <reason> »). The causes
are the ones the old rules gave (CLOSED, ROLE_OFF, NO_BUILD, NO_IMPROVE, PAUSE, HARDSTOP, quota-hard, quota-unknown,
RELEASE_OFF, five-hour, ahead-of-pace, five-hour-frugal, POOL, QUEUED): the tick and the scripts read them.

Ported from service/sessions.py (`_board`, `_gate`, the RELEASE_OFF check, the closure guard), service/_spawn_queue.py
(`gate`, `saturation`, `pool`, `pool_admit`) and domain/limits.py (`allow` for a spawn). The permission policy of ADR 0011
will be prepended to GATES.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Mapping, Optional, Tuple, Union

from guildery.domain import limits

_NUM = re.compile(r"[0-9]+([.][0-9]+)?")
_DIGITS = re.compile(r"[0-9]+")
_LANE = re.compile(r"[A-Za-z0-9._-]{1,40}")
_POOLED = ("improve-", "card-")             # the Guildery improving itself: admitted by the pool
_SELF = ("improve-", "card-")               # held by NO_IMPROVE (a card-* only on the Guildery's own board)


@dataclass(frozen=True)
class Ask:
    """What is asked: a run of the session `name`, of `role` (on `thread` for a conversation turn).
    force: lifts the pace, the 5-hour window, the queue, the gap and the machine (never a hard gate, never the pool);
    force_unknown: lifts an unknown quota; cloud: a run in Claude Code's cloud, loads nothing here (no queue, gap, machine);
    queued: the head of what waits, delivered by the engine's pass: the queue's depth does not hold it, and, as bin/spawn-drain's
    start did, it takes no allow list and no force; board: the product board of a card-* (limits.board_of; NO_IMPROVE holds
    only the Guildery's); context: the production context the role is read on (named in a ROLE_OFF refusal); release: the
    release it works for (its lane: RELEASE_OFF); closed: the session is closed (nothing wakes it)."""
    role: str
    name: str = ""
    thread: str = ""
    force: bool = False
    force_unknown: bool = False
    cloud: bool = False
    queued: bool = False
    board: str = limits.GUILDERY
    context: str = ""
    release: str = ""
    closed: bool = False


@dataclass(frozen=True)
class Machine:
    """One reading of the machine (the Host port) and guildery.conf's thresholds, raw: an unreadable one holds (fail safe).
    verify_queue: the verify queue's depth, None unreadable; verify_off: operating/NO_VERIFY (the queue is not counted);
    verify_free_roles: VERIFY_FREE_ROLES; queue_max, load_max, wait_max: DRIVE_VERIFY_QUEUE_MAX, DRIVE_LOAD_PER_CORE_MAX,
    DRIVE_CPU_WAIT_MAX as written."""
    load1: Optional[float]
    cores: Optional[int]
    psi: bool = False
    cpu_wait: Optional[float] = None
    verify_queue: Optional[int] = 0
    verify_off: bool = False
    verify_free_roles: Tuple[str, ...] = ()
    queue_max: str = ""
    load_max: str = ""
    wait_max: str = ""


@dataclass(frozen=True)
class Facts:
    """The world the gates read. snapshot: the limits' (flags, quota, budget, PAUSE_ALLOW, QUOTA_UNKNOWN_ALLOW, the roster,
    the time); role_state: the asked role on its board as role_settings says it ("off": disabled on the board, "offInh":
    disabled by the template and not re-enabled; anything else: it may run); release_off: operating/RELEASE_OFF/<lane> ->
    its motif; workers: chantiers running; improve_running: improve-* and card-* running; pool_max, improve_max: POOL_MAX,
    IMPROVE_MAX; waiting: the held starts; spawn_gap: SPAWN_GAP_S as written; last_worker_start: the newest start of a
    chantier (epoch), None when none; machine: None when no machine is read (it keeps up)."""
    snapshot: limits.Snapshot
    role_state: str = ""
    release_off: Mapping[str, str] = field(default_factory=dict)
    workers: int = 0
    improve_running: int = 0
    pool_max: int = 0
    improve_max: int = 0
    waiting: int = 0
    spawn_gap: str = "0"
    last_worker_start: Optional[float] = None
    machine: Optional[Machine] = None


@dataclass(frozen=True)
class Go:
    pass


@dataclass(frozen=True)
class Held:
    cause: str
    reason: str


@dataclass(frozen=True)
class Refused:
    cause: str
    reason: str


Verdict = Union[Go, Held, Refused]


@dataclass(frozen=True)
class Capacity:
    """workers: chantiers running; cap: how many may run (POOL_MAX less the improve-* and card-* running); waiting: the held
    starts; saturation: why the machine does not keep up, "" when it does."""
    workers: int
    cap: int
    waiting: int
    saturation: str


# ---------------------------------------------------------------- public

def admit(ask: Ask, facts: Facts) -> Verdict:
    """The first gate of GATES that answers, else Go."""
    for _name, _kind, check in GATES:
        v = check(ask, facts)
        if v is not None:
            return v
    return Go()


def capacity(facts: Facts) -> Capacity:
    return Capacity(workers=facts.workers, cap=max(facts.pool_max - facts.improve_running, 0), waiting=facts.waiting,
                    saturation=_saturation(facts.machine, ""))


# ---------------------------------------------------------------- what the gates share

def _supervisor(a: Ask) -> bool:
    return not a.thread and limits.is_supervisor(a.role)


def _worker(a: Ask, f: Facts) -> bool:
    return limits.is_worker(a.role, a.thread, f.snapshot.departments)


def _gated(a: Ask, f: Facts) -> bool:
    """A chantier that waits its turn: the queue, the gap, the machine (force and a cloud run skip them)."""
    return _worker(a, f) and not a.force and not a.cloud


def _listed(allow: Tuple[str, ...], a: Ask) -> bool:
    """PAUSE_ALLOW / QUOTA_UNKNOWN_ALLOW: a prefix of the role, or `thread` for any conversation turn."""
    return any(a.role.startswith(p) or (p == "thread" and bool(a.thread)) for p in allow)


def _flag(f: Facts, flag: str) -> Optional[Refused]:
    if flag not in f.snapshot.flags:
        return None
    r = limits.flag_refusal(flag, f.snapshot.flags[flag])
    return Refused(r.cause, r.reason)


def _pace(f: Facts) -> limits.Pace:
    return limits.pace(f.snapshot)


# ---------------------------------------------------------------- hard gates

def _closed(a: Ask, f: Facts) -> Optional[Refused]:
    return Refused("CLOSED", f"session {a.name or a.role} fermée : rien ne la réveille") if a.closed else None


def _role_off(a: Ask, f: Facts) -> Optional[Refused]:
    if f.role_state == "off":
        return Refused("ROLE_OFF", f"rôle désactivé dans le board {a.context}")
    if f.role_state == "offInh":
        return Refused("ROLE_OFF", "rôle désactivé par le modèle (core/etc/model-policy.json enabled: false)"
                       + (f", pas réactivé dans le board {a.context}" if a.context else ""))
    return None


def _no_build(a: Ask, f: Facts) -> Optional[Refused]:
    return _flag(f, "NO_BUILD") if _worker(a, f) else None


def _no_improve(a: Ask, f: Facts) -> Optional[Refused]:
    if _supervisor(a):
        return _flag(f, "NO_IMPROVE")
    if not a.role.startswith(_SELF):
        return None
    if a.role.startswith("card-") and limits.board_of(a.board) != limits.GUILDERY:
        return None
    return _flag(f, "NO_IMPROVE")


def _paused(a: Ask, f: Facts) -> Optional[Refused]:
    if "PAUSE" not in f.snapshot.flags:
        return None
    if not _supervisor(a) and not a.queued and _listed(f.snapshot.pause_allow, a):
        return None
    return _flag(f, "PAUSE")


def _hardstop(a: Ask, f: Facts) -> Optional[Refused]:
    return _flag(f, "HARDSTOP")


def _quota_hard(a: Ask, f: Facts) -> Optional[Refused]:
    return Refused("quota-hard", "weekly quota hard cap") if _pace(f).verdict == "hard" else None


def _quota_unknown(a: Ask, f: Facts) -> Optional[Refused]:
    if _pace(f).verdict != "unknown":
        return None
    if not _supervisor(a) and not a.queued and (a.force_unknown or _listed(f.snapshot.quota_unknown_allow, a)):
        return None
    return Refused("quota-unknown", "quota unknown (no reading, or one over an hour old)")


def _release_off(a: Ask, f: Facts) -> Optional[Refused]:
    rel = a.release
    lane = rel.replace("/", "-") if rel.startswith(("auto/", "deps/")) else rel
    if not lane or a.thread or not _LANE.fullmatch(lane) or lane not in f.release_off:
        return None
    motif = (f.release_off[lane] or "").strip()
    return Refused("RELEASE_OFF", f"release {lane} en pause (operating/RELEASE_OFF/{lane})" + (f" : {motif}" if motif else "")
                   + "; wait for the Director to relaunch it, don't retry")


# ---------------------------------------------------------------- soft gates

def _five_hour(a: Ask, f: Facts) -> Optional[Held]:
    if _pace(f).verdict != "hold" or (a.force and not a.queued and not _supervisor(a)):
        return None
    return Held("five-hour", "5-hour window over its hold threshold")


def _ahead(a: Ask, f: Facts) -> Optional[Held]:
    if _pace(f).verdict != "ahead":
        return None
    if _supervisor(a):
        return Held("ahead-of-pace", "ahead of the weekly pace (supervisors are paused first)")
    return None if a.force and not a.queued else Held("ahead-of-pace", "ahead of the weekly pace")


def _supervisor_frugal(a: Ask, f: Facts) -> Optional[Held]:
    q = f.snapshot.quota
    five = q.five_hour_used if q else None
    if not _supervisor(a) or five is None or five < f.snapshot.limits.five_hour_frugal_pct:
        return None
    return Held("five-hour-frugal", "5-hour window at its frugal threshold (supervisors are paused first)")


def _pool(a: Ask, f: Facts) -> Optional[Held]:
    if not a.role.startswith(_POOLED):
        return None
    m, total = f.improve_running, f.workers + f.improve_running
    if m < f.improve_max and total < f.pool_max:
        return None
    again = " : la carte orchestrée repart à la passe suivante du tick" if a.role.startswith("card-") else " : rien n'est mis en file"
    return Held("POOL", f"pool plein pour l'auto-amélioration ({m}/{f.improve_max}, total {total}/{f.pool_max}){again}")


def _queue_depth(a: Ask, f: Facts) -> Optional[Held]:
    """First come, first served: while starts wait, a new one goes behind them; a release-manager-* (its wakes follow a
    release's failures) skips the depth, not the gap."""
    if not _gated(a, f) or a.queued or a.role.startswith("release-manager-") or f.waiting <= 0:
        return None
    return Held("QUEUED", f"file de démarrage non vide ({f.waiting} en attente avant lui)")


def _spawn_gap(a: Ask, f: Facts) -> Optional[Held]:
    if not _gated(a, f):
        return None
    gap = f.spawn_gap
    if not _DIGITS.fullmatch(gap):
        return Held("QUEUED", f"SPAWN_GAP_S illisible ({gap})")
    now = int(f.snapshot.now)
    last = int(f.last_worker_start) if f.last_worker_start is not None else 0
    if int(gap) > 0 and last > now - int(gap):
        return Held("QUEUED", f"dernier chantier démarré il y a {now - last}s (SPAWN_GAP_S {gap})")
    return None


def _machine(a: Ask, f: Facts) -> Optional[Held]:
    if not _gated(a, f):
        return None
    sat = _saturation(f.machine, a.role)
    return Held("QUEUED", f"machine saturée ({sat})") if sat else None


def _saturation(m: Optional[Machine], role: str) -> str:
    """Why the machine does not keep up (« file de vérif N, charge X/cœur, attente CPU N % »), "" when it does."""
    if m is None:
        return ""
    off = ""
    if m.verify_off:
        off = "à l'arrêt"
    elif role:
        off = next((f"ignorée ({p})" for p in m.verify_free_roles if role.startswith(p)), "")
    q = m.verify_queue
    per = f"{m.load1 / m.cores:.1f}" if m.load1 is not None and m.cores and m.cores > 0 else "?"
    w = "" if not m.psi else (f"{m.cpu_wait:.0f}" if m.cpu_wait is not None else "?")
    q_over = off == "" and (q is None or not _DIGITS.fullmatch(m.queue_max) or q > int(m.queue_max))
    load_over = per == "?" or not _NUM.fullmatch(m.load_max) or (m.load1 or 0) > float(m.load_max) * (m.cores or 1)
    cpu_over = m.psi and (m.cpu_wait is None or not _NUM.fullmatch(m.wait_max) or m.cpu_wait > float(m.wait_max))
    if q_over or load_over or cpu_over:
        return f"file de vérif {off or ('?' if q is None else q)}, charge {per}/cœur" + (f", attente CPU {w} %" if m.psi else "")
    return ""


# ---------------------------------------------------------------- the order

Check = Callable[[Ask, Facts], Optional[Union[Held, Refused]]]

# (name, hard|soft, check), checked in this order; every hard gate before every soft one. ADR 0011's policy goes first.
GATES: Tuple[Tuple[str, str, Check], ...] = (
    ("closed", "hard", _closed),
    ("role-off", "hard", _role_off),
    ("no-build", "hard", _no_build),
    ("no-improve", "hard", _no_improve),
    ("pause", "hard", _paused),
    ("hardstop", "hard", _hardstop),
    ("quota-hard", "hard", _quota_hard),
    ("quota-unknown", "hard", _quota_unknown),
    ("release-off", "hard", _release_off),
    ("five-hour", "soft", _five_hour),
    ("pace", "soft", _ahead),
    ("supervisor-frugal", "soft", _supervisor_frugal),
    ("pool", "soft", _pool),
    ("queue-depth", "soft", _queue_depth),
    ("spawn-gap", "soft", _spawn_gap),
    ("machine", "soft", _machine),
)
