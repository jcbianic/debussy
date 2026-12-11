"""stream: what Claude Code's stream-json says of a run, read once for every adapter (pure: lines in, facts out).

`parse_stream(lines)` gives a run's `Summary` (its `result` event and the rate limits it reported), its `Step`s (what it said, which
tools it called) and its `RunTrace` (the tools with their outputs, the edits, the skills, how it was set up, how full its context
was); `rate_windows(info)` reads one `rate_limit_event`. `ClaudeLocal` reads a stream file and calls it; `FakeAgent` writes the
events a run would and calls it too, so the two adapters cannot say different things of the same stream."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

from debussy.kernel.clock import instant, stamp
from debussy.session.model import ModelUsage, RateWindow
from debussy.session.trace import Call, Edit, Init, RunTrace, Said, Usage

STEP_TEXT_MAX = 2000
OUTPUT_MAX = 2000  # what one tool answered, kept in the light view
ARG_MAX = 300
IMAGE = "[image]"  # what an image in a tool's answer is written as


@dataclass(frozen=True)
class Step:
    """One thing a run did: `kind` is say | tool."""

    kind: str
    text: str
    at: str = ""  # when the event was written, empty when the stream gives no time
    line: str = ""  # how one would write it: a tool's name and short argument, a say's text


@dataclass(frozen=True)
class Summary:
    cost: float | None = None
    turns: int | None = None
    error: bool = False
    result: str = ""
    rate_limits: tuple[RateWindow, ...] = ()  # the last ones the run reported; () none yet
    models: tuple[ModelUsage, ...] = ()  # what each model served, from the `result`'s `modelUsage`; () it did not say
    per_run: bool = False  # `cost` and `models` are the run's own (Vibe), not cumulative over the session (Claude Code); ADR 0090, D7


def parse_stream(lines: Sequence[str], *, whole: bool = False) -> tuple[Summary, list[Step], RunTrace]:
    """What `lines` say of a run. The parse itself cuts nothing; unless `whole`, `abridge` shortens the texts before they are given."""
    summary, steps = Summary(), list[Step]()
    says: list[Said] = []
    calls: list[Call] = []
    order: list[str] = []  # `s` a say, `t` a call, as the stream gives them
    edits: list[Edit] = []
    where: dict[str, int] = {}  # tool_use id -> index in calls, to attach the tool's result
    init, used, window = Init(), 0, 0
    limits: tuple[RateWindow, ...] = ()
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        kind = ev.get("type")
        if kind == "system" and ev.get("subtype") == "init":
            servers = tuple((str(m.get("name", "?")), str(m.get("status", ""))) for m in ev.get("mcp_servers") or [] if isinstance(m, dict))
            init = Init(
                mode=str(ev.get("permissionMode") or ""),
                model=str(ev.get("model") or ""),
                tools=tuple(str(t) for t in ev.get("tools") or []),
                servers=servers,
                seen=True,
            )
        elif kind == "assistant":
            message = ev.get("message") or {}
            at = _at(ev.get("timestamp"))
            for block in message.get("content") or []:
                if block.get("type") == "text" and block.get("text", "").strip():
                    text = block["text"].strip()
                    steps.append(Step("say", text, at, text))
                    says.append(Said(text, len(text)))
                    order.append("s")
                elif block.get("type") == "tool_use":
                    name, given = str(block.get("name", "?")), block.get("input") or {}
                    steps.append(Step("tool", f"{name} {json.dumps(given, ensure_ascii=False)}", at, f"{name} {_arg(name, given)}".strip()))
                    where[str(block.get("id", ""))] = len(calls)
                    calls.append(
                        Call(
                            name,
                            _arg(name, given),
                            skill=str(given.get("skill", "")) if name == "Skill" else "",
                            at=at,
                            input=given,
                            input_size=len(json.dumps(given, ensure_ascii=False)) if given else 0,
                        )
                    )
                    order.append("t")
                    edits += _edits(name, given)
            usage = message.get("usage") or {}
            if usage:
                used = sum(
                    int(usage.get(k) or 0)
                    for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")
                )
        elif kind == "user":
            for block in (ev.get("message") or {}).get("content") or []:
                if (
                    isinstance(block, dict)
                    and block.get("type") == "tool_result"
                    and (i := where.get(str(block.get("tool_use_id", "")))) is not None
                ):
                    c = calls[i]
                    out = _text(block.get("content"))
                    calls[i] = replace(c, output=out, output_size=len(out), ok=not block.get("is_error"))
        elif kind == "rate_limit_event":
            limits = rate_windows(ev.get("rate_limit_info")) or limits
        elif kind == "result":
            summary = Summary(
                cost=ev.get("total_cost_usd"), turns=ev.get("num_turns"), error=bool(ev.get("is_error")), result=str(ev.get("result") or "")
            )
            usage = {k: m for k, m in (ev.get("modelUsage") or {}).items() if isinstance(m, dict)}
            window = max((int(m.get("contextWindow") or 0) for m in usage.values()), default=0)
            served = tuple(
                ModelUsage(str(k), float(m["costUSD"]), int(m.get("inputTokens") or 0), int(m.get("outputTokens") or 0))
                for k, m in usage.items()
                if isinstance(m.get("costUSD"), int | float)
            )
            summary = replace(summary, models=served)
    summary = replace(summary, rate_limits=limits)
    trace = RunTrace(says=tuple(says), calls=tuple(calls), edits=tuple(edits), init=init, usage=Usage(used, window), order="".join(order))
    return (summary, steps, trace) if whole else abridge(summary, steps, trace)


def abridge(summary: Summary, steps: list[Step], trace: RunTrace) -> tuple[Summary, list[Step], RunTrace]:
    """The light view of whole facts, and the only place that cuts: a say and an output to their bounds, a tool's line to `ARG_MAX`, its
    input dropped (`input_size` and `input_cut` say what was left out). Sizes are those of the whole texts, in code points."""
    short = [replace(s, text=s.text[: STEP_TEXT_MAX if s.kind == "say" else ARG_MAX], line=s.line[:ARG_MAX]) for s in steps]
    calls = tuple(replace(c, arg=c.arg[:ARG_MAX], output=c.output[:OUTPUT_MAX], input={}, input_cut=_input_cut(c)) for c in trace.calls)
    says = tuple(Said(s.text[:STEP_TEXT_MAX], s.size) for s in trace.says)
    return summary, short, replace(trace, says=says, calls=calls)


def _input_cut(c: Call) -> bool:
    """Whether the line of a call (`arg`, kept to `ARG_MAX`) leaves part of its input out: not when the input is empty, when it has the
    one key the line shows and that fits, or when the line is the whole JSON of the input and fits."""
    if not c.input:
        return False
    if c.arg == json.dumps(c.input, ensure_ascii=False):
        return len(c.arg) > ARG_MAX
    return len(c.input) > 1 or len(c.arg) > ARG_MAX


def rate_windows(info: Any) -> tuple[RateWindow, ...]:
    """The windows a `rate_limit_event` reports: every one of `unifiedWindows`, else the one it is about (`rateLimitType`). A window
    without a share used is left out."""
    if not isinstance(info, dict):
        return ()
    given = info.get("unifiedWindows")
    if not isinstance(given, dict) or not given:
        given = {info.get("rateLimitType") or "": info}
    found = []
    for kind, w in given.items():
        if isinstance(w, dict) and isinstance(w.get("utilization"), int | float) and kind:
            resets = w.get("resetsAt")
            at = stamp(resets) if isinstance(resets, int | float) else ""
            found.append(RateWindow(str(kind), float(w["utilization"]), at, str(w.get("status") or info.get("status") or "")))
    return tuple(sorted(found, key=lambda w: w.kind))


def _at(raw: Any) -> str:
    """An event's `timestamp` as the ledger stamps it; empty when it is missing or not a time."""
    try:
        return stamp(instant(raw)) if isinstance(raw, str) and raw else ""
    except ValueError:
        return ""


def _arg(name: str, given: dict[str, Any]) -> str:
    """The short line of what a tool was given: the file, the command, the pattern; else its input as JSON."""
    for key in ("file_path", "path", "command", "pattern", "skill", "url", "query"):
        if given.get(key):
            return str(given[key])
    return json.dumps(given, ensure_ascii=False) if given else ""


def _text(content: Any) -> str:
    """A tool result's content: a string, or a list of text blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(IMAGE if b.get("type") == "image" else str(b.get("text", "")) for b in content if isinstance(b, dict))
    return ""


def _edits(name: str, given: dict[str, Any]) -> list[Edit]:
    path = str(given.get("file_path") or "")
    if not path:
        return []
    if name == "Edit":
        return [Edit(path, str(given.get("old_string", "")), str(given.get("new_string", "")))]
    if name == "MultiEdit":
        return [
            Edit(path, str(e.get("old_string", "")), str(e.get("new_string", ""))) for e in given.get("edits") or [] if isinstance(e, dict)
        ]
    if name == "Write":
        return [Edit(path, "", str(given.get("content", "")))]
    return []
