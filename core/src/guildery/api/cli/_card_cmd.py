"""`debussy card <id> <verb> …`: mounted as it is (ADR 0013, "same words"); the grammar and the usage are `_card`'s. The words after
`card` go to it untouched; `debussy card help` prints the usage."""
from __future__ import annotations

import typer

from . import _card
from ._root import ctx_of, exit_with, words_after

NOUN = "card"
HELP = "An orchestrated card's journal: card <id> frame|ask|say|build|phase|agent|check|proof|ready|blocked|help|split|thread. `card help` says it all."


def command(ctx: typer.Context) -> None:
    c = ctx_of(ctx)
    exit_with(_card.main(words_after(c, NOUN), c.out, c.err, c.home, c.environ, c.service("journal")))
