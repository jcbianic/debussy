"""bin/committee's entry point: run a steering committee the Director convened."""
from __future__ import annotations

import sys
from pathlib import Path

from guildery.api.cli.converse import guildery_spawn
from guildery.service.converse import Converse


def main(argv: list[str], *, converse: Converse | None = None, home: Path | str | None = None) -> int:
    if not argv or not argv[0]:
        print("committee: usage: committee <convocation.md>", file=sys.stderr)
        return 1
    home = Path(home or next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[4]))
    cv = converse or Converse.open(home, guildery_spawn(home))
    try:
        r = cv.committee(argv[0])
    except OSError as e:
        print(f"committee: {e}", file=sys.stderr)
        return 1
    sys.stdout.write(r.out)
    sys.stderr.write(r.err)
    return r.rc
