"""sqlite: the machinery of a ledger in one SQLite file. Debussy has one (`debussy.schema`), shared by every brick's store.

The schema is a tuple of migrations; the file's `PRAGMA user_version` says how many were applied. A new version is a new entry at the
end of the tuple, never an edit of an old one: opening the file applies the missing ones in order, each in its own transaction, and a
file newer than the code is refused. WAL mode and a busy timeout let several processes share the file (the gateway, the CLI); one
connection is shared by the threads of a process and by every brick wired on it, so they serialise their use on `ledger.lock` (one
transaction at a time on the connection). `:memory:` is a private database, for a test.

    ledger = Ledger("runtime/debussy.sqlite", MIGRATIONS)
    with ledger.lock, ledger.transaction(): ledger.db.execute(...)      # kept, or nothing is"""

from __future__ import annotations

import contextlib
import sqlite3
import threading
import weakref
from collections.abc import Iterator
from pathlib import Path


class Ledger:
    def __init__(self, path: Path | str, migrations: tuple[str, ...]):
        self._path = str(path)
        self._migrations = migrations
        self.migrated_from = 0  # the version the file was at when opened (0: a new file)
        self.lock = threading.RLock()  # the connection's one user at a time: every brick on this ledger, every thread of the process
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self._path, isolation_level=None, check_same_thread=False)
        if self._path != ":memory:":
            self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.row_factory = sqlite3.Row
        weakref.finalize(self, self.db.close)  # closed when the ledger goes, whatever order the collector frees them in
        self._migrate()

    @property
    def path(self) -> str:
        return self._path

    @property
    def version(self) -> int:
        """The schema version of the file: how many migrations it has had."""
        return int(self.db.execute("PRAGMA user_version").fetchone()[0])

    @contextlib.contextmanager
    def transaction(self) -> Iterator[None]:
        """One write transaction: everything inside is kept or nothing is (an exception rolls it back)."""
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    def _migrate(self) -> None:
        have = self.migrated_from = self.version
        if have > len(self._migrations):
            raise RuntimeError(f"{self._path}: ledger schema v{have}, this code reads up to v{len(self._migrations)}")
        for v in range(have, len(self._migrations)):
            try:
                self.db.executescript(f"BEGIN IMMEDIATE;{self._migrations[v]}PRAGMA user_version={v + 1};COMMIT;")
            except sqlite3.OperationalError:  # another process got there first: its migration stands
                with contextlib.suppress(sqlite3.OperationalError):
                    self.db.execute("ROLLBACK")
                if self.version <= v:
                    raise
