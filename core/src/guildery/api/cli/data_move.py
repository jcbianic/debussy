"""bin/data-move: move an instance's data under instance/<id>/data/ (the work is `guildery.service.data_move.DataMove`).
  data-move [--instance <id>]            say what would move (nothing is touched)
  data-move [--instance <id>] --apply    move it, leaving links at the old paths. Exit 0 done, 1 refused, 2 bad usage."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Sequence

from guildery.domain import layout
from guildery.service.data_move import DataMove


def main(argv: Sequence[str], *, home: Path | str, out=None, err=None) -> int:
    out, err, home = out or sys.stdout, err or sys.stderr, Path(home)
    args, apply, chosen = list(argv), False, os.environ.get("GUILDERY_INSTANCE", "")
    while args:
        a = args.pop(0)
        if a == "--apply":
            apply = True
        elif a == "--instance" and args:
            chosen = args.pop(0)
        else:
            print("usage: data-move [--instance <id>] [--apply]", file=err)
            return 2
    inst = home / "instance" / chosen if chosen else layout.instance_dir(home)
    if inst == home or not inst.is_dir():
        print("data-move: no instance chosen (--instance <id> or GUILDERY_INSTANCE)", file=err)
        return 2
    mover = DataMove(home, inst)
    r = mover.apply() if apply else None
    steps = r.steps if r else mover.plan()
    for s in steps:
        print(f"{s.action:9} {s.rel}" + (f"  ({s.note})" if s.note else ""), file=out)
    if not apply:
        print(f"dry run: nothing touched. {sum(s.action == 'move' for s in steps)} folder(s) would move to {mover.data}; --apply does it.", file=out)
        return 0
    return r.code
