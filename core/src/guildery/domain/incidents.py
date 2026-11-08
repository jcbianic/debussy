"""incidents: the incident.* events of the global log (memory/log/events/<day>.jsonl) read as one shape (SUP-2, design § 6), pure.

An incident is a plain entry describing what happened, written once when its episode closed: no lifecycle, no state
machine. The Board Master and the weekly retro read them later. Three generations live in the same log:

  v2       incident.card / incident.board with `v: 2`: {episode, board, card, cause, detail, step, since, until, duration_s,
           detected_by, remedies [{at, by, act, run}], outcome}
  v1       incident.card with no `v` (ProposalFlow._incident, a stalled card restarted): {card, step, since, wait_s, by,
           unblocked, message} -> cause `stall-restart`, detected_by = by, remedies [{by, act: unblocked}], duration = wait_s,
           outcome None
  board    incident.board with no `v` nor `board`, as the tick and Supervision log them ({cause, instance|family, ...}):
           read as v2 on this board ("self"), the instance or family as its detail
  core     incident.core of the gateway (a slow request): {method, path, ms, count} -> cause `core-slow`, duration = ms / 1000

  A `tm-reported` incident is written by a task-master's verb (`supervise incident`): a blockage it saw that no rule of the tick
  names; v2, its text the `detail`, `detected_by` the instance, no remedies, no outcome, since = until = the instant it was said.

  normalize(event) -> Incident | None   None for any other kind, or a cause outside CAUSES
  dedup(incidents)                      one per `episode` (a tick that crashed between its write and its state replays it)
  aggregate(events, since, until, board=None)
                                        {n, by_cause: {cause: Bucket}, by_step: {step: Bucket}}, Bucket = {n, p50_s, p90_s,
                                        remedied_pct, outcomes {outcome|"none": n}, top_cards [[card, n], ...] (3 at most)};
                                        percentiles by nearest rank over the known durations (None when there is none)
"""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from . import moment

KINDS = ("incident.card", "incident.board", "incident.core")
CARD_CAUSES = ("run-silent", "run-crashed", "run-ended-early", "restarts-spent", "blocked", "budget-run", "budget-card", "held",
               "land-stuck", "director-wait", "tm-reported")   # land-stuck: old records only (the class is gone with bin/land)
BOARD_CAUSES = ("supervisor-failed", "supervisor-capped", "custody-orphan")
CORE_CAUSES = ("core-slow",)
LEGACY_CAUSES = ("stall-restart",)   # a v1 incident.card: a stalled card restarted by the tick or the Director
CAUSES = CARD_CAUSES + BOARD_CAUSES + CORE_CAUSES + LEGACY_CAUSES
OUTCOMES = ("moved", "cleared", "director-acted", "closed", "superseded")
TOP_CARDS = 3


@dataclass(frozen=True)
class Incident:
    kind: str
    cause: str
    at: datetime | None                 # the event's `ts`: when it was written (the episode's close)
    v: int = 2
    episode: str = ""
    board: str = ""
    card: str = ""
    step: str = ""
    detail: str = ""
    since: datetime | None = None
    until: datetime | None = None
    duration_s: float | None = None
    detected_by: str = ""
    remedies: tuple = ()
    outcome: str | None = None


def _num(v) -> float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _str(v) -> str:
    return v if isinstance(v, str) else ""


def _when(v) -> datetime | None:
    return moment.parse(v) if isinstance(v, str) and v else None


def normalize(event) -> Incident | None:
    """The event as an Incident, or None when it is no incident (another kind, a cause outside CAUSES, not a dict)."""
    if not isinstance(event, dict) or event.get("kind") not in KINDS:
        return None
    kind, at = event["kind"], _when(event.get("ts"))
    if kind == "incident.core" and "cause" not in event:
        ms = _num(event.get("ms"))
        return Incident(kind, "core-slow", at, v=1, detail=f"{_str(event.get('method'))} {_str(event.get('path'))}".strip(),
                        duration_s=ms / 1000 if ms is not None else None)
    if event.get("v") is None and kind == "incident.card":
        by = _str(event.get("by"))
        return Incident(kind, "stall-restart", at, v=1, board="self", card=_str(event.get("card")), step=_str(event.get("step")),
                        since=_when(event.get("since")), until=at, duration_s=_num(event.get("wait_s")), detected_by=by,
                        remedies=({"by": by, "act": _str(event.get("unblocked"))},))
    cause = event.get("cause")
    if cause not in CAUSES:
        return None
    remedies = event.get("remedies")
    outcome = event.get("outcome")
    return Incident(kind, cause, at, v=int(_num(event.get("v")) or 2), episode=_str(event.get("episode")),
                    board=_str(event.get("board")) or "self", card=_str(event.get("card")), step=_str(event.get("step")),
                    detail=_str(event.get("detail")) or _str(event.get("instance")) or _str(event.get("family")),
                    since=_when(event.get("since")), until=_when(event.get("until")), duration_s=_num(event.get("duration_s")),
                    detected_by=_str(event.get("detected_by")),
                    remedies=tuple(r for r in remedies if isinstance(r, dict)) if isinstance(remedies, list) else (),
                    outcome=outcome if outcome in OUTCOMES else None)


def dedup(found: Iterable[Incident]) -> list[Incident]:
    """The incidents in their order, the second and later of one `episode` left out (an entry with no episode is kept)."""
    seen: set[str] = set()
    out = []
    for i in found:
        if i.episode:
            if i.episode in seen:
                continue
            seen.add(i.episode)
        out.append(i)
    return out


def _rank(values: list[float], q: float):
    """The nearest-rank percentile `q` (0 to 1) of sorted `values`; None when empty."""
    if not values:
        return None
    return values[max(0, math.ceil(q * len(values)) - 1)]


def _bucket(group: list[Incident]) -> dict:
    durations = sorted(i.duration_s for i in group if i.duration_s is not None)
    cards = Counter(i.card for i in group if i.card)
    return {"n": len(group), "p50_s": _rank(durations, 0.5), "p90_s": _rank(durations, 0.9),
            "remedied_pct": round(100 * sum(1 for i in group if i.remedies) / len(group)),
            "outcomes": dict(sorted(Counter(i.outcome or "none" for i in group).items())),
            "top_cards": [[c, n] for c, n in sorted(cards.items(), key=lambda x: (-x[1], x[0]))[:TOP_CARDS]]}


def _by(found: list[Incident], key) -> dict:
    groups: dict[str, list[Incident]] = {}
    for i in found:
        groups.setdefault(key(i), []).append(i)
    return {k: _bucket(v) for k, v in sorted(groups.items())}


def aggregate(events: Iterable, since: datetime, until: datetime, board: str | None = None) -> dict:
    """The incidents among `events` (raw event dicts or Incidents) written in [since, until], deduplicated, of `board` when
    given: their count, and per cause and per step (an incident with no step under "")."""
    found = [e if isinstance(e, Incident) else normalize(e) for e in events]
    found = dedup(i for i in found if i is not None and i.at is not None and since <= i.at <= until
                  and (board is None or i.board == board))
    return {"n": len(found), "by_cause": _by(found, lambda i: i.cause), "by_step": _by(found, lambda i: i.step)}
