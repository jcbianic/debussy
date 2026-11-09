"""trace: what a run did, read from its stream, and what a session's runs add up to. Pure: nothing here touches a file or a process.

A run's `RunTrace` is what Claude Code reported: what it said on the way, the tools it called (with their outputs), the edits it made,
how it was set up (`Init`: permission mode, tools, MCP servers) and how full its context was (`Usage`). `digest` adds the traces of a
session's runs up into the `Trace` the brick answers: each run's steps (its words and its tools, in order), the files changed (as
diffs), the skills used, the tools by name, the connectors and their calls, the context. The runner builds the traces (it knows the
stream); `Sessions.trace` digests them."""

from __future__ import annotations

import difflib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from debussy.session.model import Run
from debussy.session.views import (
    AccessView,
    ChangeView,
    ConnectorView,
    ContextView,
    SkillView,
    ToolCount,
    ToolView,
    Trace,
    TracedRun,
    TraceStep,
    WorkspaceView,
)

CONTEXT_WARN, CONTEXT_BAD = 0.7, 0.85  # the share of the window from which the context is to watch, then bad: it will have to compact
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
    """What one run did. `order` interleaves `says` and `calls` as the stream did: a letter each, `s` the next say, `t` the next call."""

    says: tuple[str, ...] = ()
    calls: tuple[Call, ...] = ()
    edits: tuple[Edit, ...] = ()
    init: Init = field(default_factory=Init)
    usage: Usage = field(default_factory=Usage)
    order: str = ""


@dataclass
class _Acc:
    """What the edits of one file add up to, while the runs are read."""

    kind: Literal["edit", "write"] = "edit"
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


def digest(session: str, runs: Sequence[tuple[Run, RunTrace]], workspace: WorkspaceView) -> Trace:
    """What the runs of `session`, in order, did and add up to, where it works being `workspace`."""
    files: dict[str, _Acc] = {}
    skills: dict[str, list[int]] = {}
    tools: Counter[str] = Counter()
    init, used, window, model = Init(), 0, 0, ""
    for r, t in runs:
        for e in t.edits:
            f = files.setdefault(e.path, _Acc())
            lines, add, dele = _diff(e)
            f.add += add
            f.dele += dele
            f.run = r.n
            f.diff += lines
            if not e.old:
                f.kind = "write"
        for c in t.calls:
            tools[c.name] += 1
            if c.skill:
                skills.setdefault(c.skill, []).append(r.n)
        if t.init.mode or t.init.servers or t.init.tools:
            init = t.init
        if t.usage.used:  # a run goes on without its window (it comes with `result`): the last one of the same model holds
            served = t.init.model or model
            window = t.usage.window or (window if served == model else 0)
            used, model = t.usage.used, served
    calls = Counter(c.name.split("__")[1] for _, t in runs for c in t.calls if c.name.startswith("mcp__") and c.name.count("__") >= 2)
    window = window or DEFAULT_WINDOW
    return Trace(
        session=session,
        runs=[TracedRun(id=r.id, n=r.n, steps=_steps(t)) for r, t in runs],
        workspace=workspace,
        changes=[ChangeView(path=p, kind=f.kind, added=f.add, removed=f.dele, run=f.run, diff=_cut(f.diff)) for p, f in files.items()],
        skills=[SkillView(name=name, count=len(ns), runs=list(dict.fromkeys(ns))) for name, ns in skills.items()],
        connectors=[ConnectorView(name=name, status=status, calls=calls.get(name, 0)) for name, status in init.servers],
        access=AccessView(mode=init.mode, tools=[ToolCount(name=n, uses=u) for n, u in tools.items()]) if init.mode or tools else None,
        context=context_of(used, window, model) if used else None,
    )


def context_of(used: int, window: int, model: str) -> ContextView:
    """The context with its share of the window (bounded to 1: the fallback window may be smaller than what the run used) and its level."""
    share = min(1.0, used / window) if window > 0 else 0.0
    level: Literal["ok", "warn", "bad"] = "bad" if share >= CONTEXT_BAD else "warn" if share >= CONTEXT_WARN else "ok"
    return ContextView(used=used, window=window, model=model, share=share, level=level)


def _steps(t: RunTrace) -> list[TraceStep]:
    """A run's words and calls, interleaved as `order` says they came; what `order` does not cover follows, words then calls."""
    say, call = iter(t.says), iter(t.calls)
    steps: list[TraceStep] = []
    for k in t.order:
        if k == "s" and (s := next(say, None)) is not None:
            steps.append(TraceStep(say=s))
        elif k == "t" and (c := next(call, None)) is not None:
            steps.append(TraceStep(tool=ToolView.model_validate(c)))
    return [*steps, *(TraceStep(say=s) for s in say), *(TraceStep(tool=ToolView.model_validate(c)) for c in call)]


def _cut(lines: list[str]) -> list[str]:
    if len(lines) <= DIFF_MAX:
        return lines
    return [*lines[:DIFF_MAX], f"… {len(lines) - DIFF_MAX} lignes de plus"]
