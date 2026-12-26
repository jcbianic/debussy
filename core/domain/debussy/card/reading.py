"""reading: `Reading`, how the brick reads its cards (card 469): each read its modules stand on is written once, here, so that they all say
the same of a card. Private to the brick, neither exported nor pinned.

  need, live(key)               a card by its key, archived or not, or refused when it is archived
  journal, held, form           its journal, what its deposits hold, the form of a type of artifact
  facts, families, awaits       what its board judges it by, the cards linked to it among them, and what the board says it awaits after each
                                line
  is_open, ended, phases, directors_parent   whether it is neither archived nor at an end, when it entered its end, the phases it went
                                through, whether its parent card is the Director's choice
  card, names, personas, board_names, words, learned, asked   it as every view shows it, and the names and labels a view shows
  cycles, vocabulary, words_of  what its board and its type declare now
  reach, reaches, below, work, works, runs   who works for it, at any depth, and what their sessions did
  walk, served, served_of       which cards of a board each agent serves, from one walk of the registry
  final_measures                the last measure of the cards a board delivered
  split_view                    a parent card's split, its sub-cards counted
  surveying                     the boards' tables read once for a read of several

It holds no `Cards` and no lambda that reads one: it is given the objects it reads (the store, the lock, the journals, the artifacts, the
sessions, the assignments, the boards) and the callables `Cards` is given itself. The lock is `Cards`'s: a read here is made under it,
or opens it. It keeps nothing from a read to the next: what a card is doing now, of which some is kept, is read above it (`Activity`)."""

from __future__ import annotations

import builtins
import contextlib
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any, Protocol

from debussy.agent import AgentPersona, Assignments, AssignmentView
from debussy.artifact import Artifact, Artifacts
from debussy.card import journal as j
from debussy.card import measure as ms
from debussy.card import model as d
from debussy.card import timeline as tl
from debussy.card.board import Board as Boards
from debussy.card.journal import Words
from debussy.card.model import MAX_DELEGATION_DEPTH, CardEntry, Job, Lent
from debussy.card.store import CardStore
from debussy.card.views import (
    BoardWords,
    CardActivity,
    CardSplit,
    CardView,
    SubCardView,
)
from debussy.cycle import (
    DIRECTOR_ONLY,
    Blocker,
    Child,
    Cycles,
    Facts,
)
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, director
from debussy.kernel.caller import key as party_key
from debussy.kernel.errors import DomainError, not_found
from debussy.session import Sessions, SessionView, TreeNode


@dataclass(frozen=True)
class Linked:
    """The cards linked to a card (card 641): its sub-cards not archived as its board reads them, and the cards that block it, as
    their board reads them (`Cycle.blockers`)."""

    children: tuple[Child, ...] = ()
    blockers: tuple[Blocker, ...] = ()


UNLINKED = Linked()

type Served = dict[
    str, tuple[builtins.list[int], bool]
]  # by agent: the cards it serves on a board, and whether it works on one (`served_of`)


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
        *,
        cycle_for: Callable[[str], Cycles],
        history: Callable[[Sequence[str]], Sequence[Job]] = lambda owners: (),
    ):
        """The objects `Cards` holds, and the callables it is given itself."""
        self._store, self._lock, self._journals, self._artifacts = store, lock, journals, artifacts
        self._sessions, self._agents, self._boards = sessions, agents, boards
        self._cycle_for, self._history = cycle_for, history

    def need(self, key: str) -> CardEntry:
        """The card of this key, archived or not; none: NOT_FOUND `UNKNOWN`. The lock held."""
        c = self._store.card(d.key(key))
        if c is None:
            raise not_found("UNKNOWN", f"pas de carte {key!r}")
        return c

    def live(self, key: str) -> CardEntry:
        """The card of this key when it is not archived (`model.unarchived`). The lock held."""
        return d.unarchived(self.need(key))

    def surveying(self, boards: int) -> AbstractContextManager[None]:
        """Board's survey (`Boards.surveying`) when `boards` are read, none for one: its tables are asked of by its id, and a loop of reads
        of one board each (the pass) must not read them whole each time."""
        return self._boards.surveying() if boards > 1 else contextlib.nullcontext()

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
        """A card's journal and what its deposits hold (`held`), read together. The lock held."""
        return self._journals.of(d.owner(card)), self.held(card)

    def directors_parent(self, c: CardEntry) -> bool:
        """Whether the card's link to its parent card is the Director's: its last `parent` line is. A link a split made, before card 642, has none."""
        owner = d.owner(c.id)
        return j.directors(self._journals.last([owner], ("parent",)).get(owner))

    def ended(self, cards: Sequence[CardEntry], cycles: Cycles) -> dict[int, str]:
        """When each of `cards` that rests at an end state entered it (`timeline.ended_at`, else when its state was written); the
        others are left out. One read of their journals."""
        over = [c for c in cards if cycles.cards.outcome(c.state)]
        with self._lock:
            states = self._journals.of_each([d.owner(c.id) for c in over], ["state"])
        return {c.id: tl.ended_at(states[d.owner(c.id)], cycles.cards.outcome) or c.state_at for c in over}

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

    def personas(self, parties: Iterable[Caller]) -> dict[str, AgentPersona]:
        """The agent that plays each session among `parties`, by its id (`Chains.players`)."""
        found = self._agents.chains.players(p.ref for p in parties if p.kind == "session")
        return {id: p.persona for id, p in found.items()}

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

    def cycles(self, c: CardEntry) -> Cycles | None:
        """The card's board's cycles, read once; None on no board, or while its definition no longer reads (its words are shown as they are)."""
        if not c.board:
            return None
        try:
            return self._cycle_for(c.board)
        except DomainError:
            return None

    def vocabulary(self, cards: Iterable[CardEntry], known: Mapping[str, Cycles] | None = None) -> dict[tuple[str, str], Words]:
        """What each board of these cards and each of their types declare now, by (board, type): the board's states, the type's types of
        artifact, what its decisions are taken on and the kinds of line it declares; from each board's cycles, read once (`known`: those
        already read, by board; a board gone or unreadable: none)."""
        read: dict[str, Cycles | None] = dict(known or {})
        found: dict[tuple[str, str], Words] = {}
        for c in cards:
            if not c.board or (c.board, c.type) in found:
                continue
            if c.board not in read:
                try:
                    read[c.board] = self._cycle_for(c.board)
                except DomainError:
                    read[c.board] = None
            if (cycles := read[c.board]) is None:
                continue
            t = cycles.cards.type_of(Facts(type=c.type))
            found[(c.board, c.type)] = Words(
                states={s.id: s.label for s in cycles.cards.states},
                columns=tuple(cycles.columns),
                types=tuple(t.artifacts),
                decisions={x.id: tuple(x.on) for x in t.decisions},
                kinds={k.id: k.label for k in t.journal},
                answers={k.id: k.answers for k in t.journal if k.answers},
                ends={s.id: end for s in cycles.cards.states if (end := cycles.cards.outcome(s.id))},
                director_asks=frozenset(k.answers for k in t.journal if k.answers and k.by in ("", DIRECTOR_ONLY)),
                recipes=(rules := self._boards.rules(c.board)).recipes,
                board=rules.name,
            )
        return found

    def words_of(self, c: CardEntry) -> Words:
        """What a card's board and its type declare now (`vocabulary`, for one card); none on no board, or one that no longer reads."""
        return self.vocabulary([c]).get((c.board, c.type), Words())

    def is_open(self, c: CardEntry, read: dict[str, Cycles | None] | None = None) -> bool:
        """Whether a card is open: not archived, and not at an end state of its board (one that does not read counts as open). `read`:
        the boards' cycles already read, by board, which it fills: a list asks it of many cards."""
        if c.archived_at is not None:
            return False
        read = {} if read is None else read
        if c.board not in read:
            try:
                read[c.board] = self._cycle_for(c.board)
            except DomainError:
                read[c.board] = None
        return (cycles := read[c.board]) is None or not cycles.cards.outcome(c.state)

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
        """The one walk of the registry `served` and `BoardReads.agent_work` share: the board's cards neither archived nor at an end state, by number,
        and what their owners (plus the board's, if `with_board`) reach, at any depth, in one grouped read; no session's label, which neither shows."""
        ends = [s.id for s in self._cycle_for(board).cards.states if s.end]
        with self._lock:
            live = self._store.alive(board, ends)
        owners = [*([f"board:{board}"] if with_board else []), *map(d.owner, live)]
        return live, (self._agents.chains.reach(owners, MAX_DELEGATION_DEPTH, labelled=False) if owners else {})

    def served(self, board: str) -> Served:
        """What each agent serves on the board (card 42): the cards neither archived nor at an end state that it handles (its
        assignments of the card, archived ones too) or that it serves by a delegation, at any depth; each card once, and whether a
        session of those assignments runs. One walk of the registry, shared with `BoardReads.agent_work`."""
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
        reached = self._agents.chains.reach(owners, MAX_DELEGATION_DEPTH, labelled=False)  # who is below whom: `owned_by` says the labels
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

    def below(self, reach: _Reach) -> dict[str, SessionView]:
        """The sub-sessions of the sessions that work for the card, by id, a level of them all in a read: sessions created by hand under one
        (a ledger of before card 131). They are no party; their cost is their session's (`tree_cost_usd`)."""
        held = {s.id for s in reach.sessions}
        found: dict[str, SessionView] = {}
        level: Collection[str] = held
        while level:
            under = self._sessions.find(owners=[f"session:{id}" for id in sorted(level)], archived=None)
            fresh = {s.id: s for s in under if s.id not in held and s.id not in found}
            found |= fresh
            level = fresh.keys()
        return found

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
