"""stewards: what Board does for its stage stewards (card 410, T2; ADR 0065 amended): each card that entered a state naming one is told to it once
per entry, a final state that names none has the instance's archivist (ADR 0056), and an answer to a question one asked is told to its post.
Internal to Board: `Boards` says it by `sweep`, `entered_state` and `tell_post`, and holds the proof of each telling in `board_told`.

The steward is an agent the board owns, born at its first message in the board's workdir, relieved at its threshold by the pass. A message,
never a barrier: one the pause refused stays to be told by the next pass. The proof and the line `staged` of the card's journal are written in
one transaction, once the steward was told."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth
from debussy.board.rules import Rules
from debussy.board.store import BoardStore
from debussy.board.views import Posting
from debussy.card import Cards, relief_rank, steward_name
from debussy.cycle import Cycles
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, engine
from debussy.kernel.clock import shifted
from debussy.kernel.errors import DomainError
from debussy.kernel.text import clipped_title
from debussy.session import Told

ARCHIVED_PER_PASS = 3  # the cards the archivist is told in one pass: the catch-up of the cards already finished is spread (ADR 0056)


class SignalCard(Protocol):
    """A card alive as `Cards.signals` gives it, by its fields."""

    @property
    def id(self) -> int: ...
    @property
    def title(self) -> str: ...
    @property
    def state(self) -> str: ...
    @property
    def state_at(self) -> str: ...


@dataclass(frozen=True)
class Notice:
    """What a card is told to its stage steward: the steward (its post's `rules`), the text and the entry it announces (`state`, `state_at`)."""

    card: SignalCard
    text: str
    state: str
    steward: Posting
    archiving: bool


def entry(c: SignalCard) -> tuple[str, str]:
    """The entry of a card: the state and when it entered it."""
    return c.state, c.state_at


def archiving(c: SignalCard, outcome: str, pruning: bool) -> str:
    """What the archivist is told of a card that stayed at a final state: the data (the card, its state and since when, delivered or
    closed, whether the instance asks to prune) and where to read it; what to do is its agent's instructions (ADR 0055, D6)."""
    how = "livrée" if outcome == "success" else "fermée sans être livrée"
    head = f"La carte {c.id} « {c.title} » est {how} : elle est restée à l'état `{c.state}` depuis {c.state_at}."
    ask = " L'instance demande l'élagage de ses artefacts (`[archive] prune`)." if pruning else ""
    return f"{head}{ask} Relis-la : `debussy card show --id {c.id}`."


def due(
    live: Sequence[SignalCard],
    told: dict[int, tuple[str, ...]],
    stage: Callable[[str], Posting | None],
    now: str,
    aside: Sequence[int],
) -> list[tuple[SignalCard, Posting]]:
    """The cards that entered a state naming a stage steward and were not told this entry, in the order they entered (the steward says
    `after`: once the card has stayed that long); the cards put aside are summoned by no one, their proof is not written."""
    away = set(aside)
    out = []
    for c in sorted(live, key=lambda c: (c.state_at, c.id)):
        o = stage(c.state)
        if c.id in away or o is None or told.get(c.id) == entry(c) or (o.after and shifted(c.state_at, o.after * 60) > now):
            continue
        out.append((c, o))
    return out


def noticed(
    waiting: Sequence[tuple[SignalCard, Posting]],
    live: Sequence[SignalCard],
    came: dict[int, list[str]],
    outcome: Callable[[str], str],
) -> list[Notice]:
    """What each of those cards is told: to the steward, which cards are there and where this one came from; the card's data to the archivist
    of a final state. `came`: the states each went through, the last this one."""
    out = []
    for c, o in waiting:
        if o.archiving:
            text = archiving(c, outcome(c.state), o.pruning)
        else:
            moves = came.get(c.id, [])
            there = [x.id for x in live if x.state == c.state and x.id != c.id]
            where = f"venue de `{moves[-2]}`" if len(moves) > 1 else "née là"
            sojourn = f"est dans l'état `{c.state}` depuis {c.state_at}" if o.after else f"est entrée dans l'état `{c.state}`"
            text = f"La carte {c.id} « {c.title} » {sojourn} ({where}). " + (
                f"Les cartes déjà là : {', '.join(map(str, there))}." if there else "Aucune autre carte n'y est."
            )
            text += f"\nRelis-la : `debussy card show --id {c.id}`."
        out.append(Notice(c, text, c.state, o, o.archiving))
    return out


def staged_text(agent: str, n: int, relief: bool) -> str:
    """What a `staged` line says: the agent told, and its relief by rank, or that the notice waits for the next relief."""
    if relief:
        return f"annoncée à {agent}, gardée pour sa relève"
    return f"annoncée à {agent}, relève {n}" if n else f"annoncée à {agent}"


def title_of(o: Posting, state: str, named: str) -> str:
    """The title of the steward of a state (the archivist of a final state) as its post says it."""
    return f"{'Archiviste' if o.archiving else 'Stage Steward'} de l'état {state} du board {named}"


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
