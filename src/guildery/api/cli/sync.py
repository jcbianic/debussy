"""bin/sync's entry point: push the Guildery's main to origin (the work is `guildery.service.sync.Sync`).

  bin/sync        (no argument; the home is the repository's main worktree, whichever worktree this runs from)

Exit 0 always (a lock timeout, a failed fetch or push is an event and a notice; the next pass catches up), but 1 on usage
(arguments, no main worktree)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable, Optional, Sequence

from guildery.service.sync import NotFound, Sync


def main(argv: Sequence[str], *, home: Path | str, tell: Optional[Callable[[str], None]] = None) -> int:
    if argv:
        print("usage: bin/sync", file=sys.stderr)
        return 1
    try:
        sync = Sync.open(home, tell)
    except NotFound as e:
        print(e, file=sys.stderr)
        return 1
    result = sync.run()
    if result.message:
        print(result.message, file=sys.stderr if result.kind in ("refused", "failed") else sys.stdout)
    return 0
