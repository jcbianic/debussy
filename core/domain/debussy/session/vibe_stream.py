"""vibe_stream: what Mistral Vibe says of a run, read purely (lines in, facts out), in the words of Claude Code (ADR 0090, D4).

`vibe -p --output streaming` writes one JSON line per entry of the session's history (a `message`, a reasoning, an `effect` for a tool
call), each carrying `sessionId`; `--output-dir` gets an `export.json` when the run ends, even in error. `parse_vibe(lines, export)` reads
both: the `Summary` comes from the export (cost, steps, outcome: of the run alone, `per_run`), the `Step`s and the `RunTrace` from the
stream, the native id of the session from the first event that has one.

Vibe tells nothing, in a run, of the tools it started with, how full its context is or what each model served: `RunTrace.init` is
`seen=False` and `usage` empty, `Summary.models` empty, and nothing is judged on them (`missing`, `renews`).

Derived from the code of mistral-vibe 3.1.4 (`vibe/app_server/models.py`, `_effect_models.py`), the first event and the export observed
without a key: the rest of the stream is not observed (`tests/fixtures/vibe/derive-du-code/`). An entry streamed more than once (in progress,
then completed) counts once, as its last version. A line that is not JSON is left out."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from debussy.session.stream import Step, Summary, _arg, _edits, abridge
from debussy.session.trace import Call, RunTrace, Said

# Vibe's tools in Claude Code's names (D4); one it has no name for here keeps its own.
TOOLS = {
    "bash": "Bash",
    "read_file": "Read",
    "write_file": "Write",
    "edit": "Edit",
    "grep": "Grep",
    "web_fetch": "WebFetch",
    "web_search": "WebSearch",
    "task": "Task",
    "skill": "Skill",
    "todo": "TodoWrite",
}
NOT_ERRORS = ("finished", "terminated")  # the outcomes of `export.json` that are not a failure of the run: it finished, or it was stopped


@dataclass(frozen=True)
class VibeRead:
    """What a run's stream and export say: its summary, its steps and its trace, and the id Vibe gave its session ("": none yet)."""

    summary: Summary
    steps: tuple[Step, ...]
    trace: RunTrace
    native: str = ""


def parse_vibe(lines: Sequence[str], export: dict[str, Any] | None, *, whole: bool = False) -> VibeRead:
    entries: dict[str, dict[str, Any]] = {}  # by id, in the order first seen; a later version replaces an earlier one
    native = ""
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        native = native or str(ev.get("sessionId") or "")
        entries[str(ev.get("id") or f"#{len(entries)}")] = ev
    steps: list[Step] = []
    says: list[Said] = []
    calls: list[Call] = []
    order: list[str] = []
    edits = []
    for ev in entries.values():
        if ev.get("type") == "message" and ev.get("role") == "assistant":
            text = "\n\n".join(
                b["text"] for b in ev.get("content") or [] if isinstance(b, dict) and b.get("type") == "text" and b.get("text")
            )
            if text.strip():
                steps.append(Step("say", text.strip(), line=text.strip()))
                says.append(Said(text.strip(), len(text.strip())))
                order.append("s")
        elif ev.get("type") == "effect":
            detail, state = ev.get("detail") or {}, ev.get("state") or {}
            name = TOOLS.get(str(detail.get("toolName")), str(detail.get("toolName") or "?"))
            given = _claude_input(name, detail.get("input"))
            # `outputText` is taken as Vibe records it: nothing here says whether Vibe itself truncates, so a cut made at its source is not marked (`abridge` marks only ours).
            output = str(state.get("outputText") or (state.get("error") or {}).get("message") or "")
            steps.append(Step("tool", f"{name} {json.dumps(given, ensure_ascii=False)}", line=f"{name} {_arg(name, given)}".strip()))
            calls.append(
                Call(
                    name,
                    _arg(name, given),
                    output,
                    state.get("status") != "failed",
                    str(given.get("skill", "")),
                    input=given,
                    input_size=len(json.dumps(given, ensure_ascii=False)) if given else 0,
                    output_size=len(output),
                )
            )
            order.append("t")
            edits += _edits(name, given)
    trace = RunTrace(says=tuple(says), calls=tuple(calls), edits=tuple(edits), order="".join(order))
    summary, shown, trace = (_summary(export, says), steps, trace) if whole else abridge(_summary(export, says), steps, trace)
    return VibeRead(summary, tuple(shown), trace, native or str((export or {}).get("session_id") or ""))


def _summary(export: dict[str, Any] | None, says: list[Said]) -> Summary:
    if export is None:  # the run is going on: nothing is known of its cost yet
        return Summary(per_run=True)
    failed = export.get("outcome") not in NOT_ERRORS
    message = str((export.get("error") or {}).get("message") or "")
    cost, steps = export.get("cost_usd"), export.get("steps")
    return Summary(
        cost=float(cost) if isinstance(cost, int | float) else None,
        turns=steps if isinstance(steps, int) else None,
        error=failed,
        result=message if failed and message else (says[-1].text if says else ""),
        per_run=True,
    )


def _claude_input(name: str, given: Any) -> dict[str, Any]:
    """A tool's input as Claude Code names its keys (`filePath` is `file_path`): what `stream` reads of a call."""
    if not isinstance(given, dict):
        return {}
    found = {re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), str(k)): v for k, v in given.items()}
    if name == "Skill" and "name" in found:
        found["skill"] = found.pop("name")
    return found
