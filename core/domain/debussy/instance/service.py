"""service: `Keeper`, the instance as Debussy acts on it from its edges. One object for the console, the gateway and the CLI; behind
it, the instance's versions (`update`) and its upkeep (`upkeep`: its session, its restart).

    about()             which Debussy runs (its version, the checkout it runs from), for which instance (None: bare)
    check()             the versions of Debussy published above the running one, checked now (and kept)
    known()             the last check, or one now when none is known (the gateway checks on its own, at start and every 6 h)
    state()             the instance's session, the definition as its file says it now, whether a restart would change it, a restart asked
    tell(text, caller)  to the instance's session, started the first time with its brief
    restart(caller)     ask the `debussy start` that runs to restart
    update(caller)      ask the `debussy start` that runs to update Debussy's checkout (pull, sync) and restart on the new code; the
                        Director's alone; refused to an installed Debussy, which an update moves to another published version"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from debussy.instance.update import UpdateCheck, Updates
from debussy.instance.upkeep import Restart, Upkeep, UpkeepState
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import refused
from debussy.kernel.instance import Instance, debussy_version
from debussy.session import Told


class About(BaseModel):
    """What runs: Debussy's version, and the instance it runs for (None: Debussy runs bare, as for its own tests)."""

    debussy: str
    checkout: Path | None = None  # Debussy runs from this checkout (a dev instance, or Debussy's own work); None: installed
    instance: Instance | None


def about(instance: Instance | None, checkout: Path | None = None) -> About:
    return About(debussy=debussy_version(), checkout=checkout, instance=instance)


class Keeper:
    def __init__(self, definition: Instance | None, checkout: Path | None, updates: Updates, upkeep: Upkeep):
        self.definition, self._checkout, self._updates, self._upkeep = definition, checkout, updates, upkeep

    def about(self) -> About:
        return about(self.definition, self._checkout)

    def check(self) -> UpdateCheck:
        return self._updates.check()

    def known(self) -> UpdateCheck:
        return self._updates.known()

    def state(self) -> UpkeepState:
        return self._upkeep.state()

    def tell(self, text: str, caller: Caller = DIRECTOR) -> Told:
        return self._upkeep.tell(text, caller)

    def restart(self, caller: Caller = DIRECTOR) -> Restart:
        return self._upkeep.restart(caller)

    def update(self, caller: Caller = DIRECTOR) -> Restart:
        if self.definition is not None and self._checkout is None:
            raise refused("INSTALLED", "Debussy est installé, pas tiré d'un checkout : sa mise à jour change la version épinglée (à venir)")
        return self._upkeep.update(caller)
