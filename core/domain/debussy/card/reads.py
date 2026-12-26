"""reads: `BoardReads`, the reads of a board, what `Cards.reads` is (card 469), on the model of `Servers`: an interface of its own,
the edges' (the gateway, the CLI), and no `Cards` behind it. It reads through `Reading`, `Activity` and `Placing`, which `Cards` shares
with it.

    on_board(board, query, only, agent, lot) a board's cards not archived in its columns, each with its activity and the states it may be moved to
    stays, stats, delivered, releases, waiting, lines, awaiting, doing, served, agent_work, counts, signals, routined, trend   the other reads of a board
                                             (card 469, T3)"""

from __future__ import annotations

import builtins
import threading
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import Future
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import debussy.card.reading as rd
from debussy.agent import Assignments
from debussy.artifact import Artifact, Artifacts
from debussy.card import branches as bs
from debussy.card import delivered as dv
from debussy.card import journal as j
from debussy.card import measure as ms
from debussy.card import model as d
from debussy.card import stats as st
from debussy.card import timeline as tl
from debussy.card.activity import Activity, _ActivityRead
from debussy.card.board import Board as Boards
from debussy.card.board import checked_id
from debussy.card.journal import Words
from debussy.card.model import MAX_DELEGATION_DEPTH, CardEntry
from debussy.card.pass_ import Pass
from debussy.card.placing import Placing, _every_placed
from debussy.card.reading import _busy
from debussy.card.store import CardStore
from debussy.card.views import (
    AgentWork,
    AnsweredCard,
    AwaitingBoard,
    AwaitingCard,
    AwaitingCards,
    BoardDelivered,
    BoardDoing,
    BoardLine,
    BoardLines,
    BoardReleases,
    BoardSignals,
    BoardStats,
    BoardStays,
    CardCounts,
    CardDoing,
    CardsOnBoard,
    ColumnDrain,
    DeliveredCard,
    DeliveredParent,
    DeliveredTheme,
    OpenedCard,
    PlacedCard,
    QualityTrend,
    RoutineCards,
    SignalCard,
    SignalGap,
    StateStays,
    Stop,
    TypeFigure,
    TypePoint,
    TypeStats,
    UnblockedCard,
    WaitingCard,
    WaitingCards,
    WaitReason,
    WorkCard,
    WorkSession,
)
from debussy.cycle import (
    DIRECTOR_WORDS,
    Cycles,
    Reading,
    Targets,
)
from debussy.git import is_pull
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import seconds, shifted
from debussy.kernel.errors import DomainError
from debussy.session import Sessions
from debussy.worksite import Worksites


def _by_wait(word: str, since: str, card: int, unblocks: Sequence[UnblockedCard] = ()) -> tuple[int, int, str, int]:
    """How what waits for the Director is read, for the Accueil, the badge and the board's line alike: an answer before a verdict, then
    the verdict that frees the most cards (card 641), then the longest wait."""
    rank = DIRECTOR_WORDS.index(word) if word in DIRECTOR_WORDS else len(DIRECTOR_WORDS)
    return (rank, -sum(1 for u in unblocks if not u.still), since, card)


@dataclass(frozen=True, slots=True)
class _Doing:
    """What `waiting`, `lines`, `awaiting` and `doing` read of a card in progress (`_InProgress`): its words, and the card placed whole
    only when `awaiting` shows it (it waits for the Director, or an answer told to whoever asked stands)."""

    id: int
    title: str
    director: str
    director_name: str
    word: str
    failure: str
    since: str
    late_by: int | None
    paused: bool
    turn: int
    handler: str  # its name
    placed: PlacedCard | None

    @staticmethod
    def of(p: PlacedCard) -> _Doing:
        a = p.activity
        shown = d.waits_for_the_director(a.word, a.failure) or bool(p.answered)
        c = p.card
        return _Doing(
            c.id, c.title, c.director, c.director_name, a.word, a.failure, a.since, a.late_by, a.paused, a.turn, a.handler_name,
            p if shown else None,
        )  # fmt: skip


_STAYS_KEPT_S = 3600  # how long `stays` says its answer again


@dataclass(frozen=True, slots=True)
class _InProgress:
    """A board's reading in progress as `BoardReads._in_progress` keeps it between reads: only what of it `waiting`, `lines`, `awaiting`,
    `doing` and `served` read (the board's queue, whether it is paused, its end states, its cards in `_every_placed`'s order, but those at
    an end, what each agent serves), so that little is kept at rest."""

    queue: frozenset[int]
    paused: bool
    ends: Mapping[str, str]  # how a card finishes at each: read with the cards, so that a board deleted since is not asked again
    cards: tuple[_Doing, ...]
    served: rd.Served

    @staticmethod
    def of(on: CardsOnBoard, served: rd.Served) -> _InProgress:
        cards = tuple(_Doing.of(p) for p in _every_placed(on) if not p.outcome)
        ends = {s.state: s.end for column in on.columns for s in column.states if s.end}
        return _InProgress(frozenset(on.turns.queue), on.turns.paused, ends, cards, served)


def _yours(on: _InProgress) -> builtins.list[_Doing]:
    """The cards a board shows that wait for the Director (`DIRECTOR_WORDS`), in the order he reads them."""
    return sorted(
        (x for x in on.cards if x.word in DIRECTOR_WORDS),
        key=lambda x: _by_wait(x.word, x.since, x.id, x.placed.unblocks if x.placed else ()),
    )


def _rounded(x: float | None) -> float | None:
    return None if x is None else round(x, 6)


def _figure(targets: Targets, type: str, points: Sequence[st.Point], measure: str, target: float | None) -> TypeFigure:
    """A type's cost or lead: the median of its history's `points` and the range it is read against, each point's side read on that range.
    A fixed `target` wins (`high`, each side read on the gap Cycle draws: a target met exactly is met). Else a figure the board tracks
    (`Targets.usual`) has the range Cycle learns from these same points (`Targets.learn`, newest first): no bounds under `USUAL_MIN`
    values, `n` says how many there are; a point has a side only past a bound on the side the board watches. Else no range and no side."""
    median = _rounded(st.median(points))
    if target is None:
        u = next((x for x in targets.usual if x.name == measure), None)
        if u is None:
            return TypeFigure(median=median, count=len(points), points=[TypePoint(card=p.card, value=p.value) for p in points])
        r = targets.learn({measure: [p.value for p in reversed(points)]})[measure]
        sides = []
        for p in points:
            seen = Reading(p.value, r.low, r.high, r.n, u.side, "usual")
            sides.append(
                TypePoint(card=p.card, value=p.value, side=("above" if seen.delta > 0 else "below") if seen.out else "", out=seen.out)
            )
        short = r.low is None and r.high is None
        return TypeFigure(median=median, low=r.low, high=r.high, n=r.n, kind="usual", short=short, count=len(sides), points=sides)
    sides = []
    for p in points:
        read = {"cost": p.value} if measure == "cost" else {"lead_s": p.value}
        (gap,) = targets.gaps(type, "", **{"cost": None, "lead_s": None, "stay_s": None, **read})
        sides.append(TypePoint(card=p.card, value=p.value, side="above" if gap.over else "below", out=gap.over))
    return TypeFigure(median=median, high=target, n=0, kind="target", count=len(sides), points=sides)


def _drawn(f: TypeFigure, titles: Mapping[int, str]) -> TypeFigure:
    """`f` with the points of the cards `titles` names alone, each by its title, and the last one (they are oldest first) marked as the
    type's latest: the brick says which card a screen sets forward."""
    points = [p.model_copy(update={"title": titles[p.card]}) for p in f.points if p.card in titles]
    if points:
        points[-1].latest = True
    return f.model_copy(update={"points": points})


def _tally(board: str, cards: Sequence[AwaitingCard]) -> AwaitingBoard:
    """A board's tally of what waits for the Director, from its cards: `verdict` is the one awaited the longest."""
    words = Counter(a.word for a in cards)
    verdict = min(((a.since, a.card.id) for a in cards if a.word == "awaits"), default=("", 0))[1]
    return AwaitingBoard(board=board, total=len(cards), asks=words["asks"], awaits=words["awaits"], failed=words["failed"], verdict=verdict)


class BoardReads:
    def __init__(
        self,
        reading: rd.Reading,
        activity: Activity,
        placing: Placing,
        store: CardStore,
        lock: Any,
        journals: Journal,
        artifacts: Artifacts,
        sessions: Sessions,
        agents: Assignments,
        boards: Boards,
        pass_: Pass,
        worksite: Worksites,
        *,
        mark: Callable[[], str],
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
        awaiting_age_s: float,
    ):
        """`reading`, `activity`, `placing`: the core of reading `Cards` holds, the same instances; the rest, the objects it reads and the
        callables `Cards` is given (never a method of `Cards`); `mark`: where all that a reading in progress reads stands, but the clock;
        `awaiting_age_s`: `Cards.AWAITING_AGE_S`, how long one is kept there."""
        self._reading, self._activity, self._placing = reading, activity, placing
        self._store, self._lock, self._journals, self._artifacts = store, lock, journals, artifacts
        self._sessions, self._agents, self._boards, self._pass = sessions, agents, boards, pass_
        self._worksite, self._mark = worksite, mark
        self._cycle_for, self._clock, self._awaiting_age_s = cycle_for, clock, awaiting_age_s
        self._in_progress_at: tuple[str, str, dict[str, Future[_InProgress]]] = ("", "", {})  # one mark's readings (`_in_progress`)
        self._keeping = threading.Lock()  # the gateway's threads take and replace them one at a time
        self._stayed: dict[str, BoardStays] = {}  # each board's last `stays`
        self._staying = threading.Lock()  # one computation for those who ask at once

    def on_board(
        self,
        board: str,
        query: str = "",
        only: Sequence[int] | None = None,
        agent: str = "",
        lot: str = "",
        caller: Caller = DIRECTOR,
    ) -> CardsOnBoard:
        """A board's cards not archived (all those in progress, and the first `ENDED_SHOWN` of each end state in its order, which `total` counts; `only` names the cards wanted, those of the board among them, none cut), placed in its columns at their state, each with the states it may be moved to
        and why its board refuses the others (`moves`, asked for each card on what its journal holds) and the decisions it awaits
        (`awaited`); those off their type's path (a state it does not go through, or the board does not declare) or off their type
        are `strays`, which the board's steward puts back. Its board's cycles are asked once (`cycle_for`), from
        the ledger alone: the console polls it, and asks `waiting`, `awaiting` and the team (`served`) with it: the board read whole holds the
        cards in progress they read, so it is given to them (`_offered`) rather than read again. `query` keeps only the cards whose title, brief or number it matches (`total` counts them);
        `agent`, only the cards that agent serves (`only` narrowed to what `served` says, before the query and the count); `lot`, only the cards that carry it (its name as the board spells it), met with the agent's.
        Each says whether it counts for the caller (`for_reader`, `model.counts_for`)."""
        on = (
            self._placing.board(board, query, only, agent, receipts=True, lot=lot)
            if query or only is not None or agent or lot
            else self._whole(board)
        )
        for p in _every_placed(on):
            p.for_reader = d.counts_for(p.card.director, caller)
        return on

    def _whole(self, board: str) -> CardsOnBoard:
        """A board read whole, what it holds in progress given to `waiting`, `awaiting` and `served` when none has it (`_offered`)."""
        mine = self._offered(board)
        try:
            on, served = self._placing.whole(board)
        except BaseException as e:
            if mine is not None:
                self._let_go(mine[0], board, mine[1])
                mine[1].set_exception(e)
            raise
        if mine is not None:
            mine[1].set_result(_InProgress.of(on, served))
        return on

    def stays(self, board: str) -> BoardStays:
        """What `_stays` computes, said again for an hour, per board (card 638): `until` is when it was computed."""
        cycles = self._cycle_for(board)  # a board removed or unreadable still says so
        with self._staying:
            now = self._clock()  # read under the lock: read before, it could be older than the answer just kept
            kept = self._stayed.get(board)
            if kept is None or not 0 <= seconds(kept.until, now) < _STAYS_KEPT_S:
                kept = self._stayed[board] = self._stays(board, cycles, now)
            return kept

    def _stays(self, board: str, cycles: Cycles, now: str) -> BoardStays:
        """The stays of a board's cards in each state that is not an end, over the 30 days before now and, for a comparison, the 30
        before (`stats.stays`, ADR 0078, D11): the cards, archived ones too, that moved within the last 60 days, their journals read
        under one lock and no session read. A read of its own, on demand: it replays each journal, so it is never polled with `stats`."""
        since = shifted(now, -st.MONTH)
        with self._lock:
            every = self._store.listed(board=board, archived=None)
            mothers = set(self._store.children(c.id for c in every))  # a parent card counts for none of its sub-cards' work (ADR 0069)
            recent = [c for c in every if (c.state_at or c.created_at) >= shifted(now, -2 * st.MONTH) and c.id not in mothers]
            standing = Counter(c.state for c in every if c.archived_at is None and c.id not in mothers)
            owners = [d.owner(c.id) for c in recent]
            journals, deposits = self._journals.of_each(owners), self._artifacts.of_each(owners)
            read = [(c, journals[d.owner(c.id)], deposits[d.owner(c.id)]) for c in recent]
        phases = [
            [st.Span(p.state, p.start, p.end, p.split.net, p.split.wait) for p in self._reading.phases(c, journal, held, cycles, now)]
            for c, journal, held in read
        ]
        asked = [(col.id, col.states) for col in cycles.columns if col.drain]
        if asked:  # the drain counts what the sessions did: read for the cards that left a column of it in the window, no other
            wanted = [set(states) for _, states in asked]
            left = [i for i, p in enumerate(phases) if any(st.passages(p, states, now) for states in wanted)]
            if left:  # none left the column: no card to read the work of (an empty ask would read every session)
                for i, spans in zip(left, self._worked([read[i] for i in left], cycles, now), strict=True):
                    phases[i] = spans
        states = [x for x in cycles.cards.states if not x.end]
        limits = dict(cycles.cards.targets.stay)
        rows = st.stays(phases, [x.id for x in states], limits, now)
        rows = [
            replace(
                r,
                p90_over=next(
                    (
                        g.over
                        for g in cycles.cards.targets.gaps("", r.state, cost=None, lead_s=None, stay_s=r.net_p90)
                        if g.measure == "stay"
                    ),
                    None,
                ),
            )
            for r in rows
        ]  # the p90 against the state's target, on its `Gap`: the rule is the target's
        label = {x.id: x.label for x in states}
        name = self._reading.board_names([board]).get(board, board)
        stock = {col: sum(standing[s] for s in held) for col, held in asked}
        places = self._places(board, asked)
        return BoardStays(
            board=board,
            board_name=name,
            since=since,
            until=now,
            states=[StateStays.of(r, label[r.state]) for r in rows],
            drains=[ColumnDrain.of(x) for x in st.drains(phases, asked, stock, now, places)],
        )

    def stats(self, board: str) -> BoardStats:
        """What the board has cost and delivered (`BoardStats`): its cards, archived ones too (but those archived before they ended), and
        the runs of the sessions they own and of their sub-sessions, read as the clock says now. From the ledger alone: no file, no
        process; the console reads it when its fold opens and on a slow tick, never with the cards."""
        cycles = self._cycle_for(board)
        with self._lock:
            found = self._store.listed(board=board, archived=None)
            owners = [f"card:{c.id}" for c in found]
            ended = self._reading.ended(found, cycles)
        reached = self._agents.chains.session_ids(
            owners, MAX_DELEGATION_DEPTH
        )  # the ids alone: stats reads the runs, not the sessions' states
        kept: builtins.list[tuple[CardEntry, str]] = []
        runs: builtins.list[tuple[str, float]] = []
        own: dict[int, float] = {}
        roots = {c.id: reached[f"card:{c.id}"] for c in found}
        below = self._sessions.runs_of({r for ids in roots.values() for r in ids})
        for c in found:
            mine: dict[tuple[str, int], tuple[str, float]] = {}
            for root in roots[c.id]:
                mine.update({(sid, n): (at, cost) for sid, n, at, cost in below[root]})
            outcome = cycles.cards.outcome(c.state)
            if c.archived_at and not outcome:
                continue  # put aside before its end: neither delivered nor failed, nor under way
            runs.extend(mine.values())  # each run once: a parent card's cost below adds its sub-cards' to its own, never to these
            own[c.id] = sum(cost for _, cost in mine.values())
            kept.append((c, outcome))
        costs = self._activity.costs([c for c, _ in kept], own)
        seen = [
            st.Seen(
                outcome,
                c.created_at,
                ended.get(c.id, c.state_at),
                costs[c.id],
                c.type,
                c.id,
            )
            for c, outcome in kept
        ]
        at = self._clock()
        return BoardStats.of(
            board, st.tally(seen, runs, at), self._by_type(cycles, seen, {c.id: c.title for c, _ in kept if not c.archived_at})
        )

    def delivered(self, board: str, query: str = "") -> BoardDelivered:
        """What the board has delivered (`BoardDelivered`, ADR 0111): its cards at a successful end, archived ones too (but those archived
        before they ended), in clusters by theme, and the mothers of those cards that are not delivered. `query` is the board's search,
        applied to the cards shown; a mother is judged on the whole board. From the ledger alone: no file, no process."""
        cycles = self._cycle_for(board)
        outcome = cycles.cards.outcome
        with self._lock:
            every = self._store.listed(board=board, archived=None)
            matching = {c.id for c in self._store.listed(board=board, query=query, archived=None)} if query else None
            name = self._reading.board_names([board])[board]
        won = dv.delivered(every, outcome)
        shown = [c for c in won if matching is None or c.id in matching]

        types = {t.id: t.label for t in cycles.cards.types}
        known = {c.id: c for c in every}
        costs = self._activity.costs(shown)
        return BoardDelivered(
            board=board,
            board_name=name,
            total=len(shown),
            themes=[DeliveredTheme(theme=t, cards=n) for t, n in dv.clusters(shown, d.fold)],
            cards=[
                DeliveredCard(
                    id=c.id,
                    title=c.title,
                    theme=c.theme,
                    type=c.type,
                    type_label=types.get(c.type, c.type),
                    state=c.state,
                    state_label=rd.state_label(cycles, c),
                    delivered_at=c.state_at,
                    cost_usd=costs[c.id],
                    archived=c.archived_at is not None,
                    parent=c.parent,
                    asked_from=c.asked_from,
                )
                for c in shown
            ],
            parents=[
                DeliveredParent(id=m.id, title=m.title, state_label=rd.state_label(cycles, m), outcome=outcome(m.state))
                for m in dv.mothers(shown, {c.id for c in won}, known)
            ],
        )

    def releases(self, board: str) -> BoardReleases:
        """The release of each delivered card of the board (`BoardReleases`, ADR 0111): the first tag of the board's default repository that
        holds the merge commit of its pull request (the pull requests deposited on it, the latest release when it has several). Outside the
        ledger and on demand, never with the cards: GitHub's merged pull requests in one call and the clone's tags, the lock released. GitHub
        or the clone not answering, a board with no repository there, is `answered=False` and no card placed: the delivered view stays whole."""
        cycles = self._cycle_for(board)
        repositories = self._boards.repositories(board)
        chosen = next((r for r in repositories if r.default), None)
        with self._lock:
            every = self._store.listed(board=board, archived=None)
        won = dv.delivered(every, cycles.cards.outcome)
        owners = {c.id: d.owner(c.id) for c in won}
        deposits = self._artifacts.of_each(owners.values())
        at = self._clock()
        none = BoardReleases(board=board, tags=[], cards={c.id: "" for c in won}, answered=False, read_at=at)
        if chosen is None or not chosen.present or not chosen.repository:
            return none
        found = self._worksite.releases(Path(chosen.path), chosen.repository)
        if found is None:
            return none
        order = {t: i for i, t in enumerate(found.tags)}

        def release(card: int) -> str:
            urls = [a.deposit.url for _, a in sorted(deposits.get(owners[card], {}).items()) if is_pull(a.deposit.url)]
            tags = [found.pulls[n] for n in bs.numbers_in(urls, chosen.repository) if n in found.pulls]
            if not tags:
                return ""
            return (
                "unreleased" if "" in tags else max(tags, key=order.__getitem__)
            )  # the latest: a merge no tag holds yet is later than any tag

        return BoardReleases(board=board, tags=list(found.tags), cards={c.id: release(c.id) for c in won}, answered=True, read_at=at)

    def waiting(self, board: str, caller: Caller = DIRECTOR) -> WaitingCards:
        """What waits on the board, every card in progress, not archived: what waits for the Director first (`asks`, then `awaits`,
        the longest wait first, as `awaiting` lists them; none on a paused board, `paused` says so), then what the machine holds, a card
        whose activity is `queued` or `unstarted`, each with its reason: the board's queue (`capacity`, or `paused` when the board is),
        a full or paused state's line, a barrier of Session on its handler, or a start the next pass gives it. Read by `on_board`
        without a search, so the board page's search never narrows it. Each says whose it is (`director`) and whether it counts for the
        caller (`for_reader`): what waits for the caller comes before what waits for another Director. The console polls it: the board's reading in progress, shared
        with `lines` and `awaiting` (`_in_progress`), is said again while nothing it reads has moved, for at most `AWAITING_AGE_S`."""
        read, failed = self._in_progress([board])
        if board in failed:
            raise failed[board]
        on = read[board]
        paused = self._boards.pace.paused(board)
        full = on.queue
        theirs = [] if paused else _yours(on)

        def said(x: _Doing, reason: WaitReason, rank: int = 0, late_by: int | None = None) -> WaitingCard:
            return WaitingCard(
                card=x.id, title=x.title, reason=reason, rank=rank, since=x.since, late=bool(late_by), late_by=late_by,
                director=x.director, director_name=x.director_name, for_reader=d.counts_for(x.director, caller),
            )  # fmt: skip

        waits: builtins.list[WaitingCard] = []
        for x in on.cards:
            if x.word not in ("queued", "unstarted"):
                continue
            reason: WaitReason
            if x.paused or (x.id in full and on.paused):
                reason = "paused"
            elif x.id in full:
                reason = "capacity"
            elif x.turn:
                reason = "state"
            else:
                reason = "start" if x.word == "unstarted" else "barrier"
            waits.append(said(x, reason, x.turn))
        held = sorted(waits, key=lambda w: (w.card not in full, w.rank if w.card in full else 0, w.since, w.card))
        director = [said(x, x.word, late_by=x.late_by) for x in theirs]  # type: ignore[arg-type]
        return WaitingCards(board=board, cards=[*sorted(director, key=lambda w: not w.for_reader), *held], paused=paused)

    def lines(self, caller: Caller = DIRECTOR) -> BoardLines:
        """Each working board on one line (`BoardLine`), by board id (the console orders them as it orders its boards): a post's board and the instance's own
        have none (their requests and learnings are threads of the Home). Its figures are each board's own reading of its cards in
        progress, so `awaiting` is what `awaiting` counts for the caller, plus the cards that reached a success state within `st.WEEK`. A board that no
        longer reads says why and counts nothing. The console polls it: each board's reading in progress, shared with `waiting` and
        `awaiting` (`_in_progress`), is said again while nothing it reads has moved, for at most `AWAITING_AGE_S`."""
        with (
            self._agents.naming(),
            self._boards.surveying(),
        ):  # every board's reading names the agents on one `stat` of their files
            return BoardLines(boards=self._lines(caller, self._clock()))

    def awaiting(self, board: str = "", caller: Caller = DIRECTOR) -> AwaitingCards:
        """The cards not archived that wait for the Director (`d.waits_for_the_director`), on every board that has some, or on `board`
        alone: those that `asks` an answer first, then those that `awaits` a verdict, in each the one that frees the most cards, then the
        longest wait, then the cards
        whose handler's run was stopped for a tool it lacks (`failed` with its reason: no other failure), on a board that is not paused;
        and each board's tally of them (`AwaitingBoard`). Each board's own reading of its cards (`on_board`, a split's sub-cards and the
        strays among them), so what is listed, and counted by `counts`, is what the boards show. Cheap, from the ledger alone: the
        console polls it. A board gone or no longer read keeps its cards aside, as the pass does (`sweep`). For a named Director, only
        his cards and the shared ones (`d.counts_for`, ADR 0102); any other caller sees them all. Each board's reading in progress, shared
        with `waiting` and `lines` (`_in_progress`), is said again while nothing it reads has moved, for at most `AWAITING_AGE_S`, so that
        the console's polls cost one reading, not one each."""
        if board:
            boards = [checked_id(board)]
        else:
            with self._lock:
                boards = self._store.boards()
        waits: builtins.list[AwaitingCard] = []
        answers: builtins.list[AnsweredCard] = []
        with (
            self._agents.naming(),
            self._reading.surveying(len(boards)),
        ):  # every board's reading names the agents on one `stat` of their files
            reading = [b for b in boards if not self._paused(b)]
            for on in self._in_progress(reading)[0].values():
                waits += [
                    AwaitingCard(
                        card=p.card,
                        word=p.activity.word,
                        since=p.activity.since,
                        late=p.activity.late,
                        why=p.activity.failure,
                        awaited=p.awaited,
                        waiting=p.waiting,
                        unblocks=p.unblocks,
                    )
                    for p in (x.placed for x in on.cards if x.placed is not None)
                    if d.waits_for_the_director(p.activity.word, p.activity.failure) and d.counts_for(p.card.director, caller)
                ]
                answers += [
                    AnsweredCard(card=p.card, receipt=r)
                    for p in (x.placed for x in on.cards if x.placed is not None)
                    if d.counts_for(p.card.director, caller)
                    for r in p.answered
                ]
        cards = sorted(waits, key=lambda a: _by_wait(a.word, a.since, a.card.id, a.unblocks))
        by_board: dict[str, builtins.list[AwaitingCard]] = {}
        for a in cards:
            by_board.setdefault(a.card.board, []).append(a)
        answered = sorted(answers, key=lambda a: a.receipt.at, reverse=True)
        return AwaitingCards(cards=cards, boards={b: _tally(b, mine) for b, mine in by_board.items()}, answered=answered)

    def doing(self, boards: Sequence[str], ended_days: int = 0) -> builtins.list[BoardDoing]:
        """The cards of each of `boards`, in the order asked, and what each is doing, in the few words the Home's list draws (`CardDoing`),
        newest first: those in progress, as `awaiting` and `lines` read them (`_in_progress`, one reading for all), and those that reached
        their end within `ended_days` days, `done`. A board that does not read says its cards and nothing of what they do."""
        read, _ = self._in_progress(boards)
        ends = {b: [*read[b].ends] if b in read else [] for b in boards}
        since = shifted(self._clock(), -ended_days * 86400) if ended_days else ""
        with self._lock:
            found = self._store.listed(board=boards, outside=ends, since=since) if boards else []  # no board named: none, not all
        words = {x.id: x for on in read.values() for x in on.cards}
        ended = {c.id: d.owner(c.id) for c in found if c.state in ends[c.board]}
        hands = self._agents.chains.reach([*ended.values()], 1) if ended else {}  # whom each was handled by: its own assignments
        learned = self._reading.learned(found)

        def said(c: CardEntry) -> CardDoing:
            x, hand = words.get(c.id), hands[ended[c.id]].current() if c.id in ended else None
            return CardDoing(
                id=c.id,
                title=c.title,
                state=c.state,
                state_at=c.state_at,
                created_at=c.created_at,
                learns=c.learns,
                learns_name=learned.get(c.learns, c.learns),
                word="done" if c.id in ended else x.word if x else "",
                since=c.state_at if c.id in ended else x.since if x else "",
                handler_name=hand.label if hand else x.handler if x else "",
            )

        return [BoardDoing(board=b, cards=[said(c) for c in found if c.board == b]) for b in boards]

    def served(self, board: str) -> rd.Served:
        """What each agent serves on the board (card 42): the cards neither archived nor at an end state that it handles (its
        assignments of the card, archived ones too) or that it serves by a delegation, at any depth; each card once, and whether a
        session of those assignments runs. The reading of the board's cards in progress says it when one was made at this mark
        (`_in_progress`), else a walk of the registry, which reads no card whole."""
        mark, at = self._mark(), self._clock()
        with self._keeping:
            reading = self._kept_at(mark, at).get(board)
        return self._reading.served(board) if reading is None else reading.result().served

    def agent_work(self, board: str, agent: str) -> AgentWork:
        """What `agent` does on the board (card 171): the cards it serves (exactly `served`'s, in the order of the first line that cites
        them), the sessions it holds there not archived (`model.work_lines`), and how many it holds off this board. A read of the ledger:
        an agent with no work gets empty lists."""
        board = checked_id(board)
        live, reached = self._reading.walk(board, with_board=True)
        found = [(o, r.assignments) for o, r in reached.items()]
        lines = d.work_lines(found, agent, _busy)
        cycles = self._cycle_for(board)
        served = self._reading.served_of(live, reached).get(agent, ([], False))[0]
        with self._lock:
            by_id = self._store.cards({*served, *(x.card for x in lines if x.kind == "card")})  # those it says, not the board's
        words = self._reading.vocabulary(by_id.values(), {board: cycles})

        def label(c: CardEntry) -> str:
            return words.get((c.board, c.type), Words()).states.get(c.state, c.state)

        cards: builtins.list[WorkCard] = []
        for n in dict.fromkeys([*(x.card for x in lines if x.kind == "card"), *served]):
            if n in served and (c := by_id.get(n)) is not None:
                cards.append(
                    WorkCard(
                        id=n,
                        title=c.title,
                        state=c.state,
                        state_label=label(c),
                        working=any(x.working for x in lines if x.card == n),
                    )
                )
        sessions = [
            WorkSession(
                session=x.session,
                kind=x.kind,
                card=x.card,
                what=by_id[x.card].title if x.kind == "card" and x.card in by_id else x.post,
                state_label=label(by_id[x.card]) if x.card in by_id else "",
                delegated=x.delegated,
                working=x.working,
                awaits=x.awaits,
                since=x.since,
                said=x.said,
            )
            for x in lines
        ]
        here = {a.key for _, assignments in found for a in assignments if a.role == agent}
        mine = self._sessions.find(role=agent)
        elsewhere = sum(1 for s in mine if s.owner.startswith("assignment:") and s.owner not in here)
        return AgentWork(board=board, agent=agent, cards=cards, sessions=sessions, elsewhere=elsewhere)

    def counts(self, caller: Caller = DIRECTOR) -> CardCounts:
        """How many cards not archived each board has, by state, and how many of them await the Director, the caller's (`awaiting`): cheap,
        from the ledger alone (the console's sidebar polls it)."""
        with self._lock:
            rows = self._store.counts()
        boards: dict[str, dict[str, int]] = {}
        for board, state, n in rows:
            boards.setdefault(board, {})[state] = n
        return CardCounts(boards=boards, awaiting={b: t.total for b, t in self.awaiting(caller=caller).boards.items()})

    def signals(
        self, board: str, entered: Iterable[int] = (), *, stops: bool = False, gaps: bool = False, archived: bool = False
    ) -> BoardSignals:
        """What Board reads of a board's cards to run its stewards (ADR 0065, D2), the ledger alone: the cards not archived (with `archived`, the
        archived ones too, each saying so), the ones put aside, and for the cards `entered` names the states each went through, the last their
        own; with `stops`, the live cards (not at an end state) a task steward may be told of, each with its signal (ADR 0046), and which of them
        ask the Director, and with `gaps`, their figures read against the board's targets (ADR 0078; none on a board without). Read by name,
        once; it grows by fields."""
        board = checked_id(board)
        asked = [*dict.fromkeys(entered)]
        with self._lock:
            every = [
                SignalCard(id=id, title=title, state=state, state_at=at, type=type, archived=away)
                for id, title, state, at, type, away in self._store.heads(board, archived=archived)
            ]
            aside = self._store.paused(c.id for c in every if not c.archived)
            moves = self._journals.of_each([d.owner(c) for c in asked], ("state",)) if asked else {}
        cycles = self._cycle_for(board) if stops or gaps else None
        stopped: builtins.list[Stop] = []
        asking: builtins.list[int] = []
        gapped: builtins.list[SignalGap] = []
        if cycles is not None and ((watching := stops and cycles.cards.watched) or (gaps and cycles.cards.targets)):
            unfinished, read = self._unfinished(board, cycles)  # one reading of activity for the stops and the figures
            if watching:
                stopped = [
                    Stop(card=c.id, since=since, at=at, silent=silent, waits_for=for_, waits_on=on)
                    for c, since, at, silent, for_, on in self._signalled(cycles, unfinished, read)
                ]
                asking = [c.id for c in unfinished if read.activity[c.id].word == "asks"]
            if gaps:
                gapped = self._gaps_of(cycles, unfinished, read, aside)
        return BoardSignals(
            cards=every,
            aside=sorted(aside),
            entered={c: [e.text for e in moves[d.owner(c)]] for c in asked},
            stops=stopped,
            asking=asking,
            gaps=gapped,
        )

    def lotted(self, board: str) -> dict[str, int]:
        """How many cards of the board each lot carries, by the lot's name, archived cards included (card 568); the ledger alone. Board,
        which keeps the lots, asks it to count them and to refuse removing one that carries a card."""
        board = checked_id(board)
        with self._lock:
            return self._store.lotted(board)

    def routined(self, board: str) -> RoutineCards:
        """What a board's routines read of its cards (ADR 0041), the ledger alone: the places its cards hold or wait for (`taken`: those
        at work and those in line), how many cards live on it (`live`), and the newest card each routine opened, archived ones too, with whether it still works (`live`:
        neither archived nor at an end state). Board, which runs the routines, asks it (ADR 0065, D5)."""
        board = checked_id(board)
        turns, live = self._pass.line(board, self._cycle_for(board))
        with self._lock:
            last = self._store.last_routines(board)
        return RoutineCards(
            board=board,
            taken=len(turns.active) + len(turns.waiting),
            live=len(live),
            opened=Counter(c.routine for c in live.values() if c.routine and not c.picked_by),
            last={r: OpenedCard(card=c.id, at=c.created_at, live=c.id in live) for r, c in last.items() if c.id is not None},
        )

    def trend(self, board: str) -> QualityTrend:
        """What the board's repository did over its cards (`QualityTrend`, ADR 0072): the final measures of its cards that ended in
        success, in the order of their end, and the median duration of `debussy test` over the measures of the last 7 days. Read from
        the ledger alone, no run and no file; NOT_FOUND on a board that does not exist."""
        targets = self._cycle_for(board).cards.targets
        with self._lock:
            ended = self._reading.final_measures(board)
            suite = str(ended[0][1].data.get("suite") or "") if ended else ""
            same = self._reading.final_measures(board, suite=suite) if suite else []  # a line with no suite is in no history
            every = self._journals.of_each([d.owner(x.id) for x in self._store.listed(board=board, archived=None)], ["measured"])
        now_ = self._clock()
        times = [
            m.report[f"{ms.TIME}total"]
            for lines in every.values()
            for e in lines
            if seconds(e.at, now_) <= st.WEEK and f"{ms.TIME}total" in (m := j.measurement(e)).report
        ]
        history: dict[str, list[float]] = {}
        for _, line in same:
            for name, value in ms.figures(j.measurement(line)).items():
                history.setdefault(name, []).append(value)
        learned = targets.learn(history)
        mine = [
            j.tracked(u, suite if suite in ("fast", "full") else "", learned.get(u.name), ended, same)  # type: ignore[arg-type]
            for u in targets.usual
        ]
        return j.quality(board, ended, times).model_copy(update={"usual": mine})

    def _worked(
        self, cards: Sequence[tuple[CardEntry, Sequence[Entry], Mapping[int, Artifact]]], cycles: Cycles | None, now: str
    ) -> builtins.list[builtins.list[st.Span]]:
        """The phases of each card as the stays read them, with the time its sessions were active in each (`Split.active`): its
        timeline told with its runs and jobs, which the lock released lets `Reading.works` read, for all the cards in the reads of one."""
        reaches = self._reading.reaches([c.id for c, _, _ in cards])
        works = self._reading.works([reaches[c.id].sessions for c, _, _ in cards])
        out = []
        for (c, journal, held), (nodes, jobs) in zip(cards, works, strict=True):
            t = tl.timeline(
                journal,
                self._reading.runs(nodes, {}),
                self._reading.awaits(c, journal, held, cycles),
                jobs=jobs,
                end=c.archived_at or now,
                live=c.archived_at is None,
            )
            out.append([st.Span(p.state, p.start, p.end, p.split.net, p.split.wait, p.split.active) for p in t.phases])
        return out

    def _places(self, board: str, columns: Sequence[tuple[str, Sequence[str]]]) -> dict[str, int]:
        """Where cards work at once in each column, at most (0: no limit): the capacity of its state, or the sum of its states', none
        when one has no limit; and the board's, whichever is the least."""
        by_state, whole = self._boards.pace.state_capacity(board), self._boards.pace.capacity(board)
        out = {}
        for column, states in columns:
            caps = [by_state.get(s, 0) for s in states]
            own = 0 if 0 in caps else sum(caps)
            out[column] = min(x for x in (own, whole) if x) if own or whole else 0
        return out

    def _unfinished(self, board: str, cycles: Cycles) -> tuple[builtins.list[CardEntry], _ActivityRead]:
        """The live cards of the board (not at an end) and what each is doing: read for them alone, whatever the page of the board shows."""
        ends = [s.id for s in cycles.cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
        return live, self._activity.activity(board, cycles, live)

    def _signalled(
        self, cycles: Cycles, live: builtins.list[CardEntry], read: _ActivityRead
    ) -> builtins.list[tuple[CardEntry, str, str, bool, str, str]]:
        with self._lock:
            last = {d.number(e): e.at for e in self._journals.last([d.owner(c.id) for c in live], None).values()}
        out: builtins.list[tuple[CardEntry, str, str, bool, str, str]] = []
        for c in live:
            a, seen = read.activity[c.id], read.judged[c.id]
            if at := cycles.cards.stalls_at(seen.facts, a.word, a.since, seen.spoke):
                out.append((c, a.since, at, False, a.waits_for, a.waits_text))
            elif at := cycles.cards.silences_at(a.word, last.get(c.id, "")):
                out.append((c, last[c.id], at, True, a.waits_for, a.waits_text))
        return out

    @staticmethod
    def _gaps_of(cycles: Cycles, live: Sequence[CardEntry], read: _ActivityRead, aside: Iterable[int]) -> builtins.list[SignalGap]:
        """The figures of the live cards of the board not put aside, read against its targets, none without: what the pass tells the Board
        Steward (ADR 0078)."""
        away = set(aside)
        return [
            SignalGap(card=c.id, measure=g.measure, state=g.state, value=g.value, target=g.target, over=g.over)
            for c in live
            if c.id not in away
            for g in j.figures(c, read.judged[c.id], cycles, read.activity[c.id].cost_usd, read.at)
        ]

    def _lines(self, caller: Caller, now: str) -> builtins.list[BoardLine]:
        """`lines`, every board read in one pass."""
        working = self._boards.working()
        read, failed = self._in_progress([b.id for b in working if not b.problem])
        won = {b: [s for s, end in on.ends.items() if end == "success"] for b, on in read.items()}
        with self._lock:
            delivered = self._store.delivered_since(won, shifted(now, -st.WEEK))
        found = []
        for b in working:
            if b.problem or b.id in failed:  # a board gone unreadable between the listing and the reading says why
                found.append(BoardLine(board=b.id, board_name=b.name, problem=b.problem or failed[b.id].why))
                continue
            on = read[b.id]
            doing = st.count([(x.word, d.waits_for_the_director(x.word, x.failure)) for x in on.cards], b.paused)
            mine = [x for x in on.cards if d.counts_for(x.director, caller)]
            found.append(
                BoardLine(
                    board=b.id,
                    board_name=b.name,
                    awaiting=st.count([(x.word, d.waits_for_the_director(x.word, x.failure)) for x in mine], b.paused).awaiting,
                    running=doing.running,
                    queued=doing.queued,
                    failed=doing.failed,
                    delivered_7d=delivered.get(b.id, 0),
                    paused=b.paused,
                )
            )
        return found

    def _paused(self, board: str) -> bool:
        """Whether the board is paused; a board gone is left aside as one that does not read."""
        try:
            return self._boards.pace.paused(board)
        except DomainError:
            return True

    def _in_progress(self, boards: Sequence[str]) -> tuple[dict[str, _InProgress], dict[str, DomainError]]:
        """The cards in progress of each of `boards`, read whole with their receipts (`Placing.boards`) and kept as `waiting`, `lines`,
        `awaiting`, `doing` and `served` read them (`_InProgress`): read once at a mark (the ledger's, and that of the files that name the
        agents), for at most `AWAITING_AGE_S`, for what the clock alone says (a wait that turns late). One
        mark's readings are kept, one a board: the first reader after a new mark, or after their age, lets them all go. The boards no
        reading holds are read together, in one pass (card 577); while a board is read, its other readers wait for that reading rather
        than read it again, and one that fails is read again by the next. A board that does not read is not in the first answer but in
        the second, with why. Read with the lock released, as any reading."""
        mark, at = self._mark(), self._clock()
        with self._keeping:
            kept = self._kept_at(mark, at)
            mine: dict[str, Future[_InProgress]] = {}
            for b in dict.fromkeys(boards):
                if b not in kept:
                    mine[b] = kept[b] = Future()  # this mark's: a reader of a newer one never meets it
            asked = {b: kept[b] for b in dict.fromkeys(boards)}
        if mine:
            try:
                with self._agents.naming(), self._reading.surveying(len(mine)):
                    read, failed = self._placing.boards(list(mine))
            except BaseException as e:
                read, failed = {}, {}
                for b, reading in mine.items():
                    self._let_go(kept, b, reading)
                    reading.set_exception(e)
            else:
                for b, reading in mine.items():
                    if b in read:
                        reading.set_result(_InProgress.of(*read[b]))
                    else:
                        self._let_go(kept, b, reading)
                        reading.set_exception(failed[b])
        got: dict[str, _InProgress] = {}
        refused: dict[str, DomainError] = {}
        for b, reading in asked.items():
            try:
                got[b] = reading.result()  # read by another thread, or being read: its answer, or its error
            except DomainError as e:
                refused[b] = e
        return got, refused

    def _kept_at(self, mark: str, at: str) -> dict[str, Future[_InProgress]]:
        """The readings of `mark`, those of another or too old let go. `_keeping` held."""
        kept_mark, kept_at, kept = self._in_progress_at
        if kept_mark != mark or not 0 <= seconds(kept_at, at) < self._awaiting_age_s:
            kept = {}
            self._in_progress_at = (mark, at, kept)
        return kept

    def _offered(self, board: str) -> tuple[dict[str, Future[_InProgress]], Future[_InProgress]] | None:
        """The place of the reading in progress of `board` at this mark, taken by who is about to read the board whole; none when a reader
        has it. Whoever takes it answers it."""
        mark, at = self._mark(), self._clock()
        with self._keeping:
            kept = self._kept_at(mark, at)
            if board in kept:
                return None
            kept[board] = Future()
            return kept, kept[board]

    def _let_go(self, kept: dict[str, Future[_InProgress]], board: str, reading: Future[_InProgress]) -> None:
        """A reading that failed is not kept: the next reader reads again."""
        with self._keeping:
            if kept.get(board) is reading:
                del kept[board]

    @staticmethod
    def _by_type(cycles: Cycles, seen: Sequence[st.Seen], titles: Mapping[int, str]) -> builtins.list[TypeStats]:
        """Every type of a board, in its order (ADR 0078), each with its history, its medians and the range it is read against; `titles`
        names the cards drawn, those not archived."""
        targets = cycles.cards.targets
        cost, lead = dict(targets.cost), dict(targets.lead)
        rows = []
        for t in cycles.cards.types:
            h = st.history(seen, t.id)
            rows.append(
                TypeStats(
                    type=t.id,
                    label=t.label,
                    cards=h.cards,
                    cost=_drawn(_figure(targets, t.id, h.cost, "cost", cost.get(t.id)), titles),
                    lead=_drawn(_figure(targets, t.id, h.lead, "lead", lead.get(t.id)), titles),
                )
            )
        return rows
