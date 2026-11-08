"""trace: what a run did, read from its stream, and what a session's runs add up to. Pure: nothing here touches a file or a process.

A run's `RunTrace` is what Claude Code reported: what it said on the way, the tools it called (with their outputs), the edits it made,
how it was set up (`Init`: permission mode, tools, MCP servers) and how full its context was (`Usage`). `digest` adds the traces of a
session's runs up: the files changed (as diffs), the skills used, the tools by name, the connectors and their calls, the context.
The runner builds the traces (it knows the stream); the service digests them for `get(full=True)`."""

from __future__ import annotations

import difflib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

DEFAULT_WINDOW = 200_000  # the context window when the stream does not say (a run still going has no `result` yet)
DIFF_MAX = 400  # lines of one file's diff kept; the counts stay whole


@dataclass(frozen=True)
class Call:
    """A tool call: its name, a short line of what it was given (`arg`), what it answered (`output`, cut), whether it succeeded.
    `skill` is the skill's name when the tool is `Skill`."""

    name: str
    arg: str
    output: str = ""
    ok: bool = True
    skill: str = ""


@dataclass(frozen=True)
class Edit:
    """One change to a file: `old` replaced by `new` (a write has an empty `old`)."""

    path: str
    old: str
    new: str


@dataclass(frozen=True)
class Init:
    """How Claude Code says it was set up for the run."""

    mode: str = ""
    model: str = ""
    tools: tuple[str, ...] = ()
    servers: tuple[tuple[str, str], ...] = ()  # (MCP server, status)


@dataclass(frozen=True)
class Usage:
    """What the context holds after the run's last turn, and what it can hold (0: not said)."""

    used: int = 0
    window: int = 0


@dataclass(frozen=True)
class RunTrace:
    says: tuple[str, ...] = ()
    calls: tuple[Call, ...] = ()
    edits: tuple[Edit, ...] = ()
    init: Init = field(default_factory=Init)
    usage: Usage = field(default_factory=Usage)


@dataclass(frozen=True)
class Change:
    """A file the session changed: edited or written, the lines added and removed over all its runs, the last run that touched it."""

    path: str
    kind: str  # edit | write
    add: int
    dele: int
    run: int
    diff: tuple[str, ...]


@dataclass(frozen=True)
class SkillUse:
    name: str
    count: int
    runs: tuple[int, ...]


@dataclass(frozen=True)
class Connector:
    name: str
    status: str
    calls: int


@dataclass(frozen=True)
class Digest:
    changes: tuple[Change, ...] = ()
    skills: tuple[SkillUse, ...] = ()
    tools: tuple[tuple[str, int], ...] = ()
    connectors: tuple[Connector, ...] = ()
    mode: str = ""
    model: str = ""
    usage: Usage = field(default_factory=Usage)


@dataclass
class _Acc:
    """What the edits of one file add up to, while the runs are read."""

    kind: str = "edit"
    add: int = 0
    dele: int = 0
    run: int = 0
    diff: list[str] = field(default_factory=list)


def _diff(edit: Edit) -> tuple[list[str], int, int]:
    lines = [
        ln
        for ln in difflib.unified_diff(edit.old.splitlines(), edit.new.splitlines(), lineterm="", n=1)
        if not ln.startswith(("---", "+++"))
    ]
    add = sum(ln.startswith("+") for ln in lines)
    dele = sum(ln.startswith("-") for ln in lines)
    return lines, add, dele


def digest(traces: Sequence[tuple[int, RunTrace]]) -> Digest:
    """What the runs, in order (`(n, trace)`), add up to."""
    files: dict[str, _Acc] = {}
    skills: dict[str, list[int]] = {}
    tools: Counter[str] = Counter()
    init, usage = Init(), Usage()
    for n, t in traces:
        for e in t.edits:
            f = files.setdefault(e.path, _Acc())
            lines, add, dele = _diff(e)
            f.add += add
            f.dele += dele
            f.run = n
            f.diff += lines
            if not e.old:
                f.kind = "write"
        for c in t.calls:
            tools[c.name] += 1
            if c.skill:
                skills.setdefault(c.skill, []).append(n)
        if t.init.mode or t.init.servers or t.init.tools:
            init = t.init
        if t.usage.used:
            usage = t.usage
    changes = tuple(Change(p, f.kind, f.add, f.dele, f.run, _cut(f.diff)) for p, f in files.items())
    skill_uses = tuple(SkillUse(name, len(runs), tuple(dict.fromkeys(runs))) for name, runs in skills.items())
    calls = Counter(c.name.split("__")[1] for _, t in traces for c in t.calls if c.name.startswith("mcp__") and c.name.count("__") >= 2)
    connectors = tuple(Connector(name, status, calls.get(name, 0)) for name, status in init.servers)
    window = usage.window or (DEFAULT_WINDOW if usage.used else 0)
    return Digest(
        changes=changes,
        skills=skill_uses,
        tools=tuple(tools.items()),
        connectors=connectors,
        mode=init.mode,
        model=init.model,
        usage=Usage(usage.used, window),
    )


def _cut(lines: list[str]) -> tuple[str, ...]:
    if len(lines) <= DIFF_MAX:
        return tuple(lines)
    return (*lines[:DIFF_MAX], f"… {len(lines) - DIFF_MAX} lignes de plus")
