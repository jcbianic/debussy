"""fake: an AgentRunner that runs nothing, for tests (the brick's, the edges', an extension's).

`launch` and `send` only register the run (kept in `launches`, with the session each one resumes); the test then plays what the
agent does, and the fake writes it down as the stream-json Claude Code would write (`say` an assistant text, `call` a `tool_use` and
its `tool_result`, `edit` an Edit call, `init` the system event, `usage` an assistant message's usage, `rate_limits` a
`rate_limit_event`, `spend` and `finish` the `result`). `observe` reads that stream with the parse `ClaudeLocal` uses
(`stream.parse_stream`), so the two adapters say the same of the same run. `vanish` makes the process disappear with no exit code
(a lost run); `transcript` says where Claude Code kept the session's transcript, which `observe` gives once the run has ended.
`kill` is recorded in `stopped`. `refuse`, when set, makes the next launches and sends raise LaunchError.
It plays the harnesses of the real adapters (their `TRAITS`), or those a test makes up (`known`): a harness the brick never heard of.

`spend` and `usage` write a `result` event too (the last one wins), so a run's cost and context window show before it ends.

The tests say what a run costs (`spend`, `served`, `finish(cost=)`); the stream, like Claude Code's, says the cumulative over the whole
session, which the fake keeps by session and by model: a run's `result` carries what the session's earlier runs cost, plus its own.
`spend_cumulative` writes a total as it is (one that goes down, or a total read as is), `forget_cumulative` starts a session over, as
a new account would."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from debussy.kernel.clock import instant
from debussy.session import claude, vibe
from debussy.session.places import PlaceKey
from debussy.session.runner import Events, Launch, LaunchError, Ref, Traits
from debussy.session.stream import parse_stream
from debussy.session.trace import RunTrace
from debussy.session.views import RateWindowView


@dataclass
class _Script:
    alive: bool = True
    rc: int | None = None
    slept_s: float | None = None
    stream: list[str] = field(default_factory=list)  # the stream-json events the run wrote, one JSON line each
    result: dict[str, Any] = field(default_factory=dict)  # what the run's `result` event says, so far
    window: int = 0
    served: dict[str, dict[str, Any]] = field(default_factory=dict)  # what each model served says in `modelUsage`
    transcript: PlaceKey | None = None
    session: str = ""
    token: str = ""
    native: str = ""  # the id the harness gave the session, once the run says it
    per_run: bool = False  # the run's `result` says the run's own cost (Vibe), not the session's cumulative (Claude Code)
    base_total: float = 0.0  # what the session had cost when this run started
    base_served: dict[str, dict[str, Any]] = field(default_factory=dict)  # what each model had served of it by then


class FakeAgent:
    def __init__(self, first_pid: int = 4000, known: Sequence[Traits] | None = None):
        self._pid = first_pid
        self._known = tuple(known) if known is not None else (claude.TRAITS, vibe.TRAITS)  # it plays every harness the real adapters run
        self._runs: dict[str, _Script] = {}
        self.launches: list[tuple[Launch, str | None]] = []  # (launch, the session it resumes, None for a new one)
        self.stopped: list[Ref] = []
        self.refuse = ""
        self._unready: dict[str, str] = {}  # harness -> why it cannot launch (see `unready`)
        self._total: dict[str, float] = {}  # the cumulative cost each session has reported, by session
        self._served: dict[tuple[str, str], dict[str, Any]] = {}  # the cumulative `modelUsage` of each (session, model)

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
            native=run.native,
            alive=run.alive,
            exit_code=run.rc,
            slept_s=run.slept_s,
            summary=replace(summary, per_run=run.per_run),
            steps=tuple(all_steps[-steps:]) if steps else (),
            transcript=None if run.alive else ref.transcript or run.transcript,
            trace=trace,
        )

    def verbatim(self, ref: Ref) -> RunTrace | None:
        run = self._runs.get(ref.run)
        return parse_stream(run.stream, whole=True)[2] if run is not None else None

    def ready(self, harness: str, runner: str = "") -> str:
        return self._unready.get(harness, "")

    def traits(self) -> Sequence[Traits]:
        return self._known

    def unready(self, harness: str, why: str) -> None:
        """From now on `harness` cannot launch, for this reason."""
        self._unready[harness] = why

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

    def call(self, run: str, name: str, arg: str, *, output: str = "", ok: bool = True, skill: str = "", at: str = "") -> None:
        """A tool call and its result. `arg` is given as the tool's `file_path`, which the parse shows as the call's line. `at`: the
        `timestamp` of the event that carries the call (none: the stream gives none)."""
        given: dict[str, Any] = {**({"file_path": arg} if arg else {}), **({"skill": skill} if skill else {})}
        self._tool(run, name, given, output, ok, at)

    def write(self, run: str, path: str, content: str, *, output: str = "") -> None:
        """A `Write` call: the file and what it was given, whole."""
        self._tool(run, "Write", {"file_path": path, "content": content}, output, True)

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
        r = self._runs[run]
        before = r.base_served.get(model, {})
        r.served[model] = {
            "costUSD": before.get("costUSD", 0.0) + cost,
            "inputTokens": before.get("inputTokens", 0) + input_tokens,
            "outputTokens": before.get("outputTokens", 0) + output_tokens,
        }
        self._served[(r.session, model)] = r.served[model]
        self._result(run)

    def spend(self, run: str, cost: float) -> None:
        """The run costs `cost`: its `result` says it on top of what its session cost before."""
        self.spend_cumulative(run, cost if self._runs[run].per_run else self._runs[run].base_total + cost)

    def spend_cumulative(self, run: str, total: float) -> None:
        """The run's `result` says `total` as it is, whatever the session cost before: a cumulative that goes down, or one read as given."""
        self._total[self._runs[run].session] = total
        self._result(run, total_cost_usd=total)

    def forget_cumulative(self, session: str) -> None:
        """The session's cumulative starts over from nothing for the runs that start next, as under another account."""
        self._total.pop(session, None)
        for key in [k for k in self._served if k[0] == session]:
            del self._served[key]

    def finish(
        self,
        run: str,
        *,
        result: str = "",
        cost: float = 0.0,
        turns: int = 1,
        rc: int = 0,
        error: bool = False,
        slept_s: float | None = None,
    ) -> None:
        r = self._runs[run]
        r.alive, r.rc, r.slept_s = False, rc, slept_s
        total = cost if r.per_run else r.base_total + cost
        self._total[r.session] = total
        self._result(run, total_cost_usd=total, num_turns=turns, is_error=error, result=result)

    def vanish(self, run: str) -> None:
        self._runs[run].alive, self._runs[run].rc = False, None

    def native(self, run: str, id: str) -> None:
        """The harness gives the session this id, as Vibe does in its first event: `observe` carries it from now on."""
        self._runs[run].native = id

    def alone(self, run: str) -> None:
        """The run's cost is its own, as Vibe's export says it: `finish(cost=)` and `spend` write it as it is, with no cumulative under it."""
        self._runs[run].per_run = True

    def transcript(self, run: str, key: str) -> None:
        """Where Claude Code kept the session's transcript: `observe` gives it once the run has ended."""
        self._runs[run].transcript = PlaceKey(key)

    def _write(self, run: str, event: dict[str, Any]) -> None:
        self._runs[run].stream.append(json.dumps(event))

    def _tool(self, run: str, name: str, given: dict[str, Any], output: str, ok: bool, at: str = "") -> None:
        n = f"toolu_{len(self._runs[run].stream)}"
        stamped = {"timestamp": at} if at else {}
        self._write(
            run, {"type": "assistant", **stamped, "message": {"content": [{"type": "tool_use", "id": n, "name": name, "input": given}]}}
        )
        block = {"type": "tool_result", "tool_use_id": n, "content": output, "is_error": not ok}
        self._write(run, {"type": "user", "message": {"content": [block]}})

    def _result(self, run: str, **fields: Any) -> None:
        """The run's `result` event again, with what it says so far (the parse keeps the last)."""
        r = self._runs[run]
        r.result.update(fields)
        usage = {**({"fake": {"contextWindow": r.window}} if r.window else {}), **r.served}
        self._write(run, {"type": "result", **r.result, **({"modelUsage": usage} if usage else {})})

    def env(self, run: str) -> dict[str, str]:
        """What the run's work would be given of the run itself, as the real adapters pose it: its token."""
        return {"DEBUSSY_TOKEN": self._runs[run].token}

    def _register(self, launch: Launch, resumes: str | None) -> Ref:
        if self.refuse:
            raise LaunchError(self.refuse)
        self._pid += 1
        self.launches.append((launch, resumes))
        served = {m: v for (s, m), v in self._served.items() if s == launch.session}
        self._runs[launch.run] = _Script(
            session=launch.session, token=launch.token, base_total=self._total.get(launch.session, 0.0), base_served=served
        )
        return Ref(launch.run, self._pid, launch.session, harness=launch.harness)
