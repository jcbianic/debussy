"""supervision_board: the rules of the console's Supervision panel (SUP-12, design § 8.6, § 10, § 11), pure.

  mode(word)                      SUP_WAKE (or SUP_BM) as the tick reads it: off (default, and any unknown word), dry or on
  down(failures)                  a supervisor is down from its taskmaster_wake.FAILURES-th failed wake in a row
  board_master_state(prompt=…, failures=…, running=…, mode=…)
                                  absent (no operating/prompts/boardmaster.md: its role prompt is missing), off (SUP_BM `mode`
                                  off: nobody wakes it; a wake running still shows), down, running, idle
  excerpt(text, limit)            the text's start, cut at a word and marked « … » when longer
  thread(messages, replies)       a supervisor's exchanges oldest first: the inbox messages (pending or read) and its replies
  last_note(lines)                a card journal's newest `note` line signed by a task-master: {at, topic, by, text}, None if none
"""
from __future__ import annotations

from collections.abc import Iterable

from . import moment
from .taskmaster_wake import FAILURES

MODES = ("off", "dry", "on")
EXCERPT = 400
THREAD_MAX = 30   # the newest exchanges kept, per supervisor


def mode(word: str | None) -> str:
    w = (word or "").strip()
    return w if w in MODES else "off"


def down(failures: int) -> bool:
    return failures >= FAILURES


def board_master_state(*, prompt: bool, failures: int, running: bool, mode: str = "on") -> str:
    if not prompt:
        return "absent"
    if mode == "off" and not running:
        return "off"
    if down(failures):
        return "down"
    return "running" if running else "idle"


def excerpt(text: str, limit: int = EXCERPT) -> str:
    t = (text or "").strip()
    if len(t) <= limit:
        return t
    cut = t[:limit]
    space = cut.rfind(" ")
    return (cut[:space] if space > limit // 2 else cut).rstrip() + " …"


def thread(messages: Iterable[dict], replies: Iterable[dict], limit: int = THREAD_MAX) -> list[dict]:
    """Every entry has an `at` (an aware datetime; one without is left out): oldest first, the newest `limit` kept."""
    found = [e for e in [*messages, *replies] if e.get("at") is not None]
    found.sort(key=lambda e: e["at"])
    return found[-limit:] if limit else found


def last_note(lines: Iterable[dict]) -> dict | None:
    """The newest `note` line from `taskmaster` (a supervisor's note on the card) whose `at` reads as an instant: {at (aware), topic,
    by, text}; None when the journal has none."""
    best = None
    for l in lines:
        if not isinstance(l, dict) or l.get("kind") != "note" or l.get("from") != "taskmaster":
            continue
        at = moment.parse(l["at"]) if isinstance(l.get("at"), str) else None
        if at is None or (best is not None and at < best["at"]):
            continue
        best = {"at": at, "topic": str(l.get("topic") or ""), "by": str(l.get("by") or ""), "text": str(l.get("text") or "")}
    return best
