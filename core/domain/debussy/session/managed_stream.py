"""managed_stream: what the events of a Claude Managed Agents session say of a run, read purely (lines in, facts out), in the words of
Claude Code (ADR 0115, D6; ADR 0090, D4).

The pump (`_pump.py`) writes the run's `.jsonl`: the first line `{"type":"debussy.session","id":"sesn_…"}` (the platform's id of the
session, the native id), then each event of the platform once, then `{"type":"debussy.end","why":<code>,"message":<text>}` when it
ends (`done`, `interrupted`, `budget`, `platform`, `pump`). `parse_managed(lines)` gives the `Summary`, the `Step`s, the `RunTrace`, the
native id and `why`, the reason a run did not go well, in French ("" when it did).

The cost is the platform's `session.usage.list_cost`, in cents as an integer string, the last one read: cumulative over the session,
so `per_run=False`. The tokens in the context are those of the last `span.model_request_end`; its window is not said (0). An event
that comes twice (the pump reads the stream, then the history) counts once, by its `id`; a type this reader does not know, and a line
that is not JSON, are left out: the API is in beta and what is unknown must not break what is known."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

from debussy.session.stream import ARG_MAX, OUTPUT_MAX, STEP_TEXT_MAX, Step, Summary, _arg, _edits
from debussy.session.trace import Call, RunTrace, Usage

# The platform's tools in Claude Code's names (D6); a tool it has no name for here (the custom `debussy`) keeps its own.
TOOLS = {
    "bash": "Bash",
    "read": "Read",
    "write": "Write",
    "edit": "Edit",
    "glob": "Glob",
    "grep": "Grep",
    "web_fetch": "WebFetch",
    "web_search": "WebSearch",
}
USED = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")
# What a stop of the session says when the pump has not said why (a run lost with its pump), in French.
STOPPED = {
    "budget_reached": "budget de session atteint ; la session distante reste en pause",
    "retries_exhausted": "la plateforme a épuisé ses nouvelles tentatives",
}
ENDED = {  # the pump's own reasons: a code of `debussy.end` -> its words when it carries no message of its own
    "interrupted": "interrompu",
    "budget": STOPPED["budget_reached"],
    "platform": "la plateforme a terminé la session en erreur",
    "pump": "la pompe n'a pas pu mener le run",
}
NOT_FAILURES = ("done", "interrupted")  # the codes of `debussy.end` that are not a failure of the run


@dataclass(frozen=True)
class ManagedRead:
    """What a run's stream says: its summary, its steps and its trace, the platform's id of its session ("": none yet) and why it failed."""

    summary: Summary
    steps: tuple[Step, ...]
    trace: RunTrace
    native: str = ""
    why: str = ""


def parse_managed(lines: Sequence[str]) -> ManagedRead:
    events: dict[str, dict[str, Any]] = {}  # by id, in the order first seen; a second reading of an event adds nothing
    native, ended, cost, anonymous = "", None, None, 0
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        kind = ev.get("type")
        if kind == "debussy.session":
            native = native or str(ev.get("id") or "")
        elif kind == "debussy.end":
            ended = ev
        elif ev.get("id") is None:
            anonymous += 1
            events[f"#{anonymous}"] = ev
        else:
            events.setdefault(str(ev["id"]), ev)
    steps: list[Step] = []
    says: list[str] = []
    calls: list[Call] = []
    order: list[str] = []
    edits = []
    where: dict[str, int] = {}  # a tool use's id -> its index in `calls`, to attach its result
    used, stop = 0, ""
    for ev in events.values():
        kind = ev.get("type")
        if kind == "agent.message":
            text = _text(ev.get("content")).strip()
            if text:
                steps.append(Step("say", text[:STEP_TEXT_MAX]))
                says.append(text[:STEP_TEXT_MAX])
                order.append("s")
        elif kind in ("agent.tool_use", "agent.custom_tool_use", "agent.mcp_tool_use"):
            name = TOOLS.get(str(ev.get("name")), str(ev.get("name") or "?"))
            given = _claude_input(name, ev.get("input"))
            steps.append(Step("tool", f"{name} {json.dumps(given, ensure_ascii=False)}"[:ARG_MAX]))
            where[str(ev.get("id"))] = len(calls)
            calls.append(Call(name, _arg(name, given), skill=str(given.get("skill", ""))))
            order.append("t")
            edits += _edits(name, given)
        elif kind in ("agent.tool_result", "agent.mcp_tool_result", "user.custom_tool_result"):
            at = where.get(str(ev.get("tool_use_id") or ev.get("mcp_tool_use_id") or ev.get("custom_tool_use_id")))
            if at is not None:
                calls[at] = replace(calls[at], output=_text(ev.get("content"))[:OUTPUT_MAX], ok=not ev.get("is_error"))
        elif kind == "span.model_request_end":
            usage = ev.get("model_usage") or {}
            used = sum(int(usage.get(k) or 0) for k in USED)
        elif kind == "session.usage":
            cost = _dollars(ev.get("list_cost", (ev.get("usage") or {}).get("list_cost")))
        elif kind == "session.status_idle":
            stop = str((ev.get("stop_reason") or {}).get("type") or "")
    why = _why(ended, stop)
    failed = bool(why) and (ended is None or ended.get("why") not in NOT_FAILURES)
    trace = RunTrace(says=tuple(says), calls=tuple(calls), edits=tuple(edits), usage=Usage(used=used), order="".join(order))
    result = why if failed else (says[-1] if says else "")
    return ManagedRead(Summary(cost=cost, error=failed, result=result), tuple(steps), trace, native, why)


def _why(ended: dict[str, Any] | None, stop: str) -> str:
    """Why a run did not go well: the pump's word if it ended it, else what the session's last stop says."""
    if ended is not None:
        code = str(ended.get("why") or "")
        return "" if code == "done" else str(ended.get("message") or ENDED.get(code, code))
    return STOPPED.get(stop, "")


def _dollars(cents: Any) -> float | None:
    """The platform's `list_cost`, an integer string of cents, in dollars; None when it is not one."""
    try:
        return int(cents) / 100
    except TypeError, ValueError:
        return None


def _text(content: Any) -> str:
    """The text of an event's content: a string, or the text blocks of a list."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n\n".join(b["text"] for b in content if isinstance(b, dict) and b.get("type") == "text" and b.get("text"))
    return ""


def _claude_input(name: str, given: Any) -> dict[str, Any]:
    """A tool's input as Claude Code names its keys (`path` is `file_path`, `old_str` is `old_string`): what `stream` reads of a call."""
    if not isinstance(given, dict):
        return {}
    found = dict(given)
    if "path" in found and name in ("Read", "Write", "Edit"):
        found["file_path"] = found.pop("path")
    for short, long in (("old_str", "old_string"), ("new_str", "new_string")):
        if short in found:
            found[long] = found.pop(short)
    return found
