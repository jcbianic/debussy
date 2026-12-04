"""trace: what a run did, read from its stream, and what a session's runs add up to. Pure: nothing here touches a file or a process.

A run's `RunTrace` is what Claude Code reported: what it said on the way, the tools it called (with their outputs), the edits it made,
how it was set up (`Init`: permission mode, tools, MCP servers) and how full its context was (`Usage`). `digest` adds the traces of a
session's runs up into the `Trace` the brick answers: each run's steps (its words and its tools, in order), the files changed (as
diffs), the skills used, the tools by name, the connectors and their calls, the context. The runner builds the traces (it knows the
stream); `Sessions.trace` digests them."""

from __future__ import annotations

import difflib
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from debussy.kernel.errors import not_found
from debussy.session.model import Context, Run, filled
from debussy.session.views import (
    AccessView,
    ChangeView,
    ConnectorView,
    ContextView,
    MessageView,
    SkillView,
    ToolCount,
    ToolView,
    Trace,
    TracedRun,
    TraceStep,
    Verbatim,
    VerbatimRun,
    VerbatimStep,
    VerbatimTool,
)

MCP_TOOL = re.compile(r"mcp__(.*?)__(.*)")  # a tool of an MCP server, as the runtime names it: `mcp__<server>__<tool>`
NOT_A_KEY = re.compile(r"[^A-Za-z0-9_-]")  # what Claude Code replaces by `_` in a server's name when it names its tools (M4)
STATUSES = ("connected", "failed", "needs-auth", "pending")  # what an `init` says of a server (M6); any other word reads as `pending`
DIFF_MAX = 400  # lines of one file's diff kept; the counts stay whole


@dataclass(frozen=True)
class Call:
    """A tool call: its name, a line of what it was given (`arg`), what it answered (`output`), whether it succeeded. `skill` is the
    skill's name when the tool is `Skill`. A parse gives it whole; `stream.abridge` cuts `arg` and `output` and drops `input` (what the
    tool was given), the sizes of the whole texts staying: `input_size` (its JSON), `output_size`, and `input_cut` (the line leaves
    part of the input out)."""

    name: str
    arg: str
    output: str = ""
    ok: bool = True
    skill: str = ""
    at: str = ""  # when the assistant event that carried it was stamped (the ledger's form); "" when the stream did not say
    input: dict[str, Any] = field(default_factory=dict)
    input_size: int = 0
    input_cut: bool = False
    output_size: int = 0


@dataclass(frozen=True)
class Said:
    """Something a run said: its `text` (cut in the light view) and the `size` of the whole, in characters."""

    text: str
    size: int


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
    seen: bool = False  # the `init` event was read


@dataclass(frozen=True)
class SeenServer:
    """What one run said of one MCP server, under its key: its `status` at `init` ("" when `init` did not list it), the calls that
    worked (`ok`) and those that failed (`ko`), and whether the run was `given` it (None: the run's Kit said nothing of servers)."""

    server: str
    status: str
    ok: int
    ko: int
    given: bool | None
    tools: tuple[tuple[str, int, int], ...] = ()  # (tool, ok, ko): the server's tools this run called, by their name without the prefix


@dataclass(frozen=True)
class Usage:
    """What the context holds after the run's last turn, and what it can hold (0: not said)."""

    used: int = 0
    window: int = 0


@dataclass(frozen=True)
class RunTrace:
    """What one run did. `order` interleaves `says` and `calls` as the stream did: a letter each, `s` the next say, `t` the next call."""

    says: tuple[Said, ...] = ()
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


def server_key(name: str) -> str:
    """A server's name as its tools carry it: `claude.ai Gmail` is `claude_ai_Gmail` in `mcp__claude_ai_Gmail__…`; one key for both."""
    return NOT_A_KEY.sub("_", name)


def seen_servers(t: RunTrace, given: Sequence[str] | None) -> list[SeenServer]:
    """The servers a run's `init` listed or its calls named, each under its key; `given` the servers its Kit gave (None: it said none)."""
    status = {server_key(n): s if s in STATUSES else "pending" for n, s in t.init.servers}
    ok: Counter[str] = Counter()
    ko: Counter[str] = Counter()
    per: dict[tuple[str, str], list[int]] = {}
    for c in t.calls:
        if m := MCP_TOOL.match(c.name):
            (ok if c.ok else ko)[m[1]] += 1
            per.setdefault((m[1], m[2]), [0, 0])[0 if c.ok else 1] += 1
    return [
        SeenServer(
            k,
            status.get(k, ""),
            ok[k],
            ko[k],
            None if given is None else k in given,
            tuple((tool, n[0], n[1]) for (sv, tool), n in per.items() if sv == k),
        )
        for k in dict.fromkeys([*status, *ok, *ko])
    ]


def digest(session: str, runs: Sequence[tuple[Run, RunTrace]], cwd: str) -> Trace:
    """What the runs of `session`, in order, did and add up to, the folder it works in being `cwd`."""
    files: dict[str, _Acc] = {}
    skills: dict[str, list[int]] = {}
    tools: Counter[str] = Counter()
    init, context = Init(), Context()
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
        context = filled(context, t.usage.used, t.usage.window, t.init.model)
    calls = Counter(m[1] for _, t in runs for c in t.calls if (m := MCP_TOOL.match(c.name)))
    return Trace(
        session=session,
        runs=[TracedRun(id=r.id, n=r.n, steps=_steps(t)) for r, t in runs],
        cwd=cwd,
        changes=[ChangeView(path=p, kind=f.kind, added=f.add, removed=f.dele, run=f.run, diff=_cut(f.diff)) for p, f in files.items()],
        skills=[SkillView(name=name, count=len(ns), runs=list(dict.fromkeys(ns))) for name, ns in skills.items()],
        connectors=[ConnectorView(name=name, status=status, calls=calls.get(name, 0)) for name, status in init.servers],
        servers_read=any(t.init.seen for _, t in runs),
        access=AccessView(mode=init.mode, tools=[ToolCount(name=n, uses=u) for n, u in tools.items()]) if init.mode or tools else None,
        context=ContextView.of(context) if context.used else None,
    )


def interleave(t: RunTrace) -> list[Said | Call]:
    """A run's words and calls, interleaved as `order` says they came; what `order` does not cover follows, words then calls. The one
    place that fixes a step's index: `Trace` and `Verbatim` both count steps by it."""
    say, call = iter(t.says), iter(t.calls)
    found: list[Said | Call] = []
    for k in t.order:
        if k == "s" and (s := next(say, None)) is not None:
            found.append(s)
        elif k == "t" and (c := next(call, None)) is not None:
            found.append(c)
    return [*found, *say, *call]


def _steps(t: RunTrace) -> list[TraceStep]:
    return [
        TraceStep(say=x.text, say_size=x.size, say_cut=x.size > len(x.text)) if isinstance(x, Said) else TraceStep(tool=_tool(x))
        for x in interleave(t)
    ]


def verbatim(session: str, runs: Sequence[tuple[Run, RunTrace | None, list[MessageView]]], step: int | None = None) -> Verbatim:
    """What the runs of `session` said and did, whole: each with the messages it read and its result (its trace None: its stream was
    not read). With `step`, only the step of that index (the one `Trace` places there) of each run, and neither messages nor result.
    A `step` no run has is not found."""
    out: list[VerbatimRun] = []
    for r, t, told in runs:
        steps = [_whole(i, x) for i, x in enumerate(interleave(t))] if t is not None else []
        if step is not None and t is not None:
            if step >= len(steps):
                raise not_found("NOT_FOUND", f"pas de pas {step} au run {r.n} ({len(steps)} pas)")
            steps = [steps[step]]
        out.append(
            VerbatimRun(
                n=r.n,
                id=r.id,
                read=t is not None,
                told=[] if step is not None else told,
                steps=steps,
                result="" if step is not None else r.result,
            )
        )
    return Verbatim(session=session, runs=out)


def _whole(i: int, x: Said | Call) -> VerbatimStep:
    if isinstance(x, Said):
        return VerbatimStep(i=i, say=x.text)
    return VerbatimStep(i=i, tool=VerbatimTool(name=x.name, input=x.input, output=x.output, ok=x.ok, at=x.at))


def _tool(c: Call) -> ToolView:
    """A call as the view shows it: the one place that reads a tool's name for its MCP server (`MCP_TOOL`)."""
    m = MCP_TOOL.match(c.name)
    return ToolView(
        name=c.name,
        arg=c.arg,
        output=c.output,
        ok=c.ok,
        at=c.at,
        server=m[1] if m else "",
        server_tool=m[2] if m else "",
        input_size=c.input_size,
        input_cut=c.input_cut,
        output_size=c.output_size,
        output_cut=c.output_size > len(c.output),
    )


def _cut(lines: list[str]) -> list[str]:
    if len(lines) <= DIFF_MAX:
        return lines
    return [*lines[:DIFF_MAX], f"… {len(lines) - DIFF_MAX} lignes de plus"]
