"""The engine's pass, in the brick Card: what a pass reads of the ledger and the board's rules to decide who works, who waits and what
is due: the board's line (`Pass.line`: its capacity held against its cards; `turns`, `lines`, pure), a card's handler started (`start`) and how it is addressed (`handler`,
`address`, `repositories_brief`). `Cards` owns the verbs and the order of the pass (`Cards.sweep`) and asks this for each step. Not exported by the brick: `Cards` alone uses it.
Its decisions read the ledger alone, but for refusals (the pause): `run` runs again only once the ledger's mark moved (`Settled`, ADR 0087 D7)."""

from __future__ import annotations

import builtins
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth, Reach, Tuning
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card.board import Board as Boards
from debussy.card.board import Posting, Rules
from debussy.card.model import CardEntry, Lent, Summons, Wake, announced, followed, owing, reunited, woken
from debussy.card.store import CardStore
from debussy.card.views import Released
from debussy.cycle import Cycles, Facts, Gap
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, engine
from debussy.kernel.errors import DomainError
from debussy.kernel.media import Media
from debussy.kernel.sqlite import Settled
from debussy.session import Attachment, Told
from debussy.worksite import Worksites

MAX_DELEGATION_DEPTH = 8  # how far below a card its assignments' delegations are followed
ASIDE = "carte en pause : ce message est gardé et sera dit à son handler à la reprise"


class Pass:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        agents: Assignments,
        boards: Boards,
        journals: Journal,
        *,
        cycle_for: Callable[[str], Cycles],
        wake: Callable[[str, str], Wake | None],
        gaps: Callable[[Sequence[CardEntry], Cycles], builtins.list[tuple[CardEntry, tuple[Gap, ...]]]],
        mothers: Callable[[str, Cycles], builtins.list[tuple[CardEntry, builtins.list[tuple[str, str, str]]]]],
        owing: Callable[[str, Cycles, Sequence[CardEntry]], builtins.list[tuple[CardEntry, builtins.list[tuple[str, str, int]]]]],
        clock: Callable[[], str],
        media: Path,
        worksite: Worksites,
        mark: Callable[[], str],
    ):
        """`mark`: where the ledger stands (`Ledger.mark`), what `run` reads to run again only once it moved; `wake`: whom a card
        entering a state of a board is told to, if anyone (the composition root's); `gaps`: the figures of live cards read against their board's targets (`Cards`', who computes them);
        `mothers`: the live parent cards of a board, each with the gates open now that read its sub-cards (`Cards`', who reads the families)."""
        self._store, self._lock, self._agents, self._boards = store, lock, agents, boards
        self._journals, self._cycle_for, self._wake, self._gaps = journals, cycle_for, wake, gaps
        self._mothers, self._owing = mothers, owing
        self._clock = clock
        self._media = Media(media)  # where the files of a card's brief are (ADR 0080)
        self._worksite = worksite  # where each card works, its folder and its work folders (ADR 0075, 0083)
        self._settled = Settled(mark)  # every decision of `run` reads the ledger alone, its refusals aside (ADR 0087, D7)

    def start(self, c: CardEntry, rules: Rules, caller: Caller) -> bool:
        """The card's handler started on its brief, in its card's folder (`workplace`); whether it was (a refusal, the pause, is not)."""
        handler = self.handler(c.id)  # born by a start the pause refused: no session yet
        if (o := rules.cards.handler(c.type)) is None or (handler is not None and handler.current is not None):
            return False
        try:
            if handler:
                tell = AssignmentTell(name=handler.key)
            else:
                cwd, told, runner = self.workplace(c)
                tell = self.address(c, o, cwd, "", told, self.mother(c), self.provisional(c), runner)
            self._agents.tell(tell, caller)
        except DomainError:
            self._settled.refused()  # refused by what the ledger does not say (the pause, an agent's file): the pass tries again
            return False
        return True

    def line(self, board: str, cycles: Cycles) -> tuple[d.Turns, dict[int, CardEntry]]:
        """The board's capacity held against all its cards that are not at an end state nor archived: who works, who waits, and those
        cards by number. A read of the ledger: the pass and a birth ask it."""
        ends = [s.id for s in cycles.cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
            aside = self._store.paused(c.id for c in live)
        reach = self._agents.reach([f"card:{c.id}" for c in live], MAX_DELEGATION_DEPTH, labelled=False)  # who works: no label shown
        turns = self.turns(
            self._boards.capacity(board), self._boards.paused(board), cycles, live, reach, aside, {o: x.below() for o, x in reach.items()}
        )
        return turns, {c.id: c for c in live}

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
                # a run, a barrier, a sub-session or a delegation at work or waiting, a message to be read; otherwise it rests, consumes nothing
                active.append(c.id)
        return d.Turns(capacity, tuple(active), tuple(waiting), paused)

    @staticmethod
    def lines(
        capacities: Mapping[str, int],
        pauses: Mapping[str, str],
        cards: Sequence[CardEntry],
        aside: Iterable[int] = (),
        resumed: Mapping[int, str] | None = None,
        parents: Iterable[int] = (),
    ) -> dict[str, d.StateLine]:
        """The board's capacities and pauses for its states held against `cards` (those not archived): who has a place at each state
        that has a limit or is paused, who is in line. A card put aside (`aside`) is in no line; one resumed enters its line at the
        time of its resumption (`resumed`, by card), never ahead of those that took its place (ADR 0059, D5). A mother (`parents`: the cards
        that have sub-cards, archived ones too) holds no place and waits for none: her sub-cards do the work, and one that held the
        place of a state would shut her own sub-cards out of it (card 573). She stays out for good, once her sub-cards ended too: a choice wider
        than the framing, which asked it of a placed mother only."""
        away, back = {*aside, *parents}, resumed or {}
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
        with self._lock:
            last = self._journals.last(list(owners), ("resumed",))
        return {owners[o]: e.at for o, e in last.items()}

    def workplace(self, c: CardEntry) -> tuple[str, str, str]:
        """Where the card's handler works and what it is told of its board's repositories, read with the lock released (ADR 0075, D3,
        D4): its worksite's folder, out of any repository, and in it a work folder per repository, where its delegations build; else (no
        worksite, a board with no repository, a folder that cannot be made) the board's workdir, as before. The third is the runner the
        folder was opened at (empty: the Hub's): opened by an order that is written before the handler's first message (ADR 0106)."""
        clones = self._boards.repositories(c.board) if c.board else []
        # the card's bench, with or without a worksite: a pointer, never its cwd (card 296)
        bench = d.bench_brief(self._worksite.bench(str(c.id)))
        place = self._worksite.open(str(c.id), [r.id for r in clones])
        if place is None:
            return self._boards.workdir(c.board), "\n\n".join(x for x in (d.repositories_brief(c, clones), bench) if x), ""
        at = bool(place.runner)  # D9: at a runner the text names relative folders and the default clone, nothing of the Hub
        works = [w.rsplit("/", 1)[-1] if at else w for w in place.works]
        told = d.repositories_brief(c, clones, at)
        brief = "\n\n".join(x for x in (told, d.workplaces_brief(c, list(zip(clones, works, strict=True)), at), bench) if x)
        return place.home, brief, place.runner

    def provisional(self, c: CardEntry) -> bool:
        """Whether the card's title is still the one derived from its brief, now: read when its handler starts, so a card the
        Director titled while it waited for its place is not said provisional."""
        return j.provisional(self._journals.last([d.owner(c.id)], j.TITLED).get(d.owner(c.id)))

    def mother(self, c: CardEntry) -> CardEntry | None:
        """The parent card of a sub-card (what its opening message names, ADR 0069); None for a card that has none."""
        if not c.parent:
            return None
        with self._lock:
            return self._store.card(c.parent)

    def address(
        self,
        c: CardEntry,
        o: Posting,
        cwd: str,
        text: str = "",
        repositories: str = "",
        mother: CardEntry | None = None,
        provisional: bool = False,
        runner: str = "",
    ) -> AssignmentTell:
        """A message to the card's handler, born with it when it has none: its role for the card, its sessions working in `cwd`
        (its board's `workdir`), and its brief, what its board says, its repositories when it has several, and its card."""
        at = bool(runner)  # D9: a handler at a runner is sent the files of its brief, never the paths where the Hub keeps them
        birth = Birth(
            role=o.role,
            owner=f"card:{c.id}",
            title=f"Handler de la carte {c.id}",
            cwd=cwd,
            brief=d.briefed(
                c,
                o.brief,
                repositories,
                mother,
                provisional,
                () if at else self._files(c),
                self._heads(mother),
                self._declared(c),
                self._chosen(c),
            ),
            threshold=o.threshold,
            runner=runner,
            tuning=Tuning.model_validate_json(c.tuning)
            if c.tuning
            else None,  # the one place a launch takes a card's tuning: nothing inherits it
        )
        return AssignmentTell(name=d.handler(c.id), text=text, birth=birth, files=self._attached(c) if at else [])

    def _heads(self, mother: CardEntry | None) -> dict[str, tuple[str, str]]:
        """What the parent card declared in her journal, repository by repository (ADR 0109); empty for a card that has none."""
        return j.declared(self._journals.of(d.owner(mother.id))) if mother else {}

    def _declared(self, c: CardEntry) -> dict[str, tuple[str, str]]:
        """What the card declared itself (the head and base of the pull request it takes up); empty for a card with no pull request."""
        return j.declared(self._journals.of(d.owner(c.id))) if c.pull else {}

    def _chosen(self, c: CardEntry) -> str:
        """The label of the state a card was armed at when it was chosen (the `chosen` of its first `state` line); empty: its type's own."""
        first = next((e for e in self._journals.of(d.owner(c.id)) if e.kind == "state"), None)
        return first.data.get("chosen", "") if first else ""

    def _files(self, c: CardEntry) -> builtins.list[str]:
        """Where the files of the card's brief are, for its handler to read at their paths (ADR 0080)."""
        return [str(self._media.path(c.id, n)) for n in c.brief_files.splitlines()]

    def _attached(self, c: CardEntry) -> builtins.list[Attachment]:
        """The files of the card's brief as files, under the names they were given (ADR 0106, D9), for a handler at a runner."""
        return [Attachment(name=n.split("-", 1)[-1], data=self._media.path(c.id, n).read_bytes()) for n in c.brief_files.splitlines()]

    def handler(self, card: int) -> AssignmentView | None:
        """The card's handler: the agent it owns, whatever its role, the one not archived first (ADR 0032, D3)."""
        return self._agents.owned_by([f"card:{card}"])[f"card:{card}"].assignment()

    def run(self) -> Released:
        """The engine's pass: on each board with cards or routines, in the order of their names, the oldest cards that wait are started
        where the board has a place, each as the handler its rules give it (a refusal, the pause, leaves the card in line for the
        next pass); then each routine that is due opens its card (ADR 0041); then what is owed is told (`announce`, `wakes`,
        `reunions`, `owings`, and the subscriptions); the stewards are told by Board's pass, after this one (card 410). A board gone or
        unreadable is passed over: its cards wait for it. Idempotent: while nothing was written since a run that nothing refused, it
        would decide the same and does nothing (ADR 0087, D7)."""
        at = self._settled.due()
        if at is None:
            return Released(started=[])
        started: builtins.list[int] = []
        with self._lock:
            boards = self._store.boards()
        for board in sorted(boards):
            try:
                rules, cycles = self._boards.rules(board), self._cycle_for(board)
            except DomainError:
                continue
            turns, cards = self.line(board, cycles)
            started += [id for id in turns.starts if self.start(cards[id], rules, engine("sweep"))]
            self.announce(board, engine("sweep"))
            self.wakes(board, engine("sweep"))
            self.reunions(board, engine("sweep"))
            busy = {*turns.active, *turns.waiting}
            self.owings(board, cycles, [c for id, c in cards.items() if id not in busy], engine("sweep"))
        self.follows(None, engine("sweep"))  # once, off any board: the followed card may have none (card 531)
        self._settled.ran(at)
        return Released(started=started)

    def announce(self, board: str, caller: Caller) -> None:
        """Each card in line at a state of the board is told once, by its handler's messages, its rank and who holds the place; one
        that has been told it waits and has a place now is told it is its turn. Idempotent: the pass and a move ask it."""
        capacities, pauses = self._boards.state_capacity(board), self._boards.state_pause(board)
        with self._lock:
            live = self._store.listed(board=board)
            told = self._store.told("line", (c.id for c in live))
            aside = self._store.paused(c.id for c in live)  # told nothing: a later pass tells it once it resumes
            mothers = self._store.children(c.id for c in live)
        if not capacities and not pauses and not told:
            return
        left = {s: 0 for s, _ in told.values()}  # a state whose limit or pause was lifted still owes its cards in line their turn
        both = {**left, **capacities}
        lines = self.lines(both, pauses, live, aside, self.resumptions(c for c in live if c.state in both or c.state in pauses), mothers)
        self.deliver(announced({c.id: c for c in live}, lines, told, aside), caller)

    def deliver(self, summons: Sequence[Summons], caller: Caller) -> None:
        """The summons told in the order given, each at most once: its proof is kept only when it was told, so one that could not be
        (a refusal, the pause) stays to be told by the next pass."""
        for s in summons:
            if not self._told(s, caller):
                continue
            with self._lock, self._store.transaction():
                self._store.set_told(s.card.id, s.proof.kind, s.proof.key)

    def _told(self, s: Summons, caller: Caller) -> bool:
        """Whether the summons was told: by its `wake` when it has one (False: refused, the pause), else to the card's handler."""
        if s.wake is None:
            return bool(self.tell_handler(s.card, s.text, caller)[0])
        if not (told := s.wake(s.text, caller)):
            self._settled.refused()
        return told

    def wakes(self, board: str, caller: Caller) -> None:
        """Each card that entered a state that wakes someone is told to them once per entry, in the order they entered. A message,
        never a barrier; one that could not be told (the pause) is told by a later pass."""
        with self._lock:
            live = self._store.listed(board=board)
            told = self._store.told("wake", (c.id for c in live))
            aside = self._store.paused(c.id for c in live)
            brought = self._store.told("clamped", (c.id for c in live))
        entered = [c for c in live if brought.get(c.id) != (c.state, c.state_at)]  # a mother brought back there did not enter it (card 573)
        self.deliver(woken(board, entered, told, lambda state: self._wake(board, state), aside), caller)

    def reunions(self, board: str, caller: Caller) -> None:
        """Each parent card alive is told to its handler once per gate that reads its sub-cards and opens (ADR 0069, D7 bis): the data
        and where to read it. A message, never a barrier; one put aside is told by a later pass, once it resumes. Idempotent: the pass, a
        move, an archiving and a decision on a sub-card ask it. The mothers are first brought back into their bounds (`clamp`)."""
        self.clamp(board, caller)  # the mothers are read where they stand now
        try:
            cycles = self._cycle_for(board)
        except DomainError:
            return
        found = self._mothers(board, cycles)
        with self._lock:
            told = self._store.told("children", (c.id for c, _ in found))
            aside = self._store.paused(c.id for c, _ in found)
        self.deliver(reunited(found, told, aside), caller)

    def clamp(self, board: str, caller: Caller) -> None:
        """Each mother alive that stands outside the bounds of her sub-cards at work is brought back to the bound she crossed (card 573,
        `CycleRules.clamp`), without `admit`: a fact, not a move she asked. The state, its line (the engine's, with the sub-cards at that
        bound for `children`) and the proof `clamped` are written together; once the lock is released those who follow her are told her
        passage. Neither the state's steward, nor its line, nor its wakes are told: she holds no place there. Idempotent."""
        try:
            cycles = self._cycle_for(board)
        except DomainError:
            return
        ends = [s.id for s in cycles.cards.states if s.end]
        brought: builtins.list[int] = []
        with self._lock, self._store.transaction():
            live = self._store.listed(board=board, outside=ends)
            family = self._store.sub_states(c.id for c in live)
            for c in live:
                if c.id not in family:
                    continue
                kids = cycles.cards.children([(n, Facts(state=state, type=type)) for n, state, type in family[c.id]])
                to = cycles.cards.clamp(Facts(state=c.state, type=c.type, children=kids))
                if not to or to == c.state:
                    continue
                at = self._clock()
                at_bound = " ".join(str(k.number) for k in kids if not k.outcome and k.state == to)
                self._store.set_state(c.id, to, at)
                self._journals.write(Entry(d.owner(c.id), at, engine("clamp"), "state", to, data={"children": at_bound}, state=to))
                self._store.set_told(c.id, "clamped", (to, at))
                brought.append(c.id)
        for id in brought:
            self.follows(id, caller)

    def follows(self, card: int | None, caller: Caller) -> None:
        """What each follower of `card` (every follower when None) is told of it, once, to its handler: its passage, from where it was last
        told to where it is (card 531). A message, never a barrier; a follower put aside is told by a later pass, once it resumes; one
        refused is told by the next passage, from the first state. Idempotent."""
        with self._lock:
            pairs = self._store.followers(None if card is None else [card])
            aside = self._store.paused(f.id for f, _, _ in pairs)
        self.deliver(followed(pairs, aside), caller)

    def owings(self, board: str, cycles: Cycles, resting: Sequence[CardEntry], caller: Caller) -> None:
        """Each card at rest (`resting`: its handler neither works nor waits a place) that owes a piece is told to its handler once per key
        (card 461): what waits for it and where to read it. A message, never a barrier; one put aside is told once it resumes."""
        if not (found := self._owing(board, cycles, resting) if resting else []):
            return
        with self._lock:
            told = self._store.told("owed", (c.id for c, _ in found))
            aside = self._store.paused(c.id for c, _ in found)
        self.deliver(owing(found, told, aside), caller)

    def tell_handler(self, c: CardEntry, text: str, caller: Caller) -> tuple[str, str]:
        """`text` told to the card's handler as it is, adding nothing, unless it is the caller or there is none: what the
        telling came to (`Told.outcome`, empty: not told) and why (a refusal, a hold). The journal stays the truth."""
        handler = self.handler(c.id)
        if handler is None or (caller.kind == "session" and handler.current and caller.ref == handler.current.id):
            return "", ""
        if self.hold(c, text):
            return "", ASIDE
        try:
            told = self._agents.tell(AssignmentTell(name=handler.key, text=text), caller)
        except DomainError as err:
            self._settled.refused()  # the pause, an agent's file that does not read: the pass tells it again
            return "", err.why
        return told.outcome, told.why

    def tell_asker(self, c: CardEntry, route: d.Route, text: str, caller: Caller) -> tuple[str, str]:
        """`text` told to whom `route` names, as `tell_handler` tells the handler (what it came to, and why not): the stage steward of
        the post, born at this message when it has none, even switched off (an answer is the Director's own gesture), or the asker's
        assignment, whose reliefs share its name. The handler when the post no longer names a steward."""
        if route.kind == "assignment":
            try:
                told = self._agents.tell(AssignmentTell(name=route.name, text=text), caller)
            except DomainError as err:
                return "", err.why
            return told.outcome, told.why
        if route.kind == "post" and self._stage_of(c, route) is not None:
            born = self._boards.tell_post(c.board, route.state, text, caller)
            return (born.outcome, born.why) if born else ("", "")
        return self.tell_handler(c, text, caller)

    def _stage_of(self, c: CardEntry, route: d.Route) -> Posting | None:
        """How the board posts the steward of the state `route` names, None when it no longer does."""
        try:
            return self._boards.rules(c.board).cards.stage(route.state)
        except DomainError:
            return None

    def tell_post(self, c: CardEntry, route: d.Route, text: str, caller: Caller) -> Told | None:
        """`text` told to the stage steward of the post `route` names, whoever holds it (Board's `tell_post`): born at this message when it has
        none, even switched off. What it answered; None when the post no longer names a steward, or the steward was refused (the pause)."""
        return self._boards.tell_post(c.board, route.state, text, caller) if self._stage_of(c, route) is not None else None

    def hold(self, c: CardEntry, text: str) -> bool:
        """`text` kept for the handler of a card put aside, to be told when it resumes; False: the card is not (or no more) aside."""
        with self._lock:
            if c.id not in self._store.paused([c.id]):
                return False
        with self._lock, self._store.transaction():
            return self._store.hold(c.id, text) if text else True
