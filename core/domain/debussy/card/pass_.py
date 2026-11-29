"""The engine's pass, in the brick Card: what a pass reads of the ledger and the board's rules to decide who works, who waits and what
is due: the board's line (`Pass.line`: its capacity held against its cards; `turns`, `lines`, pure), a routine's state and the cards
the due ones open (`routine`, `open_due`), a card's handler started (`start`) and how it is addressed (`handler`,
`address`, `repositories_brief`). `Cards` owns the verbs and the order of the pass (`Cards.sweep`) and asks this for each step; the
card a routine opens is `Cards`' too, handed in as `open`. Not exported by the brick: `Cards` alone uses it."""

from __future__ import annotations

import builtins
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth, Reach
from debussy.board import Boards, Posting, RoutineView, Rules, post_of
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card.model import TARGET_PROOF, CardEntry, Lent, Proof, Summons, Wake, announced, reunited, staged, targeted, watched, woken
from debussy.card.store import CardStore
from debussy.card.views import CardView, Released, RoutineState
from debussy.cycle import Cycles, Facts, Gap
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, engine
from debussy.kernel.errors import DomainError
from debussy.kernel.media import Media
from debussy.kernel.text import clipped_title
from debussy.session import Told
from debussy.worksite import Worksites

ARCHIVED_PER_PASS = 3  # the cards the archivist is told in one pass: the catch-up of the cards already finished is spread (ADR 0056)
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
        stalled: Callable[[str, Cycles], builtins.list[tuple[CardEntry, str, str, bool, str, str]]],
        gaps: Callable[[Sequence[CardEntry], Cycles], builtins.list[tuple[CardEntry, tuple[Gap, ...]]]],
        open: Callable[[str, RoutineView, Caller], CardView],
        clock: Callable[[], str],
        paused: Callable[[], bool],
        quota: Callable[[str], bool],
        media: Path,
        worksite: Worksites,
    ):
        """`open`: the card a routine opens, born as any card of its board (`Cards`', the verb that writes it); `wake`: whom a card
        entering a state of a board is told to, if anyone (the composition root's); `stalled`: the cards of a board a task steward may be
        told of, each with the stamp its signal is keyed by, the instant it is due and whether it is silent, not stalled (`Cards`', who
        reads their activity); `gaps`: the figures of live cards read against their board's targets (`Cards`', who computes them)."""
        self._store, self._lock, self._agents, self._boards = store, lock, agents, boards
        self._journals, self._cycle_for, self._wake, self._stalled, self._gaps = journals, cycle_for, wake, stalled, gaps
        self._open, self._clock, self._paused, self._quota = open, clock, paused, quota
        self._media = Media(media)  # where the files of a card's brief are (ADR 0080)
        self._worksite = worksite  # where each card works, its folder and its work folders (ADR 0075, 0083)

    def open_due(self, board: str, rules: Rules, cycles: Cycles) -> builtins.list[int]:
        """The cards the routines of the board that are due open, one at a time, each judged on the board as the one before left it
        (two routines that ask the last place do not both open). Nothing while Debussy is paused. A routine that fails to open its
        card (its board edited meanwhile) is left for the next pass, the others go on."""
        opened: list[int] = []
        for r in rules.routines:
            if self._paused() or self.routine(board, r, cycles).held:
                continue
            try:
                opened.append(self._open(board, r, engine("routine")).id)
            except DomainError:
                continue
        return opened

    def routine(self, board: str, r: RoutineView, cycles: Cycles) -> RoutineState:
        """Where a routine is now: its last card, when it is due, and the first thing that holds it back, in the order the Director
        would ask: the switch, the pause, its card in flight, its interval, the quota, the places. The quota, which is read outside the
        ledger, is asked last, and only if nothing else holds the routine."""
        with self._lock:
            off = f"routine:{r.id}" in self._store.off(board)
            last = self._store.last_routines(board).get(r.id)
        turns, live = self.line(board, cycles)
        due = d.due_at(last.created_at, r.every) if last else ""
        held: Literal["", "off", "paused", "running", "waiting", "quota", "places"] = ""
        why = ""
        if off:
            held, why = "off", "coupée sur cette machine"
        elif self._paused():
            held, why = "paused", "Debussy est en pause"
        elif turns.paused:
            held, why = "paused", "le board est en pause"
        elif last is not None and last.id in live:
            held, why = "running", f"la carte {last.id} de cette routine travaille encore"
        elif due > self._clock():
            held, why = "waiting", f"prochaine à {due}"
        elif r.quota and not self._quota(r.quota):
            held, why = "quota", f"le quota dépasse « {r.quota} »"
        elif r.places and (spare := turns.spare) is not None and spare < r.places:
            held, why = "places", f"il faut {r.places} {'place libre' if r.places == 1 else 'places libres'}, il en reste {spare}"
        return RoutineState(
            routine=r, on=not off, card=last.id if last else 0, last_at=last.created_at if last else "", next_at=due, held=held, why=why
        )

    def start(self, c: CardEntry, rules: Rules, caller: Caller) -> bool:
        """The card's handler started on its brief, in its card's folder (`workplace`); whether it was (a refusal, the pause, is not)."""
        handler = self.handler(c.id)  # born by a start the pause refused: no session yet
        if (o := rules.cards.handler(c.type)) is None or (handler is not None and handler.current is not None):
            return False
        try:
            if handler:
                tell = AssignmentTell(name=handler.key)
            else:
                cwd, told = self.workplace(c)
                tell = self.address(c, o, cwd, "", told, self.mother(c), self.provisional(c))
            self._agents.tell(tell, caller)
        except DomainError:
            return False
        return True

    def line(self, board: str, cycles: Cycles) -> tuple[d.Turns, dict[int, CardEntry]]:
        """The board's capacity held against all its cards that are not at an end state nor archived: who works, who waits, and those
        cards by number. A read of the ledger: the pass and a birth ask it."""
        ends = [s.id for s in cycles.cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
            aside = self._store.paused(c.id for c in live)
        reach = self._agents.reach([f"card:{c.id}" for c in live], MAX_DELEGATION_DEPTH)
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
            elif (
                current.status in ("held", "starting", "running")
                or current.tree_active
                or current.tree_pending
                or current.pending
                or any(
                    s.status in ("held", "starting", "running") or s.tree_active or s.tree_pending for s in below.get(f"card:{c.id}", ())
                )
            ):
                # a run, a gate, a sub-session or a delegation at work or waiting, a message to be read; otherwise it rests, consumes nothing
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
        with self._lock:
            last = self._journals.last(list(owners), ("resumed",))
        return {owners[o]: e.at for o, e in last.items()}

    def workplace(self, c: CardEntry) -> tuple[str, str]:
        """Where the card's handler works and what it is told of its board's repositories, read with the lock released (ADR 0075, D3,
        D4): its worksite's folder, out of any repository, and in it a work folder per repository, where its delegations build; else (no
        worksite, a board with no repository, a folder that cannot be made) the board's workdir, as before."""
        clones = self._boards.repositories(c.board) if c.board else []
        told = d.repositories_brief(c, clones)
        place = self._worksite.open(str(c.id), [r.id for r in clones])
        if place is None:
            return self._boards.workdir(c.board), told
        return place.home, "\n\n".join(x for x in (told, d.workplaces_brief(c, list(zip(clones, place.works, strict=True)))) if x)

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
    ) -> AssignmentTell:
        """A message to the card's handler, born with it when it has none: its role for the card, its sessions working in `cwd`
        (its board's `workdir`), and its brief, what its board says, its repositories when it has several, and its card."""
        birth = Birth(
            role=o.role,
            owner=f"card:{c.id}",
            title=f"Handler de la carte {c.id}",
            cwd=cwd,
            brief=d.briefed(c, o.brief, repositories, mother, provisional, self._files(c), self._heads(mother)),
            threshold=o.threshold,
        )
        return AssignmentTell(name=d.handler(c.id), text=text, birth=birth)

    def _heads(self, mother: CardEntry | None) -> dict[str, tuple[str, str]]:
        """What the parent card declared in her journal, repository by repository (ADR 0103); empty for a card that has none."""
        return j.declared(self._journals.of(d.owner(mother.id))) if mother else {}

    def _files(self, c: CardEntry) -> builtins.list[str]:
        """Where the files of the card's brief are, for its handler to read at their paths (ADR 0080)."""
        return [str(self._media.path(c.id, n)) for n in c.brief_files.splitlines()]

    def handler(self, card: int) -> AssignmentView | None:
        """The card's handler: the agent it owns, whatever its role, the one not archived first (ADR 0032, D3)."""
        return self._agents.owned(f"card:{card}").assignment()

    def run(self, archivable: int) -> Released:
        """The engine's pass: on each board with cards or routines, in the order of their names, the oldest cards that wait are started
        where the board has a place, each as the handler its rules give it (a refusal, the pause, leaves the card in line for the
        next pass); then each routine that is due opens its card (ADR 0041); then what is owed is told (`announce`, `stage`, `wakes`,
        `reunions`, `watch`, `targets`). `archivable`: what the archivist may be told in this pass, across the boards. A board gone or unreadable is passed
        over: its cards wait for it. Idempotent."""
        started: builtins.list[int] = []
        opened: builtins.list[int] = []
        with self._lock:
            boards = self._store.boards()
        for board in sorted({*boards, *self._boards.routined()}):
            try:
                rules, cycles = self._boards.rules(board), self._cycle_for(board)
            except DomainError:
                continue
            turns, cards = self.line(board, cycles)
            started += [id for id in turns.starts if self.start(cards[id], rules, engine("sweep"))]
            opened += self.open_due(board, rules, cycles)
            self.announce(board, engine("sweep"))
            archivable -= self.stage(board, engine("sweep"), archivable)
            self.wakes(board, engine("sweep"))
            self.reunions(board, engine("sweep"))
            self.watch(board, engine("sweep"))
            self.targets(board, engine("sweep"))
        return Released(started=started, opened=opened)

    def announce(self, board: str, caller: Caller) -> None:
        """Each card in line at a state of the board is told once, by its handler's messages, its rank and who holds the place; one
        that has been told it waits and has a place now is told it is its turn. Idempotent: the pass and a move ask it."""
        capacities, pauses = self._boards.state_capacity(board), self._boards.state_pause(board)
        with self._lock:
            live = self._store.listed(board=board)
            told = self._store.told("line", (c.id for c in live))
            aside = self._store.paused(c.id for c in live)  # told nothing: a later pass tells it once it resumes
        if not capacities and not pauses and not told:
            return
        left = {s: 0 for s, _ in told.values()}  # a state whose limit or pause was lifted still owes its cards in line their turn
        both = {**left, **capacities}
        lines = self.lines(both, pauses, live, aside, self.resumptions(c for c in live if c.state in both or c.state in pauses))
        self.deliver(announced({c.id: c for c in live}, lines, told, aside), caller)

    def stage(self, board: str, caller: Caller, archivable: int) -> int:
        """Each card that entered a state naming a stage steward is told to it once per entry (the steward is an agent the board owns,
        born on the first, in the board's workdir), and a final state that names none has the instance's archivist (ADR 0056), told at
        most `archivable` cards; how many it was told. A message, never a barrier."""
        try:
            rules, cycles = self._boards.rules(board), self._cycle_for(board)
        except DomainError:
            return 0
        with self._lock:
            live = self._store.listed(board=board)
            told = self._store.told("stage", (c.id for c in live))
            off = self._store.off(board)
            aside = self._store.paused(c.id for c in live)  # summoned by no one: it is due once the card resumes

        def entered(card: int) -> builtins.list[str]:
            with self._lock:
                return [e.text for e in self._journals.of(d.owner(card)) if e.kind == "state"]

        summons = staged(board, live, told, rules.cards.stage, self._clock(), cycles.cards.outcome, entered, rules.name, aside)
        # a post switched off is told nothing: what is due stays due (its proof is written at the telling) and is told once it is back on
        return self.deliver([s for s in summons if f"stage:{s.card.state}" not in off], caller, archivable)

    def deliver(self, summons: Sequence[Summons], caller: Caller, budget: int | None = None) -> int:
        """The summons told in the order given, each at most once: its proof is kept only when it was told, so one that could not be
        (a refusal, the pause) stays to be told by the next pass. `budget` bounds the archiving ones; how many were told."""
        spent = 0
        for s in summons:
            if s.archiving and budget is not None and spent >= budget:
                continue
            sent, told = (True, None) if not s.tell else self._told(s, caller)
            if not sent:
                continue
            held = self._holder(s, told) if told is not None and s.steward and (s.proof.kind == "stage" or s.line) else None
            with self._lock, self._store.transaction():
                if s.ask:  # the Director's question is the core's own line, written with its proof: both or neither
                    kind, text = s.ask
                    self._journals.write(j.written(s.card.id, self._clock(), caller, kind, text, 0, s.card.state))
                if s.line:  # the round made visible (ADR 0046, D6): a line of the core's, which says nothing of why the card stopped
                    k = s.proof.key or ()
                    data = {"keeper": s.proof.keeper, "try": k[1], "since": k[2]} if len(k) == 3 else {}
                    if held:
                        data["assignment"] = held[0].key
                    self._journals.write(j.written(s.card.id, self._clock(), caller, "watch", s.line, 0, s.card.state, data))
                if told is not None and s.steward and s.proof.kind == "stage":  # the relief that received the notice (card 186)
                    self._journals.write(self._staged(s, told, held))
                self._proved(s.card.id, s.proof)
            spent += s.archiving
        return spent

    def _told(self, s: Summons, caller: Caller) -> tuple[bool, Told | None]:
        """Whether the summons was told, and what the agent it went to answered (`Told`; None for any other one)."""
        if s.wake is not None:
            return s.wake(s.text, caller), None
        m = s.steward
        if m is None:
            return bool(self.tell_handler(s.card, s.text, caller)[0]), None
        told = self.tell_agent(m.board, m.name, m.title, s.text, m.o, caller, m.thread)
        return told is not None, told

    def _holder(self, s: Summons, told: Told) -> tuple[AssignmentView, int] | None:
        """The assignment of the board that holds the session a notice went to, and its rank among its post's births; None when
        none does. Read with the lock released."""
        assert s.steward is not None
        owned = self._agents.owned(f"board:{s.steward.board}")
        for a in owned.assignments:
            if a.current is not None and a.current.id == told.session:
                return a, d.relief_rank(owned.assignments, a.key)
        return None

    def _staged(self, s: Summons, told: Told, held: tuple[AssignmentView, int] | None) -> Entry:
        """The line of a notice delivered: which relief received it, how, which entry it announces; `relief` when it is held for the
        relief of an assignment at its threshold (only that makes a held notice go to the next one)."""
        assert s.steward is not None
        a, n = held or (None, 0)
        relief = bool(a and told.outcome == "held" and a.due)
        data = {"assignment": a.key if a else "", "outcome": told.outcome, "entered": s.card.state_at}
        if relief:
            data["relief"] = "1"
        text = d.staged_text(a.role_name if a and a.role_name else s.steward.o.role, n, relief)
        return j.written(s.card.id, self._clock(), engine("stage"), "staged", text, 0, s.card.state, data)

    def _proved(self, card: int, proof: Proof) -> None:
        if proof.keeper:
            self._store.set_watch(card, proof.keeper)
        self._store.set_told(card, proof.kind, proof.key)

    def _board_name(self, board: str) -> str:
        """The board's name, what the titles and the messages told to its agents say; its id when it does not read."""
        try:
            return self._boards.rules(board).name
        except DomainError:
            return board

    def wakes(self, board: str, caller: Caller) -> None:
        """Each card that entered a state that wakes someone is told to them once per entry, in the order they entered. A message,
        never a barrier; one that could not be told (the pause) is told by a later pass."""
        with self._lock:
            live = self._store.listed(board=board)
            told = self._store.told("wake", (c.id for c in live))
            aside = self._store.paused(c.id for c in live)
        self.deliver(woken(board, live, told, lambda state: self._wake(board, state), aside), caller)

    def reunions(self, board: str, caller: Caller) -> None:
        """Each parent card alive whose sub-cards have all ended is told to its handler once (ADR 0069, D7): the data and where to
        read it. A message, never a barrier; one put aside is told by a later pass, once it resumes. Idempotent: the pass and a move ask it."""
        try:
            cycles = self._cycle_for(board)
        except DomainError:
            return
        with self._lock:
            live = self._store.listed(board=board)
            told = self._store.told("children", (c.id for c in live))
            aside = self._store.paused(c.id for c in live)
        self.deliver(reunited(live, cycles.cards.outcome, told, aside), caller)

    def watch(self, board: str, caller: Caller) -> None:
        """Each card stalled or silent (ADR 0046) is told to a task steward of the board, once per stop or silence. A card finished or archived frees its
        place, the guard switched off or not: switched off (`card_off`), it tells nothing and judges nothing, what is due is told once it
        is back on. A message, never a barrier; one that could not be told (the pause) is told by a later pass."""
        try:
            rules, cycles = self._boards.rules(board), self._cycle_for(board)
        except DomainError:
            return
        if (o := rules.cards.watch()) is None:
            return
        with self._lock:
            off = "watch" in self._store.off(board)
            kept = self._store.watched(board)
            ending = self._store.watch_ended(board, (s.id for s in cycles.cards.states if s.end))  # by the ledger, not by the page's 500
            self._store.clear_watch(ending)
        if off:
            return
        candidates = self._stalled(board, cycles)
        now = self._clock()  # read once: what is due and what is told are judged on the same instant
        stalled = [(c, since, silent, waits_for, waits_on) for c, since, at, silent, waits_for, waits_on in candidates if at <= now]
        with self._lock:
            told = self._store.told("watch", (c.id for c, *_ in stalled))
        kept = {id: w for id, w in kept.items() if id not in ending}
        kinds = {c.id: q for c, *_ in stalled if (q := cycles.cards.question(Facts(type=c.type)))}
        self.deliver(watched(board, stalled, told, kept, o, now, kinds, self._board_name(board)), caller)
        self._ended(board, caller)

    def _ended(self, board: str, caller: Caller) -> None:
        """The rotation of each task steward that no longer keeps a card ended (card 117): its assignment archived and a line `rotation`
        in the board's journal. One that works is kept, a later pass at rest archives it."""
        with self._lock:
            keeping = set(self._store.watched(board).values())
        owned = self._agents.owned_by([f"board:{board}"]).get(f"board:{board}")
        names = {a.name for a in (owned.assignments if owned else []) if post_of(a.thread) == "watch" and not a.archived}
        for name in sorted(names - keeping):
            try:
                self._boards.end_rotation(board, name, caller)
            except DomainError:
                continue

    def targets(self, board: str, caller: Caller) -> None:
        """Each live card over a target of its board (ADR 0078) is told to the Board Steward once per figure and entry: the data and where
        to read it. Nothing is read on a board without targets, and a card put aside is judged by a later pass, once it resumes. A board
        with no steward keeps the proof and tells no one. A message, never a barrier; one that could not be told (the pause) is told by a later pass."""
        try:
            rules, cycles = self._boards.rules(board), self._cycle_for(board)
        except DomainError:
            return
        if not cycles.cards.targets:
            return
        ends = [s.id for s in cycles.cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
            aside = self._store.paused(c.id for c in live)
            told = {kind: self._store.told(kind, (c.id for c in live)) for kind in TARGET_PROOF.values()}
        found = self._gaps([c for c in live if c.id not in aside], cycles)

        def wake(text: str, caller: Caller) -> bool:
            try:
                self._boards.tell(board, text, caller)
            except DomainError:
                return False
            return True

        self.deliver(targeted(board, found, told, wake if rules.steward else None), caller)

    def tell_agent(self, board: str, name: str, title: str, text: str, o: Posting, caller: Caller, thread: str = "") -> Told | None:
        """`text` told to the agent `name` the board owns, born at its first message as `o` says (its role, its brief, its threshold),
        in the board's workdir, and relieved at its threshold (ADR 0042, D5) by the board's pass; what it answered, None when it was
        refused (the pause)."""
        birth = Birth(
            role=o.role,
            owner=f"board:{board}",
            title=clipped_title(title),
            cwd=self._boards.workdir(board),
            brief=o.brief,
            threshold=o.threshold,
            relief=True,
            thread=thread,
        )
        try:
            return self._agents.tell(AssignmentTell(name=name, text=text, birth=birth), caller)
        except DomainError:
            return None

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
        if route.kind == "post" and (o := self._stage_of(c, route)) is not None:
            born = self._tell_stage(c, route, o, text, caller)
            return (born.outcome, born.why) if born else ("", "")
        return self.tell_handler(c, text, caller)

    def _stage_of(self, c: CardEntry, route: d.Route) -> Posting | None:
        """How the board posts the steward of the state `route` names, None when it no longer does."""
        try:
            return self._boards.rules(c.board).cards.stage(route.state)
        except DomainError:
            return None

    def tell_post(self, c: CardEntry, route: d.Route, text: str, caller: Caller) -> Told | None:
        """`text` told to the stage steward of the post `route` names, whoever holds it: born at this message when it has none, even
        switched off. What it answered; None when the post no longer names a steward, or the steward was refused (the pause)."""
        o = self._stage_of(c, route)
        return self._tell_stage(c, route, o, text, caller) if o is not None else None

    def _tell_stage(self, c: CardEntry, route: d.Route, o: Posting, text: str, caller: Caller) -> Told | None:
        m = d.stage_steward(c.board, route.state, o, self._board_name(c.board))
        return self.tell_agent(m.board, m.name, m.title, text, m.o, caller, m.thread)

    def hold(self, c: CardEntry, text: str) -> bool:
        """`text` kept for the handler of a card put aside, to be told when it resumes; False: the card is not (or no more) aside."""
        with self._lock:
            if c.id not in self._store.paused([c.id]):
                return False
        with self._lock, self._store.transaction():
            return self._store.hold(c.id, text) if text else True
