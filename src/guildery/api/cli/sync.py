"""bin/sync's entry point: push the Guildery's main to origin (the work is `guildery.service.sync.Sync`).

  bin/sync        (no argument; the home is the repository's main worktree, whichever worktree this runs from)

Exit 0 always (a lock timeout, a failed fetch or push is an event and a notice; the next pass catches up), but 1 on usage
(arguments, no main worktree)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable, Optional, Sequence

from guildery.repository.git import Git, GitError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.ledger import Ledger
from guildery.service.notify import Notify
from guildery.service.sync import Sync


def main(argv: Sequence[str], *, home: Path | str, tell: Optional[Callable[[str], None]] = None) -> int:
    if argv:
        print("usage: bin/sync", file=sys.stderr)
        return 1
    try:
        common = Git(home).read("rev-parse", "--path-format=absolute", "--git-common-dir")
    except GitError as e:
        print(e.stderr.strip(), file=sys.stderr)
        return 1
    if not common.endswith("/.git"):
        print(f"sync: no main worktree at {common}", file=sys.stderr)
        return 1
    main_home = Path(common[: -len("/.git")])
    settings = Settings.load(main_home)
    store = StateStore(main_home)

    def notify(text: str) -> None:
        try:
            (tell or Notify.open(main_home).send)(text)
        except Exception:   # a notice never fails the sync
            pass

    result = Sync(Git(main_home), store, Ledger(store, settings, home=main_home), notify,
                  wait=settings.number("SYNC_LOCK_WAIT_S", 300)).run()
    if result.message:
        print(result.message, file=sys.stderr if result.kind in ("refused", "failed") else sys.stdout)
    return 0
