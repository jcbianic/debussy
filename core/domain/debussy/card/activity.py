"""activity: `Activity`, what a card is doing now, read once for all who say it (card 234): its page, its board, a list, the journal's
digest, the engine's pass. Private to the brick, neither exported nor pinned. It reads the ledger, the line of a board, the queue and the
sessions, and stands on `Reading`, which says what a card holds; the word a card's activity is said by is `journal.activity`'s, pure.

    activity(board, cycles, cards, *, whole, population)   what each of these cards of one board is doing: the page, the list and the board
                                     say the same
    activities(slices, *, whole)     the same for the cards of several boards, in the reads of one
    doing(shown, every)              what each card of a listing's page is doing, whatever their boards, and what of the whole list is out
                                     of its range
    turns, lines, resumptions        a board's capacity, and those of its states, held against its cards: who has a place, who is in line
    costs(cards, known)              what each card costs, its sub-cards' work included
    waits(cards, known, words, at)   the Director's waits on these cards, which the journal's digest counts
    due(cycles, cards)               what the engine's pass may have to tell of each of these cards of one board: gates open, blockers lost,
                                     pieces owed

It keeps three things from a read to the next: what was judged of a card (`_Kept`), the Director's waits on it (`_Waited`) and what the
engine's pass may have to tell of it (`Due`), until something they were read on moves. The lock is `Cards`'s: a read here opens it."""

from __future__ import annotations

import builtins
import contextlib
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal, Protocol

from debussy.agent import Assignments, Reach
from debussy.artifact import Artifacts
from debussy.card import journal as j
from debussy.card import measure as ms
from debussy.card import model as d
from debussy.card import timeline as tl
from debussy.card.board import Board as Boards
from debussy.card.journal import Words
from debussy.card.model import MAX_DELEGATION_DEPTH, CardEntry, Job, Lent
from debussy.card.reading import UNLINKED, Linked, Reading
from debussy.card.store import CardStore
from debussy.card.views import CardActivity
from debussy.cycle import Cycles, Facts
from debussy.journal import Entry, Journal, Wait
from debussy.kernel.caller import is_director
from debussy.kernel.errors import DomainError

KEPT = 2048  # the cards of which something is kept from a read to the next (`Activity._keep`): every card at work of a large instance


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
    """What the engine's pass may have to tell of a card (`Activity.due`), kept from a pass to the next with what it was read on, as a judgement is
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


@dataclass(frozen=True)
class _ActivityRead:
    """What the cards read are doing (`Activity.activities`), the one reading of activity: the instant it was read at, their activity, what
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
    """One board's share of a reading of activity (`Activity.activities`): its id, its cycles (None: a card on no board), the cards read and,
    when the caller holds them already, the board's population."""

    board: str
    cycles: Cycles | None
    cards: Sequence[CardEntry]
    population: Sequence[CardEntry] | None = None


def _agent_of(a: _Playing | None) -> str:
    """The agent that plays the card's handler: the role of its assignment, when that has a current session (empty: none)."""
    return a.role if a is not None and a.current is not None else ""


class _Playing(Protocol):
    """An assignment as `_agent_of` reads it: its role, and its current session."""

    @property
    def role(self) -> str: ...
    @property
    def current(self) -> object | None: ...


def _tone(a: CardActivity) -> Literal["director", "working", "blocked", "idle"]:
    """The tone of a linked card still to arrive, from what it is doing: `working` only while it runs."""
    if d.waits_for_the_director(a.word, a.failure):
        return "director"
    if a.word == "blocked":
        return "blocked"
    return "working" if a.word == "running" else "idle"


class Activity:
    def __init__(
        self,
        reading: Reading,
        store: CardStore,
        lock: Any,
        journals: Journal,
        artifacts: Artifacts,
        agents: Assignments,
        boards: Boards,
        *,
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
        jobs: Callable[[], Sequence[Job]],
    ):
        """The objects `Cards` holds, and the callables it is given itself; `jobs`: the live jobs of the queue, asked with the lock released."""
        self._reading, self._store, self._lock, self._journals, self._artifacts = reading, store, lock, journals, artifacts
        self._agents, self._boards, self._cycle_for, self._clock, self._jobs_of = agents, boards, cycle_for, clock, jobs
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
        with self._reading.surveying(len(slices)):  # Board's, read outside the lock: the ledger alone
            return self._activities(slices, whole)

    def doing(
        self, shown: Sequence[CardEntry], every: Sequence[CardEntry]
    ) -> tuple[dict[int, CardActivity], dict[int, builtins.list[ms.Tracked]]]:
        """What each card `shown` on a listing's page is doing, by number, whatever their boards, and which figures of each card of `every`,
        the whole list, are out of their range (`journal.out`; only on the boards that track or aim at some): one reading of activity for
        all of them, each counted in its own board's line, so that it says what its board says (`Placing.board`). An archived card and one on no board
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
        with self._agents.naming(), self._reading.surveying(len(by_board)):  # the agents' files and the boards' rows, once for all of them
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
            families = self._reading.families(everyone, {x.board: r for x, r in zip(slices, rules_of, strict=True)})
        # the sessions given by hand, its assignments', its delegations'; the lines of a read whole count the work of their population too
        wide = [*owners, *(d.owner(c.id) for line in lines_of for c in line.values())] if whole else owners
        reach = self._agents.chains.reach(list(dict.fromkeys(wide)), MAX_DELEGATION_DEPTH)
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
            facts[c.id] = self._reading.facts(c, weighed[o], held[o], families.get(c.id, UNLINKED), talking=talking)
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
                stay=tl.stay(whole[o], self._reading.awaits(c, whole[o], held[o], y)) if c.id in long else None,
            )
            for c, y in cards
        }

    @staticmethod
    def turns(
        capacity: int,
        paused: bool,
        cycles: Cycles,
        cards: Sequence[CardEntry],
        assignments: Mapping[str, Reach],
        aside: Iterable[int] = (),
        below: Mapping[str, Sequence[Lent]] = {},
    ) -> d.Turns:
        """`capacity` held against `cards` (`assignments`: those each card owns, by owner), a `paused` board giving no place: a card at an
        end state, put `aside` by the Director (it neither works nor waits: ADR 0059) or whose type gives no handler holds no place; one whose handler has a session works (or has a sub-session with
        a message waiting) or has a delegation at work (`below`: the sessions of the delegations under each card, owned by assignments, in no
        session's tree); the others wait, the oldest first."""
        ends = {s.id for s in cycles.cards.states if s.end}
        gives: dict[str, bool] = {}
        away = set(aside)
        active: list[int] = []
        waiting: list[int] = []
        for c in sorted(cards, key=lambda c: c.id):
            if (
                c.state in ends
                or c.id in away
                or not gives.setdefault(c.type, cycles.cards.type_of(Facts(type=c.type)).handler is not None)
            ):
                continue
            if (current := assignments[f"card:{c.id}"].current()) is None:
                waiting.append(c.id)
            elif current.busy or current.pending or any(s.busy for s in below.get(f"card:{c.id}", ())):
                active.append(c.id)
        return d.Turns(capacity, tuple(active), tuple(waiting), paused)

    @staticmethod
    def lines(
        capacities: Mapping[str, int],
        pauses: Mapping[str, str],
        cards: Sequence[CardEntry],
        aside: Iterable[int] = (),
        resumed: Mapping[int, str] | None = None,
    ) -> dict[str, d.StateLine]:
        """The board's capacities and pauses for its states held against `cards` (those not archived): who has a place at each state
        that has a limit or is paused, who is in line. A card put aside (`aside`) is in no line; one resumed enters its line at the
        time of its resumption (`resumed`, by card), never ahead of those that took its place (ADR 0059, D5)."""
        away, back = set(aside), resumed or {}
        return {
            s: d.lined(
                capacities.get(s, 0),
                [(c.id, max(c.state_at, back.get(c.id, ""))) for c in cards if c.state == s and c.id not in away],
                pauses.get(s, ""),
            )
            for s in {*capacities, *pauses}
        }

    def resumptions(self, cards: Iterable[CardEntry]) -> dict[int, str]:
        """When each of `cards` was last resumed, if ever: read from its journal, under the lock."""
        owners = {d.owner(c.id): c.id for c in cards}
        if not owners:
            return {}
        with self._lock:
            last = self._journals.last(list(owners), ("resumed",))
        return {owners[o]: e.at for o, e in last.items()}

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
        return self.turns(capacity, halted, cycles, cards, reached, aside, {o: x.below() for o, x in reached.items()})

    def _limits(self, board: str) -> tuple[int, bool]:
        """How many of its cards a board lets work at once (0: as many as it has), and whether it is paused."""
        return self._boards.pace.capacity(board), self._boards.pace.paused(board)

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
        return self._agents.chains.reach(unread, MAX_DELEGATION_DEPTH, labelled=False) if unread else {}

    def _lined(self, slices: Sequence[_Slice], lines_of: Sequence[Mapping[int, CardEntry]]) -> dict[int, str]:
        """What the lines of the states of every board of a read need of the ledger, in one read, whatever the boards: when each
        card at a state with a limit or a pause was last resumed."""
        held: builtins.list[CardEntry] = []
        for x, line in zip(slices, lines_of, strict=True):
            if x.cycles is None:
                continue
            capacities, pauses = self._boards.pace.state_capacity(x.board), self._boards.pace.state_pause(x.board)
            held += [c for c in line.values() if c.state in capacities or c.state in pauses]
        return self.resumptions(held) if held else {}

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
        capacities, pauses = self._boards.pace.state_capacity(board), self._boards.pace.state_pause(board)
        resumed = lined
        if resumed is None:
            resumed = self.resumptions([c for c in population if c.state in capacities or c.state in pauses])
        lines = self.lines(capacities, pauses, population, aside, resumed)
        for c in cards:
            if c.id in live and not turn[c.id] and c.id not in aside and c.state in lines:
                turn[c.id] = lines[c.state].rank(c.id)
                paused[c.id] = lines[c.state].paused and bool(turn[c.id])
        return turns, lines, turn, paused

    def _jobs(self, known: Mapping[str, int]) -> dict[int, builtins.list[Job]]:
        """The live jobs of the queue by the card they belong to, read once, with the lock released (the queue has its own reads and
        processes). `known`: the sessions this read has, by id, with their card; the other session ids are placed by their home (the
        card a sub-session works for), all of them in one climb (`Chains.roots`) and one read of their cards, whatever their number.
        The Director, an engine entry, another brick's party (`kind:ref`) and a session the ledger does not know belong to no card."""
        jobs = self._jobs_of()
        asked = {j.owner for j in jobs} - known.keys()
        roots = self._agents.chains.roots(o for o in asked if not (":" in o or is_director(o) or o == "external"))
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
            reach = self._agents.chains.reach(owners, MAX_DELEGATION_DEPTH, labelled=False)
            for i, o in zip(need, owners, strict=True):
                have[i] = self._own_cost([*reach[o].direct, *reach[o].sessions], reach[o].below())
        return {c.id: round(have[c.id] + sum(have[k] for k in kids.get(c.id, ())), 6) for c in cards}

    def waits(
        self, cards: Sequence[CardEntry], known: Mapping[str, Cycles], words: Mapping[tuple[str, str], Words], at: str
    ) -> builtins.list[Wait]:
        """The Director's waits on these cards (`JournalReader.waits` says which they are), card by card. `known`, `words`: their boards' cycles and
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
                decided = tl.waits(journals[o], self._reading.awaits(c, journals[o], deposits[o], cycles), end, live)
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
            family = self._reading.families(cards, cycles)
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
                facts = self._reading.facts(c, weighed[o], held[o], linked)
                gates, owed = cycles.cards.reunion(facts), tuple(x for x in cycles.cards.owed(facts) if x[2])
                read[c.id] = Due(places[c.id], cycles, c.state, c.type, linked, tuple(gates), cycles.cards.lost(facts), owed)
            found |= read
            if settled:
                self._keep(self._due, read)
        return found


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
