"""budget: the Director's budget instruction, read and written in one place (operating/budget.json; the rules are domain/budget_order.py).

  read() -> Standing | None   what the file says now: each level active until its deadline (an expired one stays, as expired)
  set(order)                  the console's instruction: operating/budget.json (`guildery.conf` reads it: the same figures for every
                              script), or no file when everything is normal; the governor gets it as a message, to steer by it and
                              confirm; then the tick is woken. `order` is `budget_order.parse(...)`'s, already checked

A reader builds `Budget(home)` alone. To `set`: `settings` (guildery.conf: POOL_SET, IMPROVE_SET, for the message's figures), `post`
(how the Director's words reach the governor: `Talk.post`) and `switches` (which wakes the tick) are needed; `clock` is an aware datetime.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

from guildery.domain import budget_order as rules
from guildery.domain.moment import PARIS
from guildery.repository.state_store import StateStore
from guildery.service.switches import Switches

FILE = "operating/budget.json"


class Budget:
    def __init__(self, home: Path | str, *, settings=None, post: Callable[..., str] | None = None, switches: Switches | None = None,
                 clock: Callable[[], datetime] | None = None):
        self._home = Path(home)
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._store = StateStore(self._home, self._clock)
        self._settings, self._post, self._switches = settings, post, switches

    def read(self) -> rules.Standing | None:
        return rules.read(self._store.read(FILE), self._clock())

    def set(self, order: rules.Order) -> None:
        """OSError when the disk refuses; the file is written before the message, the message before the tick."""
        now = self._clock()
        doc = order.document(now)
        if doc is not None:
            self._store.write(FILE, doc)
        else:
            (self._home / FILE).unlink(missing_ok=True)
        g = self._settings.get
        self._post(order.brief(now, _count(g("POOL_SET")), _count(g("IMPROVE_SET"))), meta={"budget": order.tags()})
        self._switches.wake(drive=False)


def _count(value: str) -> int:
    try:
        return int(value or 0)
    except ValueError:
        return 0
