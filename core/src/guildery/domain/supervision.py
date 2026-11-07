"""supervision: the deterministic class of a live orchestrated card (SUP-1, design § 3, § 5.1-5.2), pure.

The tick sees, an LLM judges: what a card is doing is one class among CLASSES, computed from signals the service gathers
(file mtimes, one transcript tail, the engine and land state, the Director's presence), never from a journal line's time.
No I/O, no clock: the caller passes the signals and `now`.

  classify(sig, th, now) -> CardClass   the first row of the ladder that matches (CLASSES, in that order)
  needs_judgment(c, flagged)            whether the class wakes a task-master (JUDGMENT; director-overdue once per ask)
  digest(classes, inbox)                sha256 of the sorted (card, class, key) and inbox ids: no time enters it, so two
                                        ticks with the same digest mean « nothing changed »
  in_flight(lines, live)                the newest tool call of a transcript tail with no result yet, an Agent/Task call
                                        whose sub-agent is live (its tool_use id in `live`) not counted: it is no leaf
  wait_of(entries)                      when the Director's oldest open item (frame, question, validation) opened, and its id
                                        (the director classes' key is `<id>@<when it opened>`: one per ask, a reframe's too)

The ladder (design § 3, plus `stopped`, a deliberate stop that must not wake a supervisor):
  closed            verdict close, or landed
  budget            the tick said the budget (a run over its cap, the card over CARD_BUDGET_USD)
  blocked           the journal's last work line is `blocked`
  restarts-spent    the tick would resume the last run (failed, lost, done while nothing is awaited) but its
                    AUTO_TRIES are spent
  stopped           the last run was stopped and the journal waits for nothing
  run-silent        a run going whose files moved `silent_s` ago or more, with no tool in flight or one for `tool_s`
  land-stuck        ready, a land refusal that is not retrying (1, or 3 under LAND_RETRIES tries) unchanged for `land_s`;
                    refusal 4 (the home's changes conflict: the Director's) at once
  director-overdue  awaiting the Director for `wait_s` while he was active at the console after the ask
  awaiting-director awaiting the Director
  held              the last start or resume was refused by the limits (held_since, SUP-2)
  landing           ready
  later             verdict later
  restarting        no run going: the tick starts or resumes one
  moving            a run going with recent activity
AUTO_TRIES and LAND_RETRIES are the tick's: _tick_cards.CARD_AUTO_TRIES and _tick_land.LAND_RETRIES read them (a test pins
them). FAILURES is the supervisors' (taskmaster_wake.FAILURES, boardmaster_wake.FAILURES, supervision_board.down).
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from . import moment
from .card_log import Journal, entry_faults

CLASSES = ("closed", "budget", "blocked", "restarts-spent", "stopped", "run-silent", "land-stuck", "director-overdue",
           "awaiting-director", "held", "landing", "later", "restarting", "moving")
JUDGMENT = ("budget", "blocked", "restarts-spent", "run-silent", "land-stuck", "director-overdue")
AUTO_TRIES = 2       # _tick_cards.CARD_AUTO_TRIES: resumes of a card's run before the tick gives up
LAND_DIRECTOR = 4    # bin/land exit 4: the home's uncommitted changes conflict with the branch (the Director's to settle)
LAND_RETRIES = 2     # _tick_land.LAND_RETRIES: extra bin/land runs of a branch refused 3 at the same head
FAILURES = 2         # consecutive failed wakes that hold a supervisor (a task-master or the Board Master) for the backoff
_AGENT_TOOLS = ("Agent", "Task")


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
    budget_run: bool = False            # the budget said is the last run's own cap (else the card's cumulated cost)
    landed: bool = False
    land_refusal: tuple[int, int] | None = None
    land_since: datetime | None = None
    wait_since: datetime | None = None
    wait_item: str = ""
    director_active: bool = False
    held_since: datetime | None = None
    held_why: str = ""                  # the limits' cause of the refusal held since held_since (PAUSE, POOL, five-hour...)
    blocked_at: datetime | None = None


@dataclass(frozen=True)
class CardClass:
    """One card's class, the item that identifies its episode (`key`), since when, and whether it needs an LLM's judgment."""
    card: str
    cls: str
    key: str
    since: datetime | None
    judgment: bool


def _age(since: datetime | None, now: datetime) -> float:
    return (now - since).total_seconds() if since else -1.0


def _silent(sig: Signals, th: Thresholds, now: datetime) -> bool:
    at = sig.activity_at or sig.run_started_at
    if sig.run_status != "running" or at is None or _age(at, now) < th.silent_s:
        return False
    return sig.in_flight is None or _age(sig.in_flight.since, now) >= th.tool_s


def _stuck(sig: Signals, th: Thresholds, now: datetime) -> bool:
    if not sig.journal.ready or sig.land_refusal is None or sig.land_since is None:
        return False
    code, tries = sig.land_refusal
    if code == LAND_DIRECTOR:   # bin/land says « tell the Director »: nothing the tick or a session can retry, no age to wait
        return True
    retrying = code == 1 or (code == 3 and tries < LAND_RETRIES)
    return not retrying and _age(sig.land_since, now) >= th.land_s


def _stamp(at: datetime | None) -> str:
    return moment.z(at) if at else ""


def _class(sig: Signals, cls: str, key: str, since: datetime | None) -> CardClass:
    return CardClass(sig.card, cls, key, since, cls in JUDGMENT)


def classify(sig: Signals, th: Thresholds, now: datetime) -> CardClass:
    """The card's class: the first row of the ladder (CLASSES' order) that matches."""
    j = sig.journal
    waits = bool(j.awaiting or j.ready or j.blocked or j.verdict == "later")
    going = sig.run_status == "running"
    if j.verdict == "close" or sig.landed:
        return _class(sig, "closed", "landed" if sig.landed else "close", j.verdict_at if j.verdict == "close" else None)
    if sig.budget_said:
        return _class(sig, "budget", sig.run_id, sig.run_started_at)
    if j.blocked:
        return _class(sig, "blocked", _stamp(sig.blocked_at) or j.blocked[:80], sig.blocked_at)
    resumable = sig.run_status in ("failed", "lost") or (sig.run_status == "done" and not waits)
    if resumable and sig.respawns >= AUTO_TRIES:
        return _class(sig, "restarts-spent", sig.run_id, sig.run_started_at)
    if sig.run_status == "stopped" and not waits:
        return _class(sig, "stopped", sig.run_id, sig.run_started_at)
    if _silent(sig, th, now):
        return _class(sig, "run-silent", sig.run_id, sig.activity_at or sig.run_started_at)
    if _stuck(sig, th, now):
        return _class(sig, "land-stuck", f"{sig.land_refusal[0]}@{_stamp(sig.land_since)}", sig.land_since)
    if j.awaiting == "director":
        overdue = sig.wait_since is not None and _age(sig.wait_since, now) >= th.wait_s and sig.director_active
        # The key is the item and when it opened: a reframe's new `verdict` (or a question id reused) is a new ask.
        key = f"{sig.wait_item}@{_stamp(sig.wait_since)}" if sig.wait_since else sig.wait_item
        return _class(sig, "director-overdue" if overdue else "awaiting-director", key, sig.wait_since)
    if sig.held_since is not None:
        return _class(sig, "held", _stamp(sig.held_since), sig.held_since)
    if j.ready:
        return _class(sig, "landing", _stamp(j.built_at), j.built_at)
    if j.verdict == "later":
        return _class(sig, "later", "later", j.verdict_at)
    if not going:
        return _class(sig, "restarting", sig.run_id, None)
    return _class(sig, "moving", sig.run_id, sig.run_started_at)


def same_key(stored: str, key: str) -> bool:
    """Whether a persisted class key names the same thing as `key`: equal, or a bare item written before the director classes'
    key carried its stamp (`<item>` then, `<item>@<when it opened>` now: review 1 X2), the same item."""
    return stored == key or ("@" not in stored and "@" in key and key.split("@", 1)[0] == stored)


def needs_judgment(c: CardClass, flagged: Iterable[str] = ()) -> bool:
    """Whether the class wakes a task-master: a JUDGMENT class; director-overdue once per ask (its key not yet `flagged`)."""
    if c.cls == "director-overdue" and any(same_key(f, c.key) for f in flagged):
        return False
    return c.cls in JUDGMENT


def digest(classes: Iterable[CardClass], inbox: Iterable[str] = ()) -> str:
    """sha256 of the sorted (card, class, key) and the sorted inbox ids: order-independent, no timestamp in it."""
    rows = sorted([c.card, c.cls, c.key] for c in classes)
    return hashlib.sha256(json.dumps({"cards": rows, "inbox": sorted(inbox)}).encode()).hexdigest()


def _event(line) -> dict | None:
    if isinstance(line, dict):
        return line
    try:
        e = json.loads(line)
    except (TypeError, ValueError):
        return None
    return e if isinstance(e, dict) else None


def _blocks(e: dict) -> list:
    m = e.get("message")
    c = m.get("content") if isinstance(m, dict) else None
    return [b for b in c if isinstance(b, dict)] if isinstance(c, list) else []


def in_flight(lines: Iterable, live: Iterable[str] = ()) -> InFlight | None:
    """The newest tool call of `lines` (a transcript's JSONL lines, or their objects) with no tool_result among them. An
    Agent/Task call whose id is in `live` (its sub-agent still runs) is not a leaf: its sub-agent's own calls are."""
    live = set(live)
    calls: dict[str, InFlight] = {}
    for line in lines:
        e = _event(line)
        if e is None:
            continue
        for b in _blocks(e):
            if b.get("type") == "tool_use" and b.get("id"):
                at = moment.parse(e.get("timestamp")) if e.get("timestamp") else None
                if at is not None:
                    calls[str(b["id"])] = InFlight(str(b.get("name") or ""), at, str(b["id"]))
            elif b.get("type") == "tool_result" and b.get("tool_use_id"):
                calls.pop(str(b["tool_use_id"]), None)
    open_ = [c for c in calls.values() if not (c.name in _AGENT_TOOLS and c.tool_use_id in live)]
    return max(open_, key=lambda c: c.since, default=None)


def wait_of(entries: Iterable[dict]) -> tuple[datetime | None, str]:
    """When the Director's oldest open item opened (the `at` of its frame, ask or validate line) and its id: `verdict` for
    a frame's verdict, the question id otherwise; (None, "") when nothing waits. The same items as card_log.fold's."""
    verdict: datetime | None = None
    frame_qs: dict[str, datetime] = {}
    asks: dict[str, datetime] = {}
    validating: tuple[datetime, str] | None = None
    for e in entries:
        if entry_faults(e):
            continue
        at, kind = moment.parse(e["at"]), e["kind"]
        if kind == "frame":
            verdict, frame_qs = at, {q: at for q in e["questions"]}
        elif kind == "ask":
            if e["validate"]:
                validating = validating or (at, e["id"])
            else:
                asks.setdefault(e["id"], at)
        elif kind == "answer":
            v, q = e.get("verdict"), e.get("question")
            if q is not None:
                frame_qs.pop(q, None)
                asks.pop(q, None)
            if v in ("go", "reframe", "close"):
                verdict, frame_qs = None, {}
            elif v in ("validate", "refuse"):
                validating = None
    items = [(verdict, "verdict")] if verdict else []
    items += [(t, q) for q, t in frame_qs.items()] + [(t, q) for q, t in asks.items()]
    if validating:
        items.append(validating)
    if not items:
        return None, ""
    return min(items, key=lambda x: x[0])
