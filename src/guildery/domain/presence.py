"""presence: whether the Director is at the console, from the console v2's beats (SUP-4, decision D7, OQ-7 « minimal »).

Pure: it is given the instants and the documents, it never reads the clock nor a file.

The console sends a beat about every minute while its page is visible AND an input happened in the last 120 s
(`{route, active: true}`), and one `{active: false}` when the page is hidden. Nothing else: no text, no labels,
no coordinates. The gateway keeps the last state in runtime/presence.json and logs one `presence.span` event when
a span closes:

  beat(prev, now, active, route, device, gap_s)  -> (state, closed span or None)
      An active beat more than `gap_s` after the previous active one closes the span that beat ended
      ([span_start, last_active_at]) and opens a new one; an inactive beat closes the live span at once.
      A span is closed once: after an inactive beat there is no live span left to close.
  active_now(now, presence, ttl_s)               an active beat less than `ttl_s` ago, its span still open
  director_active(now, presence, since, spans)   at least `min_active_s` of presence between `since` and `now`
                                                 (the live span and the closed `spans`, their union), SUP-5's
                                                 « active ≥ 2 min after the ask » (OQ-6)
  spans_of(events)                               the closed spans of the event log's `presence.span` lines

A span runs from its first beat to its last one: a lone beat is a span of 0 minutes, so the count is conservative.
Instants are written in UTC « Z » (`moment.z`), like the console contract.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable

from guildery.domain.moment import parse, z

GAP_S = 300          # no active beat for 5 min ends a span (PRESENCE_GAP_S in guildery.conf)
ACTIVE_TTL_S = 180   # an active beat this recent: the Director is there now (3 missed beats)
MIN_ACTIVE_S = 120   # « active after the ask »: 2 min of presence after it (OQ-6)
SPAN_EVENT = "presence.span"


def _at(state: dict | None, key: str) -> datetime | None:
    return parse(state.get(key)) if isinstance(state, dict) and state.get(key) else None


def _span(start: datetime, end: datetime, device: str) -> dict:
    return {"start": z(start), "end": z(end), "minutes": round((end - start).total_seconds() / 60, 1), "device": device}


def beat(prev: dict | None, now: datetime, *, active: bool, route: str, device: str = "",
         gap_s: float = GAP_S) -> tuple[dict, dict | None]:
    """The presence state after one beat at `now`, and the span it closed (None when none)."""
    start, last = _at(prev, "span_start"), _at(prev, "last_active_at")
    was = prev.get("device", "") if isinstance(prev, dict) else ""
    live = start is not None and last is not None and start <= last
    closed = None
    if active:
        if live and (now - last).total_seconds() > gap_s:
            closed, live = _span(start, last, was), False
        if not live:
            start = now
        last = now
    elif live:
        closed, start = _span(start, last, was), None
    else:
        start = None
    state = {"span_start": z(start) if start else None, "last_active_at": z(last) if last else None,
             "last_seen_at": z(now), "route": route, "device": device if active else (was or device)}
    return state, closed


def active_now(now: datetime, presence: dict | None, ttl_s: float = ACTIVE_TTL_S) -> bool:
    """An active beat less than `ttl_s` ago whose span is still open."""
    last = _at(presence, "last_active_at")
    return _at(presence, "span_start") is not None and last is not None and timedelta(0) <= now - last <= timedelta(seconds=ttl_s)


def spans_of(events: Iterable[dict]) -> list[dict]:
    """{start, end} of each `presence.span` line of the event log."""
    return [{"start": e.get("start"), "end": e.get("end")} for e in events if isinstance(e, dict) and e.get("kind") == SPAN_EVENT]


def director_active(now: datetime, presence: dict | None, since: datetime, spans: Iterable[dict] = (),
                    min_active_s: float = MIN_ACTIVE_S) -> bool:
    """At least `min_active_s` seconds of presence between `since` and `now`: the closed `spans` and the live span of
    `presence`, clipped to [since, now], their overlaps counted once. An absent Director is never active."""
    intervals = []
    for s in [*spans, presence]:
        a, b = (_at(s, "start"), _at(s, "end")) if s is not presence else (_at(s, "span_start"), _at(s, "last_active_at"))
        if a is None or b is None:
            continue
        a, b = max(a, since), min(b, now)
        if a < b:
            intervals.append((a, b))
    total, reach = 0.0, None
    for a, b in sorted(intervals):
        if reach is not None and a < reach:
            a = reach
        if a < b:
            total += (b - a).total_seconds()
            reach = b
    return total >= min_active_s
