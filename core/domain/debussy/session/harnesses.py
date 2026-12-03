"""harnesses: the router of the runners, one adapter per harness (ADR 0090, D2).

`Harnesses` is itself an `AgentRunner`, so `Sessions` knows nothing of it: a run goes to the adapter of its session's harness, by the
`Launch` for `launch` and `send`, by the `Ref` for `observe` and `kill`. It is given the adapters and reads from each the harnesses it
runs (`traits`): no name is written here, and the first adapter's is the harness of a session that names none. A harness with no
adapter wired fails the launch naming it (a `LaunchError`); a run of one is read as gone and has nothing to kill.

A session of a `cloud` harness (`Traits.cloud`) is never at a runner: `ready`, `launch` and `send` refuse it with its reason, and it
does not fall back on the seat (ADR 0115, D10).

A run of a session at a runner (`Launch.runner`, `Ref.runner`) goes to `remote` (`Remote`, ADR 0106, D3), whatever its harness: it writes the order
the runner takes. Wired with none, such a run is never launched on this machine, and says so (`_here`)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from debussy.session.remote import Remote
from debussy.session.runner import AgentRunner, Events, Launch, LaunchError, Ref, Traits


class Harnesses:
    def __init__(self, runners: Sequence[AgentRunner], remote: Remote | None = None):
        self._remote = remote
        self._traits = tuple(t for r in runners for t in r.traits())
        self._runners = {t.harness: r for r in runners for t in r.traits()}

    def launch(self, launch: Launch) -> Ref:
        self._not_for_a_workshop(launch.harness, launch.runner)
        if launch.runner and self._remote is not None:
            return replace(self._remote.launch(launch), harness=launch.harness)
        self._here(launch)
        return replace(self._of(launch.harness).launch(launch), harness=launch.harness)

    def send(self, session: str, launch: Launch) -> Ref:
        self._not_for_a_workshop(launch.harness, launch.runner)
        if launch.runner and self._remote is not None:
            return replace(self._remote.send(session, launch), harness=launch.harness)
        self._here(launch)
        return replace(self._of(launch.harness).send(session, launch), harness=launch.harness)

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        if ref.runner and self._remote is not None:
            return self._remote.observe(ref, steps)
        runner = self._runners.get(ref.harness)
        return runner.observe(ref, steps) if runner is not None else Events(alive=False)

    def kill(self, ref: Ref) -> None:
        if ref.runner and self._remote is not None:
            self._remote.kill(ref)
        elif (runner := self._runners.get(ref.harness)) is not None:
            runner.kill(ref)

    def ready(self, harness: str, runner: str = "") -> str:
        if why := self._cloud_at(harness, runner):
            return why
        if runner and self._remote is not None:
            return self._remote.ready(harness, runner)
        if (adapter := self._runners.get(harness)) is None:
            return f"pas d'adaptateur pour le harnais {harness!r}"
        return adapter.ready(harness)

    def _cloud_at(self, harness: str, runner: str) -> str:
        """Why a session of a `cloud` harness cannot be at a workshop (ADR 0115, D10), or "": it is born at the seat and spends on its account, which
        a Director who has a workshop is never made to do (ADR 0106, D5); it does not fall back on the seat either."""
        if runner and any(t.harness == harness and t.cloud for t in self._traits):
            return (
                f"une session cloud ne part pas pour l'atelier {runner!r} : elle naît au siège et dépense sur son compte, "
                "ce qu'un Directeur qui a son atelier n'a pas à faire"
            )
        return ""

    def _not_for_a_workshop(self, harness: str, runner: str) -> None:
        if why := self._cloud_at(harness, runner):
            raise LaunchError(why)

    @staticmethod
    def _here(launch: Launch) -> None:
        """A run for a runner is never launched on this machine (ADR 0106): the seam that reaches it is not wired yet."""
        if launch.runner:
            raise LaunchError(
                f"l'atelier {launch.runner!r} n'est pas encore joignable : un run d'atelier ne se lance pas sur cette machine"
            )

    def traits(self) -> Sequence[Traits]:
        return self._traits

    def _of(self, harness: str) -> AgentRunner:
        try:
            return self._runners[harness]
        except KeyError:
            raise LaunchError(f"pas d'adaptateur pour le harnais {harness!r}") from None
