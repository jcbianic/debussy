"""agent_fake: an AgentRunner that runs nothing, for tests (the four verbs of ADR 0013 D10).

`launch` and `send` only register the run (the launches are kept in `launches`, with the session each
one resumes); the test then plays what the agent does: `say` adds a step, `progress` a cost so far, `finish` ends
the run with a result, a cost and an exit code, `vanish` makes the process disappear with no exit code (a lost run).
`observe` answers from that script, like ClaudeLocal's; `kill` is recorded in `stopped`. `refuse`, when set, makes
the next launches and sends raise CloudError with it (a launch that started nothing).
"""
from __future__ import annotations

from typing import Optional

from guildery.repository.agent_runner import CloudError, Context, Events, Launch, Ref, Step, Subagent, Summary, TAIL_BYTES


class FakeAgent:
    def __init__(self, first_pid: int = 4000):
        self._pid = first_pid
        self._runs: dict[str, dict] = {}
        self.launches: list[tuple[Launch, Optional[str]]] = []   # (launch, the session it resumes, None for a new one)
        self.stopped: list[Ref] = []
        self.refuse = ""                                          # why the next launches and sends fail, when set

    def launch(self, l: Launch) -> Ref:
        return self._register(l, None, l.session)

    def send(self, session: str, l: Launch) -> Ref:
        return self._register(l, session, session)

    def observe(self, ref: Ref, steps: int = 0, tail_bytes: int = TAIL_BYTES) -> Events:
        run = self._runs.get(ref.run)
        if run is None:   # a run this fake never started: a process of an earlier life, gone
            return Events(alive=False, session=ref.session or ref.run, transcript=ref.transcript)
        return Events(alive=run["alive"], exit_code=run["rc"], session=run["session"], transcript=run["transcript"],
                      summary=run["summary"], context=run["context"], last_event=run["last"],
                      steps=tuple(run["steps"][-steps:]) if steps else (),
                      subagents=tuple(run["subagents"]) if steps else ())

    def kill(self, ref: Ref) -> None:
        self.stopped.append(ref)
        run = self._runs.get(ref.run)
        if run:
            run["alive"] = False

    # ------------------------------------------------------------ the test's script

    def say(self, run: str, text: str, kind: str = "say", at: Optional[str] = None) -> None:
        self._runs[run]["steps"].append(Step(at, kind, text))
        self._runs[run]["last"] = "assistant"

    def subagent(self, run: str, sub: Subagent) -> None:
        self._runs[run]["subagents"].append(sub)

    def finish(self, run: str, *, result: str = "", cost: float = 0.0, turns: int = 1, rc: int = 0,
               error: bool = False, capped: bool = False, usage: Optional[dict] = None,
               context: Optional[Context] = None) -> None:
        self._runs[run].update(alive=False, rc=rc, context=context, last="result",
                               summary=Summary(cost=cost, cost_est=cost, turns=turns, error=error, capped=capped, result=result, usage=usage))

    def progress(self, run: str, *, cost_est: float, transcript: Optional[str] = None) -> None:
        """The run goes on: it has cost `cost_est` so far and its transcript is known."""
        r = self._runs[run]
        r["summary"] = Summary(cost=cost_est, cost_est=cost_est)
        if transcript:
            r["transcript"] = transcript

    def vanish(self, run: str) -> None:
        self._runs[run].update(alive=False, rc=None)

    # --------------------------------------------------------------- internal

    def _register(self, l: Launch, resumes: Optional[str], session: str) -> Ref:
        if self.refuse:
            raise CloudError(self.refuse)
        self._pid += 1
        self.launches.append((l, resumes))
        self._runs[l.run] = {"alive": True, "rc": None, "session": session, "transcript": None, "summary": Summary(),
                             "context": None, "last": "", "steps": [], "subagents": []}
        return Ref(l.run, self._pid, session, None)
