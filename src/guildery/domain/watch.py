"""watch: the rules of the console's background rounds (what `watcher()` of bin/console decided), from instants.

Pure: no clock, no probe. The caller gives `now` (epoch seconds) and, when `reading_due` says so, what it saw.

  due(now, last)                    which tasks to start at `now`, `last` = when each was last started
  Hand, reading_due, hand_after     who holds the hand over the console's state: the v1 console, the gateway, or nobody (`off`),
                                    and what a reading of the v1 changes (never two writers: a doubt is « the v1 runs »)
  v1_up(code)                       what the exit code of `svc is-active` says
  mode_of(value)                    `off` (default, and any unknown value) or `auto`
"""
from __future__ import annotations

from dataclasses import dataclass, replace

# The periods of watcher() (bin/console): gh 120 s; summaries right after a GitHub read (less than 60 s), at most every 60 s; quota 300 s;
# gates 600 s; remote access every turn.
PERIODS = {"gh": 120.0, "summaries": 60.0, "pace": 300.0, "gates": 600.0}
SUMMARY_AFTER_GH_S = 60.0
EVERY_TURN = ("remote",)
OWNER_TTL_S = 10.0       # how old a reading « does the v1 run? » may be
TAKEOVER_READINGS = 2    # successive readings of an inactive v1 before taking the hand


def mode_of(value: str | None) -> str:
    """`auto` when GATEWAY_LOOPS says so, else `off`."""
    return "auto" if (value or "off").strip().lower() == "auto" else "off"


def due(now: float, last: dict[str, float]) -> set[str]:
    """The tasks to start at `now` (a task never started is due). Summaries follow a GitHub read, the one started in this same turn included."""
    out = set(EVERY_TURN)
    if now - last.get("gh", 0.0) > PERIODS["gh"]:
        out.add("gh")
    last_gh = now if "gh" in out else last.get("gh", 0.0)
    if now - last_gh < SUMMARY_AFTER_GH_S and now - last.get("summaries", 0.0) > PERIODS["summaries"]:
        out.add("summaries")
    if now - last.get("pace", 0.0) > PERIODS["pace"]:
        out.add("pace")
    if now - last.get("gates", 0.0) > PERIODS["gates"]:
        out.add("gates")
    return out


@dataclass(frozen=True)
class Hand:
    """Who holds the hand: `off` (nothing runs), `v1` (until a reading says otherwise) or `gateway`; `quiet` = successive readings of an
    inactive v1, `checked` = when the last reading was taken."""
    owner: str = "v1"
    quiet: int = 0
    checked: float = float("-inf")


def v1_up(code: int) -> bool:
    """`svc is-active --quiet`: 0 active, 3 inactive; any other code (2 usage, 127 not found…) is a doubt, so « the v1 runs »."""
    return code != 3


def reading_due(hand: Hand, now: float, ttl: float = OWNER_TTL_S) -> bool:
    return now - hand.checked >= ttl


def hand_after(hand: Hand, now: float, mode: str, v1_runs: bool | None) -> Hand:
    """The hand after a turn at `now`. `v1_runs`: what the reading taken in this turn said, None when none was taken (only in `auto`, and
    when `reading_due`). `off` drops the hand; a running v1 takes it back at once; the gateway takes it after `TAKEOVER_READINGS` readings in a row
    of an inactive v1; passing from `off` to `auto`, the v1 holds it until the first reading."""
    if mode == "off":
        return replace(hand, owner="off")
    if v1_runs is None:
        return replace(hand, owner="v1") if hand.owner == "off" else hand
    quiet = 0 if v1_runs else hand.quiet + 1
    owner = "v1" if v1_runs else ("gateway" if quiet >= TAKEOVER_READINGS else hand.owner)
    return Hand(owner, quiet, now)
