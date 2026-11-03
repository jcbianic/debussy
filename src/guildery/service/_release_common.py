"""_release_common: what the release modules share: the refusal a command raises, the board's shape, the limits, the patterns and the small readers of a time, a version, a conversation."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable
from zoneinfo import ZoneInfo


PARIS = ZoneInfo("Europe/Paris")
NOTE_MAX = 3000        # RELEASE_NOTE_MAX of the contract
FINDING_ANSWERS = ("fix", "issue", "follow-up", "accept", "dig")   # the v1's choices (/api/review/answer)
SHIP_BASE = "bridge/archives"
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$")


class ReleaseRefused(Exception):
    """A command that wrote nothing: `code` is invalid, conflict or unavailable."""

    def __init__(self, code: str, message: str, field_: str | None = None):
        super().__init__(message)
        self.code, self.message, self.field = code, message, field_


@dataclass
class _Board:
    """What the page needs of the open releases, computed from the state files: `views` the open releases' views (in the
    cache's order), `proposals` the names the next release of each nature would take, `talk` the grill's free conversation
    per release, `stage` a PR's step on the board, `pull_facts` what the console knows of a PR (step, reason, verdict, sessions, demos)."""
    views: dict[str, dict] = field(default_factory=dict)
    proposals: dict | None = None
    talk: dict[str, list[dict]] = field(default_factory=dict)
    stage: Callable[[dict], str | None] = lambda p: None
    pull_facts: Callable[[dict], dict] = lambda p: {}


def _one_line(s: Any, n: int = 160) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def _clean(s: Any, n: int = 4000) -> str:
    return str(s or "").replace("\r", "").strip()[:n]


def _names(labels: Any) -> list[str]:
    return [x["name"] if isinstance(x, dict) else str(x) for x in labels or []]


def _invalid(message: str, field_: str | None = None) -> ReleaseRefused:
    return ReleaseRefused("invalid", message, field_)


def _conflict(message: str) -> ReleaseRefused:
    return ReleaseRefused("conflict", message)


LOT_KINDS = ("auto", "deps")


def _ts(s: Any) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=PARIS)
    except ValueError:
        return None


def _subject(thread: str) -> str:
    """What a conversation is about: its thread id without the -YYYYmmdd-HHMMSS of a second, third... conversation."""
    return re.sub(r"-\d{8}-\d{6}$", "", thread)


def _issue_labels(i: dict) -> dict:
    names = [l["name"] for l in i.get("labels") or []]
    pick = lambda pre: [n[len(pre):] for n in names if n.startswith(pre)]   # noqa: E731
    sujets = pick("sujet:")
    return {"priority": (pick("priority:") or [""])[0], "type": (pick("type:") or [""])[0], "depts": pick("dept:"),
            "sujet": (sujets or [""])[0]} | ({"sujets": sujets} if len(sujets) > 1 else {})


class _NoName:
    nature = ""
