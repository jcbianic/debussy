"""debussy_usage: the console's use, traced on this machine so that it can be improved (Self Analytics, ADR 0086, card 104).

Its console layer (`console/`) sends batches of closed events to `POST /usage/events` (`gateway`); `events` is their vocabulary,
checked here, `catalogue` the words of the console's sources an element may be named by, `store` the day's files in
`<runtime>/extensions/usage/`, `service` what records a batch. Interface: `NAME`, `OPTIONS`, `wire`, `options`."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from debussy.kernel.extension import config

if TYPE_CHECKING:
    from debussy.build import Debussy

NAME = "usage"
OPTIONS = {"days", "board"}  # the keys its table `[extensions.usage]` may hold
DAYS = 30


def options(debussy: Debussy) -> tuple[int, str | None]:
    """The extension's configuration, `days` (1 to 365, 30 by default) and `board`; raises ValueError on what it does not accept."""
    table = config(debussy.settings.instance, NAME)
    if unknown := sorted(set(table) - OPTIONS):
        raise ValueError(f"clé inconnue {unknown[0]!r}")
    days, board = table.get("days", DAYS), table.get("board")
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 365:
        raise ValueError("days : un entier de 1 à 365")
    if board is not None and not isinstance(board, str):
        raise ValueError("board : une chaîne")
    return days, board


def wire(debussy: Debussy) -> None:
    """What Debussy calls at start: reads and checks the configuration, and takes over once the folder of before (`<runtime>/usage/`)
    into `<runtime>/extensions/usage/` (card 446). Creates no file: when both exist the new one is kept, the old left, and said."""
    options(debussy)
    runtime = debussy.settings.runtime
    old, new = runtime / NAME, runtime / "extensions" / NAME
    if not old.is_dir():
        return
    if new.exists():
        logging.getLogger(__name__).warning("usage : %s et %s existent ; le second est gardé, le premier laissé", old, new)
        return
    new.parent.mkdir(parents=True, exist_ok=True)
    old.rename(new)
