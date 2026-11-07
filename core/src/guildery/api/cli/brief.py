"""bin/brief's entry point: the Director's reader on every open ask (Director 2026-10-01).

  brief scan        each tick: start a reader on open asks without a card
  brief <key>       start one now (also after the Director asked for a re-read)

A reader session (core/prompts/director-reader.md) reads one ask from bridge/asks.md as the Director would,
gathers what it points to, and writes the decision card bridge/briefs/<key>.json: enough to decide, short enough to
read. The console shows that card in place of the raw ask; a card it can't make decidable goes back to the governor
(verdict "bounced"). The Director's "pas assez clair" from the console writes bridge/briefs/<key>.redo (his note):
the next scan re-reads with it. An edited ask gets a new key, hence a new card.
"""
from __future__ import annotations

import sys
from pathlib import Path

from guildery.api.cli.converse import guildery_spawn, say
from guildery.service.converse import Converse, ConverseError


def main(argv: list[str], *, converse: Converse | None = None, home: Path | str | None = None) -> int:
    if argv not in (["scan"],) and len(argv) != 1:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    home = Path(home or next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[4]))
    cv = converse or Converse.open(home, guildery_spawn(home), say=say)
    try:
        for line in cv.brief("" if argv == ["scan"] else argv[0]):
            print(line)
    except ConverseError as e:
        print(e.reason, file=sys.stderr)
        return e.code
    return 0
