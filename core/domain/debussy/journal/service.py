"""service: `Journal`, the module Journal's table read and written for owners it knows only as opaque `<kind>:<ref>` (ADR 0062). A
line is written in the transaction its owner holds open, with whatever it decides on (`write` never opens one: `Ledger.transaction`
does not nest), and comes back placed; it is never rewritten, and removed only with its whole owner (`purge`). The reads give an owner's lines in their order, each owner's
of many at once, the last of some kinds, a window of the lines at a scope, or, through the readers it is given (ADR 0070), a `page` of
the lines at a scope as a person reads them: a scope is `<kind>:<ref>` or `*` (everything), and a reader tells which owners of its kind
the scope reaches and what its lines say."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from typing import Final, Protocol

from debussy.journal.digest import compute
from debussy.journal.model import Entry, actor_of
from debussy.journal.store import JournalStore
from debussy.journal.views import JOURNAL_MAX, Digest, Line, Page, Wait
from debussy.kernel import clock
from debussy.kernel.caller import OWNED, Caller
from debussy.kernel.errors import invalid
from debussy.kernel.sqlite import Ledger

DAY = re.compile(r"\d{4}-\d{2}-\d{2}")  # a day, as the ledger's stamps begin
KIND = re.compile(r"[a-z][a-z0-9_-]*")  # a kind of line, as its owner words it: one word
DAY_SECONDS = 24 * 3600
DIGEST_DAYS = (1, 31)  # the days a digest may span


class Every:
    """Every owner of a reader's kind (`ALL`)."""

    def __repr__(self) -> str:
        return "ALL"


ALL: Final = Every()


class Reader(Protocol):
    """What an owner hands the module so that it reads that owner's lines (ADR 0070): the `kind` of owner it reads, the `owners` of that
    kind a scope reaches (`ALL` of them, or none: a scope it knows nothing of; an owner it must find and does not, refused), and the
    `read` of their entries as lines. It never reads a line that is not of its kind."""

    kind: str

    def owners(self, scope: str) -> Iterable[str] | Every: ...

    def read(self, entries: Sequence[Entry]) -> list[Line]: ...

    # And, when the owners it reads can be waited on, a `waits(owners, since, until, moved) -> list[Wait]`: the waits on those owners (`ALL`:
    # every owner of its kind) that overlap [`since`, `until`) or are open now, which the digest passes on as they are; `moved`, those of
    # its owners that have a line in the window, which the digest has read: the reader does not read them again.


class Journal:
    def __init__(self, ledger: Ledger, readers: Sequence[Reader] = (), clock: Callable[[], str] = clock.now):
        self._ledger, self._store, self._lock, self._readers = ledger, JournalStore(ledger), ledger.lock, tuple(readers)
        self._clock = clock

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

    def of_each(self, owners: Iterable[str], kinds: Iterable[str] | None = None, actor: Caller | None = None) -> dict[str, list[Entry]]:
        """The journals of these owners, each in its order, read at once; `kinds`: only the lines of these kinds (None: all), `actor`:
        only those it wrote (None: anyone's). Each owner named is there, an empty list when it has no line."""
        with self._lock:
            return self._store.of_each(owners, kinds, actor)

    def last(self, owners: Iterable[str], kinds: Iterable[str] | None = None) -> dict[str, Entry]:
        """The last line of one of these kinds (None: of any kind) in each of these owners' journals (an owner that has none is left out)."""
        with self._lock:
            return self._store.last(owners, kinds)

    def lines(
        self,
        *,
        owners: Iterable[str] | None = None,
        owner_kinds: Iterable[str] = (),
        kinds: Iterable[str] = (),
        state: str = "",
        actor: Caller | None = None,
        before: int = 0,
        after: int = 0,
        since: str = "",
        until: str = "",
        limit: int,
    ) -> tuple[list[Entry], bool]:
        """The lines in scope, in their order: the last `limit` written before the place `before` (0: the latest), or the first `limit`
        after the place `after`; and whether more remain in that window (`since` included to `until` excluded, as the ledger stamps).
        The scope: these owners' journals and those of every owner of `owner_kinds` (neither: any), the lines of these `kinds` (none: any), the lines written
        at a state, those an actor wrote; all of them together."""
        with self._lock:
            return self._store.lines(
                owners=owners,
                owner_kinds=owner_kinds,
                kinds=kinds,
                state=state,
                actor=actor,
                before=before,
                after=after,
                since=since,
                until=until,
                limit=limit,
            )

    def page(
        self,
        scope: str,
        *,
        actor: str = "",
        state: str = "",
        kinds: Sequence[str] = (),
        day: str = "",
        before: int = 0,
        after: int = 0,
    ) -> Page:
        """A page of the lines at `scope`, read by the readers: at most `JOURNAL_MAX`, in the order of their places, those of `actor`
        (its key), of `state` and of `kinds` (opaque words; none: every kind) only: the default day, `more` and the places are read among
        those lines. At most one of `day`, `before` and `after`. Without one, the last day that has lines, a UTC day;
        `day`, that day (`YYYY-MM-DD`); `before`, the lines before that place back to the start of the day of the line that precedes it
        (the rest of a long day, or the day before, empty days skipped); `after`, the lines after it, the oldest first, to refresh.
        `more`: older lines remain (newer, for `after`). A scope no reader reads is `SCOPE`; an owner a reader does not find, its refusal."""
        if before < 0 or after < 0 or sum(map(bool, (day, before, after))) > 1 or (day and not valid(day)):
            raise invalid("PAGE", "page invalide : un seul de day (AAAA-MM-JJ), before ou after, le second une place")
        if bad := [k for k in kinds if not KIND.fullmatch(k)]:
            raise invalid("KIND", f"genre {bad[0]!r} : un mot, en minuscules (`[a-z][a-z0-9_-]*`)")
        owners, whole = self._reach(scope)
        try:
            who = actor_of(actor) if actor.strip() else None
        except ValueError:
            raise invalid("ACTOR", f"acteur {actor!r} : `director`, `director:<identifiant>`, `engine` ou l'id d'une session") from None

        def window(*, limit: int, before: int = 0, after: int = 0, since: str = "", until: str = "") -> tuple[list[Entry], bool]:
            return self._store.lines(
                owners=owners,
                owner_kinds=whole,
                kinds=kinds,
                state=state.strip(),
                actor=who,
                before=before,
                after=after,
                since=since,
                until=until,
                limit=limit,
            )

        with self._lock:
            if after:
                entries, more = window(after=after, limit=JOURNAL_MAX)
                return Page(lines=self._read(entries), more=more)
            if not day:
                edge, _ = window(before=before, limit=1)
                if not edge:
                    return Page(lines=[])
                day = edge[0].at[:10]
            start = f"{day}T00:00:00Z"
            end = clock.shifted(start, DAY_SECONDS)
            entries, _ = window(before=before, since=start, until="" if before else end, limit=JOURNAL_MAX)
            if entries:
                older, _ = window(before=entries[0].id or 0, limit=1)
            else:
                older, _ = window(until=start, limit=1)
            return Page(lines=self._read(entries), more=bool(older), day=day)

    def digest(self, scope: str, *, days: int = 7) -> Digest:
        """What the scope did over the last `days` UTC days, today's included (1 to 31): per day, its lines by hour, weight and role, the
        owners that moved, were judged, ended, and the waits that began; per owner a day or a wait cites, its names and its waits; the waits open now. Read
        from the lines of the window, one more line per owner from before it, and the `waits` of the readers that have them. A scope as
        for `page`; `DAYS` for another number of days."""
        low, high = DIGEST_DAYS
        if not low <= days <= high:
            raise invalid("DAYS", f"{days} jours : de {low} à {high}")
        owners, whole = self._reach(scope)
        now = self._clock()
        today = f"{now[:10]}T00:00:00Z"
        start, end = clock.shifted(today, -(days - 1) * DAY_SECONDS), clock.shifted(today, DAY_SECONDS)
        names = [clock.shifted(today, -i * DAY_SECONDS)[:10] for i in range(days)]
        with self._lock:
            entries, _ = self._store.lines(
                owners=owners, owner_kinds=whole, kinds=(), state="", actor=None, before=0, after=0, since=start, until=end, limit=1 << 30
            )
        lines = self._read(entries)
        moved = {e.owner for e in entries}
        waits: list[Wait] = []
        for r in self._readers:
            if (waiting := getattr(r, "waits", None)) is None:
                continue
            mine: Iterable[str] | Every = ALL if r.kind in whole else [o for o in owners if o.partition(":")[0] == r.kind]
            waits += waiting(mine, start, end, {o for o in moved if o.partition(":")[0] == r.kind})
        with self._lock:
            earlier = self._store.before({x.owner for x in lines} | {w.owner for w in waits}, start)
        return compute(lines, {x.owner: x for x in self._read(list(earlier.values()))}, waits, names, now)

    def _reach(self, scope: str) -> tuple[list[str], list[str]]:
        """The owners a scope reaches and the kinds it reaches whole, from the readers."""
        if scope != "*" and not (OWNED.fullmatch(scope) and any(r.kind == scope.partition(":")[0] for r in self._readers)):
            raise invalid("SCOPE", f"portée {scope!r} : `*`, ou un propriétaire (`<genre>:<réf>`) dont un lecteur lit le genre")
        owners: set[str] = set()
        kinds: set[str] = set()
        for r in self._readers:
            reached = r.owners(scope)
            if isinstance(reached, Every):
                kinds.add(r.kind)
            else:
                owners.update(reached)
        return sorted(owners), sorted(kinds)

    def _read(self, entries: Sequence[Entry]) -> list[Line]:
        """These lines as a person reads them, each read by the reader of its owner's kind, in the order of their places."""
        read: list[Line] = []
        for r in self._readers:
            mine = [e for e in entries if e.owner.partition(":")[0] == r.kind]
            if mine:
                read += r.read(mine)
        return sorted(read, key=lambda x: x.id)


def valid(day: str) -> bool:
    """Whether `day` is a day written `YYYY-MM-DD` that exists."""
    if not DAY.fullmatch(day):
        return False
    try:
        clock.instant(f"{day}T00:00:00Z")
    except ValueError:
        return False
    return True
