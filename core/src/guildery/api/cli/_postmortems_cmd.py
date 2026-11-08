"""`debussy postmortems …`: mounted as it is (ADR 0013, "same words"); the grammar is `_postmortems`'s, the work
`guildery.service.postmortems.Postmortems`. Read-only. Exit 0 done, 1 no such report, 2 usage."""
from __future__ import annotations

import typer

from . import _postmortems
from ._root import ctx_of, exit_with, usage_text, words_after

NOUN = "postmortems"
HELP = "The task-masters' post-mortems and the Board Master's roll-ups (read-only): postmortems [--kind tm|bm] [filters] [--json] [<id>]."


def command(ctx: typer.Context) -> None:
    from guildery.service.postmortems import Postmortems
    c = ctx_of(ctx)
    postmortems = c.service("postmortems")
    try:
        code = _postmortems.main(words_after(c, NOUN), c.out, lambda: postmortems or Postmortems.for_tree(c.home, c.environ), err=c.err)
    except _postmortems.Usage as e:
        c.err.write(f"{e}\n")
        c.out.write(usage_text(_postmortems.USAGE))
        code = 2
    exit_with(code)
