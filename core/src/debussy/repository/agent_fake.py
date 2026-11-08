"""agent_fake: an AgentRunner that runs nothing, for tests.

`launch` and `send` only register the run (kept in `launches`, with the session each one resumes); the test then plays what the
agent does: `say` adds a step, `finish` ends the run with a result, a cost and an exit code, `vanish` makes the process disappear
with no exit code (a lost run). `observe` answers from that script; `kill` is recorded in `stopped`. `refuse`, when set, makes
the next launches and sends raise LaunchError."""
from __future__ import annotations

from typing import Optional

from debussy.repository.agent_runner import Events, Launch, LaunchError, Ref, Step, Summary


class FakeAgent:
    def __init__(self, first_pid: int = 4000):
        self._pid = first_pid
        self._runs: dict[str, dict] = {}
        self.launches: list[tuple[Launch, Optional[str]]] = []   # (launch, the session it resumes, None for a new one)
        self.stopped: list[Ref] = []
        self.refuse = ""

    def launch(self, l: Launch) -> Ref:
        return self._register(l, None)

    def send(self, session: str, l: Launch) -> Ref:
        return self._register(l, session)

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        run = self._runs.get(ref.run)
        if run is None:   # a run this fake never started: a process of an earlier life, gone
            return Events(alive=False)
        return Events(alive=run["alive"], exit_code=run["rc"], summary=run["summary"], steps=tuple(run["steps"][-steps:]) if steps else ())

    def kill(self, ref: Ref) -> None:
        self.stopped.append(ref)
        if run := self._runs.get(ref.run):
            run["alive"] = False

    # ------------------------------------------------------------ the test's script

    def say(self, run: str, text: str, kind: str = "say") -> None:
        self._runs[run]["steps"].append(Step(kind, text))

    def finish(self, run: str, *, result: str = "", cost: float = 0.0, turns: int = 1, rc: int = 0, error: bool = False) -> None:
        self._runs[run].update(alive=False, rc=rc, summary=Summary(cost=cost, turns=turns, error=error, result=result))

    def vanish(self, run: str) -> None:
        self._runs[run].update(alive=False, rc=None)

    def _register(self, l: Launch, resumes: Optional[str]) -> Ref:
        if self.refuse:
            raise LaunchError(self.refuse)
        self._pid += 1
        self.launches.append((l, resumes))
        self._runs[l.run] = {"alive": True, "rc": None, "summary": Summary(), "steps": []}
        return Ref(l.run, self._pid, l.session)
