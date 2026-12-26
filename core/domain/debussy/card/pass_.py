"""The engine's pass, in the brick Card: what a pass reads of the ledger and the board's rules to decide who works, who waits and what
is due: the board's line (`Pass.line`: its capacity held against its cards), a card's handler started (`start`), how it is addressed (`handler`,
`address`), whether it is at work (`at_work`) and what it is told (`tells`, `tell_handler`). It stands above `Activity`, which
says what may be due to each card (`due`), what the cards do (`activity`) and who has a place (`turns`, `lines`). Not exported by the brick: `Cards`
and the interfaces it holds alone use it.
Its decisions read the ledger alone, but for refusals (the pause): `run` runs again only once the ledger's mark moved (`Settled`, ADR 0087 D7)."""

from __future__ import annotations

import builtins
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth, Tuning
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card.activity import Activity
from debussy.card.board import Board as Boards
from debussy.card.board import Posting, Rules
from debussy.card.model import MAX_DELEGATION_DEPTH, CardEntry, Summons, Wake, announced, followed, orphaned, owing, reunited, woken
from debussy.card.store import CardStore
from debussy.card.views import Released
from debussy.cycle import Blocker, Cycles
from debussy.journal import Journal
from debussy.kernel.caller import Caller, engine
from debussy.kernel.errors import DomainError
from debussy.kernel.media import Media
from debussy.kernel.sqlite import Settled
from debussy.session import Attachment, Told
from debussy.worksite import Worksites

ASIDE = "carte en pause : ce message est gardé et sera dit à son handler à la reprise"


class Pass:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        agents: Assignments,
        boards: Boards,
        journals: Journal,
        activity: Activity,
        *,
        cycle_for: Callable[[str], Cycles],
        wake: Callable[[str, str], Wake | None],
        clock: Callable[[], str],
        media: Path,
        worksite: Worksites,
        mark: Callable[[], str],
    ):
        """`mark`: where the ledger stands (`Ledger.mark`), what `run` reads to run again only once it moved; `wake`: whom a card
        entering a state of a board is told to, if anyone (the composition root's); `activity`: what is due to the cards and what they are
        doing, the same instance as the pages'."""
        self._store, self._lock, self._agents, self._boards = store, lock, agents, boards
        self._journals, self._cycle_for, self._wake = journals, cycle_for, wake
        self._activity = activity
        self._clock = clock
        self._media = Media(media)
        self._worksite = worksite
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
        reach = self._agents.chains.reach([f"card:{c.id}" for c in live], MAX_DELEGATION_DEPTH, labelled=False)  # who works: no label shown
        turns = self._activity.turns(
            self._boards.pace.capacity(board),
            self._boards.pace.paused(board),
            cycles,
            live,
            reach,
            aside,
            {o: x.below() for o, x in reach.items()},
        )
        return turns, {c.id: c for c in live}

    def workplace(self, c: CardEntry) -> tuple[str, str, str]:
        """Where the card's handler works and what it is told of its board's repositories, read with the lock released (ADR 0075, D3,
        D4): its worksite's folder, out of any repository, and in it a work folder per repository, where its delegations build; else (no
        worksite, a board with no repository, a folder that cannot be made) the board's workdir, as before. The third is the runner the
        folder was opened at (empty: the Hub's): opened by an order that is written before the handler's first message (ADR 0106)."""
        clones = self._boards.repositories(c.board) if c.board else []
        # the card's bench, with or without a worksite: a pointer, never its cwd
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

    def at_work(self, c: CardEntry) -> bool:
        """Whether the card's handler or one of its delegations is at work (a session that waits for a place is not): what the relief and the merge of a
        pull request both refuse. The one place that says it."""
        handler = self.handler(c.id)
        below = self._agents.chains.reach([f"card:{c.id}"], MAX_DELEGATION_DEPTH)[f"card:{c.id}"].below()
        return bool(handler and handler.working) or any(s.busy for s in below)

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
        self.follows(None, engine("sweep"))  # once, off any board: the followed card may have none
        self._settled.ran(at)
        return Released(started=started)

    def announce(self, board: str, caller: Caller) -> None:
        """Each card in line at a state of the board is told once, by its handler's messages, its rank and who holds the place; one
        that has been told it waits and has a place now is told it is its turn. Idempotent: the pass and a move ask it."""
        capacities, pauses = self._boards.pace.state_capacity(board), self._boards.pace.state_pause(board)
        with self._lock:
            told = self._store.told_on("line", board)
            left = {s: 0 for s, _ in told.values()}  # a state whose limit or pause was lifted still owes its cards in line their turn
            both = {**left, **capacities}
            if not both and not pauses:
                return
            live = self._store.listed(board=board, state={*both, *pauses})  # the cards of the lines alone, not the board's
            aside = self._store.paused(c.id for c in live)  # told nothing: a later pass tells it once it resumes
        lines = self._activity.lines(both, pauses, live, aside, self._activity.resumptions(live))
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
            states = self._store.states(board)
        wakes = {s: w for s in states if (w := self._wake(board, s)) is not None}
        if not wakes:
            return
        with self._lock:
            live = self._store.listed(board=board, state=wakes)  # the cards that wake someone alone, not the board's
            told = self._store.told("wake", (c.id for c in live))
            aside = self._store.paused(c.id for c in live)
        self.deliver(woken(board, live, told, wakes.get, aside), caller)

    def reunions(self, board: str, caller: Caller) -> None:
        """Each parent card alive is told to its handler once per gate that reads its sub-cards and opens (ADR 0069, D7 bis): the data
        and where to read it. A message, never a barrier; one put aside is told by a later pass, once it resumes. Idempotent: the pass, a
        move, an archiving and a decision on a sub-card ask it."""
        try:
            cycles = self._cycle_for(board)
        except DomainError:
            return
        linked = self._sub_cards(board)  # before the gates are read: what comes after may not be in them
        found = self._mothers(board, cycles)
        with self._lock:
            told = self._store.told("children", (c.id for c, _, _ in found))
            aside = self._store.paused(c.id for c, _, _ in found)
        self.deliver(reunited([(c, gates) for c, gates, _ in found], told, aside), caller)
        with self._lock, self._store.transaction():
            # a sub-card attached while the gates were being told: the proof just kept says them told of the sub-cards without it
            for mother in {parent for _, parent in self._sub_cards(board) - linked}:
                if c := self._store.card(mother):
                    self.untold(c)
        if bereft := [(c, lost) for c, _, lost in found if lost]:  # the proofs are read only when a blocker is lost
            with self._lock:
                said = self._store.told("lost", (c.id for c, _ in bereft))
            self.deliver(orphaned(bereft, said, aside), caller)

    def _sub_cards(self, board: str) -> set[tuple[int, int]]:
        """The board's live sub-cards, each with its parent card."""
        with self._lock:
            return self._store.sub_links(board)

    def _mothers(self, board: str, cycles: Cycles) -> builtins.list[tuple[CardEntry, builtins.list[tuple[str, str, str]], tuple[int, ...]]]:
        """The live cards of the board (not at an end) with a sub-card not archived or a card that blocks them, each with the gates open now
        that read those (`CycleRules.reunion`); a gate that reads no sub-card only when the blockers opened it (`_opened`), and the blockers
        it has lost (`CycleRules.lost`). What each says is `Activity.due`'s: a card that did not move is not read again."""
        ends = [s.id for s in cycles.cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends, ids=self._store.linked(board))
        due = self._activity.due(cycles, live) if live else {}
        out = []
        for c in live:
            read = due[c.id]
            gates = [
                (s + link, label, what)
                for s, label, what, named in read.gates
                if (link := self._opened(c, read.linked.blockers, named, cycles)) is not None
            ]
            if gates or read.lost:
                out.append((c, gates, read.lost))
        return out

    def _opened(self, c: CardEntry, blockers: Sequence[Blocker], named: Sequence[str], cycles: Cycles) -> str | None:
        """Whether an open gate of `c` is to be told (None: not): always for one that reads its sub-cards (`named` empty), else only when
        the cards that block it arrived after its last own line (`arrived_since`). What it answers marks the gate told: the line of the last
        link posed on the card, at its birth or later (`""` without one), so a gate a later link closed again is told again."""
        if not named:
            return ""
        owner = d.owner(c.id)
        with self._lock:
            own = self._journals.of_each([owner], ("state", "decision", "reply", "artifact", "block"))[owner]
            theirs = self._journals.of_each([d.owner(b.number) for b in blockers], ("state",))

        def lifts(x: str) -> Callable[[str], bool]:
            return lambda state: x in cycles.cards.blockers([(0, state, False)])[0].reached

        if not any(d.arrived_since(own, theirs.values(), lifts(x)) for x in named):
            return None
        link = max((e.id or 0 for e in own if e.kind == "block" and e.data.get("on") == "yes"), default=0)
        return f"+{link}" if link else ""

    def untold(self, mother: CardEntry) -> None:
        """The gates of `mother` that read its sub-cards are no more said told: with a new one, each is news when it opens again. Those
        the cards that block it open alone stay said (card 641). In the caller's transaction."""
        if told := self._store.told("children", [mother.id]).get(mother.id):
            gates = self._cycle_for(mother.board).cards.sub_card_gates
            self._store.set_told(mother.id, "children", (told[0], *(s for s in told[1:] if s not in gates)))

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

    def _owing(
        self, board: str, cycles: Cycles, cards: Sequence[CardEntry]
    ) -> builtins.list[tuple[CardEntry, builtins.list[tuple[str, str, int]]]]:
        """The cards among `cards` that owe a piece (`CycleRules.owed`), are not put aside nor told it already at its key (`owed_key`), and
        are at rest (`idle`, by the one reading of activity), each with what it owes: what a handler at rest is told once (card 461). What
        is owed reads the journal and the deposits alone (`Activity.due`: of the cards that moved), so it is read first for every card; the
        activity, for the cards left (at rest: none). A piece never deposited (line 0) is not told: nothing of the journal made it stale, and a
        card that never started would be woken beyond its board's capacity."""
        owes = {n: [*x.owed] for n, x in self._activity.due(cycles, cards).items() if x.owed}
        if not owes:
            return []
        with self._lock:
            told, aside = self._store.told("owed", owes), self._store.paused(owes)
        fresh = [c for c in cards if c.id in owes and c.id not in aside and told.get(c.id) != d.owed_key(c, owes[c.id])]
        doing = self._activity.activity(board, cycles, fresh).activity if fresh else {}
        return [(c, owes[c.id]) for c in fresh if doing[c.id].word == "idle"]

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

    def tells(self, c: CardEntry, text: str, caller: Caller) -> None:
        """What follows a change, told to the card's handler; nothing to say, nothing told."""
        if text:
            self.tell_handler(c, text, caller)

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
