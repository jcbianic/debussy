"""sqlite: the machinery of a ledger in one SQLite file. Debussy has one (`debussy.schema`), shared by every brick's store.

The schema is a tuple of migrations; the file's `PRAGMA user_version` says how many were applied. A new version is a new entry at the
end of the tuple, never an edit of an old one. A new file gets them all; a file behind the code gets the missing ones, in order, each in
its own transaction, only when its opener asks (`migrate=True`: `debussy start` and its restarts, while the instance is down), and is
refused otherwise, as a file newer than the code always is: a code that is not the instance's (a branch's, run where the instance's
ledger is) cannot migrate it under the Debussy that runs, which would then read it no more. A migration runs with the foreign keys off, as SQLite asks of one that rebuilds a table (create
the new one, copy, drop the old, rename), and is kept only if no row then points nowhere (`PRAGMA foreign_key_check`). WAL mode and
a busy timeout let several processes share the file (the gateway, the CLI); with `synchronous=NORMAL`, as SQLite advises in WAL, a commit
writes the log without waiting on the disk: the file is never corrupted, and only the last commits before a power cut (not a crash
of the process) may be lost. `:memory:` is a private database, for a test.

Two kinds of connection (ADR 0095). The writer is one connection, shared by the threads of a process and by every brick wired on it,
so they serialise their use of it on `ledger.lock`: one transaction at a time. The lock guards that connection, nothing else: it is
held to read the ledger or to run a transaction on it, and released for what is slow and outside it (a process launched or killed, a
file, a stream, `git`, the network), done before the transaction that decides on it or after the one that committed it. It is
re-entrant, so a brick may call a brick below it while holding it; a verb of a brick below that launches, kills or reads outside the
ledger is then called with it released, or it could not let go.

The readers are one connection per thread, opened where a `reading()` scope asks for it, which the gateway opens for every GET but
`/changes`: `query_only`, the writer's pragmas, its SQL functions (`function`), and a refusal of a file whose schema is not the code's.
The threads in the scope wait for no lock (`with ledger.lock` takes nothing there, `version` is read there too); a `transaction()` opened
inside it takes the real lock and runs on the writer's connection, so a write in a GET goes through one, and one outside it fails
(`attempt to write a readonly database`). A read is an autocommit statement: it sees what was committed when it ran, not one snapshot
per request. `metered()` counts what a scope took of the ledger (`LedgerTime`: its duration, the lock, its SQL statements), and by threads that copied its context. In `:memory:`, a
private database with no possible reader, the scope does nothing.

`mark()` says where the file stands, and moves at every commit to it (ADR 0087); it is read on a connection of its own, which waits for no
transaction and is counted by no scope. `Settled` keeps the mark a step of the pass that reads
the ledger alone last ran whole at, so that it runs again only once the mark moved; a step the time brings back too, at the latest
`AGE_S` after (ADR 0087, D7).

    ledger = Ledger("runtime/debussy.sqlite", MIGRATIONS)
    with ledger.lock, ledger.transaction(): ledger.db.execute(...)      # kept, or nothing is"""

from __future__ import annotations

import contextlib
import contextvars
import dataclasses
import json
import sqlite3
import threading
import time
import weakref
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, cast

from debussy.kernel.caller import Party
from debussy.kernel.clock import seconds
from debussy.kernel.errors import refused

# Many parties in one parameter (a chain of ORs stops at 1000): `(x_kind, x_ref) IN {PAIRS}`, bound to `pairs(parties)`.
PAIRS = "(SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]') FROM json_each(?))"


def pairs(parties: Iterable[Party]) -> str:
    """What `PAIRS` is bound to: the parties as a JSON list of `[kind, ref]`."""
    return json.dumps([[p.kind, p.ref] for p in parties])


@dataclasses.dataclass
class LedgerTime:
    """What a scope took of the ledger, in seconds: `elapsed` the scope's own duration, then of the lock `waited` before the takes, `held` between take and release, `longest` one
    take held, `taken` how many (the outermost take of a thread only: a re-entrant one is part of it)."""

    elapsed: float = 0.0
    waited: float = 0.0
    held: float = 0.0
    longest: float = 0.0
    taken: int = 0
    ran: list[None] = dataclasses.field(default_factory=list, repr=False)  # one per statement: `append` is atomic, so a count takes no lock

    @property
    def statements(self) -> int:
        """The `execute` and `executemany` calls on a ledger connection, readers' included; never `executescript` (the migrations)."""
        return len(self.ran)


class _Lock:
    """The ledger's `RLock` with the API of one. Only `with` is timed, at the outermost take of a thread, and only when a `metered()`
    scope is open in its context; `acquire`, `release` and `_is_owned` are the raw lock's, untimed (the test suite's own use of it).
    In a `reading()` scope, `with` takes nothing, unless this thread is writing there (`real()` is the take that is always real)."""

    def __init__(self) -> None:
        self._raw = threading.RLock()
        self._reading: contextvars.ContextVar[bool] = contextvars.ContextVar(f"reading-{id(self)}", default=False)
        self._meters: contextvars.ContextVar[tuple[LedgerTime, ...]] = contextvars.ContextVar(f"meters-{id(self)}", default=())
        self._count = threading.Lock()
        self._mine = threading.local()

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        return self._raw.acquire(blocking, timeout)

    def release(self) -> None:
        self._raw.release()

    def _is_owned(self) -> bool:
        return bool(self._raw._is_owned())  # type: ignore[attr-defined]

    def _apart(self) -> bool:
        """Whether this context reads apart: in a `reading()` scope and not inside a transaction this thread opened there."""
        return self._reading.get() and not getattr(self._mine, "writing", 0)

    def __enter__(self) -> bool:
        stack = self._mine.__dict__.setdefault("apart", [])
        stack.append(self._apart())
        if stack[-1]:
            return True
        return self._take()

    def __exit__(self, *_: object) -> None:
        if not self._mine.apart.pop():
            self._drop()

    @contextlib.contextmanager
    def real(self) -> Iterator[None]:
        """The take of the real lock, timed, whatever the scope."""
        self._take()
        try:
            yield
        finally:
            self._drop()

    def _take(self) -> bool:
        mine = self._mine
        depth = getattr(mine, "depth", 0)
        if depth:
            mine.depth = depth + 1
            return self._raw.acquire()
        asked = time.perf_counter()
        meters = self._meters.get()
        self._raw.acquire()
        mine.depth, mine.took = 1, (meters, asked, time.perf_counter())
        return True

    def _drop(self) -> None:
        mine = self._mine
        mine.depth -= 1
        if mine.depth:
            self._raw.release()
            return
        meters, asked, took = mine.took
        released = time.perf_counter()
        self._raw.release()
        if meters:
            with self._count:
                for m in meters:
                    m.waited += took - asked
                    m.held += released - took
                    m.longest = max(m.longest, released - took)
                    m.taken += 1

    @contextlib.contextmanager
    def metered(self) -> Iterator[LedgerTime]:
        meter = LedgerTime()
        token = self._meters.set((*self._meters.get(), meter))
        began = time.perf_counter()
        try:
            yield meter
        finally:
            meter.elapsed = time.perf_counter() - began
            self._meters.reset(token)


def _counting(lock: _Lock) -> type[sqlite3.Connection]:
    """The connection class of a ledger (`factory=`): `execute` and `executemany` count in each open `metered()` scope; still a `sqlite3.Connection`."""

    class Counting(sqlite3.Connection):
        def execute(self, *args: Any) -> sqlite3.Cursor:
            for m in lock._meters.get():
                m.ran.append(None)
            return super().execute(*args)

        def executemany(self, *args: Any) -> sqlite3.Cursor:
            for m in lock._meters.get():
                m.ran.append(None)
            return super().executemany(*args)

    return Counting


class _Db:
    """What `ledger.db` is, for the stores that captured it at their wiring: the connection the calling context uses now (the writer's,
    or the thread's reader in a `reading()` scope)."""

    def __init__(self, ledger: Ledger):
        self._ledger = ledger

    def __getattr__(self, name: str) -> Any:
        return getattr(self._ledger._connection(), name)


class _Reader:
    """A thread's read connection, closed when the thread goes."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.functions = 0
        weakref.finalize(self, _close, conn)


def _close(conn: sqlite3.Connection) -> None:
    with contextlib.suppress(sqlite3.ProgrammingError):  # another thread's: it closes with its own
        conn.close()


class Ledger:
    def __init__(self, path: Path | str, migrations: tuple[str, ...], *, migrate: bool = False):
        self._path = str(path)
        self._migrations = migrations
        self.migrated_from = 0
        self.lock = _Lock()  # the writer's one user at a time (every brick on this ledger, every thread); a reader waits for none
        self._functions: list[tuple[str, int, Callable[..., Any]]] = []
        self._readers = threading.local()
        self._watcher: sqlite3.Connection | None = None  # `mark`'s, opened by its first
        self._watching = threading.Lock()  # its one user at a time, for microseconds
        self._factory = _counting(self.lock)
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._writer = sqlite3.connect(self._path, isolation_level=None, check_same_thread=False, factory=self._factory)
        if self._path != ":memory:":
            self._writer.execute("PRAGMA journal_mode=WAL")
            self._writer.execute("PRAGMA synchronous=NORMAL")  # in WAL, a commit is not synced: the checkpoint is (see the docstring)
        self._writer.execute("PRAGMA busy_timeout=5000")
        self._writer.execute("PRAGMA foreign_keys=ON")
        self._writer.row_factory = sqlite3.Row
        self.db = cast(sqlite3.Connection, _Db(self))  # stable: the stores capture it once, and it says which connection it is by who asks
        weakref.finalize(self, self._writer.close)  # closed when the ledger goes, whatever order the collector frees them in
        self._migrate(migrate)

    def metered(self) -> AbstractContextManager[LedgerTime]:
        """A scope that counts the lock's takes made in it, and by threads that copied its context (`asyncio.to_thread`); one
        nested in another counts in both. Nothing is counted outside a scope."""
        return self.lock.metered()

    @contextlib.contextmanager
    def reading(self) -> Iterator[None]:
        """A scope that reads apart (see the docstring). Nothing changes in `:memory:`."""
        if self._path == ":memory:":
            yield
            return
        token = self.lock._reading.set(True)
        try:
            yield
        finally:
            self.lock._reading.reset(token)

    def function(self, name: str, n: int, fn: Callable[..., Any]) -> None:
        """An SQL function on every connection of the ledger: the writer's now, a reader's when it next serves (a connection is its
        thread's alone, so only that thread may give it one)."""
        self._functions.append((name, n, fn))
        self._writer.create_function(name, n, fn, deterministic=True)

    def _connection(self) -> sqlite3.Connection:
        if self.lock._apart():
            return self._reader()
        return self._writer

    def _reader(self) -> sqlite3.Connection:
        held: _Reader | None = getattr(self._readers, "one", None)
        if held is None:
            setup = self.lock._meters.set(())  # a reader's own pragmas are no statement of the scope's
            try:
                conn = sqlite3.connect(self._path, isolation_level=None, factory=self._factory)
                conn.execute("PRAGMA busy_timeout=5000")
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("PRAGMA query_only=ON")
                conn.row_factory = sqlite3.Row
                held = _Reader(conn)  # closed with its thread even when the version below refuses it
                have = int(conn.execute("PRAGMA user_version").fetchone()[0])
                if have != self.latest:
                    raise self._mismatch(have, False) or RuntimeError(
                        f"{self._path}: ledger schema v{have}, this code is at v{self.latest}"
                    )
            finally:
                self.lock._meters.reset(setup)
            self._readers.one = held
        while held.functions < len(self._functions):
            name, n, fn = self._functions[held.functions]
            held.conn.create_function(name, n, fn, deterministic=True)
            held.functions += 1
        return held.conn

    @property
    def path(self) -> str:
        return self._path

    @property
    def version(self) -> int:
        """The schema version of the file: how many migrations it has had. Read apart in a `reading()` scope (the file's own, whoever
        reads it), else on the writer's connection under the lock."""
        if self.lock._apart():
            return int(self._reader().execute("PRAGMA user_version").fetchone()[0])
        with self.lock.real():
            return int(self._writer.execute("PRAGMA user_version").fetchone()[0])

    def mark(self) -> str:
        """Where the file stands: a mark that moves at every commit to it, whoever makes it, and stays while nothing is written. What the
        gateway watches to tell the console that the ledger changed (ADR 0087); it says nothing of what changed. It waits for no
        transaction: it is read on a connection that writes nothing, for which every commit is another's (`PRAGMA data_version`), and what
        is read after it is never older. In `:memory:`, which no other connection opens, the rows changed."""
        if self._path == ":memory:":
            return str(self._writer.total_changes)
        with self._watching:
            if self._watcher is None:
                self._watcher = sqlite3.connect(self._path, isolation_level=None, check_same_thread=False)
                self._watcher.execute("PRAGMA busy_timeout=5000")
                weakref.finalize(self, self._watcher.close)
            return str(self._watcher.execute("PRAGMA data_version").fetchone()[0])

    @property
    def latest(self) -> int:
        """The schema version this code reads up to: how many migrations it has."""
        return len(self._migrations)

    @contextlib.contextmanager
    def transaction(self) -> Iterator[None]:
        """One write transaction: everything inside is kept or nothing is (an exception rolls it back). In a `reading()` scope it takes
        the lock itself and runs on the writer's connection, then gives the reading back."""
        if not self.lock._reading.get():
            with self._transaction():
                yield
            return
        with self.lock.real():
            mine = self.lock._mine
            mine.writing = getattr(mine, "writing", 0) + 1
            try:
                with self._transaction():
                    yield
            finally:
                mine.writing -= 1

    @contextlib.contextmanager
    def _transaction(self) -> Iterator[None]:
        db = self.db
        db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            db.execute("ROLLBACK")
            raise
        db.execute("COMMIT")

    def _mismatch(self, have: int, asked: bool) -> Exception | None:
        """Why a file at schema `have` is not this code's to open (`asked`: its opener may migrate it), else None."""
        if have > self.latest:
            return RuntimeError(f"{self._path}: ledger schema v{have}, this code reads up to v{self.latest}")
        if have and have < self.latest and not asked:
            return refused(
                "LEDGER_BEHIND",
                f"{self._path}: ledger schema v{have}, this code is at v{self.latest}; it migrates only when the instance "
                "starts or updates (`debussy start`, `debussy update`), with the Debussy it pins: this code is not that one, or the "
                "instance runs. Run it on a ledger of its own (DEBUSSY_RUNTIME=$(mktemp -d))",
            )
        return None

    def _migrate(self, asked: bool) -> None:
        have = self.migrated_from = self.version
        if (why := self._mismatch(have, asked)) is not None:
            raise why
        if have == self.latest:
            return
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


# The longest a step that reads the clock stays settled: how late what only the time says may come (ADR 0087, D7).
AGE_S = 30


class Settled:
    """Where a step of the engine's pass whose decisions read the ledger alone last settled (ADR 0087, D7): it runs again only once the
    ledger's mark moved since its last run that nothing refused. The mark is read before the step's reads, so a commit that lands while
    it runs moves the mark past it; a run that acted wrote, so the next pass runs it once more, finds nothing and settles. An act refused
    by what the ledger does not say (Debussy's pause, a file that does not read) leaves the run unsettled (`refused`), and so does a run
    that raised: the next pass tries again. A step given a clock reads more than the ledger (the time, what a file or the quota says): it
    also runs once `AGE_S` passed since its last run started, or the clock went back. The pass runs it on one thread at a time; a refusal
    heard from a verb's own telling between two runs is harmless: the next `due` forgets it, and the verb answered its caller. A step a
    verb runs too (`Boards.sync`, at `instance reload`) may lose a refusal when it crosses the pass: the age brings it back."""

    def __init__(self, mark: Callable[[], str], clock: Callable[[], str] | None = None):
        """`mark`: where the ledger stands (`Ledger.mark`); `clock`: the brick's, for a step the time brings back."""
        self._mark, self._clock = mark, clock
        self._at: str | None = None  # the mark the last settled run started at
        self._started = self._since = ""  # when the run going on started, and the last settled one
        self._refused = False

    def due(self) -> str | None:
        """The mark this run starts at, to hand back to `ran`; None while nothing was written since the last settled run, and it is not
        too old."""
        at = self._mark()
        now = self._clock() if self._clock else ""
        if at == self._at and (not self._clock or 0 <= seconds(self._since, now) < AGE_S):
            return None
        self._refused, self._started = False, now
        return at

    def refused(self) -> None:
        """An act of this run was refused by what the ledger does not say: the run does not settle."""
        self._refused = True

    def ran(self, at: str) -> None:
        """The run that started at the mark `at` went to its end: settled there, unless one of its acts was refused."""
        self._at, self._since = None if self._refused else at, self._started


def _statements(script: str) -> Iterator[str]:
    """The statements of a migration, one by one (`executescript` would commit the transaction it is run in)."""
    pending = ""
    for piece in script.split(";"):
        pending += piece + ";"
        if sqlite3.complete_statement(pending):
            if pending.strip(" \t\n;"):
                yield pending
            pending = ""
