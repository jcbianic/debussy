"""service: `Journal`, the module Journal's table read and written for owners it knows only as opaque `<kind>:<ref>` (ADR 0062). A
line is written in the transaction its owner holds open, with whatever it decides on (`write` never opens one: `Ledger.transaction`
does not nest), and comes back placed; it is never rewritten, and removed only with its whole owner (`purge`). The reads give an owner's lines in their order, each owner's
of many at once, the last of some kinds, or a page of the lines at a scope."""

from __future__ import annotations

from collections.abc import Iterable

from debussy.journal.model import Entry
from debussy.journal.store import JournalStore
from debussy.kernel.caller import Caller
from debussy.kernel.sqlite import Ledger


class Journal:
    def __init__(self, ledger: Ledger):
        self._ledger, self._store, self._lock = ledger, JournalStore(ledger), ledger.lock

    def write(self, e: Entry) -> Entry:
        """`e` written at the end of its owner's journal, in the transaction the owner holds open (written alone, it would say what its
        owner did not decide): the entry with its place."""
        with self._lock:
            if not self._ledger.db.in_transaction:
                raise RuntimeError("a line of a journal is written in its owner's transaction")
            return self._store.write(e)

    def purge(self, owners: Iterable[str]) -> int:
        """Every line of these owners removed, in the transaction their deletion holds open: the one removal the module allows, for an
        owner that is itself gone (a line is never removed while its owner stays). How many lines went."""
        with self._lock:
            if not self._ledger.db.in_transaction:
                raise RuntimeError("a journal is purged in its owner's transaction")
            return self._store.purge(owners)

    def of(self, owner: str) -> list[Entry]:
        """`owner`'s journal, in its order."""
        return self.of_each([owner])[owner]

    def of_each(self, owners: Iterable[str], kinds: Iterable[str] | None = None) -> dict[str, list[Entry]]:
        """The journals of these owners, each in its order, read at once; `kinds`: only the lines of these kinds (None: all). Each owner
        named is there, an empty list when it has no line."""
        with self._lock:
            return self._store.of_each(owners, kinds)

    def last(self, owners: Iterable[str], kinds: Iterable[str] | None = None) -> dict[str, Entry]:
        """The last line of one of these kinds (None: of any kind) in each of these owners' journals (an owner that has none is left out)."""
        with self._lock:
            return self._store.last(owners, kinds)

    def lines(
        self,
        *,
        owners: Iterable[str] | None = None,
        of_kind: str = "",
        state: str = "",
        actor: Caller | None = None,
        before: int = 0,
        limit: int,
    ) -> tuple[list[Entry], bool]:
        """The last `limit` lines in scope written before the place `before` (0: the latest), in their order, and whether older ones
        remain. The scope: these owners' journals (None: any), those of the owners of one kind (`of_kind`), the lines written at a
        state, those an actor wrote; all of them together."""
        with self._lock:
            return self._store.lines(owners=owners, of_kind=of_kind, state=state, actor=actor, before=before, limit=limit)
