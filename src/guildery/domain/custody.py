"""custody: which task-master instance holds which orchestrated card (SUP-8, design § 7), pure.

A task-master instance `tm-<board>-<n>` has CAPACITY slots for its lifetime: a slot is taken when a card is assigned and
ended (never removed, never refilled) when the card ends. No I/O, no clock: the caller passes the registry, the cards' facts
and `now`.

  plan(reg, cards, now)   one pass: cards from their Go on, oldest Go first, to the newest instance of the board with an unused
                          slot, else a new instance (n = 1 + the highest n ever, retired ones included)
  holder(reg, card)       the instance with a live slot for the card, None when the card is in no custody
  facts(journals, classes) the cards' facts: their Go (Journal.go_at) and their end (verdict close, or the class closed/landed)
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
ID = re.compile(r"tm-([a-z0-9]+)-([1-9][0-9]*)")
_KNOWN = ("id", "board", "created_at", "retired_at", "slots", "failures", "last_failure_at")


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
    extra: Mapping = field(default_factory=dict, hash=False)   # the file's keys this module does not own


@dataclass(frozen=True)
class Registry:
    instances: tuple[Instance, ...] = ()


@dataclass(frozen=True)
class Card:
    """What custody needs of a card: its Go (None: never given, no custody) and its end (landed | close, None while live)."""
    go_at: datetime | None
    outcome: str | None


@dataclass(frozen=True)
class Plan:
    """The registry after a pass and what changed: (card, instance) assigned, instances spawned, (card, instance, outcome)
    released, instances retired."""
    registry: Registry
    assigned: tuple[tuple[str, str], ...] = ()
    spawned: tuple[str, ...] = ()
    released: tuple[tuple[str, str, str], ...] = ()
    retired: tuple[str, ...] = ()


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


def _newest(instances: list[Instance], board: str) -> int | None:
    """The index of the board's instance with the highest n, None when the board has none."""
    mine = [i for i, inst in enumerate(instances) if inst.board == board]
    return max(mine, key=lambda i: number(instances[i].id)) if mine else None


def _spawn(instances: list[Instance], board: str, now: datetime) -> Instance:
    n = 1 + max((number(i.id) for i in instances if i.board == board), default=0)
    return Instance(id=f"tm-{board}-{n}", board=board, created_at=now)


def plan(reg: Registry, cards: Mapping[str, Card], now: datetime, board: str = "self") -> Plan:
    """One pass over the registry: assign the cards that have a Go, are not ended and are in no custody."""
    instances = list(reg.instances)
    assigned, spawned = [], []
    waiting = sorted((c.go_at, cid) for cid, c in cards.items()
                     if c.go_at is not None and c.outcome is None and holder(Registry(tuple(instances)), cid) is None)
    for _, cid in waiting:
        k = _newest(instances, board)
        if k is None or instances[k].retired_at is not None or len(instances[k].slots) >= CAPACITY:
            instances.append(_spawn(instances, board, now))
            spawned.append(instances[-1].id)
            k = len(instances) - 1
        instances[k] = replace(instances[k], slots=instances[k].slots + (Slot(cid, now),))
        assigned.append((cid, instances[k].id))
    return Plan(Registry(tuple(instances)), tuple(assigned), tuple(spawned))


def facts(journals: Mapping[str, Journal], classes: Iterable[CardClass]) -> dict[str, Card]:
    """The facts of every orchestrated card: its last Go, and `close` (verdict close) or `landed` (class closed, key landed)."""
    landed = {c.card for c in classes if c.cls == "closed" and c.key == "landed"}
    out = {}
    for cid, j in journals.items():
        if j.mode != "orchestrated":
            continue
        out[cid] = Card(j.go_at, "close" if j.verdict == "close" else "landed" if cid in landed else None)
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
    if created is None or not isinstance(doc.get("board"), str) or None in slots or not isinstance(failures, int):
        return None
    return Instance(id=doc["id"], board=doc["board"], created_at=created, slots=tuple(slots), retired_at=_at(doc.get("retired_at")),
                    failures=failures, last_failure_at=_at(doc.get("last_failure_at")),
                    extra={k: v for k, v in doc.items() if k not in _KNOWN})


def to_doc(inst: Instance) -> dict:
    """The instance as its file's JSON: the absent optional keys left out, `extra`'s keys after the owned ones."""
    doc = {"id": inst.id, "board": inst.board, "created_at": _iso(inst.created_at)}
    if inst.retired_at is not None:
        doc["retired_at"] = _iso(inst.retired_at)
    doc["slots"] = [{"card": s.card, "assigned_at": _iso(s.assigned_at)}
                    | ({"ended_at": _iso(s.ended_at), "outcome": s.outcome} if s.ended_at is not None else {}) for s in inst.slots]
    doc["failures"] = inst.failures
    if inst.last_failure_at is not None:
        doc["last_failure_at"] = _iso(inst.last_failure_at)
    return doc | dict(inst.extra)
