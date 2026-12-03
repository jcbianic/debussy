"""serve: the runner's half of the orders (ADR 0106, D1). `serve(hub, performers, folder).turn()` takes the orders its Hub gives, in
order and never one twice (what it has taken, and the secret of a take still under way, is kept in `<folder>/state.json`, so a restart goes on from there), and entrusts each to
the performer of its family (`<family>.<verb>`); a family with no performer here gets a refusal, `pas de cette sorte ici`. Each turn ends
by letting every performer move its orders on (`pump`): stream pushed, ends reported."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from debussy.runners.hub import Hub
from debussy.runners.views import Order, Report


class Performer(Protocol):
    """One family of orders, at the runner. `perform`: an order just taken with its `secret`; a `Report` when it is over at once (a refusal, a
    kill), `None` when it goes on. `pump`: move on the orders that go on."""

    def perform(self, order: Order, secret: str, hub: Hub) -> Report | None: ...
    def pump(self, hub: Hub) -> None: ...


class Serve:
    def __init__(self, hub: Hub, performers: Mapping[str, Performer], folder: Path):
        self._hub, self._performers, self._state = hub, dict(performers), folder / "state.json"
        folder.mkdir(parents=True, exist_ok=True)

    def turn(self) -> None:
        """Take and perform what is pending. The secret of a take is kept before the order is performed: a turn that fails after it
        (a report lost, a link cut) takes the same order again under that secret. A take whose answer was lost left no secret: the order
        is then taken again with none, which the Hub allows its own runner, never leaving it taken for good."""
        state = self._read()
        for order in self._hub.pending(int(state.get("after", 0)), 0):
            performer = self._performers.get(order.kind.split(".", 1)[0])
            former = str(state["secret"]) if state.get("order") == order.id else ""
            taken = self._hub.take(order.id, former)
            self._write({**state, "order": order.id, "secret": taken.secret})
            report = (
                Report(code=1, why=f"pas de cette sorte ici : {order.kind}")
                if performer is None
                else performer.perform(order, taken.secret, self._hub)
            )
            if report is not None:
                self._hub.report(order.id, report)
            state = {"after": order.id}
            self._write(state)
        for performer in self._performers.values():
            performer.pump(self._hub)

    def _read(self) -> dict[str, int | str]:
        try:
            read = json.loads(self._state.read_text())
            return read if isinstance(read, dict) else {}
        except OSError, ValueError:
            return {}

    def _write(self, state: dict[str, int | str]) -> None:
        self._state.write_text(json.dumps(state))


def serve(hub: Hub, performers: Mapping[str, Performer], folder: Path) -> Serve:
    return Serve(hub, performers, folder)
