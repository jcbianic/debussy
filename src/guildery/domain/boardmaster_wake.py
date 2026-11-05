"""boardmaster_wake: whether the tick wakes the Board Master this pass, and the brief it hands it (SUP-13, design § 11, § 12), pure.

The tick sees, an LLM judges: the Board Master is woken about hourly when the board changed, at once when its inbox holds a
message (a task-master's escalate, the tick's supervisor-failed, the Director). No I/O, no clock: the caller passes its state
(runtime/supervision/boardmaster.json, the tick its only writer), this pass's digest and `now`.

  decide(state, digest, inbox, *, active, running, failures, last_failure_at, now, every_s, backoff_s, what) -> Decision
      first row that matches wins (SUP_BM off is the caller's: no decision at all):
      a wake of the Board Master still running            skip, nothing saved (whoever started it)
      2 failures in a row, the last within backoff        held "failed" (then one try once the backoff is over)
      no live card, no incident in 24 h (`active` False),  nothing
        and no inbox
      the inbox holds n messages                          wake, reason `urgent: inbox (n)`, the interval ignored
      1 failure and the digest is not the committed one   wake, reason `retry`
      the digest is the committed one                     nothing
      the last opened wake is younger than `every_s`      nothing, nothing saved (tried again next pass)
      otherwise                                           wake, reason `changed: <what>`
  A wake's digest is what to commit once it ends done (or stopped): until then it is pending, and a failed, lost or
  over-budget wake leaves the committed one, so the same change is tried again.

  board_digest(rows, last_episode, registry_rows, inbox, held=()) -> str   sha256 of: the sorted (card, class) of the live
      cards, keys left out (a new run of a moving card is no change); the newest closed episode's id; the task-masters'
      registry (id, live slots, failures, retired); the cards held SUP_HELD_MIN or more; the inbox's file names.
  headline(rows) -> str   what changed, for the reason: `2 live, judgment: d14 blocked`.
  state_of(doc) -> State   the committed digest and the last opened wake's instant; anything malformed reads as nothing.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime

from . import moment
from .supervision import JUDGMENT

FAILURES = 2          # consecutive failed wakes that hold the Board Master for the backoff (and raise incident.board once)


@dataclass(frozen=True)
class State:
    """What the Board Master last judged (the committed digest) and when its last wake was opened (`at`)."""
    digest: str = ""
    at: datetime | None = None


@dataclass(frozen=True)
class Decision:
    """`wake`: open a session (`reason` says why, `digest` what it commits once it ends done); `held`: why it is held."""
    wake: bool = False
    reason: str = ""
    held: str = ""
    digest: str = ""


def state_of(doc) -> State:
    """The State of runtime/supervision/boardmaster.json ({digest, at, ...}); a malformed field reads as empty."""
    doc = doc if isinstance(doc, Mapping) else {}
    digest = doc.get("digest") if isinstance(doc.get("digest"), str) else ""
    at = moment.parse(doc["at"]) if isinstance(doc.get("at"), str) else None
    return State(digest, at)


def board_digest(rows: Iterable[tuple[str, str]], last_episode: str, registry_rows: Iterable[tuple[str, int, int, bool]],
                 inbox: Iterable[str], held: Iterable[str] = ()) -> str:
    """sha256 of what the Board Master watches (the module's doc): order-independent, no timestamp, no class key in it."""
    doc = {"cards": sorted([str(c), str(k)] for c, k in rows), "episode": last_episode or "",
           "registry": sorted([str(i), int(n), int(f), bool(r)] for i, n, f, r in registry_rows),
           "held": sorted(set(held)), "inbox": sorted(inbox)}
    return hashlib.sha256(json.dumps(doc).encode()).hexdigest()


def headline(rows: Iterable[tuple[str, str]]) -> str:
    """`<n> live`, then the cards in a judgment class: `2 live, judgment: d14 blocked, d16 director-overdue`."""
    rows = sorted(rows)
    judged = [f"{c} {k}" for c, k in rows if k in JUDGMENT]
    return f"{len(rows)} live" + (f", judgment: {', '.join(judged)}" if judged else "")


def decide(state: State, digest: str, inbox: list[str], *, active: bool, running: bool, failures: int,
           last_failure_at: datetime | None, now: datetime, every_s: float, backoff_s: float, what: str = "") -> Decision:
    """This pass's decision for the Board Master (the table of the module's doc)."""
    if running:
        return Decision()
    if failures >= FAILURES and last_failure_at is not None and (now - last_failure_at).total_seconds() < backoff_s:
        return Decision(held="failed")
    if not active and not inbox:
        return Decision()
    if inbox:
        return Decision(wake=True, reason=f"urgent: inbox ({len(inbox)})", digest=digest)
    if failures == 1 and digest != state.digest:
        return Decision(wake=True, reason="retry", digest=digest)
    if digest == state.digest:
        return Decision()
    if state.at is not None and (now - state.at).total_seconds() < every_s:
        return Decision()
    return Decision(wake=True, reason=f"changed: {what}" if what else "changed", digest=digest)
