"""agent_fake: an AgentRunner that runs nothing, for tests.

`start` and `send` only register the run (the launches are kept in `launches`, with the session each
one resumes); the test then plays what the agent does: `say` adds a step, `finish` ends the run with a
result, a cost and an exit code, `vanish` makes the process disappear with no exit code (a lost run).
`events` answers from that script, like ClaudeCli's, `stop` is recorded in `stopped`.
"""
from __future__ import annotations

from typing import Optional

from guildery.repository.agent_runner import Context, Events, Launch, Ref, Step, Summary, TAIL_BYTES


class FakeAgent:
    def __init__(self, first_pid: int = 4000):
        self._pid = first_pid
        self._runs: dict[str, dict] = {}
        self.launches: list[tuple[Launch, Optional[str]]] = []   # (launch, the session it resumes, None for a new one)
        self.stopped: list[Ref] = []

    def start(self, launch: Launch) -> Ref:
        return self._register(launch, None, launch.id)

    def send(self, session: str, launch: Launch) -> Ref:
        return self._register(launch, session, session)

    def events(self, ref: Ref, steps: int = 0, tail_bytes: int = TAIL_BYTES) -> Events:
        run = self._runs.get(ref.id)
        if run is None:   # a run this fake never started: a process of an earlier life, gone
            return Events(alive=False, session=ref.session or ref.id, transcript=ref.transcript)
        return Events(alive=run["alive"], exit_code=run["rc"], session=run["session"], transcript=run["transcript"],
                      summary=run["summary"], context=run["context"], last_event=run["last"],
                      steps=tuple(run["steps"][-steps:]) if steps else ())

    def stop(self, ref: Ref) -> None:
        self.stopped.append(ref)
        run = self._runs.get(ref.id)
        if run:
            run["alive"] = False

    # ------------------------------------------------------------ the test's script

    def say(self, run_id: str, text: str, kind: str = "say", at: Optional[str] = None) -> None:
        self._runs[run_id]["steps"].append(Step(at, kind, text))
        self._runs[run_id]["last"] = "assistant"

    def finish(self, run_id: str, *, result: str = "", cost: float = 0.0, turns: int = 1, rc: int = 0,
               error: bool = False, capped: bool = False, usage: Optional[dict] = None,
               context: Optional[Context] = None) -> None:
        run = self._runs[run_id]
        run.update(alive=False, rc=rc, context=context, last="result",
                   summary=Summary(cost=cost, cost_est=cost, turns=turns, error=error, capped=capped, result=result, usage=usage))

    def progress(self, run_id: str, *, cost_est: float, transcript: Optional[str] = None) -> None:
        """The run goes on: it has cost `cost_est` so far and its transcript is known."""
        run = self._runs[run_id]
        run["summary"] = Summary(cost=cost_est, cost_est=cost_est)
        if transcript:
            run["transcript"] = transcript

    def vanish(self, run_id: str) -> None:
        self._runs[run_id].update(alive=False, rc=None)

    # --------------------------------------------------------------- internal

    def _register(self, launch: Launch, resumes: Optional[str], session: str) -> Ref:
        self._pid += 1
        self.launches.append((launch, resumes))
        self._runs[launch.id] = {"alive": True, "rc": None, "session": session, "transcript": None, "summary": Summary(),
                                 "context": None, "last": "", "steps": []}
        return Ref(launch.id, self._pid, session, None)
