"""placing: `Placing`, the cards of one or many boards placed in their columns, each with what its tile shows of it, in one pass over the ledger,
private to the brick (neither exported nor pinned). It stands on `Activity`, which says what a card is doing, and on `Reading`, which says
what it is called by; here is what the page of a board draws of them. It keeps nothing from a read to the next.

    board(board, query, only, agent, live, receipts, lot)    a board's cards not archived, placed at their state (`BoardReads.on_board`)
    whole(board), boards(ids)       a board read whole, or the cards in progress of several in one pass, with what each agent serves there
    only(board, ids, agent, lot)    the cards wanted, narrowed to those an agent serves and those that carry a lot"""

from __future__ import annotations

import builtins
import contextlib
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any, Literal

from debussy.agent import Assignments, Reach
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card.activity import Activity, _ActivityRead, _Slice, _tone
from debussy.card.model import CardEntry
from debussy.card.reading import Reading, Served, parties
from debussy.card.store import CardStore
from debussy.card.views import (
    AnswerReceipt,
    CardColumn,
    CardHead,
    CardsAtState,
    CardsOnBoard,
    CardSplit,
    FollowedCard,
    PlacedCard,
    SplitGroup,
    StateLineView,
    TurnsView,
    UnblockedCard,
    WaitedCard,
)
from debussy.cycle import Cycles, Facts, Sort
from debussy.journal import Entry
from debussy.kernel.caller import Caller, shown
from debussy.kernel.errors import DomainError
from debussy.kernel.text import clipped_title
from debussy.session import Sessions, SessionState


@dataclass(frozen=True)
class _Part:
    """The cards found on one board and what was read of them (`Placing._placed`)."""

    board: str
    cycles: Cycles
    found: Sequence[CardEntry]
    read: _ActivityRead


@dataclass(frozen=True)
class _Drawn:
    """The splits a board's page may draw (`Placing._splits_to_draw`): the parent cards `shown`, with their cards, and `beyond` the cards
    read, those of the splits drawn that the page does not hold."""

    shown: builtins.list[int]
    mothers: dict[int, CardEntry]
    by_parent: dict[int, builtins.list[CardEntry]]
    beyond: builtins.list[CardEntry]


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


def _waited(part: _Part, facts: Facts) -> list[WaitedCard]:
    """The cards one of `part`'s waits for, each with its tone, from what was read of the board."""
    found = []
    for b in part.cycles.cards.waits(facts):
        a = part.read.activity.get(b.number)
        tone: Literal["director", "working", "blocked", "failed", "idle"] = "failed" if b.gone else _tone(a) if a else "idle"
        found.append(WaitedCard(id=b.number, state=b.at, tone=tone))
    return found


class Placing:
    def __init__(
        self,
        reading: Reading,
        activity: Activity,
        store: CardStore,
        lock: Any,
        sessions: Sessions,
        agents: Assignments,
        *,
        cycle_for: Callable[[str], Cycles],
        post_of: Callable[[str], str | None],
        clock: Callable[[], str],
        ended_shown: int,
    ):
        """The objects `Cards` holds. `sessions`, `agents`, `post_of`: who holds the post an answer was told to now, and its runs since;
        `ended_shown`: the cards of each end state a board's page draws (`Cards.ENDED_SHOWN`)."""
        self._reading, self._activity, self._store, self._lock = reading, activity, store, lock
        self._sessions, self._agents = sessions, agents
        self._cycle_for, self._post_of, self._clock, self._ended_shown = cycle_for, post_of, clock, ended_shown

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
        """`BoardReads.on_board`; `live`, its cards at an end left out, unplaced: what waits and what awaits the Director, which they never do (their
        activity is `done`), read among the cards in progress without placing the ended ones, which only grow. One read of the agents'
        names (`Assignments.naming`), whatever the number of cards: a caller that reads many boards opens it around them all."""
        with self._agents.naming():
            return self._read_boards([board], query, only, agent, live, receipts, lot=lot)[0][board][0]

    def whole(self, board: str) -> tuple[CardsOnBoard, Served]:
        """`board` read whole with its receipts, and what each agent serves on it."""
        with self._agents.naming():
            return self._read_boards([board], "", None, "", False, True)[0][board]

    def boards(self, ids: Sequence[str]) -> tuple[dict[str, tuple[CardsOnBoard, Served]], dict[str, DomainError]]:
        """`board` of each of `ids`, its cards in progress alone (`live`) with their receipts, and what each agent serves on it, all in one
        pass (card 577): the statements it sends do not grow with the boards nor with their cards. A board that does not read is not there
        but in the second answer, with why; the others are read."""
        with self._agents.naming(), self._reading.surveying(len(ids)):
            return self._read_boards(list(ids), "", None, "", True, True, lenient=True)

    def only(self, board: str, ids: Sequence[int] | None, agent: str, lot: str = "") -> Sequence[int] | None:
        """`ids` narrowed to the cards `agent` serves on the board (the same `served` as its count) and to those that carry `lot` (as the
        ledger spells it), both when both are named; `ids` itself when neither is."""
        if agent:
            mine = self._reading.served(board).get(agent, ([], False))[0]
            ids = mine if ids is None else [i for i in mine if i in set(ids)]
        if lot:
            with self._lock:
                carried = self._store.in_lot(board, lot)
            ids = carried if ids is None else [i for i in carried if i in set(ids)]
        return ids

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
        reads = self._activity.activities(
            [_Slice(b, cycles[b], [*found[b], *drawn[b].beyond, *read_too[b]], every[b]) for b in boards], whole=True
        )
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
            shown[b] = on, self._reading.served_of([c.id for c in every[b] or ()], read.reach)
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
            split = self._reading.split_view(mother, members, read.activity, cycles)
            splits.append(split.model_copy(update={"columns": [col.id for col in cycles.columns if col.id in here]}))
        return splits, together, standing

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
        names = self._reading.board_names(c.board for cards in followed.values() for c in cards)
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
        names, personas = self._reading.names([*parties(c for c, _, _ in everyone), *asking]), self._reading.personas(asking)
        answered = self._receipts(parts, self._clock()) if receipts else {}
        freed = self._freed(parts)
        found = [c for c, _, _ in everyone]
        boards, learned, where = (
            self._reading.words({p.board: p.cycles for p in parts}),
            self._reading.learned(found),
            self._reading.asked(found),
        )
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
        reach = self._agents.chains.reach(sorted({f"board:{board}" for board, _ in told.values()}), 1, labelled=False)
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
        names = self._reading.names([Caller("session", s) for s in sorted({who.id for _, _, who, _ in standing})])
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
                reach |= self._agents.chains.reach([owner], 1, labelled=False)
        post, name = self._post_of(me[0]), me[1]
        same = [a for a in reach[owner].assignments if (self._post_of(a.thread) == post if post else a.name == name)]
        best = min(same, key=lambda a: (a.archived, -a.id), default=None)
        return best.current if best is not None else None
