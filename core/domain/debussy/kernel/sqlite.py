"""sqlite: the machinery of a ledger in one SQLite file. Debussy has one (`debussy.schema`), shared by every brick's store.

The schema is a tuple of migrations; the file's `PRAGMA user_version` says how many were applied. A new version is a new entry at the
end of the tuple, never an edit of an old one. A new file gets them all; a file behind the code gets the missing ones, in order, each in
its own transaction, only when its opener asks (`migrate=True`: `debussy start` and its restarts, while the instance is down), and is
refused otherwise, as a file newer than the code always is: a code that is not the instance's (a branch's, run where the instance's
ledger is) cannot migrate it under the Debussy that runs, which would then read it no more. A migration runs with the foreign keys off, as SQLite asks of one that rebuilds a table (create
the new one, copy, drop the old, rename), and is kept only if no row then points nowhere (`PRAGMA foreign_key_check`). WAL mode and
a busy timeout let several processes share the file (the gateway, the CLI); with `synchronous=NORMAL`, as SQLite advises in WAL, a commit
writes the log without waiting on the disk: the file is never corrupted, and only the last commits before a power cut (not a crash
of the process) may be lost; one connection is shared by the threads of a process and
by every brick wired on it, so they serialise their use on `ledger.lock` (one transaction at a time on the connection). `:memory:` is
a private database, for a test.

The lock guards the connection, nothing else: it is held to read the ledger or to run a transaction on it, and released for what
is slow and outside it (a process launched or killed, a file, a stream, `git`, the network), done before the transaction that
decides on it or after the one that committed it. It is re-entrant, so a brick may call a brick below it while holding it; a
verb of a brick below that launches, kills or reads outside the ledger is then called with it released, or it could not let go.

    ledger = Ledger("runtime/debussy.sqlite", MIGRATIONS)
    with ledger.lock, ledger.transaction(): ledger.db.execute(...)      # kept, or nothing is"""

from __future__ import annotations

import contextlib
import sqlite3
import threading
import weakref
from collections.abc import Iterator
from pathlib import Path

from debussy.kernel.errors import refused


class Ledger:
    def __init__(self, path: Path | str, migrations: tuple[str, ...], *, migrate: bool = False):
        self._path = str(path)
        self._migrations = migrations
        self.migrated_from = 0  # the version the file was at when opened (0: a new file)
        self.lock = threading.RLock()  # the connection's one user at a time (every brick on this ledger, every thread): only `db`
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self._path, isolation_level=None, check_same_thread=False)
        if self._path != ":memory:":
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=NORMAL")  # in WAL, a commit is not synced: the checkpoint is (see the docstring)
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.row_factory = sqlite3.Row
        weakref.finalize(self, self.db.close)  # closed when the ledger goes, whatever order the collector frees them in
        self._migrate(migrate)

    @property
    def path(self) -> str:
        return self._path

    @property
    def version(self) -> int:
        """The schema version of the file: how many migrations it has had."""
        with self.lock:
            return int(self.db.execute("PRAGMA user_version").fetchone()[0])

    def mark(self) -> str:
        """Where the file stands: a mark that moves at every commit to it, this connection's (the rows it changed) or another
        process's (`PRAGMA data_version`), and stays while nothing is written. What the gateway watches to tell the console that the
        ledger changed (ADR 0087); it says nothing of what changed. A transaction this connection rolls back may move it too."""
        with self.lock:
            return f"{self.db.execute('PRAGMA data_version').fetchone()[0]}.{self.db.total_changes}"

    @property
    def latest(self) -> int:
        """The schema version this code reads up to: how many migrations it has."""
        return len(self._migrations)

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

    def _migrate(self, asked: bool) -> None:
        have = self.migrated_from = self.version
        if have > self.latest:
            raise RuntimeError(f"{self._path}: ledger schema v{have}, this code reads up to v{self.latest}")
        if have == self.latest:
            return
        if have and not asked:
            raise refused(
                "LEDGER_BEHIND",
                f"{self._path}: ledger schema v{have}, this code is at v{self.latest}; it migrates only when the instance "
                "starts or updates (`debussy start`, `debussy update`), with the Debussy it pins: this code is not that one, or the "
                "instance runs. Run it on a ledger of its own (DEBUSSY_RUNTIME=$(mktemp -d))",
            )
        self.db.execute("PRAGMA foreign_keys=OFF")  # a no-op inside a transaction: set before, restored after
        try:
            for v in range(have, self.latest):
                self.db.execute("BEGIN IMMEDIATE")
                try:
                    if self.version > v:  # another process applied it while this one waited for the lock
                        self.db.execute("ROLLBACK")
                        continue
                    for statement in _statements(self._migrations[v]):
                        self.db.execute(statement)
                    self.db.execute(f"PRAGMA user_version={v + 1}")
                    if self.db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                        raise RuntimeError(f"{self._path}: migration {v + 1} leaves rows that point nowhere")
                except BaseException:
                    self.db.execute("ROLLBACK")
                    raise
                self.db.execute("COMMIT")
        finally:
            self.db.execute("PRAGMA foreign_keys=ON")


def _statements(script: str) -> Iterator[str]:
    """The statements of a migration, one by one (`executescript` would commit the transaction it is run in)."""
    pending = ""
    for piece in script.split(";"):
        pending += piece + ";"
        if sqlite3.complete_statement(pending):
            if pending.strip(" \t\n;"):
                yield pending
            pending = ""
