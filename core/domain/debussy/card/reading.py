"""reading: `Reading`, what `Cards` and `BoardReads` read a board with, under both and private to the brick (card 469).

  activity(board, cycles, cards, *, whole, population)   the one read of the activity of cards (card 234): the page, the list and the board say the same
  doing(shown, every)           what each card of a listing's page is doing, whatever their boards, and what of the whole list is out of its range
  board(board, query, only, agent, live, receipts)             a board's cards not archived, placed at their state (`BoardReads.on_board`)
  whole(board), boards(ids)     a board read whole, or the cards in progress of several in one pass, with what each agent serves there
  facts, families, journal, held, phases, awaits   what a card's journal and deposits say, and what the board's cycles make of it
  card, names, board_names, words, learned, asked   a card seen as the console shows it, and the names and labels it shows
  walk, served, served_of   what each agent of a board serves, from one walk of the registry
  waits(cards, known, words, at)   the Director's waits on these cards, which the journal's digest counts
  due(cycles, cards)               what the engine's pass may have to tell of each of these cards of one board: gates open, blockers lost, pieces owed

It holds no `Cards` and no lambda that reads one: it is given the objects it reads (the store, the lock, the journals, the artifacts, the
sessions, the assignments, the boards, the pass) and the callables `Cards` is given itself. The lock is `Cards`'s: a read here is made under it,
or opens it, as it was in `service.py`; the bodies are the ones that were there. It keeps three things from a read to the next: what was judged
of a card (`_Kept`), the Director's waits on it (`_Waited`) and what the engine's pass may have to tell of it (`Due`), until something they
were read on moves."""

from __future__ import annotations

import builtins
import contextlib
import threading
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from functools import cache, partial
from typing import Any, Literal, Protocol

from debussy.agent import AgentPersona, Assignments, AssignmentView, Reach
from debussy.artifact import Artifact, Artifacts
from debussy.card import journal as j
from debussy.card import measure as ms
from debussy.card import model as d
from debussy.card import timeline as tl
from debussy.card.board import Board as Boards
from debussy.card.journal import Words
from debussy.card.model import CardEntry, Job, Lent
from debussy.card.pass_ import MAX_DELEGATION_DEPTH, Pass
from debussy.card.store import CardStore
from debussy.card.views import (
    AnswerReceipt,
    BoardWords,
    CardActivity,
    CardColumn,
    CardHead,
    CardsAtState,
    CardsOnBoard,
    CardSplit,
    CardView,
    FollowedCard,
    LinkedCard,
    PlacedCard,
    SplitGroup,
    StateLineView,
    SubCardView,
    TurnsView,
    UnblockedCard,
    WaitedCard,
)
from debussy.cycle import (
    Blocker,
    Child,
    Cycles,
    Facts,
    Sort,
)
from debussy.journal import Entry, Journal, Wait
from debussy.kernel.caller import Caller, director, is_director, shown
from debussy.kernel.caller import key as party_key
from debussy.kernel.errors import DomainError
from debussy.kernel.text import clipped_title
from debussy.session import Sessions, SessionState, SessionView, TreeNode


@dataclass(frozen=True)
class Linked:
    """The cards linked to a card (card 641): its sub-cards not archived as its board reads them, and the cards that block it, as
    their board reads them (`Cycle.blockers`)."""

    children: tuple[Child, ...] = ()
    blockers: tuple[Blocker, ...] = ()


UNLINKED = Linked()
KEPT = 2048  # the cards of which something is kept from a read to the next (`Reading._keep`): every card at work of a large instance


@dataclass(frozen=True)
class _Kept:
    """What was judged of a card, kept from a read to the next, with what it was judged on: the place of its journal's last line, its
    board's cycles, whether it was archived; its state, its type, its links and whether the Director's message was taken in are in its facts."""

    place: int
    cycles: Cycles | None
    archived: bool
    judged: j.Judged

    def holds(self, c: CardEntry, place: int, cycles: Cycles | None, linked: Linked, reach: Reach, now: str) -> bool:
        """Whether judging the card now would say the same. Every line moves `place`, and every change of its deposits writes one with it, in
        one transaction (`deposits`); a board's file edited gives other cycles (`Boards.cycles`); the time that passes changes nothing here but
        a stay that gets over its target, whose journal is then read (`journal.overstays`)."""
        facts = self.judged.facts
        return (
            (self.place, self.archived, facts.state, facts.type) == (place, c.archived_at is not None, c.state, c.type)
            and self.cycles is cycles
            and (facts.children, facts.blockers) == (linked.children, linked.blockers)
            and facts.talking == j.in_discussion(self.judged.told, reach.current(), reach.below())
            and (self.judged.stay is not None or not j.overstays(c, cycles, now))
        )


@dataclass(frozen=True)
class _Waited:
    """The Director's waits on a card, kept from a digest of the journal to the next with what they were read on: the place of its journal's last
    line, which every change of its deposits moves (`_Kept.holds`), its board's cycles, its row. Those open ran to the instant they were read at."""

    place: int
    cycles: Cycles | None
    card: CardEntry
    waits: tuple[Wait, ...]


@dataclass(frozen=True)
class Due:
    """What the engine's pass may have to tell of a card (`Reading.due`), kept from a pass to the next with what it was read on, as a judgement is
    (`_Kept.holds`): the place of its journal's last line, its board's cycles, its state, its type, its links.

    gates, lost, owed     the gates open now that read the cards linked to it (`CycleRules.reunion`), the blockers it lost (`CycleRules.lost`),
                          and the pieces it owes (`CycleRules.owed`), those never deposited aside"""

    place: int
    cycles: Cycles
    state: str
    type: str
    linked: Linked
    gates: tuple[tuple[str, str, str, tuple[str, ...]], ...]
    lost: tuple[int, ...]
    owed: tuple[tuple[str, str, int], ...]


type Served = dict[
    str, tuple[builtins.list[int], bool]
]  # by agent: the cards it serves on a board, and whether it works on one (`served_of`)


@dataclass(frozen=True)
class _ActivityRead:
    """What the cards read are doing (`Reading.activities`), the one reading of activity: the instant it was read at, their activity, what
    each was judged on (`journal.Judged`), what works for each owner it was read on (`reach`), and the board's lines of state. `turns`, the
    board's capacity held against its whole line, and `lines` are read for the board's header only when asked (`whole`): none otherwise, so
    that no partial count leaves."""

    at: str
    activity: dict[int, CardActivity]
    judged: dict[int, j.Judged]
    reach: Mapping[str, Reach]
    lines: dict[str, d.StateLine] | None
    turns: d.Turns | None


@dataclass(frozen=True)
class _Slice:
    """One board's share of a reading of activity (`Reading.activities`): its id, its cycles (None: a card on no board), the cards read and,
    when the caller holds them already, the board's population."""

    board: str
    cycles: Cycles | None
    cards: Sequence[CardEntry]
    population: Sequence[CardEntry] | None = None


@dataclass(frozen=True)
class _Part:
    """The cards found on one board and what was read of them (`Reading._placed`)."""

    board: str
    cycles: Cycles
    found: Sequence[CardEntry]
    read: _ActivityRead


@dataclass(frozen=True)
class _Drawn:
    """The splits a board's page may draw (`Cards._splits_to_draw`): the parent cards `shown`, with their cards, and `beyond` the cards
    read, those of the splits drawn that the page does not hold."""

    shown: builtins.list[int]
    mothers: dict[int, CardEntry]
    by_parent: dict[int, builtins.list[CardEntry]]
    beyond: builtins.list[CardEntry]


def parties(cards: Iterable[CardEntry]) -> Iterator[Caller]:
    """Who the view of each of these cards names: its requester and, when it has one, its Director."""
    for c in cards:
        yield c.requester
        if c.director:
            yield director(c.director)


def state_label(cycles: Cycles, c: CardEntry) -> str:
    """The label of the state a card is in, on its board's cycles."""
    return next((s.label for s in cycles.cards.states if s.id == c.state), c.state)


def _busy(session: Lent | None) -> bool:
    """Whether a session runs, or has a sub-session that does or a message waiting: an agent is at work through it."""
    return session is not None and session.busy


def _agent_of(a: _Playing | None) -> str:
    """The agent that plays the card's handler: the role of its assignment, when that has a current session (empty: none)."""
    return a.role if a is not None and a.current is not None else ""


class _Playing(Protocol):
    """An assignment as `_agent_of` reads it: its role, and its current session."""

    @property
    def role(self) -> str: ...
    @property
    def current(self) -> object | None: ...


def _ranked(sort: Sort, p: PlacedCard) -> tuple[int, bool, float, int]:
    """Where a card ranks at its state under `sort`: its number, its entry into the state and what it is doing."""
    return sort.key(p.card.id, p.card.state_at, p.activity.word)


def _groups(
    states: Sequence[str],
    parents: Sequence[int],
    together: Mapping[int, tuple[str, int]],
    mothers: Mapping[int, str],
    placed: Mapping[int, PlacedCard],
) -> builtins.list[SplitGroup]:
    """The groups of a column whose states are `states` (ADR 0069), one per split with a card read here: the parent card first when she
    stands in the column, then the sub-cards grouped here by number. `here` counts the sub-cards grouped here, read or not (`placed`
    holds the cards read)."""
    groups = []
    for p in parents:
        here = {m for m, (state, parent) in together.items() if parent == p and state in states}
        read = [placed[i] for i in (*([p] if mothers.get(p) in states else []), *sorted(here)) if i in placed]
        if read:
            groups.append(SplitGroup(parent=p, here=len(here), cards=read))
    return groups


def _every_placed(on: CardsOnBoard) -> builtins.list[PlacedCard]:
    """Every card a board's reading shows, once each: those at the states of its columns, those in its splits' groups (a parent card and
    her sub-cards, never among their state's cards: ADR 0069), then its strays."""
    return [
        *(p for col in on.columns for s in col.states for p in s.cards),
        *(p for col in on.columns for g in col.groups for p in g.cards),
        *on.strays,
    ]


def _tone(a: CardActivity) -> Literal["director", "working", "blocked", "idle"]:
    """The tone of a linked card still to arrive, from what it is doing: `working` only while it runs."""
    if d.waits_for_the_director(a.word, a.failure):
        return "director"
    if a.word == "blocked":
        return "blocked"
    return "working" if a.word == "running" else "idle"


def _waited(part: _Part, facts: Facts) -> list[WaitedCard]:
    """The cards one of `part`'s waits for, each with its tone, from what was read of the board."""
    found = []
    for b in part.cycles.cards.waits(facts):
        a = part.read.activity.get(b.number)
        tone: Literal["director", "working", "blocked", "failed", "idle"] = "failed" if b.gone else _tone(a) if a else "idle"
        found.append(WaitedCard(id=b.number, state=b.at, tone=tone))
    return found


def _linked(
    cycles: Cycles, read: _ActivityRead, o: CardEntry, by_director: bool, *, arrived: bool, still: Sequence[int] = (), waited: bool = False
) -> LinkedCard:
    """The card `o` at the other end of a link, as a card's page says it."""
    tone: Literal["director", "working", "blocked", "failed", "idle", "arrived"]
    if arrived:  # delivered, then archived, is delivered still: red says it will not arrive
        tone = "arrived"
    elif o.archived_at or cycles.cards.outcome(o.state) == "failure":
        tone = "failed"
    else:
        tone = _tone(read.activity[o.id])
    label = next((x.label for x in cycles.cards.states if x.id == o.state), o.state)
    return LinkedCard(
        id=o.id,
        title=o.title,
        state=o.state,
        label=label,
        archived=o.archived_at is not None,
        tone=tone,
        still=list(still),
        waited=waited,
        by_director=by_director,
    )


@dataclass(frozen=True)
class _Reach:
    """What works for a card: what each cost (`spends`), the sessions that hold the work (a tree each), and the owners they have (the
    card, then each assignment of it and of its delegations)."""

    spends: list[d.Spend]
    sessions: list[SessionView]
    owners: list[str]
    direct: list[SessionView]
    assigned: list[tuple[int, AssignmentView, list[SessionView]]]
    own: _OwnWork


class _OwnWork(Protocol):
    """What a card has through its own assignments, as `Assignments.owned_by` reads it."""

    sessions: list[SessionView]

    def assignment(self, role: str = "", *, name: str = "") -> AssignmentView | None: ...

    def current(self, role: str = "", *, name: str = "") -> SessionView | None: ...


class Reading:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        journals: Journal,
        artifacts: Artifacts,
        sessions: Sessions,
        agents: Assignments,
        boards: Boards,
        pass_: Pass,
        *,
        cycle_for: Callable[[str], Cycles],
        post_of: Callable[[str], str | None],
        clock: Callable[[], str],
        jobs: Callable[[], Sequence[Job]],
        ended_shown: int,
        history: Callable[[Sequence[str]], Sequence[Job]] = lambda owners: (),
    ):
        """`ended_shown`: the cards of each end state a board's page draws (`Cards.ENDED_SHOWN`); the rest, as `Cards` is given it."""
        self._store, self._lock, self._journals, self._artifacts = store, lock, journals, artifacts
        self._sessions, self._agents, self._boards, self._pass = sessions, agents, boards, pass_
        self._cycle_for, self._post_of, self._clock, self._jobs_of = cycle_for, post_of, clock, jobs
        self._ended_shown, self._history = ended_shown, history
        self._kept: dict[int, _Kept] = {}  # by card, the first judged first
        self._waited: dict[int, _Waited] = {}  # by card, the first read first
        self._due: dict[int, Due] = {}  # by card, the first read first
        self._keeping = threading.Lock()

    def activity(
        self,
        board: str,
        cycles: Cycles | None,
        cards: Sequence[CardEntry],
        *,
        whole: bool = False,
        population: Sequence[CardEntry] | None = None,
    ) -> _ActivityRead:
        """What each of `cards` is doing on one `board`: `activities` of one slice."""
        return self.activities([_Slice(board, cycles, cards, population)], whole=whole)[0]

    def activities(self, slices: Sequence[_Slice], *, whole: bool = False) -> builtins.list[_ActivityRead]:
        """What each card of each slice is doing, the one reading of activity (card 234, card 577): the ledger, the line and Agent are read
        here and nowhere else, once for the cards of every board of `slices`, so that what it sends does not grow with their number. A
        slice is one board's cards (`cycles`: its cycles, None for a card on no board, which has no line, no watch and no missed figure).
        The line is counted on the board's population, the cards neither archived nor at an end and those of `cards` not archived, so that
        a card says the same rank whatever `cards` holds; an archived card holds no place and waits for none. The rest of the line (the
        population but `cards`) has its work read only when it counts: for the board's header (`whole`), or when a card waits a place that
        a capacity or a pause may refuse. A card that works reads no line. `population`: the cards neither archived nor at an end, when the
        caller holds all of them already (a board read whole): they are not read twice."""
        with self.surveying(len(slices)):  # Board's, read outside the lock: the ledger alone
            return self._activities(slices, whole)

    def doing(
        self, shown: Sequence[CardEntry], every: Sequence[CardEntry]
    ) -> tuple[dict[int, CardActivity], dict[int, builtins.list[ms.Tracked]]]:
        """What each card `shown` on a listing's page is doing, by number, whatever their boards, and which figures of each card of `every`,
        the whole list, are out of their range (`journal.out`; only on the boards that track or aim at some): one reading of activity for
        all of them, each counted in its own board's line, so that it says what its board says (`board`). An archived card and one on no board
        have none here, nor has the card of a board that does not read, or goes while it is read: the others' are read all the same."""
        page = {c.id for c in shown}
        by_board: dict[str, builtins.list[CardEntry]] = {}
        for c in {c.id: c for c in (*shown, *every)}.values():
            if c.board and not c.archived_at:
                by_board.setdefault(c.board, []).append(c)
        activity: dict[int, CardActivity] = {}
        outs: dict[int, builtins.list[ms.Tracked]] = {}
        if not by_board:
            return activity, outs
        with self._agents.naming(), self.surveying(len(by_board)):  # the agents' files and the boards' rows, once for all of them
            slices: builtins.list[_Slice] = []
            for board, mine in by_board.items():
                with contextlib.suppress(DomainError):
                    cycles = self._cycle_for(board)
                    counted = cycles.cards.targets or cycles.cards.targets.usual  # `usual` alone tracks figures too
                    if wanted := mine if counted else [c for c in mine if c.id in page]:
                        slices.append(_Slice(board, cycles, wanted))
            try:
                reads = self.activities(slices) if slices else []
            except DomainError:  # a board went since its cycles were read: each alone, so that its cards alone lose theirs
                reads = []
                for x in slices:
                    with contextlib.suppress(DomainError):
                        reads += self.activities([x])
        cards = {c.id: c for mine in by_board.values() for c in mine}
        rules = {x.board: x.cycles for x in slices}
        for read in reads:
            for n, a in read.activity.items():
                c = cards[n]
                outs[n] = j.out(c, read.judged[n], rules[c.board], a.cost_usd, read.at)
                if n in page:
                    activity[n] = a
        return activity, outs

    def _activities(self, slices: Sequence[_Slice], whole: bool) -> builtins.list[_ActivityRead]:
        cards_of = [[*{c.id: c for c in x.cards}.values()] for x in slices]
        rules_of = [x.cycles if x.cycles is not None else Cycles.none() for x in slices]
        everyone = [c for cards in cards_of for c in cards]
        owners = [d.owner(c.id) for c in everyone]
        ends_of = [[s.id for s in rules.cards.states if s.end] for rules in rules_of]
        holds = [self._boards.holding(x.board) if x.cycles is not None else None for x in slices]
        with self._lock:
            lines_of = [{c.id: c for c in cards if c.archived_at is None} for cards in cards_of]
            lacking = {x.board: ends for x, ends in zip(slices, ends_of, strict=True) if x.cycles is not None and x.population is None}
            listed: dict[str, builtins.list[CardEntry]] = {b: [] for b in lacking}  # the lines not given: every board's, in one read
            for c in self._store.listed(board=[*lacking], outside=lacking) if lacking else []:
                listed[c.board].append(c)
            for x, line in zip(slices, lines_of, strict=True):
                if x.cycles is not None:
                    line |= {c.id: c for c in (x.population if x.population is not None else listed[x.board]) if c.id not in line}
            aside = self._store.paused([*(i for line in lines_of for i in line), *(c.id for c in everyone)])
            families = self.families(everyone, {x.board: r for x, r in zip(slices, rules_of, strict=True)})
        # the sessions given by hand, its assignments', its delegations'; the lines of a read whole count the work of their population too
        wide = [*owners, *(d.owner(c.id) for line in lines_of for c in line.values())] if whole else owners
        reach = self._agents.reach(list(dict.fromkeys(wide)), MAX_DELEGATION_DEPTH)
        delegated = {o: x.below() for o, x in reach.items()}
        owned = {o: sorted([*reach[o].direct, *reach[o].sessions], key=lambda s: s.started_at, reverse=True) for o in owners}
        known = {s.id: c.id for c in everyone for s in [*owned[d.owner(c.id)], *delegated[d.owner(c.id)]]}
        jobs = self._jobs(known)
        agent_names = self._agents.agent_names({s.role for o in owners for s in [*owned[o], *delegated[o]] if s.role})
        costs = self.costs(everyone, {c.id: self._own_cost(owned[d.owner(c.id)], delegated[d.owner(c.id)]) for c in everyone})
        limits = cache(self._limits)  # one answer a board: what a write sets meanwhile would count a line whose work was not read
        reach |= {} if whole else self._rest(slices, cards_of, lines_of, reach, aside, limits)
        lined = self._lined(slices, lines_of) if len(slices) > 1 else None
        now = self._clock()
        judged = self._judged([(c, x.cycles) for x, cards in zip(slices, cards_of, strict=True) for c in cards], families, reach, now)
        found = []
        for x, hold, cards, line in zip(slices, holds, cards_of, lines_of, strict=True):
            told = {c.id: hold.stopped[c.id] for c in cards if hold and c.id in hold.stopped}
            handed = {c.id: hold.handed[c.id] for c in cards if hold and c.id in hold.handed}
            missed = self._missed(cards, x.cycles, hold.judged if hold else {})
            kept = hold.kept if hold else {}
            turns, lines, turn, paused = self._queues(x.board, x.cycles, cards, [*line.values()], reach, aside, whole, limits, lined)
            doing = {
                c.id: j.activity(
                    c,
                    j.ActivityFacts(
                        judged=judged[c.id],
                        owned=owned[d.owner(c.id)],
                        handler=reach[d.owner(c.id)].current(),
                        below=delegated[d.owner(c.id)],
                        agent=_agent_of(reach[d.owner(c.id)].assignment()),
                        agent_names=agent_names,
                        jobs=jobs.get(c.id, ()),
                        cost=costs[c.id],
                        missed=missed.get(c.id, ()),
                        turn=turn.get(c.id, 0),
                        queued_paused=paused.get(c.id, False),
                        aside=aside.get(c.id),
                        kept=kept.get(c.id, ""),
                        told=told.get(c.id),
                        stage=self._handed(c, handed.get(c.id)),
                    ),
                    x.cycles,
                    now,
                )
                for c in cards
            }
            mine = {c.id: judged[c.id] for c in cards}
            found.append(_ActivityRead(now, doing, mine, reach, lines if whole else None, turns if whole else None))
        return found

    def _judged(
        self,
        cards: Sequence[tuple[CardEntry, Cycles | None]],
        families: Mapping[int, Linked],
        reach: Mapping[str, Reach],
        now: str,
    ) -> dict[int, j.Judged]:
        """What the journal and the deposits of each of `cards` say of it, judged by its board's cycles (`journal.judged`). `families`: the
        cards linked to each; `reach`: its sessions, which say whether the Director's last message is taken in; `now`: what a stay is set
        against its target at. A card nothing of which moved since it was judged is not read again (`_Kept.holds`): a board read again when
        one card moved reads that one."""
        places, settled = self._places([c for c, _ in cards])
        found: dict[int, j.Judged] = {}
        for c, y in cards:
            kept = self._kept.get(c.id)
            if kept is not None and kept.holds(c, places[c.id], y, families.get(c.id, UNLINKED), reach[d.owner(c.id)], now):
                found[c.id] = kept.judged
        if moved := [(c, y) for c, y in cards if c.id not in found]:
            found |= (judged := self._judge(moved, families, reach, now))
            if settled:
                self._keep(self._kept, {c.id: _Kept(places[c.id], y, c.archived_at is not None, judged[c.id]) for c, y in moved})
        return found

    def _places(self, cards: Sequence[CardEntry]) -> tuple[dict[int, int], bool]:
        """The place of the last line of each card's journal, read before the lines (what is made of them is then never older than the place it
        is kept at), and whether it may be kept: a line written here may still be rolled back, and its place be given to another."""
        with self._lock:
            last = self._journals.last([d.owner(c.id) for c in cards], None)
            settled = not self._store.in_transaction()
        return {c.id: (e.id or 0) if (e := last.get(d.owner(c.id))) else 0 for c in cards}, settled

    def _keep[T](self, kept: dict[int, T], read: Mapping[int, T]) -> None:
        """What was `read` of these cards, kept as the last read, `KEPT` cards at most."""
        with self._keeping:
            for n, x in read.items():
                kept.pop(n, None)
                kept[n] = x
            while len(kept) > KEPT:
                del kept[next(iter(kept))]

    def _judge(
        self,
        cards: Sequence[tuple[CardEntry, Cycles | None]],
        families: Mapping[int, Linked],
        reach: Mapping[str, Reach],
        now: str,
    ) -> dict[int, j.Judged]:
        """`_judged`, nothing kept: read in as many statements whatever the cards and their boards."""
        owners = [d.owner(c.id) for c, _ in cards]
        rules = {c.id: (y if y is not None else Cycles.none()).cards for c, y in cards}
        kinds = {r: frozenset((*j.WEIGHED, j.PROTOTYPE_ANSWER, *r.weighed)) for r in {*rules.values()}}
        long = {c.id for c, y in cards if j.overstays(c, y, now)}
        with self._lock:
            read = self._journals.of_each(owners, frozenset[str]().union(*kinds.values()))
            weighed = {o: [e for e in read[o] if e.kind in kinds[rules[c.id]]] for o, (c, _) in zip(owners, cards, strict=True)}
            held = self._artifacts.of_each(owners)
            said, titled = self._journals.last(owners, ("progress",)), self._journals.last(owners, j.TITLED)
            tracked = [d.owner(c.id) for c, _ in cards if rules[c.id].targets.usual]
            measured = self._journals.last(tracked, ("measured",)) if tracked else {}
            told = {c.id: back for c, _ in cards if not rules[c.id].outcome(c.state) and (back := j.told_back(weighed[d.owner(c.id)]))}
            whole = self._journals.of_each(map(d.owner, long | told.keys())) if long or told else {}
        facts: dict[int, Facts] = {}
        for c, _ in cards:
            o = d.owner(c.id)
            talking = j.talking(weighed[o], reach[o].current(), reach[o].below())
            facts[c.id] = self.facts(c, weighed[o], held[o], families.get(c.id, UNLINKED), talking=talking)
        spoke = self._spoke({c.id: ("progress", *rules[c.id].kinds(facts[c.id])) for c, _ in cards if rules[c.id].watched})
        return {
            c.id: j.judged(
                c,
                facts[c.id],
                weighed[o := d.owner(c.id)],
                held[o],
                y,
                said=said.get(o),
                spoke=spoke.get(c.id, ""),
                titled=titled.get(o),
                measured=measured.get(o),
                answers=[(e, j.taken_up(e, whole[o])) for e in told.get(c.id, ())],
                stay=tl.stay(whole[o], self.awaits(c, whole[o], held[o], y)) if c.id in long else None,
            )
            for c, y in cards
        }

    def _turns(
        self,
        cycles: Cycles,
        cards: Sequence[CardEntry],
        reach: Mapping[str, Reach],
        aside: Mapping[int, tuple[str, str]],
        capacity: int = 0,
        halted: bool = False,
    ) -> d.Turns:
        """The board's places held against `cards`, whose work `reach` has. Who waits does not depend on the capacity."""
        reached = {o: reach[o] for c in cards if (o := d.owner(c.id)) in reach}
        return self._pass.turns(capacity, halted, cycles, cards, reached, aside, {o: x.below() for o, x in reached.items()})

    def _limits(self, board: str) -> tuple[int, bool]:
        """How many of its cards a board lets work at once (0: as many as it has), and whether it is paused."""
        return self._boards.capacity(board), self._boards.paused(board)

    def _rest(
        self,
        slices: Sequence[_Slice],
        cards_of: Sequence[Sequence[CardEntry]],
        lines_of: Sequence[Mapping[int, CardEntry]],
        reach: Mapping[str, Reach],
        aside: Mapping[int, tuple[str, str]],
        limits: Callable[[str], tuple[int, bool]],
    ) -> dict[str, Reach]:
        """The work of the rest of each board's line, for every board in one read, where it counts: where one of the cards read waits a
        place that its board limits or halts. A card that works reads neither the capacity nor the rest of the line."""
        unread: builtins.list[str] = []
        for x, cards, line in zip(slices, cards_of, lines_of, strict=True):
            others = [o for i in line if (o := d.owner(i)) not in reach]
            if x.cycles is None or not others or not self._turns(x.cycles, [c for c in cards if c.id in line], reach, aside).waiting:
                continue
            if any(limits(x.board)):
                unread += others
        return self._agents.reach(unread, MAX_DELEGATION_DEPTH, labelled=False) if unread else {}

    def _lined(self, slices: Sequence[_Slice], lines_of: Sequence[Mapping[int, CardEntry]]) -> dict[int, str]:
        """What the lines of the states of every board of a read need of the ledger, in one read, whatever the boards: when each
        card at a state with a limit or a pause was last resumed."""
        held: builtins.list[CardEntry] = []
        for x, line in zip(slices, lines_of, strict=True):
            if x.cycles is None:
                continue
            capacities, pauses = self._boards.state_capacity(x.board), self._boards.state_pause(x.board)
            held += [c for c in line.values() if c.state in capacities or c.state in pauses]
        return self._pass.resumptions(held) if held else {}

    def _queues(
        self,
        board: str,
        cycles: Cycles | None,
        cards: Sequence[CardEntry],
        population: Sequence[CardEntry],
        reach: Mapping[str, Reach],
        aside: Mapping[int, tuple[str, str]],
        whole: bool,
        limits: Callable[[str], tuple[int, bool]],
        lined: Mapping[int, str] | None = None,
    ) -> tuple[d.Turns | None, dict[str, d.StateLine] | None, dict[int, int], dict[int, bool]]:
        """The board's turns and the lines of its states, counted on its `population`, and where each of `cards` stands in them: its rank
        (the board's queue, else its state's line) and whether its state's pause holds it. `reach` has the work of `cards`, and of the
        rest of the population where it counts (`whole`, or `_rest`). `lined`: what the lines need of the ledger, when it was read for
        every board."""
        if cycles is None:
            return None, {}, {}, {}
        live = {c.id for c in cards if c.archived_at is None}
        group = [c for c in population if c.id in live]
        turns = self._turns(cycles, group, reach, aside)
        if whole or turns.waiting:
            capacity, halted = limits(board)
            turns = self._turns(cycles, population if whole or capacity or halted else group, reach, aside, capacity, halted)
        turn = {c.id: turns.rank(c.id) for c in cards if c.id in live}
        paused: dict[int, bool] = {}
        if not whole and all(turn.values()):
            return turns, None, turn, paused
        capacities, pauses = self._boards.state_capacity(board), self._boards.state_pause(board)
        resumed = lined
        if resumed is None:
            resumed = self._pass.resumptions([c for c in population if c.state in capacities or c.state in pauses])
        lines = self._pass.lines(capacities, pauses, population, aside, resumed)
        for c in cards:
            if c.id in live and not turn[c.id] and c.id not in aside and c.state in lines:
                turn[c.id] = lines[c.state].rank(c.id)
                paused[c.id] = lines[c.state].paused and bool(turn[c.id])
        return turns, lines, turn, paused

    def _jobs(self, known: Mapping[str, int]) -> dict[int, builtins.list[Job]]:
        """The live jobs of the queue by the card they belong to, read once, with the lock released (the queue has its own reads and
        processes). `known`: the sessions this read has, by id, with their card; the other session ids are placed by their home (the
        card a sub-session works for), all of them in one climb (`Assignments.roots`) and one read of their cards, whatever their number.
        The Director, an engine entry, another brick's party (`kind:ref`) and a session the ledger does not know belong to no card."""
        jobs = self._jobs_of()
        asked = {j.owner for j in jobs} - known.keys()
        roots = self._agents.roots(o for o in asked if not (":" in o or is_director(o) or o == "external"))
        places = {
            o: int(ref) for o, (root, _, _) in roots.items() for kind, _, ref in [root.partition(":")] if kind == "card" and ref.isdigit()
        }
        with self._lock:
            cards = self._store.cards(sorted({*places.values()})) if places else {}
        homes = {**{o: c for o, c in places.items() if c in cards}, **known}
        by_card: dict[int, builtins.list[Job]] = {}
        for job in jobs:
            if job.owner in homes:
                by_card.setdefault(homes[job.owner], []).append(job)
        return by_card

    def _spoke(self, kinds: Mapping[int, tuple[str, ...]]) -> dict[int, str]:
        """When each card last said where it is, or wrote a line of a kind its own type declares (ADR 0046; `kinds`, by card): what explains
        its stop."""
        by_kinds: dict[tuple[str, ...], list[int]] = {}
        for card, mine in kinds.items():
            by_kinds.setdefault(mine, []).append(card)
        with self._lock:
            return {d.number(e): e.at for mine, ids in by_kinds.items() for e in self._journals.last(map(d.owner, ids), mine).values()}

    @staticmethod
    def _missed(
        cards: Sequence[CardEntry], cycles: Cycles | None, judged: Mapping[str, Mapping[int, tuple[str, ...]]]
    ) -> dict[int, builtins.list[str]]:
        """What the pass judged over their targets, by card (`d.missed`), from what Board kept (`Holding.judged`); none on a board without targets."""
        if cycles is None or not cycles.cards.targets:
            return {}
        return {c.id: d.missed(c, {k: t[c.id] for k, t in judged.items() if c.id in t}) for c in cards}

    @staticmethod
    def _handed(c: CardEntry, key: Sequence[str] | None) -> str:
        """The stage steward that has the card in hand, or empty: `key` is what Board says (`Holding.handed`): the steward's name, the state and the
        entry it was told, none when its post is switched off; it holds the card while it is still in that entry."""
        return key[0] if key and c.state and tuple(key[1:]) == (c.state, c.state_at) else ""

    @staticmethod
    def _own_cost(sessions: Sequence[Lent], below: Sequence[Lent]) -> float:
        """What a card's own work cost: the trees of the sessions it holds (given by hand, its assignments') and of the delegations
        below them, which are in no session's tree."""
        return sum(s.tree_cost_usd for s in [*sessions, *below])

    def ended(self, cards: Sequence[CardEntry], cycles: Cycles) -> dict[int, str]:
        """When each of `cards` that rests at an end state entered it (`timeline.ended_at`, else when its state was written); the
        others are left out. One read of their journals."""
        over = [c for c in cards if cycles.cards.outcome(c.state)]
        with self._lock:
            states = self._journals.of_each([d.owner(c.id) for c in over], ["state"])
        return {c.id: tl.ended_at(states[d.owner(c.id)], cycles.cards.outcome) or c.state_at for c in over}

    def costs(self, cards: Sequence[CardEntry], known: Mapping[int, float] | None = None) -> dict[int, float]:
        """What each card costs, the one figure of its activity, its stats and its cost: its own work (`_own_cost`) and, for a parent
        card, its sub-cards' own work (one level, ADR 0069), archived ones too. `known`: the own costs a caller already read; the
        others are read here. Never the board's total, which is the sum of the runs, each once."""
        with self._lock:
            kids = self._store.children(c.id for c in cards)
        have = dict(known or {})
        need = sorted({i for i in [*(c.id for c in cards), *(k for ks in kids.values() for k in ks)] if i not in have})
        if need:
            owners = [d.owner(i) for i in need]
            reach = self._agents.reach(owners, MAX_DELEGATION_DEPTH, labelled=False)
            for i, o in zip(need, owners, strict=True):
                have[i] = self._own_cost([*reach[o].direct, *reach[o].sessions], reach[o].below())
        return {c.id: round(have[c.id] + sum(have[k] for k in kids.get(c.id, ())), 6) for c in cards}

    def board(
        self,
        board: str,
        query: str = "",
        only: Sequence[int] | None = None,
        agent: str = "",
        live: bool = False,
        receipts: bool = False,
        lot: str = "",
    ) -> CardsOnBoard:
        """`on_board`; `live`, its cards at an end left out, unplaced: what waits and what awaits the Director, which they never do (their
        activity is `done`), read among the cards in progress without placing the ended ones, which only grow. One read of the agents'
        names (`Assignments.naming`), whatever the number of cards: a caller that reads many boards opens it around them all."""
        with self._agents.naming():
            return self._read_boards([board], query, only, agent, live, receipts, lot=lot)[0][board][0]

    def whole(self, board: str) -> tuple[CardsOnBoard, Served]:
        """`board` read whole with its receipts, and what each agent serves on it."""
        with self._agents.naming():
            return self._read_boards([board], "", None, "", False, True)[0][board]

    def surveying(self, boards: int) -> AbstractContextManager[None]:
        """Board's survey (`Boards.surveying`) when `boards` are read, none for one: its tables are asked of by its id, and a loop of reads
        of one board each (the pass) must not read them whole each time."""
        return self._boards.surveying() if boards > 1 else contextlib.nullcontext()

    def boards(self, ids: Sequence[str]) -> tuple[dict[str, tuple[CardsOnBoard, Served]], dict[str, DomainError]]:
        """`board` of each of `ids`, its cards in progress alone (`live`) with their receipts, and what each agent serves on it, all in one
        pass (card 577): the statements it sends do not grow with the boards nor with their cards. A board that does not read is not there
        but in the second answer, with why; the others are read."""
        with self._agents.naming(), self.surveying(len(ids)):
            return self._read_boards(list(ids), "", None, "", True, True, lenient=True)

    def _read_boards(
        self,
        boards: Sequence[str],
        query: str,
        only: Sequence[int] | None,
        agent: str,
        live: bool,
        receipts: bool,
        *,
        lenient: bool = False,
        lot: str = "",
    ) -> tuple[dict[str, tuple[CardsOnBoard, Served]], dict[str, DomainError]]:
        """`board` of every one of `boards`, and what each agent serves on it, nothing when its cards are narrowed; a search, the cards named
        and an agent narrow the one board a caller then names. A board that does not read raises, or with `lenient` is left out and returned
        with why."""
        named = only is not None  # the caller's own list is never cut: the agent's filter fills `only` below, which does not make it a list
        cycles: dict[str, Cycles] = {}
        failed: dict[str, DomainError] = {}
        for b in boards:
            try:
                cycles[b] = self._cycle_for(b)  # the ledger's, read once: what the board's page polls reads no file
            except DomainError as e:
                if not lenient:
                    raise
                failed[b] = e
        boards = [b for b in boards if b in cycles]
        if not boards:
            return {}, failed
        alone = boards[0] if len(boards) == 1 else ""
        only = self.only(alone, only, agent, lot) if alone else None
        ended = {b: [s.id for s in cycles[b].cards.states if cycles[b].cards.outcome(s.id)] for b in boards}
        found: dict[str, builtins.list[CardEntry]] = {b: [] for b in boards}
        totals: dict[str, int] = {}
        by_lot: dict[str, dict[str, int]] = {}
        with self._lock:
            for c in self._store.listed(board=boards, query=query, ids=only, outside=ended):
                found[c.board].append(c)
            if not live:
                for state in ended[alone]:
                    cut = 0 if named else self._ended_shown
                    found[alone] += self._store.listed(
                        board=alone, state=state, query=query, ids=only, limit=cut, by=cycles[alone].cards.sort(state).by
                    )
                    by_lot[state] = self._store.counted_by_lot(board=alone, state=state, query=query, ids=only)
                    totals[state] = sum(by_lot[state].values())
            tally = self._store.tally(ended)
            filtered = alone and (query or only is not None)
            total_of = {b: tally.get(b, (0, {}))[0] for b in boards}
            if filtered:
                total_of[alone] = self._store.counted(board=alone, query=query, ids=only)
        drawn = self._splits_to_draw(boards, cycles, found, ended if not live else {}, query, only)
        every = {b: None if query or only is not None else [c for c in found[b] if c.state not in ended[b]] for b in boards}
        read_too = self._blockers_beyond(found, drawn)
        reads = self.activities([_Slice(b, cycles[b], [*found[b], *drawn[b].beyond, *read_too[b]], every[b]) for b in boards], whole=True)
        parts = [_Part(b, cycles[b], found[b], r) for b, r in zip(boards, reads, strict=True)]
        placed = self._placed(parts, receipts, {} if live else self._follows(parts))
        shown: dict[str, tuple[CardsOnBoard, Served]] = {}
        for b, read in zip(boards, reads, strict=True):
            on = self._on_board(
                b,
                cycles[b],
                found[b],
                read,
                drawn[b],
                placed,
                totals if b == alone else {},
                by_lot if b == alone else {},
                total_of[b],
                tally.get(b, (0, {}))[1],
            )
            shown[b] = on, self.served_of([c.id for c in every[b] or ()], read.reach)
        return shown, failed

    def _blockers_beyond(
        self, found: Mapping[str, Sequence[CardEntry]], drawn: Mapping[str, _Drawn]
    ) -> dict[str, builtins.list[CardEntry]]:
        """By board, the cards that block those `found` and are not read with them (a search, a filter or the page's cut leaves them
        out), not archived: their tone needs what they are doing."""
        held = {b: {c.id for c in (*found[b], *drawn[b].beyond)} for b in found}
        with self._lock:
            links = self._store.blockers_of(c.id for cs in found.values() for c in cs)
            missing = {n for ns in links.values() for n, _, archived in ns if not archived} - set().union(*held.values())
            cards = self._store.cards(sorted(missing)) if missing else {}
        return {b: [c for c in cards.values() if c.board == b] for b in found}

    def _on_board(
        self,
        board: str,
        cycles: Cycles,
        found: Sequence[CardEntry],
        read: _ActivityRead,
        drawn: _Drawn,
        placed: Mapping[int, PlacedCard],
        totals: Mapping[str, int],
        lots: Mapping[str, Mapping[str, int]],
        total: int,
        open_by_lot: dict[str, int],
    ) -> CardsOnBoard:
        """The board's columns, its splits and its strays, from the cards `found`, `placed` and what was read of them: no read."""
        facts, turns, lines = {n: x.facts for n, x in read.judged.items()}, read.turns, read.lines
        assert turns is not None and lines is not None  # asked whole
        splits, together, mothers = self._drawn_splits(cycles, drawn, read, facts)
        at: dict[str, list[PlacedCard]] = {}
        for c in found:
            if cycles.cards.on_path(facts[c.id]) and c.id not in together and c.id not in mothers:
                at.setdefault(c.state, []).append(placed[c.id])
        for state, cards in at.items():  # each state's own order; none declared: the highest number first
            cards.sort(key=partial(_ranked, cycles.cards.sort(state)))
        grouped_at = Counter(state for state, _ in together.values())
        parents = sorted({p for _, p in together.values()} | set(mothers))
        shown_ids = {c.id for c in found}
        states = {s.id: s for s in cycles.cards.states}
        columns = [
            CardColumn(
                id=col.id,
                label=col.label,
                drain=col.drain,
                states=[
                    CardsAtState(
                        state=s,
                        label=states[s].label,
                        start=states[s].start,
                        fold=states[s].fold,
                        cards=at.get(s, []),
                        grouped=grouped_at[s],
                        end=states[s].end,
                        total=totals[s] if s in totals else len(at.get(s, [])) + grouped_at[s],
                        lots=dict(lots.get(s, {})),
                    )
                    for s in col.states
                ],
                count=sum(totals[s] if s in totals else len(at.get(s, [])) + grouped_at[s] for s in col.states)
                + sum(1 for m, s in mothers.items() if m in shown_ids and s in col.states),
                groups=_groups(col.states, parents, together, mothers, placed),
            )
            for col in cycles.columns
        ]
        strays = [placed[c.id] for c in found if not cycles.cards.on_path(facts[c.id])]
        shown = TurnsView(capacity=turns.capacity, active=list(turns.active), queue=list(turns.queue), paused=turns.paused)
        in_line = {
            s: StateLineView(capacity=x.capacity, placed=list(x.placed), queue=list(x.queue), paused=x.paused) for s, x in lines.items()
        }
        return CardsOnBoard(
            board=board,
            columns=columns,
            strays=strays,
            splits=splits,
            total=total,
            open=sum(open_by_lot.values()),
            open_by_lot=open_by_lot,
            turns=shown,
            state_lines=in_line,
        )

    def only(self, board: str, ids: Sequence[int] | None, agent: str, lot: str = "") -> Sequence[int] | None:
        """`ids` narrowed to the cards `agent` serves on the board (the same `served` as its count) and to those that carry `lot` (as the
        ledger spells it), both when both are named; `ids` itself when neither is."""
        if agent:
            mine = self.served(board).get(agent, ([], False))[0]
            ids = mine if ids is None else [i for i in mine if i in set(ids)]
        if lot:
            with self._lock:
                carried = self._store.in_lot(board, lot)
            ids = carried if ids is None else [i for i in carried if i in set(ids)]
        return ids

    def _splits_to_draw(
        self,
        boards: Sequence[str],
        cycles: Mapping[str, Cycles],
        found: Mapping[str, Sequence[CardEntry]],
        ended: Mapping[str, Sequence[str]],
        query: str = "",
        only: Sequence[int] | None = None,
    ) -> dict[str, _Drawn]:
        """The splits each board draws among `found` (`d.split_drawn`), counted on all their sub-cards, whatever was searched or capped: the
        sub-cards by parent card, the parent cards, which of them are `shown`, and the cards of those splits that `found` does not hold
        (`beyond`: the mothers and their sub-cards), from the ledger alone, in one read of every board's. Nothing is asked of the cards
        outside `found` unless a split is drawn: a board with no split is read as it always was. `ended`: the states whose cards the page
        cut, by board (none: it cut none)."""
        with self._lock:
            members = self._store.sub_cards_of(boards)
            mothers = self._store.cards({c.parent for c in members})
        drawn: dict[str, _Drawn] = {}
        for board in boards:
            by_parent: dict[int, builtins.list[CardEntry]] = {}
            for c in members:
                if c.board == board:
                    by_parent.setdefault(c.parent, []).append(c)
            read = {c.id for c in found[board]}
            passing = set(read)  # the sub-cards that pass the search and the agent: those read, and the ones at an end the page cut
            cut = [c.id for ms in by_parent.values() for c in ms if c.state in ended.get(board, ()) and c.id not in read]
            if cut and query == "" and only is None:
                passing.update(cut)
            elif cut:
                with self._lock:
                    passing.update(
                        c.id for c in self._store.listed(board=board, query=query, ids=cut if only is None else set(cut) & set(only))
                    )
            shown = [
                p
                for p, ms in sorted(by_parent.items())
                if p in mothers
                and d.split_drawn(
                    mothers[p].archived_at is None and not cycles[board].cards.outcome(mothers[p].state), [m.id for m in ms], passing
                )
            ]
            beyond = [c for p in shown for c in (mothers[p], *by_parent[p]) if c.id not in read]
            drawn[board] = _Drawn(shown, mothers, by_parent, beyond)
        return drawn

    def _drawn_splits(
        self, cycles: Cycles, drawn: _Drawn, read: _ActivityRead, facts: Mapping[int, Facts]
    ) -> tuple[builtins.list[CardSplit], dict[int, tuple[str, int]], dict[int, str]]:
        """The splits `drawn` draws, as `read` has its cards: the sub-cards grouped (`d.grouped`), every one of them, by number: where each
        stands (its state) and her parent card's number; and the parent cards of those splits that stand on their path, by number, with
        their state: they open their group, in their column."""
        column_of = {s: col.id for col in cycles.columns for s in col.states}
        together: dict[int, tuple[str, int]] = {}
        standing: dict[int, str] = {}
        splits = []
        for p in drawn.shown:
            mother, members = drawn.mothers[p], drawn.by_parent[p]
            on_path = [m for m in members if d.grouped(cycles.cards.on_path(facts[m.id]), bool(cycles.cards.outcome(m.state)))]
            together.update({m.id: (m.state, p) for m in on_path})
            here = {column_of[m.state] for m in on_path}
            if cycles.cards.on_path(facts[p]) and mother.state in column_of:
                here.add(column_of[mother.state])
                standing[p] = mother.state
            split = self.split_view(mother, members, read.activity, cycles)
            splits.append(split.model_copy(update={"columns": [col.id for col in cycles.columns if col.id in here]}))
        return splits, together, standing

    @staticmethod
    def split_view(mother: CardEntry, members: Sequence[CardEntry], activity: Mapping[int, CardActivity], cycles: Cycles) -> CardSplit:
        """The split of `mother` and her `members` (not archived, in order), each as `activity` says, counted."""
        cards = [
            SubCardView(
                id=x.id,
                title=x.title,
                state=x.state,
                column=next((col.id for col in cycles.columns if x.state in col.states), ""),
                outcome=cycles.cards.outcome(x.state),
                word=activity[x.id].word,
            )
            for x in members
        ]
        done, total, waiting = d.split_counts((x.outcome, x.word) for x in cards)
        return CardSplit(parent=mother.id, title=mother.title, cards=cards, done=done, total=total, waiting=waiting)

    def _follows(self, parts: Sequence[_Part]) -> dict[int, builtins.list[FollowedCard]]:
        """What each card in progress among `parts` still follows (`model.still_followed`), in its board's words: one read of the
        subscriptions, and the cycle of each other board a followed card sits on, once. A board that does not read says its states' ids."""
        at_work = {c.id: p.board for p in parts for c in p.found if not p.cycles.cards.outcome(c.state)}
        with self._lock:
            followed = self._store.following(at_work)
        if not followed:
            return {}
        cycles: dict[str, Cycles] = {p.board: p.cycles for p in parts}
        for b in {c.board for cards in followed.values() for c in cards if c.board} - cycles.keys():
            with contextlib.suppress(DomainError):
                cycles[b] = self._cycle_for(b)
        states = {b: {s.id: (rank, s.label) for rank, s in enumerate(y.cards.states)} for b, y in cycles.items()}
        names = self.board_names(c.board for cards in followed.values() for c in cards)
        shown = {}
        for follower, cards in followed.items():
            kept = d.still_followed(
                (c, cycles[c.board].cards.outcome(c.state) if c.board in cycles else "", states.get(c.board, {}).get(c.state, (0, ""))[0])
                for c in cards
            )
            shown[follower] = [
                FollowedCard(
                    id=c.id,
                    title=c.title,
                    state=states.get(c.board, {}).get(c.state, (0, c.state))[1],
                    board_name="" if c.board == at_work[follower] else names.get(c.board, ""),
                    lost=lost,
                )
                for c, lost in kept
            ]
        return shown

    def _placed(
        self, parts: Sequence[_Part], receipts: bool = False, follows: Mapping[int, builtins.list[FollowedCard]] | None = None
    ) -> dict[int, PlacedCard]:
        """The cards found on each board of `parts`, each placed with what it is doing now (its activity, read: the one reading of it),
        what it awaits and where it may go, read from the ledger alone, for every board at once. `receipts`: also where the answers told
        to whoever asked stand (`_receipts`), which reads the agents and the sessions."""
        everyone = [(c, p, p.read.judged[c.id]) for p in parts for c in p.found]
        asking = [e.actor for _, _, seen in everyone for e in seen.asking]
        names, personas = self.names([*parties(c for c, _, _ in everyone), *asking]), self.personas(asking)
        answered = self._receipts(parts, self._clock()) if receipts else {}
        freed = self._freed(parts)
        found = [c for c, _, _ in everyone]
        boards, learned, where = self.words({p.board: p.cycles for p in parts}), self.learned(found), self.asked(found)
        return {
            c.id: PlacedCard(
                card=CardHead.of(c, names, boards, learned, where),
                title_provisional=seen.provisional,
                activity=p.read.activity[c.id],
                awaited=list(seen.awaited),
                held=list(seen.held),
                waiting=j.waiting(seen.asked, seen.asking, names, personas),
                answered=answered.get(c.id, []),
                outcome=p.cycles.cards.outcome(c.state),
                out=j.out(c, seen, p.cycles, p.read.activity[c.id].cost_usd, p.read.at),
                follows=(follows or {}).get(c.id, []),
                blockers=(waited := _waited(p, seen.facts)),
                arrived=len(seen.facts.blockers) - len(waited),
                unblocks=freed.get(c.id, []),
            )
            for c, p, seen in everyone
        }

    def _freed(self, parts: Sequence[_Part]) -> dict[int, builtins.list[UnblockedCard]]:
        """Of each card found that awaits a verdict, the cards it blocks that the verdict frees: the links of all of them in one read,
        and the blockers of the cards they block in another."""
        judged = {c.id: p for p in parts for c in p.found if p.read.judged[c.id].awaited}
        with self._lock:
            downstream = self._store.blocked_by(judged)
            if not downstream:
                return {}
            theirs = self._store.blockers_of(n for ds in downstream.values() for n, _, _ in ds)
        found: dict[int, builtins.list[UnblockedCard]] = {}
        for card, ds in downstream.items():
            p = judged[card]
            rules = p.cycles.cards
            for n, state, type in ds:
                other = Facts(state=state, type=type, blockers=rules.blockers(theirs[n]))
                still = None if rules.outcome(state) else rules.unblocks(p.read.judged[card].facts, other, card)
                if still is not None:
                    found.setdefault(card, []).append(UnblockedCard(id=n, still=[*still]))
        return found

    def _receipts(self, parts: Sequence[_Part], now: str) -> dict[int, builtins.list[AnswerReceipt]]:
        """Where the answers told to whoever asked stand (`model.receipt`), for the cards in progress among the cards found that hold one
        (`Judged.answers`): the recipient is the holder of the author's post now (`_holder`), the receipt read from its runs and its lines
        on the card. The ones whose time is over (`until`) are left out before the runs are read. Locks released."""
        told = {c.id: (p.board, p.read.judged[c.id].answers) for p in parts for c in p.found if not p.cycles.cards.outcome(c.state)}
        told = {c: (board, given) for c, (board, given) in told.items() if given}
        if not told:
            return {}
        reach = self._agents.reach(sorted({f"board:{board}" for board, _ in told.values()}), 1, labelled=False)
        held = {(k, b): self._holder(k, f"board:{b}", reach) for b, given in told.values() for k in {e.data["for"] for e, _ in given}}
        standing: builtins.list[tuple[int, Entry, SessionState, Entry | None]] = []
        for card, (board, given) in told.items():
            for e, taken in given:
                if (who := held[(e.data["for"], board)]) is None:
                    continue
                resumed = taken.get(who.id)
                until = d.receipt(e.at, "", resumed.at if resumed else "", who.live).until
                if not until or until > now:
                    standing.append((card, e, who, resumed))
        since = sorted({who.id for _, e, who, _ in standing if who.run_started_at >= e.at})  # a run of it began since: from when
        ran = self._sessions.runs_of(since) if since else {}
        names = self.names([Caller("session", s) for s in sorted({who.id for _, _, who, _ in standing})])
        out: dict[int, builtins.list[AnswerReceipt]] = {}
        for card, e, who, resumed in standing:
            read = min((at for s, _, at, _ in ran.get(who.id, []) if s == who.id and at >= e.at), default="")
            r = d.receipt(e.at, read, resumed.at if resumed else "", who.live)
            out.setdefault(card, []).append(
                AnswerReceipt(
                    line=e.id or 0,
                    to=j.answered(e),
                    recipient=who.id,
                    recipient_name=shown(Caller("session", who.id), names),
                    step=r.step,
                    at=e.at,
                    read_at=read,
                    resumed_at=resumed.at if resumed else "",
                    said=clipped_title(resumed.text, 200) if resumed else "",
                    lost_at=r.lost_at,
                    until=r.until,
                )
            )
        return out

    def _holder(self, key: str, owner: str, reach: dict[str, Reach]) -> SessionState | None:
        """The session an answer told by the assignment `key` reaches now: the current one of the live assignment of the same post (same
        owner, `post_of(thread)`: the rule of `relief_rank`; an agent that holds none, the same name), the newest when none is live;
        None when there is none. `owner`: the board, looked in first; `reach`: what each owner read has, and `key`'s own when it is another."""
        me = next(((a.thread, a.name) for a in reach[owner].assignments if a.key == key), None)
        if me is None:
            try:
                other = self._agents.get(key, named=False).assignment
            except DomainError:
                return None
            me, owner = (other.thread, other.name), other.owner
            if owner not in reach:
                reach |= self._agents.reach([owner], 1, labelled=False)
        post, name = self._post_of(me[0]), me[1]
        same = [a for a in reach[owner].assignments if (self._post_of(a.thread) == post if post else a.name == name)]
        best = min(same, key=lambda a: (a.archived, -a.id), default=None)
        return best.current if best is not None else None

    def facts(
        self,
        c: CardEntry,
        journal: Iterable[Entry],
        held: Mapping[int, Artifact],
        linked: Linked | None = None,
        cycles: Cycles | None = None,
        talking: bool = False,
    ) -> Facts:
        """What the card's board reads: where it is, its deposits and its decisions, by their place in the journal (what its deposits
        hold: `held`), and its sub-cards not archived as the board reads them (`linked`: read by the caller who holds them already; else
        read here, `families`, the one place that reads them)."""
        if linked is None:
            linked = self.families([c], cycles).get(c.id, UNLINKED)
        return j.facts(c.state, journal, held, c.type, linked.children, talking, linked.blockers)

    def linked(
        self,
        c: CardEntry,
        cycles: Cycles | None,
        facts: Facts,
        read: _ActivityRead,
        ends: tuple[Sequence[tuple[CardEntry, bool]], Sequence[tuple[CardEntry, bool]]],
    ) -> tuple[builtins.list[LinkedCard], builtins.list[LinkedCard]]:
        """The two `ends` of `c`'s links as its page says them (card 641): the cards that block it, those still waited for first, then
        those it blocks, each with what it still waits for but `c`. `read` holds what each is doing."""
        if cycles is None:
            return [], []
        here = set(cycles.cards.arrived(facts))
        held = set() if cycles.cards.outcome(c.state) else {b.number for b in cycles.cards.waits(facts)}
        upstream = [_linked(cycles, read, o, by, arrived=o.id in here, waited=o.id in held) for o, by in ends[0]]
        with self._lock:
            theirs = self._store.blockers_of(o.id for o, _ in ends[1]) if ends[1] else {}
        downstream = []
        for o, by in ends[1]:
            other = Facts(state=o.state, type=o.type, blockers=cycles.cards.blockers(theirs.get(o.id, ())))
            done = cycles.cards.outcome(o.state)
            still = () if done else [b.number for b in cycles.cards.waits(other) if b.number != c.id]
            downstream.append(_linked(cycles, read, o, by, arrived=done == "success", still=still))
        return sorted(upstream, key=lambda x: (x.tone == "arrived", x.id)), downstream

    def families(
        self,
        cards: Iterable[CardEntry],
        cycles: Cycles | Mapping[str, Cycles] | None = None,
        known: Mapping[str, Sequence[Entry]] | None = None,
    ) -> dict[int, Linked]:
        """The cards linked to each of `cards`, in one place: its sub-cards not archived as its board reads them (`Cycle.children`) and
        the cards that block it. A read of the links, a read of the sub-cards' states, then one read of the journals (artifacts and
        decisions) of those still at work, an end state needing only its state. `cycles`: the one cycle of the board, when the caller
        holds it; `known`: journals already read, by owner. A card with neither is left out. `cycles` may be each board's own, by board."""
        mine = [c for c in cards if c.board]
        sub = self._store.sub_states(c.id for c in mine) if mine else {}
        blockers = self._store.blockers_of(c.id for c in mine) if mine else {}
        read = {
            c.id: (cycles.get(c.board) if isinstance(cycles, Mapping) else cycles) or self._cycle_for(c.board)
            for c in mine
            if c.id in sub or c.id in blockers
        }
        work = {d.owner(n): n for c in mine if c.id in sub for n, state, _ in sub[c.id] if not read[c.id].cards.outcome(state)}
        lines = {o: v for o, v in (known or {}).items() if o in work}
        if unread := [o for o in work if o not in lines]:
            lines |= self._journals.of_each(unread, ("artifact", "decision"))
        found: dict[int, Linked] = {}
        for c in mine:
            kids: tuple[Child, ...] = ()
            if c.id in sub:
                kids = read[c.id].cards.children([(n, j.facts(state, lines.get(d.owner(n), ()), {}, type)) for n, state, type in sub[c.id]])
            by = read[c.id].cards.blockers(blockers[c.id]) if c.id in blockers else ()
            if kids or by:
                found[c.id] = Linked(kids, by)
        return found

    def journal(self, card: int) -> tuple[builtins.list[Entry], dict[int, Artifact]]:
        """A card's journal and what its deposits hold (`_held`), read together. The lock held."""
        return self._journals.of(d.owner(card)), self.held(card)

    def phases(
        self, c: CardEntry, journal: Sequence[Entry], held: Mapping[int, Artifact], cycles: Cycles | None, now: str
    ) -> tuple[tl.Phase, ...]:
        """The phases of `c`'s timeline told from its journal alone, no run read: the split between work and system is not right, but
        the net time (`Split.net`) does not depend on it. Its end is `now`, or when it was archived."""
        end, live = c.archived_at or now, c.archived_at is None
        return tl.timeline(journal, (), self.awaits(c, journal, held, cycles), end=end, live=live).phases

    def awaits(
        self, c: CardEntry, journal: Sequence[Entry], held: Mapping[int, Artifact], cycles: Cycles | None
    ) -> builtins.list[tuple[str, ...]]:
        """After each line of the journal, the decisions (the Director's, all of them) that its board then says the card awaits (none on no
        board): what the timeline's Director's waits are made of."""
        if cycles is None:
            return [()] * len(journal)
        awaited = cycles.cards.awaited
        return j.awaits(journal, held, c.type, lambda f: tuple(x.label for x in awaited(f)))

    def waits(
        self, cards: Sequence[CardEntry], known: Mapping[str, Cycles], words: Mapping[tuple[str, str], Words], at: str
    ) -> builtins.list[Wait]:
        """The Director's waits on these cards (`_Reader.waits` says which they are), card by card. `known`, `words`: their boards' cycles and
        what these declare; `at`: now, which an open wait runs to. A card nothing of which moved since its waits were read is not read again."""
        places, settled = self._places(cards)
        found: dict[int, tuple[Wait, ...]] = {}
        for c in cards:
            kept = self._waited.get(c.id)
            if kept is not None and (kept.place, kept.card) == (places[c.id], c) and kept.cycles is known.get(c.board):
                found[c.id] = kept.waits
        if moved := [c for c in cards if c.id not in found]:
            with self._lock:
                owners = [d.owner(c.id) for c in moved]
                journals, deposits = self._journals.of_each(owners), self._artifacts.of_each(owners)
            read: dict[int, _Waited] = {}
            for c, o in zip(moved, owners, strict=True):
                cycles, end, live = known.get(c.board), c.archived_at or at, c.archived_at is None
                decided = tl.waits(journals[o], self.awaits(c, journals[o], deposits[o], cycles), end, live)
                mine = [Wait(owner=o, owner_name=c.title, start=w.start, end=w.end, open=w.open, what=list(w.decisions)) for w in decided]
                mine += _asked(c, journals[o], words.get((c.board, c.type), Words()), end, live)
                read[c.id] = _Waited(places[c.id], cycles, c, tuple(mine))
            found |= {n: x.waits for n, x in read.items()}
            if settled:
                self._keep(self._waited, read)
        return [w.model_copy(update={"end": at}) if w.open else w for c in cards for w in found[c.id]]

    def due(self, cycles: Cycles, cards: Sequence[CardEntry]) -> dict[int, Due]:
        """What the engine's pass may have to tell of each of `cards`, of one board and not archived, by number: read on their journals and their
        deposits alone, no conversation (`Facts.talking`). The pass asks it of every live card after every write of the instance: a card nothing
        of which moved since is not read again."""
        places, settled = self._places(cards)
        with self._lock:
            family = self.families(cards, cycles)
        found: dict[int, Due] = {}
        for c in cards:
            kept, asked = self._due.get(c.id), (places[c.id], c.state, c.type, family.get(c.id, UNLINKED))
            if kept is not None and kept.cycles is cycles and (kept.place, kept.state, kept.type, kept.linked) == asked:
                found[c.id] = kept
        if moved := [c for c in cards if c.id not in found]:
            with self._lock:
                owners = [d.owner(c.id) for c in moved]
                weighed = self._journals.of_each(owners, (*j.WEIGHED, j.PROTOTYPE_ANSWER, *cycles.cards.weighed))
                held = self._artifacts.of_each(owners)
            read: dict[int, Due] = {}
            for c, o in zip(moved, owners, strict=True):
                linked = family.get(c.id, UNLINKED)
                facts = self.facts(c, weighed[o], held[o], linked)
                gates, owed = cycles.cards.reunion(facts), tuple(x for x in cycles.cards.owed(facts) if x[2])
                read[c.id] = Due(places[c.id], cycles, c.state, c.type, linked, tuple(gates), cycles.cards.lost(facts), owed)
            found |= read
            if settled:
                self._keep(self._due, read)
        return found

    def card(
        self,
        c: CardEntry,
        names: Mapping[str, str],
        boards: Mapping[str, BoardWords] | None = None,
        agents: Mapping[str, str] | None = None,
        asked: Mapping[str, str] | None = None,
    ) -> CardView:
        """A card as every view shows it. `names`: those of its `parties`; `boards`, `agents`, `asked`: read once by a caller that shows many."""
        return CardView.of(
            c,
            names,
            boards if boards is not None else self.words({c.board: None}),
            agents or self.learned([c]),
            asked if asked is not None else self.asked([c]),
        )

    def names(self, parties: Iterable[Caller]) -> dict[str, str]:
        """The names of `parties`, which a view shows by their names (`kernel.caller.shown`)."""
        return self._sessions.names(party_key(p) for p in parties)

    def personas(self, parties: Iterable[Caller]) -> dict[str, AgentPersona | None]:
        """The persona of the agent that plays each session among `parties`, by its id (None when none does): one read of the sessions
        (`states`, which gives their owners) and one of each distinct owner's persona, whatever the number of lines. No read when no
        party is a session (the home, which reads this list in a loop, is most often there)."""
        ids = {p.ref for p in parties if p.kind == "session"}
        if not ids:
            return {}
        owners = {s.id: s.owner for s in self._sessions.states(ids).values()}
        found: dict[str, AgentPersona | None] = {}
        for owner in set(owners.values()):
            try:
                found[owner] = self._agents.persona(owner)
            except DomainError:
                found[owner] = None
        return {id: found[owner] for id, owner in owners.items()}

    def words(self, boards: Mapping[str, Cycles | None]) -> dict[str, BoardWords]:
        """What a person reads of each of these boards (their cycles when the caller has read them): a board that does not read is its id."""
        found: dict[str, BoardWords] = {}
        with self.surveying(len(boards)):
            for id, name in self.board_names(boards).items():
                try:
                    rules = (boards[id] or self._cycle_for(id)).cards
                    found[id] = BoardWords(name, {s.id: s.label for s in rules.states}, {t.id: t.label for t in rules.types})
                except DomainError:
                    found[id] = BoardWords(name)
        return found

    def board_names(self, ids: Iterable[str]) -> dict[str, str]:
        """The name of each of these boards, by id (the ledger's active definition: no file); a board that does not read is its id."""
        found: dict[str, str] = {}
        for id in {i for i in ids if i}:
            try:
                found[id] = self._boards.rules(id).name
            except DomainError:
                found[id] = id
        return found

    def learned(self, found: Iterable[CardEntry]) -> dict[str, str]:
        """The names of the agents the cards make learn, once for all of them (the lock is not held); no ask when none does."""
        ids = {c.learns for c in found if c.learns}
        return self._agents.agent_names(ids) if ids else {}

    def asked(self, found: Iterable[CardEntry]) -> dict[str, str]:
        """The name of each place the requests among `found` were asked from, by key, once for all of them: a board's, an agent's, a
        card's title; a place that is gone is left out (the view then shows its key)."""
        places = {c.asked_from: d.asked_from(c.asked_from) for c in found if c.asked_from}
        shown = {key: key for key, (kind, _) in places.items() if kind == "instance"}
        agents = {ref for kind, ref in places.values() if kind == "agent"}
        names = self._agents.agent_names(agents) if agents else {}
        cards = [int(ref) for kind, ref in places.values() if kind == "card"]
        titles: dict[int, str] = {}
        if cards:  # no query when no card of the page was asked from a card
            with self._lock:
                titles = {c.id: c.title for c in self._store.cards(cards).values()}
        for key, (kind, ref) in places.items():
            if kind == "board":
                with contextlib.suppress(DomainError):  # a board gone, or one that does not read, has no name to show
                    shown[key] = self._boards.rules(ref).name
            elif kind == "agent" and (names[ref] != ref or self._agents.known(ref)):
                shown[key] = names[ref]
            elif kind == "card" and int(ref) in titles:
                shown[key] = titles[int(ref)]
        return shown

    def walk(self, board: str, *, with_board: bool = False) -> tuple[builtins.list[int], dict[str, Any]]:
        """The one walk of the registry `served` and `agent_work` share: the board's cards neither archived nor at an end state, by number,
        and what their owners (plus the board's, if `with_board`) reach, at any depth, in one grouped read; no session's label, which neither shows."""
        ends = [s.id for s in self._cycle_for(board).cards.states if s.end]
        with self._lock:
            live = self._store.alive(board, ends)
        owners = [*([f"board:{board}"] if with_board else []), *map(d.owner, live)]
        return live, (self._agents.reach(owners, MAX_DELEGATION_DEPTH, labelled=False) if owners else {})

    def served(self, board: str) -> Served:
        """What each agent serves on the board (card 42): the cards neither archived nor at an end state that it handles (its
        assignments of the card, archived ones too) or that it serves by a delegation, at any depth; each card once, and whether a
        session of those assignments runs. One walk of the registry, shared with `agent_work`."""
        return self.served_of(*self.walk(board))

    @staticmethod
    def served_of(live: Sequence[int], reached: Mapping[str, Any]) -> Served:
        links = [
            (n, a.role, _busy(a.current) if a.depth == 0 else any(_busy(s) for s in a.sessions))
            for n in live
            for a in reached[d.owner(n)].assignments
        ]
        return d.served(links)

    def form(self, c: CardEntry, artifact: str) -> str:
        """The form of an artifact's type on the card's board; for a type it does not declare (a free deposit, or a type removed), the form
        its deposits say (`journal.undeclared_form`)."""
        try:
            return self._cycle_for(c.board).cards.artifact(Facts(type=c.type), artifact).form if c.board else "file"
        except DomainError:
            with self._lock:
                held = self.held(c.id)
            return j.undeclared_form(a for a in held.values() if a.deposit.type == artifact)

    def held(self, card: int) -> dict[int, Artifact]:
        """What a card's deposits hold: their rows in the module Artefact's table, by place (ADR 0060). The lock held."""
        return self._artifacts.of(f"card:{card}")

    def final_measures(self, board: str, but: int = 0, suite: str | None = None) -> builtins.list[tuple[CardEntry, Entry]]:
        """The cards of the board (not `but`) that ended in success and have a measure, the last to end first, no more than the window of
        the hot spots, each with the line of its last measure: its final one. With a `suite`, only those taken by it (a line with none
        is in no suite), chosen before the window so that a rare suite is not starved by the other."""
        if not board:
            return []
        outcome = self._cycle_for(board).cards.outcome
        ended = [x for x in self._store.listed(board=board, archived=None) if x.id != but and outcome(x.state) == "success"]
        ended.sort(key=lambda x: (x.state_at, x.id), reverse=True)
        found = self._journals.last([d.owner(x.id) for x in ended], ["measured"])
        return [(x, found[o]) for x in ended if (o := d.owner(x.id)) in found and (suite is None or found[o].data.get("suite") == suite)][
            : ms.WINDOW
        ]

    def reach(self, card: int) -> _Reach:
        """Everything that works for a card (`reaches` of one)."""
        return self.reaches([card])[card]

    def reaches(self, cards: Sequence[int]) -> dict[int, _Reach]:
        """Everything that works for each of these cards, from the ledger alone, in the reads of one: the sessions given to it by hand,
        its assignments (depth 0) and the delegations below them (depth 1, 2…, each owned by an assignment of the level above), each
        with its sessions and their cost."""
        owners = [f"card:{c}" for c in dict.fromkeys(cards)]
        if not owners:  # `find` with no owner is every session
            return {}
        with self._lock:
            found = self._sessions.find(owners=owners, archived=None)
        reached = self._agents.reach(owners, MAX_DELEGATION_DEPTH, labelled=False)  # who is below whom: `owned_by` says the labels
        parents = {p: None for o in owners for p in (o, *dict.fromkeys(r.key for r in reached[o].assignments))}
        owned = self._agents.owned_by(builtins.list(parents))
        out = {}
        for owner in owners:
            direct = [s for s in found if s.owner == owner]
            spends = [d.Spend(None, "", s.tree_cost_usd) for s in direct]
            sessions, keys, assigned = [*direct], [owner], []
            sessions += owned[owner].sessions
            for r in reached[owner].assignments:
                above = owned[r.parent or owner]
                view = next(a for a in above.assignments if a.key == r.key)
                mine = [s for s in above.sessions if s.owner == r.key]
                spends.append(d.Spend(r.depth, r.role, sum(s.tree_cost_usd for s in mine)))
                if r.depth:
                    sessions += mine
                keys.append(r.key)
                assigned.append((r.depth, view, mine))
            out[int(owner.removeprefix("card:"))] = _Reach(spends, sessions, keys, direct, assigned, owned[owner])
        return out

    def work(self, owned: Sequence[SessionView]) -> tuple[builtins.list[TreeNode], Sequence[Job]]:
        """What the sessions `owned` did: their trees' sessions (with their runs) and the jobs those asked of the queue, live and ended.
        The one way the timeline and the drain read the work, the lock released."""
        return self.works([owned])[0]

    def works(self, groups: Sequence[Sequence[SessionView]]) -> builtins.list[tuple[builtins.list[TreeNode], Sequence[Job]]]:
        """`work` of each group of sessions, in the reads of one: every tree at once, every job at once."""
        trees = self._sessions.trees({s.id for g in groups for s in g})
        nodes = [[x for s in g for x in trees[s.id].sessions] for g in groups]
        jobs = self._history(sorted({x.id for ns in nodes for x in ns}))
        return [(ns, [j for j in jobs if j.owner in {x.id for x in ns}]) for ns in nodes]

    @staticmethod
    def runs(nodes: Sequence[TreeNode], labels: Mapping[str, str]) -> builtins.list[tl.Run]:
        """The runs of `nodes` as the timeline reads them, each session by `labels` (its own name when none is given)."""
        runs: dict[tuple[str, int], tl.Run] = {}
        for x in nodes:
            for r in x.runs:
                runs[(x.id, r.n)] = tl.Run(x.id, labels.get(x.id, x.name), r.n, r.status, r.started_at, r.ended_at, r.cost_usd)
        return builtins.list(runs.values())


def _asked(card: CardEntry, journal: Sequence[Entry], words: Words, end: str, live: bool) -> list[Wait]:
    """The lines of a kind the Director may answer, each waiting from its line to the line that answers it, else to `end` (open while the
    card goes on)."""
    replied = {j.answered(e): e for e in journal if e.kind in words.answers and j.answered(e)}
    out: list[Wait] = []
    for e in journal:
        if e.kind in words.director_asks:
            answer = replied.get(e.id or 0)
            if answer is not None and words.answers[answer.kind] != e.kind:
                answer = None
            out.append(
                Wait(
                    owner=d.owner(card.id),
                    owner_name=card.title,
                    start=e.at,
                    end=answer.at if answer else end,
                    open=answer is None and live,
                    what=[e.text],
                )
            )
    return out
