"""release_model: what a release is called, which steps and gates it goes through.

Pure rules, no I/O: the pipeline config (operating/pipeline.json, already
parsed) comes in as a parameter.

A release's name is a version `x.y.z`, a provisional name `<nature>-<word>`
(`patch-banniere`, numbered at the Livraison), or an auto lot's key
`auto-<date>[-<n>]`. A topic grill's `topic-<slug>` is none of them. Its branch
is `release/<name>` (`auto/<date>[-<n>]` for a lot).

Public interface: parse_name, release_of_branch, next_steps, gate_state, order.
The compiled patterns are exported as constants for the callers that still
match names themselves (bin/lib/release_steps re-exports them).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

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
    name = str(ref or "").removeprefix("refs/heads/")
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
