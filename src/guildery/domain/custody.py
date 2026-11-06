"""custody: which task-master instance holds which orchestrated card (SUP-8, design § 7), pure.

A task-master instance `tm-<board>-<n>` has its own `capacity` slots for its lifetime (SUP_TM_SLOTS at its spawn, recorded in
its file; a file without one: CAPACITY, 5): a slot is taken when a card is assigned and
ended (never removed, never refilled) when the card ends. No I/O, no clock: the caller passes the registry, the cards' facts
and `now`.

  plan(reg, cards, now, hidden=, capacity=)  one pass: the slots of the ended cards ended (landed | close; a card absent from `cards`
                          keeps its slot), the cards from their arming on (the Go changes nothing), oldest first, to the newest instance of the board with
                          an unused slot, else a new instance (n = 1 + the highest n ever, retired ones included); an instance
                          whose slots all ended retires when it is full or no longer the newest (it would never get a card
                          again). `hidden`: the unreadable instances, set aside (plan's doc), their possible cards `orphans`
  reassign(reg, card, to, now, capacity=)  the card moved to "new" (a fresh instance) or to an instance with an unused slot, its old slot
                          ended `reassigned` (it still counts); CustodyRefused when it cannot be
  wake_ended(inst, status, now) the consecutive failures after a wake (FAIL_STATUSES: one more; done: back to 0)
  ended_as(status, over_budget=, timed_out=)  the status a wake's end counts as (over-budget, timed-out, else the record's)
  faults(reg)             what breaks the rules (over its own capacity, a card live twice, a retired instance with a live card, an id twice)
  holder(reg, card)       the instance with a live slot for the card, None when the card is in no custody
  facts(journals, classes) the cards' facts: their start (the arming of their journal) and their end (verdict close, or the class closed/landed)
  of_doc / to_doc         an instance from/to its file runtime/supervision/tm/<id>.json; unknown keys (other writers': the
                          last digest, the last wake, the day's spend) ride along in `extra`, untouched
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime

from . import moment
from .card_log import Journal
from .supervision import CardClass

CAPACITY = 5
OUTCOMES = ("landed", "close", "reassigned")
TIMED_OUT = "timed-out"   # a wake the tick stopped after SUP_WAKE_MAX_MIN (_tick_supervise: its record says stopped)
FAIL_STATUSES = ("failed", "lost", "over-budget", TIMED_OUT)   # a wake ended so counts one failure of its instance
ID = re.compile(r"tm-([a-z0-9]+)-([1-9][0-9]*)")
_KNOWN = ("id", "board", "created_at", "retired_at", "slots", "failures", "last_failure_at", "capacity")


@dataclass(frozen=True)
class Slot:
    card: str
    assigned_at: datetime
    ended_at: datetime | None = None
    outcome: str | None = None          # landed | close | reassigned, once ended


@dataclass(frozen=True)
class Instance:
    id: str
    board: str
    created_at: datetime
    slots: tuple[Slot, ...] = ()
    retired_at: datetime | None = None
    failures: int = 0                   # consecutive failed wakes
    last_failure_at: datetime | None = None
    capacity: int = CAPACITY            # its slots for its lifetime, set at its spawn (a file without it: CAPACITY)
    extra: Mapping = field(default_factory=dict, hash=False)   # the file's keys this module does not own


@dataclass(frozen=True)
class Registry:
    instances: tuple[Instance, ...] = ()
    unreadable: tuple[str, ...] = ()    # the files of runtime/supervision/tm/ that are no instance (Custody: read, never planned)


@dataclass(frozen=True)
class Card:
    """What custody needs of a card: when its custody starts (the arming of its journal: a task-master holds a card from
    its framing; None: no journal, no custody) and its end (landed | close, None while live)."""
    since: datetime | None
    outcome: str | None
    board: str = "self"                 # the journal's context ('' => self): its task-master is an instance of this board


@dataclass(frozen=True)
class Plan:
    """The registry after a pass and what changed: (card, instance) assigned, instances spawned, (card, instance, outcome)
    released, instances retired."""
    registry: Registry
    assigned: tuple[tuple[str, str], ...] = ()
    spawned: tuple[str, ...] = ()
    released: tuple[tuple[str, str, str], ...] = ()
    retired: tuple[str, ...] = ()
    orphans: tuple[str, ...] = ()       # cards left unassigned: their holder may be an unreadable instance (plan's `hidden`)
    faults: tuple[str, ...] = ()        # what the service said this pass (Custody.settle: once per distinct set), else ()


def number(instance_id: str) -> int:
    """The n of `tm-<board>-<n>`, 0 when the id is not one."""
    m = ID.fullmatch(instance_id)
    return int(m.group(2)) if m else 0


def holder(reg: Registry, card: str) -> str | None:
    """The instance holding `card` in a live (not ended) slot, None when none does."""
    for inst in reg.instances:
        if any(s.card == card and s.ended_at is None for s in inst.slots):
            return inst.id
    return None


def _newest(instances: list[Instance], board: str, hidden: Iterable[str] = ()) -> int | None:
    """The index of the board's instance with the highest n, None when the board has none or when an unreadable one
    (`hidden`) has a higher n (it cannot take a card: a fresh instance does)."""
    mine = [i for i, inst in enumerate(instances) if inst.board == board]
    k = max(mine, key=lambda i: number(instances[i].id)) if mine else None
    top = max((number(h) for h in hidden if h.startswith(f"tm-{board}-")), default=0)
    return None if k is None or top > number(instances[k].id) else k


def _spawn(instances: list[Instance], board: str, now: datetime, hidden: Iterable[str] = (), capacity: int = CAPACITY) -> Instance:
    n = 1 + max([number(i.id) for i in instances if i.board == board] + [number(h) for h in hidden if h.startswith(f"tm-{board}-")],
                default=0)
    return Instance(id=f"tm-{board}-{n}", board=board, created_at=now, capacity=capacity)


def plan(reg: Registry, cards: Mapping[str, Card], now: datetime,
         hidden: Mapping[str, datetime] | None = None, capacity: int = CAPACITY) -> Plan:
    """One pass over the registry: end the slots of the cards that ended (a card absent from `cards` is left as it is: a read
    that missed it must not free its slot), assign the cards that are armed (Go or not), are not ended and are in no custody (each to an instance of its own board), then retire
    the instances whose slots all ended and that are full or no longer the newest.

    `hidden`: the instances whose file cannot be read ({id: the file's last write}): what they hold is unknown, so the
    registry is the readable ones, and a card in none of them is assigned only when its arming is later than every unreadable
    file's last write (no write of that file can hold it); the others are `orphans`, left unassigned until the file is read
    again. Their ids keep their numbers (a spawn takes the next n), and a newer unreadable instance takes no card: a fresh one
    does. So no card is ever live in two instances once the file is repaired, and no instance goes over its own capacity.
    `capacity`: the slots of an instance spawned by this pass (the others keep theirs)."""
    hidden = dict(hidden or {})
    blind = max(hidden.values(), default=None)
    instances = list(reg.instances)
    released = []
    for k, inst in enumerate(instances):
        slots = list(inst.slots)
        for j, s in enumerate(slots):
            out = cards[s.card].outcome if s.ended_at is None and s.card in cards else None
            if out is not None:
                slots[j] = replace(s, ended_at=now, outcome=out)
                released.append((s.card, inst.id, out))
        instances[k] = replace(inst, slots=tuple(slots))
    assigned, spawned = [], []
    waiting = sorted((c.since, cid) for cid, c in cards.items()
                     if c.since is not None and c.outcome is None and holder(Registry(tuple(instances)), cid) is None)
    orphans = tuple(cid for go, cid in waiting if blind is not None and go <= blind)
    for _, cid in waiting:
        if cid in orphans:
            continue
        board = cards[cid].board
        k = _newest(instances, board, hidden)
        if k is None or instances[k].retired_at is not None or len(instances[k].slots) >= instances[k].capacity:
            instances.append(_spawn(instances, board, now, hidden, capacity))
            spawned.append(instances[-1].id)
            k = len(instances) - 1
        instances[k] = replace(instances[k], slots=instances[k].slots + (Slot(cid, now),))
        assigned.append((cid, instances[k].id))
    retired = []
    for k, inst in enumerate(instances):
        if inst.retired_at is None and all(s.ended_at is not None for s in inst.slots) \
                and (len(inst.slots) >= inst.capacity or k != _newest(instances, inst.board, hidden)):
            instances[k] = replace(inst, retired_at=now)
            retired.append(inst.id)
    return Plan(Registry(tuple(instances)), tuple(assigned), tuple(spawned), tuple(released), tuple(retired), orphans)


class CustodyRefused(Exception):
    """A reassignment refused: the card in no custody, the target unknown, retired, full, or the card's own holder."""


def reassign(reg: Registry, card: str, to: str, now: datetime, capacity: int = CAPACITY) -> Plan:
    """Move `card` from its holder to `to`: "new" (a fresh instance of the holder's board, `capacity` slots) or an instance that
    is not retired and has an unused slot. The old slot ends `reassigned` and still counts toward its instance's capacity."""
    src = holder(reg, card)
    if src is None:
        raise CustodyRefused(f"{card}: in no custody")
    instances = list(reg.instances)
    k = next(i for i, inst in enumerate(instances) if inst.id == src)
    spawned: tuple[str, ...] = ()
    if to == "new":
        instances.append(_spawn(instances, instances[k].board, now, capacity=capacity))
        spawned = (instances[-1].id,)
        d = len(instances) - 1
    else:
        d = next((i for i, inst in enumerate(instances) if inst.id == to), None)
        if d is None:
            raise CustodyRefused(f"{to}: no such instance")
        if d == k:
            raise CustodyRefused(f"{card}: already held by {to}")
        if instances[d].board != instances[k].board:
            raise CustodyRefused(f"{card}: a {instances[k].board} card, {to} is a {instances[d].board} task-master")
        if instances[d].retired_at is not None:
            raise CustodyRefused(f"{to}: retired")
        if len(instances[d].slots) >= instances[d].capacity:
            raise CustodyRefused(f"{to}: its {instances[d].capacity} slots are used")
    instances[k] = replace(instances[k], slots=tuple(replace(s, ended_at=now, outcome="reassigned")
                                                     if s.card == card and s.ended_at is None else s for s in instances[k].slots))
    instances[d] = replace(instances[d], slots=instances[d].slots + (Slot(card, now),))
    return Plan(Registry(tuple(instances)), ((card, instances[d].id),), spawned, ((card, src, "reassigned"),))


def wake_ended(inst: Instance, status: str, now: datetime) -> Instance:
    """The instance after one of its wakes ended `status`: a failure (FAIL_STATUSES) counts one more, `done` resets the count,
    any other status leaves it."""
    if status in FAIL_STATUSES:
        return replace(inst, failures=inst.failures + 1, last_failure_at=now)
    if status == "done":
        return replace(inst, failures=0)
    return inst


def ended_as(status: str, *, over_budget: bool, timed_out: bool) -> str:
    """How a supervisor's wake ended, as its liveness counts it: over-budget (its run went over its cap), timed-out (a stopped
    run the tick stopped after SUP_WAKE_MAX_MIN: its wake file says so), else its record's status."""
    if over_budget:
        return "over-budget"
    return TIMED_OUT if timed_out and status == "stopped" else status


def faults(reg: Registry) -> list[str]:
    """What breaks custody's rules: an instance over its own capacity, a card live twice, a retired instance with a live card,
    an id twice. Empty when the registry is sound."""
    out, seen, where = [], set(), {}
    for inst in reg.instances:
        if len(inst.slots) > inst.capacity:
            out.append(f"{inst.id}: {len(inst.slots)} slots, over {inst.capacity}")
        live = [s.card for s in inst.slots if s.ended_at is None]
        for card in sorted(set(live)):
            if live.count(card) > 1:
                out.append(f"{inst.id}: {card} live in {live.count(card)} slots")
            where.setdefault(card, []).append(inst.id)
        if inst.retired_at is not None:
            out += [f"{inst.id}: retired with {card} live" for card in sorted(set(live))]
        if inst.id in seen:
            out.append(f"{inst.id}: id twice")
        seen.add(inst.id)
    out += [f"{card}: live in {', '.join(ids)}" for card, ids in sorted(where.items()) if len(ids) > 1]
    return out


def facts(journals: Mapping[str, Journal], classes: Iterable[CardClass]) -> dict[str, Card]:
    """The facts of every orchestrated card (its board: the journal's context, '' => self; a context that is no [a-z0-9]+ is skipped): its start (the arming of its journal: it never moves, so a Go changes nothing, and `plan`'s `hidden` test stays sound), and `close` (verdict close) or `landed` (class closed, key landed)."""
    landed = {c.card for c in classes if c.cls == "closed" and c.key == "landed"}
    out = {}
    for cid, j in journals.items():
        if j.mode != "orchestrated":
            continue
        board = j.context or "self"
        if re.fullmatch(r"[a-z0-9]+", board):
            out[cid] = Card(j.armed_at, "close" if j.verdict == "close" else "landed" if cid in landed else None, board)
    return out


def _at(v) -> datetime | None:
    return moment.parse(v) if isinstance(v, str) and v else None


def _iso(d: datetime) -> str:
    return d.astimezone(moment.PARIS).isoformat(timespec="seconds")


def _slot(d) -> Slot | None:
    if not isinstance(d, dict) or not isinstance(d.get("card"), str) or not d["card"]:
        return None
    assigned = _at(d.get("assigned_at"))
    ended = _at(d.get("ended_at"))
    outcome = d.get("outcome")
    if assigned is None or (ended is None) != (outcome is None) or (outcome is not None and outcome not in OUTCOMES):
        return None
    return Slot(d["card"], assigned, ended, outcome)


def of_doc(doc) -> Instance | None:
    """An instance from its file's JSON, None when the document is not one (an id, a board, a creation, well-formed slots)."""
    if not isinstance(doc, dict) or not isinstance(doc.get("id"), str) or not ID.fullmatch(doc["id"]):
        return None
    created = _at(doc.get("created_at"))
    raw = doc.get("slots")
    slots = [_slot(s) for s in raw] if isinstance(raw, list) else [None]
    failures = doc.get("failures", 0)
    cap = doc.get("capacity", CAPACITY)
    if created is None or not isinstance(doc.get("board"), str) or None in slots or not isinstance(failures, int) \
            or type(cap) is not int or cap < 1:
        return None
    return Instance(id=doc["id"], board=doc["board"], created_at=created, slots=tuple(slots), retired_at=_at(doc.get("retired_at")),
                    failures=failures, last_failure_at=_at(doc.get("last_failure_at")), capacity=cap,
                    extra={k: v for k, v in doc.items() if k not in _KNOWN})


def to_doc(inst: Instance) -> dict:
    """The instance as its file's JSON: the absent optional keys left out (`capacity` when it is CAPACITY, as an old file reads),
    `extra`'s keys after the owned ones."""
    doc = {"id": inst.id, "board": inst.board, "created_at": _iso(inst.created_at)}
    if inst.retired_at is not None:
        doc["retired_at"] = _iso(inst.retired_at)
    doc["slots"] = [{"card": s.card, "assigned_at": _iso(s.assigned_at)}
                    | ({"ended_at": _iso(s.ended_at), "outcome": s.outcome} if s.ended_at is not None else {}) for s in inst.slots]
    doc["failures"] = inst.failures
    if inst.last_failure_at is not None:
        doc["last_failure_at"] = _iso(inst.last_failure_at)
    if inst.capacity != CAPACITY:
        doc["capacity"] = inst.capacity
    return doc | dict(inst.extra)
