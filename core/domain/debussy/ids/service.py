"""service: `Ids`, the registry of the ids the system emitted (ADR 0076). `emit` draws one, checks it against the registry and what the
caller says to avoid, and inscribes it, in one transaction: it is in the registry from its birth. `known` says whether an id was
inscribed for a kind; `seed` adopts the ids of a kind while the registry has none of it (a ledger new on this machine); `adopt` inscribes the ids a caller says it holds (a fixture, a machine's files, a migration: the paths the ADR
names), whatever their form."""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable

from debussy.ids.model import KIND, draw, is_issued
from debussy.ids.store import IdStore
from debussy.kernel.clock import now
from debussy.kernel.sqlite import Ledger

TRIES = 1000  # more draws than this that all meet a taken id is the registry's mistake, not luck


class Ids:
    def __init__(self, ledger: Ledger, *, draw: Callable[[], str] = draw, clock: Callable[[], str] = now):
        """`draw`: how an id is drawn (default: at random, in the format); a test forces it. `clock`: the stamp of an inscription."""
        self._ledger, self._store, self._draw, self._clock, self._lock = ledger, IdStore(ledger), draw, clock, ledger.lock

    def emit(self, kind: str, avoid: Collection[str] = ()) -> str:
        """A new id of `kind`, inscribed: drawn again while it is in the registry or among `avoid` (the ids a caller sees that the registry
        does not: the files of a folder, the words of its vocabulary). Inscribed in the caller's transaction when one is open, else in its own."""
        self._kind(kind)
        return self._inscribed(lambda: self._emit(kind, avoid))

    def known(self, id: str, kind: str) -> bool:
        """Whether `id` was inscribed as an id of `kind`: an id of another kind is no more known than one that never was."""
        with self._lock:
            return self._store.has(id) == kind

    def adopt(self, ids: Iterable[str], kind: str) -> None:
        """These ids inscribed as ids of `kind`, whatever their form; those already inscribed stay as they are. One inscribed for
        another kind is a mistake of the caller."""
        self._kind(kind)
        return self._inscribed(lambda: self._adopt(ids, kind))

    def admits(self, id: str, kind: str) -> bool:
        """Whether `id` is an id of `kind`, a file that bears it being the proof (ADR 0076 D1, amended by card 322). True when the registry
        holds it for `kind`; else, when it is at the form of an emitted id and no other kind holds it, it is inscribed now (in the caller's
        transaction when one is open, else in its own) and true: a ledger restored, new, or another machine's meets the files its repository
        carries. False for a word or an id another kind holds, and nothing is written. Asked only of an id something carries (a file
        present, a role the ledger cites), never of a typed value that names nothing: that would inscribe it (`known` is strict)."""
        self._kind(kind)
        return self._inscribed(lambda: self._admits(id, kind))

    def seed(self, ids: Iterable[str], kind: str) -> None:
        """These ids adopted, but only while the registry holds none of `kind`: a ledger new on this machine takes the files its
        repository carries once, and a file written by hand on a registry in service stays refused. The test and the inscription are
        one transaction (the CLI and the gateway wire at the same time)."""
        self._kind(kind)
        return self._inscribed(lambda: self._seed(ids, kind))

    def _inscribed[T](self, inscribe: Callable[[], T]) -> T:
        """What `inscribe` writes, kept whole: in the caller's transaction when one is open, else in one of its own."""
        with self._lock:
            if self._ledger.db.in_transaction:
                return inscribe()
            with self._ledger.transaction():
                return inscribe()

    def _emit(self, kind: str, avoid: Collection[str]) -> str:
        for _ in range(TRIES):
            id = self._draw()
            if id in avoid or self._store.has(id) is not None:
                continue
            self._store.add(id, kind, self._clock())
            return id
        raise RuntimeError(f"{TRIES} draws all met an id already taken (last: {id}): the registry gives nothing new")

    def _adopt(self, ids: Iterable[str], kind: str) -> None:
        for id in ids:
            held = self._store.has(id)
            if held is None:
                self._store.add(id, kind, self._clock())
            elif held != kind:
                raise ValueError(f"the id {id} is inscribed for {held}, not {kind}")

    def _admits(self, id: str, kind: str) -> bool:
        held = self._store.has(id)
        if held is None and is_issued(id):
            self._store.add(id, kind, self._clock())
            return True
        return held == kind

    def _seed(self, ids: Iterable[str], kind: str) -> None:
        if not self._store.holds(kind):
            self._adopt(ids, kind)

    @staticmethod
    def _kind(kind: str) -> None:
        if not KIND.fullmatch(kind):
            raise ValueError(f"an id is of a kind in one word, not {kind!r}")
