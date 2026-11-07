"""watch: the rules of the console's background rounds, from instants.

Pure: no clock. The caller gives `now` (epoch seconds).

  due(now, last)                    which tasks to start at `now`, `last` = when each was last started
  mode_of(value)                    `off` (default, and any unknown value) or `auto`
"""
from __future__ import annotations

# The periods: gh 120 s; summaries right after a GitHub read (less than 60 s), at most every 60 s; quota 300 s;
# gates 600 s; remote access every turn.
PERIODS = {"gh": 120.0, "summaries": 60.0, "pace": 300.0, "gates": 600.0}
SUMMARY_AFTER_GH_S = 60.0
EVERY_TURN = ("remote",)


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
