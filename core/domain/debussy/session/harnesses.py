"""harnesses: the router of the runners, one adapter per harness (ADR 0090, D2).

`Harnesses` is itself an `AgentRunner`, so `Sessions` knows nothing of it: a run goes to the adapter of its session's harness, by the
`Launch` for `launch` and `send`, by the `Ref` for `observe` and `kill`. A harness with no adapter wired fails the launch naming it
(a `LaunchError`); a run of one is read as gone and has nothing to kill."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from debussy.session.runner import AgentRunner, Events, Launch, LaunchError, Ref


class Harnesses:
    def __init__(self, runners: Mapping[str, AgentRunner]):
        self._runners = dict(runners)

    def launch(self, launch: Launch) -> Ref:
        self._here(launch)
        return replace(self._of(launch.harness).launch(launch), harness=launch.harness)

    def send(self, session: str, launch: Launch) -> Ref:
        self._here(launch)
        return replace(self._of(launch.harness).send(session, launch), harness=launch.harness)

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        runner = self._runners.get(ref.harness)
        return runner.observe(ref, steps) if runner is not None else Events(alive=False)

    def kill(self, ref: Ref) -> None:
        if (runner := self._runners.get(ref.harness)) is not None:
            runner.kill(ref)

    def ready(self, harness: str) -> str:
        if (runner := self._runners.get(harness)) is None:
            return f"pas d'adaptateur pour le harnais {harness!r}"
        return runner.ready(harness)

    @staticmethod
    def _here(launch: Launch) -> None:
        """A run for a runner is never launched on this machine (ADR 0106): the seam that reaches it is not wired yet."""
        if launch.runner:
            raise LaunchError(
                f"l'atelier {launch.runner!r} n'est pas encore joignable : un run d'atelier ne se lance pas sur cette machine"
            )

    def _of(self, harness: str) -> AgentRunner:
        try:
            return self._runners[harness]
        except KeyError:
            raise LaunchError(f"pas d'adaptateur pour le harnais {harness!r}") from None
