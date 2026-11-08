"""`debussy incidents …`: mounted as it is (ADR 0013, "same words"); the grammar is `_incidents`'s, the work
`guildery.service.supervision.Supervision.incidents`. Read-only. Exit 0 done, 2 usage."""
from __future__ import annotations

import typer

from . import _incidents
from ._root import ctx_of, exit_with, usage_text, words_after

NOUN = "incidents"
HELP = "The event log's incidents, aggregated or listed (read-only): incidents [--days N] [--json] [--list] [--cause C] [--card ID] [--board B]."


def command(ctx: typer.Context) -> None:
    from guildery.service.supervision import Supervision
    c = ctx_of(ctx)
    supervision = c.service("supervision")
    try:
        code = _incidents.main(words_after(c, NOUN), c.out, lambda: supervision or Supervision.for_tree(c.home, c.environ))
    except _incidents.Usage as e:
        c.err.write(f"{e}\n")
        c.out.write(usage_text(_incidents.USAGE))
        code = 2
    exit_with(code)
