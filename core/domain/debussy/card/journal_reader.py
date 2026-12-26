"""journal_reader: `JournalReader`, what the module Journal reads the lines of the cards with: its port `Reader`, which `Cards.reader` gives
`build.py` (ADR 0070). Private to the brick, neither exported nor pinned.

    owners(scope)                        the cards a scope of the journal reaches
    read(entries)                        their lines, as a person reads them
    waits(owners, since, until, moved)   the Director's waits on them, which the digest counts"""

from __future__ import annotations

import builtins
import contextlib
from collections.abc import Callable, Iterable, Sequence
from typing import Any

from debussy.artifact import Artifacts
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card.activity import Activity
from debussy.card.reading import Reading
from debussy.card.store import CardStore
from debussy.cycle import Cycles
from debussy.journal import ALL, Entry, Every, Line, Wait
from debussy.kernel.errors import DomainError


class JournalReader:
    """Card's reader for the module Journal: it reads the lines of the owners `card:<n>`, never a board's cycle to find them."""

    kind = "card"

    def __init__(
        self,
        store: CardStore,
        lock: Any,
        artifacts: Artifacts,
        reading: Reading,
        activity: Activity,
        *,
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
    ):
        self._store, self._lock, self._artifacts = store, lock, artifacts
        self._reading, self._activity = reading, activity
        self._cycle_for, self._clock = cycle_for, clock

    def owners(self, scope: str) -> Iterable[str] | Every:
        """The cards a scope reaches: itself at `card:<n>` (refused when there is none), those of a board at `board:<id>`, archived ones
        too, and all of them at `*`; none at any other scope."""
        kind, _, ref = scope.partition(":")
        if scope == "*":
            return ALL
        with self._lock:
            if kind == "card":
                return [d.owner(self._reading.need(ref).id)]
            if kind == "board":
                return [d.owner(x.id) for x in self._store.listed(board=ref, archived=None)]
        return []

    def read(self, entries: Sequence[Entry]) -> builtins.list[Line]:
        with self._lock:
            cards = self._store.cards(map(d.number, entries))
            # only an `artifact` line reads its row: the deposits of the cards that have none among these lines are not read
            held = {
                p: a
                for held in self._artifacts.of_each({e.owner for e in entries if e.kind == "artifact"}).values()
                for p, a in held.items()
            }
        players = self._reading.personas(e.actor for e in entries)
        return j.lines(
            entries, cards, self._reading.names(e.actor for e in entries), self._reading.vocabulary(cards.values()), held, players
        )

    def waits(self, owners: Iterable[str] | Every, since: str, until: str, moved: Iterable[str]) -> builtins.list[Wait]:
        """The Director's waits on these cards (`ALL`: every card) that overlap [`since`, `until`) or are open now, the one definition of
        them: the decisions the timeline counts, framing included (`timeline.waits`, replayed as `CardTrace.timeline` does), and the lines
        of a kind the Director may answer, from the line to its answer (open until it has one). A card is read only when it has a line in
        the window (`moved`, the digest's) or is not archived (it may wait now). An archived card's waits end when it was archived."""
        at = self._clock()
        with self._lock:
            asked = None if isinstance(owners, Every) else [int(o.removeprefix("card:")) for o in owners]
            wanted = set(moved) | {d.owner(x.id) for x in self._store.listed(archived=False, ids=asked)}
            cards = [x for _, x in sorted(self._store.cards(int(o.removeprefix("card:")) for o in wanted).items())]
        known: dict[str, Cycles] = {}
        for b in sorted({x.board for x in cards if x.board}):
            with contextlib.suppress(DomainError):
                known[b] = self._cycle_for(b)
        found = self._activity.waits(cards, known, self._reading.vocabulary(cards, known), at)
        return sorted((w for w in found if w.start < until and (w.open or w.end > since)), key=lambda w: (w.start, w.owner))
