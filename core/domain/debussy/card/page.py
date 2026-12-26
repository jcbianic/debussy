"""page: `Page`, a card's page, all that is said of a card at once. Private to the brick, neither exported nor pinned.

    of(key, caller)    what `Cards.get` answers (`CardDetail`): the card, its journal as a person reads it, its deposits, its decisions, what
                       its board awaits of it and lets it do, what it is doing and what it measures, who works on it, the cards linked to it

It gathers, and rules nothing: what a card holds is `Reading`'s, what it is doing `Activity`'s, how each is folded for a person the pure
files' (`journal.py`, `marks.py`, `contract.py`). The console polls it: it reads the ledger, the lock released between two reads, and of the
agents' files their names and, when the type's handler is tunable, that agent's (`Assignments.tuning`)."""

from __future__ import annotations

import builtins
from collections.abc import Callable, Collection, Sequence
from contextlib import suppress
from typing import Any, Literal

from debussy.agent import Assignments, Tuned, Tuning
from debussy.card import contract as ct
from debussy.card import journal as j
from debussy.card import marks as mk
from debussy.card import model as d
from debussy.card import reading as rd
from debussy.card import recap
from debussy.card import relations as rel
from debussy.card.activity import Activity, _ActivityRead, _tone
from debussy.card.board import Board as Boards
from debussy.card.journal import Words
from debussy.card.model import CardEntry
from debussy.card.reading import Reading, _Reach
from debussy.card.store import CardStore
from debussy.card.views import ArtifactGroup, CardAgent, CardDetail, CardLot, GapView, LinkedCard, Picked
from debussy.cycle import CardTypeView, Cycles, Facts
from debussy.git import is_pull
from debussy.journal import Entry
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError
from debussy.session import Sessions, SessionView


class Page:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        reading: Reading,
        activity: Activity,
        sessions: Sessions,
        agents: Assignments,
        boards: Boards,
        *,
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
    ):
        """The objects `Cards` holds, and the callables it is given itself; `reading`, `activity`: the instances the other reads share."""
        self._store, self._lock, self._reading, self._activity = store, lock, reading, activity
        self._sessions, self._agents, self._boards = sessions, agents, boards
        self._cycle_for, self._clock = cycle_for, clock

    def of(self, key: str, caller: Caller) -> CardDetail:
        """The card of this key, archived or not, and all its page says of it, read once. The agents are named by the caller's scope
        (`Assignments.naming`), on one `stat` of their files."""
        with self._lock:
            c = self._reading.need(key)
            journal, held = self._reading.journal(c.id)
        reach = self._reading.reach(c.id)  # read first: the discussion with its handler is part of the facts
        below = [s for depth, _, mine in reach.assigned if depth for s in mine]
        handler = reach.own.current()
        with self._lock:
            facts = self._reading.facts(c, journal, held, talking=j.talking(journal, handler, below))
        cycles = self._cycle_for(c.board) if c.board else None
        with self._lock:
            follows, followed_by = self._store.follows(c.id)
            ends = self._store.links(c.id)
        split = self._split_members(c)
        parent_by_director = bool(c.parent) and self._reading.directors_parent(c)
        read = self._activity.activity(c.board, cycles, [c, *(split[1] if split else []), *(o for end in ends for o, _ in end)])
        blocked_by, blocks = self._linked(c, cycles, facts, read, ends)
        doing = read.activity[c.id]
        t = cycles.cards.type_of(facts) if cycles else None
        cycle_rules = cycles.cards if cycles and c.archived_at is None else None
        names = self._reading.names([*rd.parties([c]), *(e.actor for e in journal)])
        words, now = self._reading.vocabulary([c], {c.board: cycles} if cycles else {}), self._clock()
        w = words.get((c.board, c.type), Words())
        awaited = cycle_rules.awaited(facts) if cycle_rules else []
        held_ = cycle_rules.held(facts) if cycle_rules else []
        asked = cycle_rules.waiting(facts) if cycle_rules else []
        asking = {w.id for w in asked}
        working = handler is not None and handler.status in ("starting", "running")
        labels = {x.id: x.label for x in cycles.cards.states} if cycles else {}
        figures = j.figures(c, read.judged[c.id], cycles, doing.cost_usd, read.at)
        last = _last_measured(journal)
        measure = j.card_measure(last, cycles.cards.targets if cycles else None) if last else None
        shown = sorted([*reach.direct, *reach.own.sessions, *below], key=lambda s: s.started_at, reverse=True)
        groups = j.groups(journal, held, w, names, awaited, working)
        thread, said = self._thread(handler, groups)  # the handler's runs, read from the ledger with the card's lock released
        on_board = list(self._boards.lots.on_board(c.board)) if cycles else []
        carried = next((CardLot(name=x.name, goal=x.goal, state=x.state) for x in on_board if x.name == c.lot), None)
        return CardDetail(
            picked=self._picked(c, journal, cycles),
            parent_by_director=parent_by_director,
            follows=follows,
            followed_by=followed_by,
            blocked_by=blocked_by,
            blocks=blocks,
            contract=ct.grid(
                c.id,
                held,
                w.types,
                groups,
                j.measurement(last) if last else None,
                cycles is not None and cycles.cards.validating(facts),
            ),
            card=self._reading.card(c, names, self._reading.words({c.board: cycles})),
            for_reader=d.counts_for(c.director, caller),
            lot=carried,
            lots=[x.name for x in on_board if x.state == "open"] if c.archived_at is None else [],
            title_provisional=j.provisional(j.titled(journal)),
            board_name=board.name if (board := self._boards.rules(c.board) if cycles else None) else "",
            board_icon=board.icon if board else "",
            tuned=self._tuned(c, t),
            activity=doing,
            journal=j.read(journal, {c.id: c}, names, words),
            sessions=shown,
            handler=handler,
            type=t,
            codes=(board is not None and board.codes) or bool(j.declared(journal)) or any(is_pull(a.deposit.url) for a in held.values()),
            outcome=cycles.cards.outcome(c.state) if cycles else "",
            stray=cycle_rules is not None and not cycle_rules.on_path(facts),
            retypes=cycle_rules.retypes(facts) if cycle_rules else [],
            writable=cycle_rules.writable(facts, "director") if cycle_rules else [],
            artifacts=j.artifacts(journal, held, w, names, working),
            decisions=j.decisions(journal, names),
            ask_steps=cycle_rules.ask_steps(facts) if cycle_rules else [],
            demands=cycle_rules.demands(facts) if cycle_rules else [],
            moves=cycle_rules.moves(facts) if cycle_rules else [],
            gates=cycle_rules.gates(facts) if cycle_rules else [],
            artifacts_first=list(self._boards.artifacts_first(c.board)) if cycles else [],
            awaited=j.awaiting(awaited, journal, held, w, names, now),
            held=held_,
            waiting=j.waiting(asked, journal, names, self._reading.personas(e.actor for e in journal if e.id in asking)),
            course=j.course(
                journal, w, cycle_rules.course(facts) if cycle_rules else [], c.state, now, [x.id for x in awaited], [x.id for x in held_]
            ),
            since=j.since(journal),
            groups=groups,
            waited=j.waited(journal, w),
            agents=self._intervened(reach, journal, doing.handler_agent),
            recapped_at=last.at if (last := recap.last(journal)) else "",
            measure=measure,
            signal=j.signal(measure, figures),
            split=self._reading.split_view(split[0], split[1], read.activity, cycles) if split and cycles else None,
            targets=[GapView.of(g, labels.get(g.state, g.state) if g.state else "") for g in figures],
            seen=max((e.id for e in journal if e.id is not None), default=0),
            gate=j.gate(journal),
            walked=j.walked(journal),
            marks=mk.marks(groups, thread, now, c.id, said),
        )

    def _thread(
        self, handler: SessionView | None, groups: builtins.list[ArtifactGroup]
    ) -> tuple[builtins.list[rel.Run], builtins.list[mk.Bubble]]:
        """The runs of the card's handler, oldest first, and what its thread says (the messages its runs read, and their replies):
        `marks` places the deposits among the runs and finds the citations in the bubbles. Nothing without a handler, and nothing read
        while the card declares no type (no mark to make: the page of a card with no artifact pays nothing for them)."""
        if handler is None or not any(g.types for g in groups):
            return [], []
        try:
            read = self._sessions.get(handler.id)
        except DomainError:  # a session gone since the handler was read: the marks stand at the head of the thread, the page still reads
            return [], []
        runs = [rel.Run(r.id, handler.id, r.n, r.status, r.started_at, r.ended_at) for r in read.runs]
        number = {r.id: r.n for r in read.runs}
        bubbles = [mk.Bubble(number[m.run], m.id, m.at, m.text) for m in read.messages if m.id and m.run in number]
        bubbles += [mk.Bubble(r.n, 0, r.ended_at or "", r.result) for r in read.runs if r.result]
        return runs, bubbles

    def _split_members(self, c: CardEntry) -> tuple[CardEntry, builtins.list[CardEntry]] | None:
        """The split `c` belongs to, as its parent card or as a sub-card (ADR 0069): the parent card and her sub-cards not archived, in
        order, from the ledger alone; None for a card in none, or whose parent card is on no board (a sub-card is born on its parent's
        board)."""
        with self._lock:
            mother = self._store.card(c.parent) if c.parent else c
            ids = self._store.sub_cards(mother.id) if mother else []
            found = self._store.listed(board=mother.board, ids=ids)[::-1] if ids and mother and mother.board else []
        return (mother, found) if mother is not None and ids and mother.board else None

    def _tuned(self, c: CardEntry, t: CardTypeView | None) -> Tuned | None:
        """The tuning the handler of `c` runs with, from Agent (ADR 0115): what the card asked laid over its agent's file, each value with its
        origin, the harness's `models` and its name; nothing when its type offers none. It says what the card was given, whatever the
        account of its harness is now."""
        if t is None or t.handler is None or not t.handler.tunable:
            return None
        asked = Tuning.model_validate_json(c.tuning) if c.tuning else None
        try:
            return self._agents.tuning(t.handler.agent, asked, check=False)
        except DomainError:
            return None

    def _picked(self, c: CardEntry, journal: Sequence[Entry], cycles: Cycles | None) -> Picked | None:
        """How `c` was chosen, when a routine's card armed it: the reason is its birth line's."""
        if not c.picked_by:
            return None
        declared = self._boards.rules(c.board).routines if cycles else ()
        label = next((r.label for r in declared if r.id == c.routine), c.routine)
        why = next((str(e.data.get("why", "")) for e in journal if e.kind == "created"), "")
        return Picked(card=c.picked_by, routine=c.routine, routine_label=label, why=why)

    def _linked(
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
        upstream = [_linked_card(cycles, read, o, by, arrived=o.id in here, waited=o.id in held) for o, by in ends[0]]
        with self._lock:
            theirs = self._store.blockers_of(o.id for o, _ in ends[1]) if ends[1] else {}
        downstream = []
        for o, by in ends[1]:
            other = Facts(state=o.state, type=o.type, blockers=cycles.cards.blockers(theirs.get(o.id, ())))
            done = cycles.cards.outcome(o.state)
            still = () if done else [b.number for b in cycles.cards.waits(other) if b.number != c.id]
            downstream.append(_linked_card(cycles, read, o, by, arrived=done == "success", still=still))
        return sorted(upstream, key=lambda x: (x.tone == "arrived", x.id)), downstream

    def _intervened(self, reach: _Reach, journal: Sequence[Entry], handler: str = "") -> builtins.list[CardAgent]:
        """The agents that intervened on a card (`model.workers`): those that work for it (`reach`: its handler's assignments, the delegations
        below them) and those whose session wrote a line of its journal (a steward, an archivist), each with its sessions there, the newest
        first, its handler (`handler`, an agent id) at the head whenever it came after another. The sessions of no agent make a last entry,
        "Sans agent" (its id is empty)."""
        seen = {s.id: s for s in reach.sessions} | self._reading.below(reach)  # a sub-session has no agent: "Sans agent"
        seen |= self._writers(dict.fromkeys(e.actor.ref for e in journal if e.actor.kind == "session" and e.actor.ref not in seen))
        served, persona = [], {}
        mine: dict[str, builtins.list[SessionView]] = {}
        loose: builtins.list[SessionView] = []
        for s in seen.values():
            if s.owner not in persona:
                try:
                    persona[s.owner] = self._agents.persona(s.owner)
                except DomainError:
                    persona[s.owner] = None
            if (p := persona[s.owner]) is not None:
                served.append(d.Served(p.id, s.id, s.status, s.started_at))
                mine.setdefault(p.id, []).append(s)
            else:
                loose.append(s)
        by = {p.id: p for p in persona.values() if p is not None}

        def newest(sessions: Sequence[SessionView]) -> builtins.list[SessionView]:
            return sorted(sessions, key=lambda s: (s.started_at, s.id), reverse=True)

        agents = [
            CardAgent(
                id=w.agent,
                name=by[w.agent].name,
                has_face=by[w.agent].has_face,
                title=by[w.agent].title,
                description=by[w.agent].description,
                session=w.session,
                status=w.status,
                interventions=w.interventions,
                sessions=newest(mine[w.agent]),
            )
            for w in d.workers(served)
        ]
        agents.sort(key=lambda a: a.id != handler)
        if loose:
            last = newest(loose)
            agents.append(
                CardAgent(
                    id="",
                    name="Sans agent",
                    has_face=False,
                    session=last[0].id,
                    status=last[0].status,
                    interventions=len(loose),
                    sessions=last,
                )
            )
        return agents

    def _writers(self, ids: Collection[str]) -> dict[str, SessionView]:
        """Each of these sessions that wrote on a card without working for it, by the id its lines carry, one that is gone left out: an
        agent's is found among those of its assignment, all in one read, as `Sessions.get` reads every run and message of a session, and
        a steward's are hundreds."""
        states = self._sessions.states(ids) if ids else {}
        owners = sorted({s.owner for s in states.values() if s.owner.startswith("assignment:")})
        found = {s.id: s for s in self._sessions.find(owners=owners, archived=None) if s.id in ids} if owners else {}
        for id in ids:
            if id not in found:
                with suppress(DomainError):
                    found[id] = self._sessions.get(id).session
        return found


def _last_measured(journal: Sequence[Entry]) -> Entry | None:
    """The last line of a journal that keeps a measure."""
    return next((e for e in reversed(journal) if e.kind == "measured"), None)


def _linked_card(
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
