"""stewards: what Board does for its stewards (card 410, T2 and T3; ADR 0065 amended): each card that entered a state naming a stage steward is
told to it once per entry, a final state that names none has the instance's archivist (ADR 0056), and an answer to a question one asked is told
to its post (`StagePass`); each card stalled or silent is told to a task steward of the board, which keeps it until it ends, and each card over a
target to the Board Steward (`TaskPass`).
Internal to Board: `Boards` says it by `sweep`, `entered_state` and `tell_post`, and holds the proof of each telling in `board_told`, who keeps
which card in `board_watch`. What is told and to whom is due is `notices.py`'s, pure.

The steward is an agent the board owns, born at its first message in the board's workdir, relieved at its threshold by the pass. A message,
never a barrier: one the pause refused stays to be told by the next pass. The proof and the line `staged` of the card's journal are written in
one transaction, once the steward was told."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth, Told
from debussy.board.notices import (
    ARCHIVED_PER_PASS,
    Notice,
    Posting,
    Steward,
    Task,
    due,
    entry,
    noticed,
    staged_text,
    targeted,
    title_of,
    watched,
)
from debussy.board.rules import Rules
from debussy.board.store import BoardStore
from debussy.card import TARGET_PROOF, Cards, post_of, relief_rank, steward_name
from debussy.cycle import Cycles, Facts, Gap
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, engine
from debussy.kernel.errors import DomainError
from debussy.kernel.text import clipped_title

__all__ = ["ARCHIVED_PER_PASS", "StagePass", "TaskPass"]


def holder(agents: Assignments, board: str, told: Told) -> tuple[AssignmentView, int] | None:
    """The assignment of the board that holds the session a notice went to, and its rank among its post's births; None when none does."""
    owned = agents.owned_by([f"board:{board}"])[f"board:{board}"]
    for a in owned.assignments:
        if a.current is not None and a.current.id == told.session:
            return a, relief_rank(owned.assignments, a.key)
    return None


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
        return holder(self._agents, board, told)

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


class TaskPass:
    """Board's task stewards and its figures over their targets: each card stalled or silent told to a task steward, once per stop; each card over a
    target told to the Board Steward, once per figure and entry."""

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
        steward: Callable[[str, str, Caller], object],
        end_rotation: Callable[[str, str, Caller], None],
    ):
        """`steward`: a message to the board's Board Steward (`Boards.tell`); `end_rotation`: a task steward's rotation ended (`Boards._end_rotation`)."""
        self._lock, self._store, self._agents, self._journals, self._clock = lock, store, agents, journals, clock
        self._rules, self._cycles, self._workdir, self._cards = rules, cycles, workdir, cards
        self._steward, self._end_rotation = steward, end_rotation

    def watch(self, board: str, caller: Caller) -> None:
        """Each card stalled or silent (ADR 0046) is told to a task steward of the board, once per stop or silence. A card finished or archived
        frees its place, the guard switched off or not: switched off, it tells nothing and judges nothing, what is due is told once it is back on.
        A message, never a barrier; one that could not be told (the pause) is told by a later pass. Nothing when Board has no cards."""
        cards = self._cards()
        if cards is None:
            return
        try:
            rules, cycles = self._rules(board), self._cycles(board)
        except DomainError:
            return
        if (o := rules.cards.watch()) is None:
            return
        with self._lock:
            off, kept = "watch" in self._store.posts_off(board), self._store.watchers(board)
        seen = cards.signals(board, stops=not off)
        ends = {s.id for s in cycles.cards.states if s.end}
        alive = {c.id for c in seen.cards if c.state not in ends}
        with self._lock:
            self._store.clear_watch(ending := [id for id in kept if id not in alive])  # by the ledger, not by the page's 500
        if off:
            return
        now = self._clock()  # read once: what is due and what is told are judged on the same instant
        by_id = {c.id: c for c in seen.cards}
        stalled = [(by_id[s.card], s.since, s.silent, s.waits_for, s.waits_on) for s in seen.stops if s.at <= now and s.card in by_id]
        with self._lock:
            told = self._store.told(board, "watch", (c.id for c, *_ in stalled))
        kept = {id: w for id, w in kept.items() if id not in ending}
        kinds = {c.id: q for c, *_ in stalled if (q := cycles.cards.question(Facts(type=c.type)))}
        self._deliver(board, watched(board, stalled, told, kept, o, now, kinds, rules.name), caller)
        self._ended(board, caller)

    def _ended(self, board: str, caller: Caller) -> None:
        """The rotation of each task steward that no longer keeps a card ended (card 117): its assignment archived and a line `rotation` in the
        board's journal. One that works is kept, a later pass at rest archives it."""
        with self._lock:
            keeping = set(self._store.watchers(board).values())
        owned = self._agents.owned_by([f"board:{board}"]).get(f"board:{board}")
        names = {a.name for a in (owned.assignments if owned else []) if post_of(a.thread) == "watch" and not a.archived}
        for name in sorted(names - keeping):
            try:
                self._end_rotation(board, name, caller)
            except DomainError:
                continue

    def targets(self, board: str, caller: Caller) -> None:
        """Each live card over a target of its board (ADR 0078) is told to the Board Steward once per figure and entry: the data and where to read
        it. Nothing is read on a board without targets, and a card put aside is judged by a later pass, once it resumes. A board with no steward
        keeps the proof and tells no one. A message, never a barrier; one that could not be told (the pause) is told by a later pass."""
        cards = self._cards()
        if cards is None:
            return
        try:
            rules, cycles = self._rules(board), self._cycles(board)
        except DomainError:
            return
        if not cycles.cards.targets:
            return
        seen = cards.signals(board, gaps=True)
        by_id = {c.id: c for c in seen.cards}
        found: dict[int, list[Gap]] = {}
        for g in seen.gaps:
            found.setdefault(g.card, []).append(Gap(g.measure, g.state, g.value, g.target))
        with self._lock:
            told: dict[str, dict[int, tuple[str, ...]]] = {kind: self._store.told(board, kind) for kind in TARGET_PROOF.values()}
        self._deliver(board, targeted(board, [(by_id[c], gaps) for c, gaps in found.items()], told, bool(rules.steward)), caller)

    def _deliver(self, board: str, tasks: Sequence[Task], caller: Caller) -> None:
        """The tasks told in the order given, each at most once: its proof is kept only when it was told, so one that could not be (a refusal, the
        pause) stays to be told by the next pass. The proof, the lines the core writes and who keeps the card are written in one transaction."""
        for t in tasks:
            told: Told | None = None
            if not t.tell:
                sent = True
            elif t.steward is None:
                sent = self._said(board, t.text, caller)
            else:
                told = self._tell(board, t.steward, t.text, caller)
                sent = told is not None
            if not sent:
                continue
            held = holder(self._agents, board, told) if told is not None and t.line else None
            with self._lock, self._store.transaction():
                if t.ask:  # the Director's question is the core's own line, written with its proof: both or neither
                    kind, text = t.ask
                    self._journals.write(Entry(f"card:{t.card.id}", self._clock(), caller, kind, text, state=t.card.state))
                if t.line:  # the round made visible (ADR 0046, D6): a line of the core's, which says nothing of why the card stopped
                    data = {"keeper": t.keeper, "try": t.key[1], "since": t.key[2]} if len(t.key) == 3 else {}
                    if held:
                        data["assignment"] = held[0].key
                    self._journals.write(Entry(f"card:{t.card.id}", self._clock(), caller, "watch", t.line, data=data, state=t.card.state))
                if t.keeper:
                    self._store.set_watch(board, t.card.id, t.keeper)
                self._store.set_told(board, t.card.id, t.kind, t.key)

    def _said(self, board: str, text: str, caller: Caller) -> bool:
        """`text` told to the Board Steward; whether it was (a refusal, the pause, is not)."""
        try:
            self._steward(board, text, caller)
        except DomainError:
            return False
        return True

    def _tell(self, board: str, s: Steward, text: str, caller: Caller) -> Told | None:
        """`text` told to the task steward `s`, born at its first message as its post says, in the board's workdir, and relieved at its threshold
        (ADR 0042, D5) by the pass; what it answered, None when it was refused (the pause)."""
        birth = Birth(
            role=s.o.role,
            owner=f"board:{board}",
            title=clipped_title(s.title),
            cwd=self._workdir(board),
            brief=s.o.brief,
            threshold=s.o.threshold,
            relief=True,
            thread=s.thread,
        )
        try:
            return self._agents.tell(AssignmentTell(name=s.name, text=text, birth=birth), caller)
        except DomainError:
            return None
