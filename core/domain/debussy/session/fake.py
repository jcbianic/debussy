"""fake: an AgentRunner that runs nothing, for tests (the brick's, the edges', an extension's).

`launch` and `send` only register the run (kept in `launches`, with the session each one resumes); the test then plays what the
agent does: `say` adds a step, `finish` ends the run with a result, a cost and an exit code, `vanish` makes the process disappear
with no exit code (a lost run), `spend` sets what the run cost so far, `rate_limits` what it reports of the account's rate limits; `init`, `call`, `edit` and `usage` script the trace a run leaves
(its set-up, the tools it called, the edits it made, how full its context is). `observe` answers from that script; `kill` is recorded in
`stopped`. `refuse`, when set, makes the next launches and sends raise LaunchError."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from debussy.session.model import RateWindow
from debussy.session.runner import Events, Launch, LaunchError, Ref, Step, Summary
from debussy.session.trace import Call, Edit, Init, RunTrace, Usage


@dataclass
class _Script:
    alive: bool = True
    rc: int | None = None
    summary: Summary = field(default_factory=Summary)
    steps: list[Step] = field(default_factory=list)
    calls: list[Call] = field(default_factory=list)
    edits: list[Edit] = field(default_factory=list)
    init: Init = field(default_factory=Init)
    usage: Usage = field(default_factory=Usage)
    order: str = ""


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
        trace = RunTrace(
            says=tuple(s.text for s in run.steps if s.kind == "say"),
            calls=tuple(run.calls),
            edits=tuple(run.edits),
            init=run.init,
            usage=run.usage,
            order=run.order,
        )
        return Events(alive=run.alive, exit_code=run.rc, summary=run.summary, steps=tuple(run.steps[-steps:]) if steps else (), trace=trace)

    def kill(self, ref: Ref) -> None:
        self.stopped.append(ref)
        if run := self._runs.get(ref.run):
            run.alive = False

    # ------------------------------------------------------------ the test's script

    def say(self, run: str, text: str, kind: str = "say") -> None:
        self._runs[run].steps.append(Step(kind, text))
        if kind == "say":
            self._runs[run].order += "s"

    def init(
        self, run: str, *, mode: str = "", model: str = "", tools: tuple[str, ...] = (), servers: tuple[tuple[str, str], ...] = ()
    ) -> None:
        self._runs[run].init = Init(mode, model, tools, servers)

    def call(self, run: str, name: str, arg: str, *, output: str = "", ok: bool = True, skill: str = "") -> None:
        self._runs[run].calls.append(Call(name, arg, output, ok, skill))
        self._runs[run].order += "t"

    def edit(self, run: str, path: str, old: str, new: str) -> None:
        self._runs[run].edits.append(Edit(path, old, new))

    def usage(self, run: str, *, used: int, window: int = 0) -> None:
        self._runs[run].usage = Usage(used, window)

    def rate_limits(self, run: str, *windows: RateWindow) -> None:
        """What the run reports of the account's rate limits, so far."""
        self._runs[run].summary = replace(self._runs[run].summary, rate_limits=windows)

    def spend(self, run: str, cost: float) -> None:
        self._runs[run].summary = replace(self._runs[run].summary, cost=cost)

    def finish(self, run: str, *, result: str = "", cost: float = 0.0, turns: int = 1, rc: int = 0, error: bool = False) -> None:
        r = self._runs[run]
        r.alive, r.rc = False, rc
        r.summary = Summary(cost=cost, turns=turns, error=error, result=result, rate_limits=r.summary.rate_limits)

    def vanish(self, run: str) -> None:
        self._runs[run].alive, self._runs[run].rc = False, None

    def _register(self, launch: Launch, resumes: str | None) -> Ref:
        if self.refuse:
            raise LaunchError(self.refuse)
        self._pid += 1
        self.launches.append((launch, resumes))
        self._runs[launch.run] = _Script()
        return Ref(launch.run, self._pid, launch.session)
