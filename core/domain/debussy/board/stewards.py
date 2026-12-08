"""stewards: what Board does for its stage stewards (card 410, T2; ADR 0065 amended): each card that entered a state naming one is told to it once
per entry, a final state that names none has the instance's archivist (ADR 0056), and an answer to a question one asked is told to its post.
Internal to Board: `Boards` says it by `sweep`, `entered_state` and `tell_post`, and holds the proof of each telling in `board_told`. What is told and
to whom is due is `notices.py`'s, pure.

The steward is an agent the board owns, born at its first message in the board's workdir, relieved at its threshold by the pass. A message,
never a barrier: one the pause refused stays to be told by the next pass. The proof and the line `staged` of the card's journal are written in
one transaction, once the steward was told."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth, Told
from debussy.board.notices import ARCHIVED_PER_PASS, Notice, due, entry, noticed, staged_text, title_of
from debussy.board.rules import Rules
from debussy.board.store import BoardStore
from debussy.board.views import Posting
from debussy.card import Cards, relief_rank, steward_name
from debussy.cycle import Cycles
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, engine
from debussy.kernel.errors import DomainError
from debussy.kernel.text import clipped_title

__all__ = ["ARCHIVED_PER_PASS", "StagePass"]


class StagePass:
    """Board's stage stewards: told the cards that enter their state, and the answers to what they asked."""

    def __init__(
        self,
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        journals: Journal,
        clock: Callable[[], str],
        rules: Callable[[str], Rules],
        cycles: Callable[[str], Cycles],
        workdir: Callable[[str], str],
        cards: Callable[[], Cards | None],
    ):
        self._lock, self._store, self._agents, self._journals, self._clock = lock, store, agents, journals, clock
        self._rules, self._cycles, self._workdir, self._cards = rules, cycles, workdir, cards

    def stage(self, board: str, caller: Caller, archivable: int) -> int:
        """Each card that entered a state naming a stage steward is told to it once per entry (born on the first), and a final state that names
        none has the instance's archivist, told at most `archivable` cards; how many it was told. A post switched off is told nothing: what is
        due stays due (its proof is written at the telling) and is told once it is back on. Nothing when Board has no cards."""
        cards = self._cards()
        if cards is None:
            return 0
        try:
            rules, cycles = self._rules(board), self._cycles(board)
        except DomainError:
            return 0
        with self._lock:
            off, told = self._store.posts_off(board), self._store.told(board, "stage")
        seen = cards.signals(board)
        waiting = [(c, o) for c, o in due(seen.cards, told, rules.cards.stage, self._clock(), seen.aside) if f"stage:{c.state}" not in off]
        needed = [c.id for c, o in waiting if not o.archiving]
        came = cards.signals(board, entered=needed).entered if needed else {}
        notices = noticed(waiting, seen.cards, came, cycles.cards.outcome)
        return self._deliver(board, rules.name, notices, caller, archivable)

    def _deliver(self, board: str, named: str, notices: Sequence[Notice], caller: Caller, budget: int) -> int:
        """The notices told in the order given, each at most once: its proof is kept only when it was told. `budget` bounds the archiving ones."""
        spent = 0
        for n in notices:
            if n.archiving and spent >= budget:
                continue
            told = self._tell(board, named, n.state, n.steward, n.text, caller)
            if told is None:
                continue
            held = self._holder(board, told)
            with self._lock, self._store.transaction():
                self._journals.write(self._line(n, told, held))
                self._store.set_told(board, n.card.id, "stage", entry(n.card))
            spent += n.archiving
        return spent

    def tell(self, board: str, state: str, text: str, caller: Caller) -> Told | None:
        """`text` told to the stage steward of `state`, whoever holds it: born at this message when it has none, even switched off (an answer is
        the Director's own gesture). What it answered; None when the state no longer names a steward, or the steward was refused (the pause)."""
        try:
            o = self._rules(board).cards.stage(state)
            named = self._rules(board).name
        except DomainError:
            return None
        return self._tell(board, named, state, o, text, caller) if o is not None else None

    def _tell(self, board: str, named: str, state: str, o: Posting, text: str, caller: Caller) -> Told | None:
        birth = Birth(
            role=o.role,
            owner=f"board:{board}",
            title=clipped_title(title_of(o, state, named or board)),
            cwd=self._workdir(board),
            brief=o.brief,
            threshold=o.threshold,
            relief=True,
            thread=f"stage:{state}",
        )
        try:
            return self._agents.tell(AssignmentTell(name=steward_name(board, state), text=text, birth=birth), caller)
        except DomainError:
            return None

    def _holder(self, board: str, told: Told) -> tuple[AssignmentView, int] | None:
        """The assignment of the board that holds the session a notice went to, and its rank among its post's births; None when none does."""
        owned = self._agents.owned_by([f"board:{board}"])[f"board:{board}"]
        for a in owned.assignments:
            if a.current is not None and a.current.id == told.session:
                return a, relief_rank(owned.assignments, a.key)
        return None

    def _line(self, n: Notice, told: Told, held: tuple[AssignmentView, int] | None) -> Entry:
        """The line of a notice delivered, on the card's journal: which relief received it, how, which entry it announces; `relief` when it is held
        for the relief of an assignment at its threshold (only that makes a held notice go to the next one)."""
        a, rank = held or (None, 0)
        relief = bool(a and told.outcome == "held" and a.due)
        data = {"assignment": a.key if a else "", "outcome": told.outcome, "entered": n.card.state_at}
        if relief:
            data["relief"] = "1"
        text = staged_text(a.role_name if a and a.role_name else n.steward.role, rank, relief)
        return Entry(f"card:{n.card.id}", self._clock(), engine("stage"), "staged", text, data=data, state=n.card.state)
