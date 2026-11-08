"""schema: Debussy's one ledger, `runtime/debussy.sqlite`. Every brick's tables live in it, so a card can reference its session and
its board, a read can join them, and one transaction can span them.

Its history is `MIGRATIONS`, in order, across bricks: each entry is one brick's change, whose SQL lives in that brick (`store.py`).
A schema change is a new constant in the brick and a new entry at the END of this tuple, never an edit of an old one; the file's
`user_version` counts the entries applied (`kernel.sqlite.Ledger`).

Each table belongs to one brick, and only that brick's store writes it. Another brick may reference it (a foreign key on its id) and
read it in a join; it changes it only through the owner's interface."""

from __future__ import annotations

from pathlib import Path

from debussy.kernel.sqlite import Ledger
from debussy.session import store as session

MIGRATIONS: tuple[str, ...] = (
    session.SCHEMA_V1,  # 1. sessions, runs, events, messages
    session.SCHEMA_V2,  # 2. sessions.effort
    session.SCHEMA_V3,  # 3. sessions.title, sessions.role; owner and sender by session id
)

LEGACY = "sessions.sqlite"  # the Session brick's own file before the one ledger: its v1 is the ledger's v1


def open_ledger(path: Path | str) -> Ledger:
    """The ledger at `path`, created or migrated to `MIGRATIONS`. `:memory:` is a private one, for a test."""
    if str(path) != ":memory:":
        _adopt_legacy(Path(path))
    return Ledger(path, MIGRATIONS)


def _adopt_legacy(path: Path) -> None:
    """A host that ran Debussy before the one ledger has `sessions.sqlite` beside it: it becomes the ledger, its sessions kept.
    (To delete once no host has such a file.)"""
    old = path.with_name(LEGACY)
    if path.exists() or not old.exists():
        return
    for suffix in ("", "-wal", "-shm"):
        if (src := old.with_name(old.name + suffix)).exists():
            src.rename(path.with_name(path.name + suffix))
