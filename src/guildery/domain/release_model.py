"""release_model: what a release is called, which steps and gates it goes through.

Pure rules, no I/O: the pipeline config (operating/pipeline.json, already
parsed) comes in as a parameter.

A release's name is a version `x.y.z`, a provisional name `<nature>-<word>`
(`patch-banniere`, numbered at the Livraison), or an auto lot's key
`auto-<date>[-<n>]`. A topic grill's `topic-<slug>` is none of them. Its branch
is `release/<name>` (`auto/<date>[-<n>]` for a lot).

Public interface: parse_name, release_of_branch, next_steps, gate_state, order, pr_stage, pr_facts.
The compiled patterns are exported as constants for the callers that still
match names themselves (bin/lib/release_steps re-exports them).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

NATURES = {"patch": "patch", "mineure": "minor", "majeure": "major"}   # a provisional prefix -> its nature
_WORD = r"[a-z0-9][a-z0-9-]{0,22}[a-z0-9]"   # 2 to 24 characters, neither starting nor ending with a dash
PROVISIONAL = re.compile(rf"(patch|mineure|majeure)-({_WORD})")
NUMBER = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
TOPIC = re.compile(r"topic-[a-z0-9](?:[a-z0-9\-]{0,38}[a-z0-9])?")
AUTO_LOT = re.compile(r"auto-(\d{4}-\d{2}-\d{2}(?:-\d+)?)")
# Any release name: never a topic grill's name nor an option (`--help`).
VERSION = re.compile(r"\d+\.\d+\.\d+|auto-\d{4}-\d{2}-\d{2}(?:-\d+)?|(?:patch|mineure|majeure)-" + _WORD)

DEFAULT_STEPS = ("grill", "release-review", "sync", "straighten", "release-watch", "postmortem")
GATES_ALL = ("merged", "packages", "published", "live")
_LOT_KINDS = ("auto", "deps")   # the archive kinds that are lots, not a version


@dataclass(frozen=True)
class ReleaseName:
    """kind: version | provisional | lot | topic. `number` for a version, `nature`
    (patch, minor, major) for a version or a provisional name, `word` for a
    provisional name, `date` (`<date>[-<n>]`) for a lot, `slug` for a topic."""
    name: str
    kind: str
    number: tuple[int, int, int] | None = None
    nature: str = ""
    word: str = ""
    date: str = ""

    @property
    def is_release(self) -> bool:
        """Something the steps, gates and judges read as a release (not a topic)."""
        return self.kind != "topic"


def parse_name(name: str) -> ReleaseName | None:
    """The name of a release, a lot or a topic grill; None for anything else
    (an option, a `v`-prefixed version, a branch)."""
    name = str(name or "")
    if m := re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", name):
        t = tuple(map(int, m.groups()))
        return ReleaseName(name, "version", number=t, nature="patch" if t[2] else "minor" if t[1] else "major")
    if m := PROVISIONAL.fullmatch(name):
        return ReleaseName(name, "provisional", nature=NATURES[m[1]], word=m[2])
    if m := AUTO_LOT.fullmatch(name):
        return ReleaseName(name, "lot", date=m[1])
    if TOPIC.fullmatch(name):
        return ReleaseName(name, "topic")
    return None


def release_of_branch(ref: str) -> ReleaseName | None:
    """The release a `release/<name>` branch carries (a version or a provisional
    name only: not a lot, not a topic); None for any other branch."""
    name = str(ref or "")
    if not name.startswith("release/"):
        return None
    r = parse_name(name[len("release/"):])
    return r if r and r.kind in ("version", "provisional") else None


def next_steps(pipeline) -> tuple[str, ...]:
    """The steps bin/tick runs once per tick, in order: `release_steps` of the
    parsed pipeline file when it is an object holding a list of strings (an
    empty list skips the step), else DEFAULT_STEPS."""
    steps = pipeline.get("release_steps") if isinstance(pipeline, dict) else None
    if isinstance(steps, list) and all(isinstance(s, str) for s in steps):
        return tuple(steps)
    return DEFAULT_STEPS


@dataclass(frozen=True)
class GateState:
    gates: tuple[str, ...]   # the gates followed, `merged` first
    open: tuple[str, ...]    # the followed gates not crossed yet (empty: nothing waits)

    @property
    def pending(self) -> bool:
        return bool(self.open)


def gate_state(pipeline, record: dict) -> GateState:
    """The gates a release crosses after its merge into main. `pipeline` is the
    parsed pipeline file: its `gates` are followed when all are in `known`, each
    once, `merged` first; else GATES_ALL. `record` is the release's archive: a
    lot (kind auto) or one not merged into main waits for nothing; a record
    with no `gates` yet has all of them open; a backfilled record never waits
    for `live`."""
    g = pipeline.get("gates") if isinstance(pipeline, dict) else None
    ok = (isinstance(g, list) and all(isinstance(k, str) and k in GATES_ALL for k in g)
          and len(set(g)) == len(g) and g[:1] == ["merged"])
    gates = tuple(g) if ok else tuple(GATES_ALL)
    if record.get("kind") in _LOT_KINDS or not (record.get("merged_main") or {}).get("merged"):
        return GateState(gates, ())
    crossed = record.get("gates")
    if crossed is None:
        return GateState(gates, gates)
    return GateState(gates, tuple(k for k in gates
                                  if not crossed.get(k) and not (k == "live" and record.get("gates_backfilled"))))


def order(releases) -> list[str]:
    """The board's order. `releases`: names, or (name, launched ISO date) pairs.
    Versions and lots by their numbers (a lot's date digits), then the provisional
    names by launch date, then name."""
    def key(item):
        v, launched = (item, "") if isinstance(item, str) else item
        if PROVISIONAL.fullmatch(v):
            return (1, [], launched, v)
        return (0, [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", v)], "", "")
    return [i if isinstance(i, str) else i[0] for i in sorted(releases, key=key)]


# ---------------------------------------------------------------- a PR's step on the board
# The rule of the console v1's `prStage` (its app.js, retired); tests/fixtures/pr_stage_cases.json,
# frozen on it, pins this port. Inputs as the page's `S`: `pr` (a release's PR: number, issues, state, merged, draft, head,
# review, last_commit, demo_due), `running` (the running sessions), `verdicts` (the Director's last
# verdict per PR number) and `demos` (the media under bridge/review/, with `num`, `kind`, `path`).

STAGES = ("merged", "building", "review", "fixes", "mergeq", "proving", "ready")


def _ms(iso: Any) -> float:
    """`t()` of the page in epoch ms; absent or unreadable is 0, like a `""` compared to a date in JS."""
    if not iso or not isinstance(iso, str):
        return 0.0
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp() * 1000


def _item_num(k: Any) -> str | None:
    m = re.fullmatch(r"(?:pr|issue)-(\d+)", k) if isinstance(k, str) else None
    return m.group(1) if m else None


def _items(s: dict) -> list:
    return (s.get("scope") or {}).get("items") or []


def _pr_keys(pr: dict) -> list[int]:
    return [pr["number"], *(pr.get("issues") or [])]


def _owns(pr: dict, s: dict) -> bool:
    cwd, head = s.get("cwd") or "", pr.get("head")
    return (any(_item_num(k) == str(pr["number"]) for k in _items(s)) or "/worktrees/" not in cwd
            or cwd.endswith("/" + ("undefined" if head is None else str(head))))


def _sessions_on(keys: list, running: list[dict], pr: dict | None = None) -> list[dict]:
    wanted = {str(k) for k in keys}
    return [s for s in running or [] if any(k in wanted or _item_num(k) in wanted for k in _items(s)) and (not pr or _owns(pr, s))]


def _live_verdict(pr: dict, verdicts: dict) -> dict | None:
    """His verdict, unless « changes »/« question » followed by commits, or a « question » already handled."""
    v = (verdicts or {}).get(str(pr["number"])) or (verdicts or {}).get(pr["number"])
    if v and v.get("verdict") in ("changes", "question") and pr.get("last_commit") and _ms(pr["last_commit"]) > _ms(v.get("at")):
        return None
    if v and v.get("verdict") == "question" and v.get("handled"):
        return None
    return v


def _demo_media(pr: dict, demos: list[dict]) -> list:
    ns = _pr_keys(pr)
    return [d.get("path") for d in demos or [] if d.get("num") in ns and d.get("kind") != "md"]


def pr_stage(pr: dict, running: list[dict], verdicts: dict, demos: list[dict]) -> tuple[str, str, dict]:
    """(step, reason key, reason arguments) of a PR: the reasons are rendered by the page (ISO stamps here)."""
    if pr.get("state") == "MERGED":
        return "merged", "merged", {"at": pr.get("merged")}
    runs = [s for s in _sessions_on(_pr_keys(pr), running, pr) if s.get("worker")]
    role = lambda s: s.get("role") or ""   # noqa: E731
    b = next((s for s in runs if role(s).startswith(("build", "fix"))), None)
    if b:
        return "building", "worker_running", {"since": b.get("started_at")}
    r = next((s for s in runs if role(s).startswith("review")), None)
    if r:
        return "review", "review_running", {"since": r.get("started_at")}
    if pr.get("draft"):
        return "building", "draft", {}
    rev, v = pr.get("review"), _live_verdict(pr, verdicts)
    if v and v.get("verdict") == "approve":
        return "mergeq", "approved", {"at": v.get("at")}
    if v and v.get("verdict") in ("changes", "question") and (not rev or _ms(v.get("at")) > _ms(rev.get("at"))):
        return "fixes", "director_feedback", {"at": v.get("at")}
    if not rev:
        return "review", "never_reviewed", {}
    if pr.get("last_commit") and _ms(pr["last_commit"]) > _ms(rev.get("at")):
        return "review", "commits_unreviewed", {"at": pr["last_commit"]}
    if rev.get("base_blocked"):
        return "fixes", "base_blocked", {"wait": rev.get("base_wait") or None}
    if rev.get("needs_fixes"):
        return "fixes", "fixes_requested", {"at": rev.get("at")}
    d = next((s for s in _sessions_on(_pr_keys(pr), running, pr) if (s.get("role") or "").startswith("demo-")), None)
    if d:
        return "proving", "demo_running", {"since": d.get("started_at")}
    if pr.get("demo_due") and not _demo_media(pr, demos):
        return "proving", "demo_due", {}
    return "ready", "review_ok", {"at": rev.get("at")}


def pr_facts(pr: dict, running: list[dict], verdicts: dict, demos: list[dict]) -> dict:
    """What the console knows of a PR: its step and reason (`stage`, `key`, `args`), the Director's live verdict,
    the running sessions on it and the media shown for it."""
    stage, key, args = pr_stage(pr, running, verdicts, demos)
    keys = _pr_keys(pr)
    return {"stage": stage, "key": key, "args": args, "verdict": _live_verdict(pr, verdicts),
            "sessions": _sessions_on(keys, running, pr),
            "demos": [d for d in demos if d.get("num") in keys and d.get("kind") != "md"]}
