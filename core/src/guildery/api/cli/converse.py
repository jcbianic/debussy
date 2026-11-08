"""bin/converse's entry point: one turn of a Director conversation, told to its session in-process (Sessions.tell)."""
from __future__ import annotations

import sys
from pathlib import Path

from guildery.service.converse import Converse, ConverseError

USAGE = "usage: converse <agent> <thread>"


def guildery_spawn(home: Path):
    """LEGACY (`bin/guildery` is gone, ADR 0013): the runner `Converse.open` no longer takes; the callers still pass it, nothing
    is run from here."""
    return None


def say(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


def main(argv: list[str], *, converse: Converse | None = None, home: Path | str | None = None) -> int:
    if len(argv) < 2 or not argv[0] or not argv[1]:
        print(f"converse: {USAGE}", file=sys.stderr)
        return 1
    home = Path(home or next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[4]))
    cv = converse or Converse.open(home, guildery_spawn(home), say=say)
    try:
        t = cv.turn(argv[0], argv[1])
    except ConverseError as e:
        print(e.reason, file=sys.stderr)
        return e.code
    sys.stdout.write(t.out)
    sys.stderr.write(t.err)
    return t.rc
