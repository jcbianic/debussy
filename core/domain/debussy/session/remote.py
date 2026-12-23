"""remote: a session at a runner, as an adapter of `AgentRunner` that runs nothing here (ADR 0106, D3): it writes orders and reads them.

  launch(l) / send(s, l)   write the order `run.launch` / `run.send`: its body is the `Launch` without its token (the run's token is minted
                           at the take, never written), its ref the run's id
  observe(ref, n)          the run from its order: not taken, it waits (`Events.waiting`); not taken and its runner silent, it is
                           cancelled and withdrawn (`Events.withdrawn`)
  verbatim(ref)            the run's whole trace, read again from the stream the runner pushed (None: the order is not taken)
  skills(ref)              the skills it called, from the same stream (none: the order is not taken)
  kill(ref)                an order not taken is cancelled

It is given to `Harnesses` (`remote=`), which sends it every run of a session that works at a runner. It names no harness."""

from __future__ import annotations

import contextlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path

from pydantic import TypeAdapter

from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError
from debussy.runners import Order, Runners
from debussy.session.local import StreamReader
from debussy.session.places import PlaceKey
from debussy.session.runner import Events, Launch, LaunchError, Ref
from debussy.session.stream import Summary
from debussy.session.trace import RunTrace

LAUNCH = "run.launch"
SEND = "run.send"
KILL = "run.kill"
_BODY = TypeAdapter(Launch)


class Remote:
    def __init__(self, runners: Runners, readers: Mapping[str, StreamReader] | None = None, *, clock: Callable[[], str] = now):
        """`readers`: for each harness a runner can run, the reader of its stream (`local.StreamReader`)."""
        self._runners = runners
        self._readers = dict(readers or {})
        self._clock = clock

    def launch(self, launch: Launch) -> Ref:
        return self._write(LAUNCH, launch, launch)

    def send(self, session: str, launch: Launch) -> Ref:
        return self._write(SEND, launch, replace(launch, session=session))

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        order = self._order(ref.run)
        if order is None or not order.taken_at:
            return self._waiting(ref, order)
        if order.report is not None and order.report.why:
            return Events(alive=False, withdrawn=order.report.why)
        summary, steps_, trace = (
            self._readers[ref.harness].light(self._runners.stream(order.id))
            if ref.harness in self._readers
            else ((Summary(), (), RunTrace()))
        )
        done = order.report
        return Events(
            alive=not order.ended_at,
            exit_code=done.code if done else None,
            summary=summary,
            steps=steps_[-steps:] if steps else (),
            trace=trace,
            native=done.native if done else "",
            transcript=PlaceKey(done.transcript) if done and done.transcript else None,
        )

    def verbatim(self, ref: Ref) -> RunTrace | None:
        """The run's whole trace, read again from the stream the runner pushed; None when the order was not taken or the harness has no reader."""
        pushed = self._pushed(ref)
        return self._readers[ref.harness].whole(pushed) if pushed is not None else None

    def skills(self, ref: Ref) -> Sequence[str]:
        pushed = self._pushed(ref)
        return self._readers[ref.harness].skills(pushed) if pushed is not None else ()

    def ready(self, harness: str, runner: str = "") -> str:
        return "" if harness in self._readers else f"le harnais {harness!r} n'est pas encore à l'atelier"

    def kill(self, ref: Ref) -> None:
        order = self._order(ref.run)
        if order is None or order.cancelled_at or order.ended_at:
            return
        if not order.taken_at:
            self._runners.cancel(order.id)
            return
        with contextlib.suppress(DomainError):  # a runner now absent cannot be told: its run is read as it ends, or is lost
            self._runners.order(ref.runner, KILL, json.dumps({"order": order.id}), ref.run)

    def _write(self, kind: str, launch: Launch, body: Launch) -> Ref:
        if why := self.ready(launch.harness, launch.runner):
            raise LaunchError(why)
        text = json.dumps(
            {k: v for k, v in _BODY.dump_python(body, mode="json").items() if k != "token"}
        )  # no token: it is minted at the take
        try:
            self._runners.order(launch.runner, kind, text, launch.run)
        except DomainError as e:
            raise LaunchError(e.why) from e
        return Ref(launch.run, None, launch.session, runner=launch.runner)

    def _order(self, run: str) -> Order | None:
        found = [o for o in self._runners.orders_of(run) if o.kind in (LAUNCH, SEND)]
        return found[-1] if found else None

    def _pushed(self, ref: Ref) -> Path | None:
        """The stream the runner pushed of a run; None when its order was not taken or its harness has no reader."""
        order = self._order(ref.run)
        if order is None or not order.taken_at or ref.harness not in self._readers:
            return None
        return self._runners.stream(order.id)

    def _waiting(self, ref: Ref, order: Order | None) -> Events:
        """An order not taken waits; its runner silent, it is cancelled (the runner will not take it later) and the run withdrawn."""
        if order is None:  # being written: the launch is still on its way
            return Events(alive=True, waiting=True)
        if order.cancelled_at:
            return Events(alive=False, withdrawn="ordre annulé")
        if why := self._runners.absent(ref.runner, self._clock()):
            self._runners.cancel(order.id)
            return Events(alive=False, withdrawn=why)
        return Events(alive=True, waiting=True)
