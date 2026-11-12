"""fake: an AgentRunner that runs nothing, for tests (the brick's, the edges', an extension's).

`launch` and `send` only register the run (kept in `launches`, with the session each one resumes); the test then plays what the
agent does, and the fake writes it down as the stream-json Claude Code would write (`say` an assistant text, `call` a `tool_use` and
its `tool_result`, `edit` an Edit call, `init` the system event, `usage` an assistant message's usage, `rate_limits` a
`rate_limit_event`, `spend` and `finish` the `result`). `observe` reads that stream with the parse `ClaudeLocal` uses
(`stream.parse_stream`), so the two adapters say the same of the same run. `vanish` makes the process disappear with no exit code
(a lost run); `transcript` says where Claude Code kept the session's transcript, which `observe` gives once the run has ended.
`kill` is recorded in `stopped`. `refuse`, when set, makes the next launches and sends raise LaunchError.

`spend` and `usage` write a `result` event too (the last one wins), so a run's cost and context window show before it ends."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from debussy.kernel.clock import instant
from debussy.session.runner import Events, Launch, LaunchError, Ref
from debussy.session.stream import parse_stream
from debussy.session.views import RateWindowView


@dataclass
class _Script:
    alive: bool = True
    rc: int | None = None
    stream: list[str] = field(default_factory=list)  # the stream-json events the run wrote, one JSON line each
    result: dict[str, Any] = field(default_factory=dict)  # what the run's `result` event says, so far
    window: int = 0
    served: dict[str, dict[str, Any]] = field(default_factory=dict)  # what each model served says in `modelUsage`
    transcript: str | None = None


class FakeAgent:
    def __init__(self, first_pid: int = 4000):
        self._pid = first_pid
        self._runs: dict[str, _Script] = {}
        self.launches: list[tuple[Launch, str | None]] = []  # (launch, the session it resumes, None for a new one)
        self.stopped: list[Ref] = []
        self.refuse = ""

    def launch(self, launch: Launch) -> Ref:
        return self._register(launch, None)

    def send(self, session: str, launch: Launch) -> Ref:
        return self._register(launch, session)

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        run = self._runs.get(ref.run)
        if run is None:  # a run this fake never started: a process of an earlier life, gone
            return Events(alive=False)
        summary, all_steps, trace = parse_stream(run.stream)
        return Events(
            alive=run.alive,
            exit_code=run.rc,
            summary=summary,
            steps=tuple(all_steps[-steps:]) if steps else (),
            transcript=None if run.alive else ref.transcript or run.transcript,
            trace=trace,
        )

    def kill(self, ref: Ref) -> None:
        self.stopped.append(ref)
        if run := self._runs.get(ref.run):
            run.alive = False

    # ------------------------------------------------------------ the test's script

    def say(self, run: str, text: str) -> None:
        self._write(run, {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}})

    def init(
        self, run: str, *, mode: str = "", model: str = "", tools: tuple[str, ...] = (), servers: tuple[tuple[str, str], ...] = ()
    ) -> None:
        self._write(
            run,
            {
                "type": "system",
                "subtype": "init",
                "permissionMode": mode,
                "model": model,
                "tools": list(tools),
                "mcp_servers": [{"name": name, "status": status} for name, status in servers],
            },
        )

    def call(self, run: str, name: str, arg: str, *, output: str = "", ok: bool = True, skill: str = "") -> None:
        """A tool call and its result. `arg` is given as the tool's `file_path`, which the parse shows as the call's line."""
        given: dict[str, Any] = {**({"file_path": arg} if arg else {}), **({"skill": skill} if skill else {})}
        self._tool(run, name, given, output, ok)

    def edit(self, run: str, path: str, old: str, new: str) -> None:
        """An `Edit` call on `path`: a call and a step like any other, and the edit it made."""
        self._tool(run, "Edit", {"file_path": path, "old_string": old, "new_string": new}, "", True)

    def usage(self, run: str, *, used: int, window: int = 0) -> None:
        self._write(run, {"type": "assistant", "message": {"content": [], "usage": {"input_tokens": used}}})
        if window:
            self._runs[run].window = window
            self._result(run)

    def rate_limits(self, run: str, *windows: RateWindowView) -> None:
        """What the run reports of the account's rate limits, so far: one `rate_limit_event` with all these windows."""
        given: dict[str, Any] = {}
        for w in windows:
            at = {"resetsAt": instant(w.resets_at).timestamp()} if w.resets_at else {}
            given[w.kind] = {"utilization": w.used, "status": w.status, **at}
        self._write(run, {"type": "rate_limit_event", "rate_limit_info": {"unifiedWindows": given}})

    def served(self, run: str, model: str, cost: float, *, input_tokens: int = 0, output_tokens: int = 0) -> None:
        """What `model` served of the run, as its `result` says it in `modelUsage`: its cost and its tokens."""
        self._runs[run].served[model] = {"costUSD": cost, "inputTokens": input_tokens, "outputTokens": output_tokens}
        self._result(run)

    def spend(self, run: str, cost: float) -> None:
        self._result(run, total_cost_usd=cost)

    def finish(self, run: str, *, result: str = "", cost: float = 0.0, turns: int = 1, rc: int = 0, error: bool = False) -> None:
        r = self._runs[run]
        r.alive, r.rc = False, rc
        self._result(run, total_cost_usd=cost, num_turns=turns, is_error=error, result=result)

    def vanish(self, run: str) -> None:
        self._runs[run].alive, self._runs[run].rc = False, None

    def transcript(self, run: str, path: str) -> None:
        """Where Claude Code kept the session's transcript: `observe` gives it once the run has ended."""
        self._runs[run].transcript = path

    def _write(self, run: str, event: dict[str, Any]) -> None:
        self._runs[run].stream.append(json.dumps(event))

    def _tool(self, run: str, name: str, given: dict[str, Any], output: str, ok: bool) -> None:
        n = f"toolu_{len(self._runs[run].stream)}"
        self._write(run, {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": n, "name": name, "input": given}]}})
        block = {"type": "tool_result", "tool_use_id": n, "content": output, "is_error": not ok}
        self._write(run, {"type": "user", "message": {"content": [block]}})

    def _result(self, run: str, **fields: Any) -> None:
        """The run's `result` event again, with what it says so far (the parse keeps the last)."""
        r = self._runs[run]
        r.result.update(fields)
        usage = {**({"fake": {"contextWindow": r.window}} if r.window else {}), **r.served}
        self._write(run, {"type": "result", **r.result, **({"modelUsage": usage} if usage else {})})

    def _register(self, launch: Launch, resumes: str | None) -> Ref:
        if self.refuse:
            raise LaunchError(self.refuse)
        self._pid += 1
        self.launches.append((launch, resumes))
        self._runs[launch.run] = _Script()
        return Ref(launch.run, self._pid, launch.session)
