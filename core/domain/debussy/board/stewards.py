"""stewards: what watches a board, and what Board does for it (card 410; ADR 0065 amended). `BoardStewards` is what `Boards.stewards` is:

    on_board(key)                         each steward the board declares, its assignments, the cards told and to tell, the next due
    relieve(key, post, why, name, caller)    a steward relieved now by the Director: a new one takes its post, told the cards it kept
    switch(key, post, on, caller)         a steward's post switched on or off on this machine, and what watches the board as it is now

The two passes are private to the brick (T2 and T3): each card that entered a state naming a stage steward is told to it once per entry, a
final state that names none has the instance's archivist (ADR 0056), and an answer to a question one asked is told to its post (`StagePass`);
each card stalled or silent is told to a task steward of the board, which keeps it until it ends, and each card over a target to the Board
Steward (`TaskPass`). `Boards` runs them by `sweep`, `entered_state` and `tell_post`; the proof of each telling is in `board_told`, who keeps
which card in `board_watch`. What is told and to whom is due is `notices.py`'s, pure.

The steward is an agent the board owns, born at its first message in the board's workdir, relieved at its threshold by the pass. A message,
never a barrier: one the pause refused stays to be told by the next pass. The proof and the line `staged` of the card's journal are written in
one transaction, once the steward was told."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth, Told
from debussy.board.handover import Handover, relief_count
from debussy.board.journal import BoardJournal
from debussy.board.model import post_of, steward_name
from debussy.board.notices import (
    ARCHIVED_PER_PASS,
    Notice,
    Posting,
    Steward,
    Task,
    due,
    entry,
    noticed,
    staged_text,
    targeted,
    title_of,
    watched,
)
from debussy.board.reading import Reading
from debussy.board.reliefs import (
    HANDLED,
    LINE_MAX,
    Staged,
    at_work,
    awaits_director,
    relief_rank,
    relief_text,
    reliefs,
    signalled,
    staged,
    steward_status,
    task_outcome,
)
from debussy.board.store import BoardStore
from debussy.board.views import Handled, Keeper, Relief, StewardCard, Stewards, StewardState, WatchedCard
from debussy.card import TARGET_PROOF, Cards, stop_told
from debussy.cycle import Facts, Gap
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller, engine, is_director
from debussy.kernel.clock import shifted
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.text import clipped_title

__all__ = ["ARCHIVED_PER_PASS", "BoardStewards", "StagePass", "TaskPass"]


def owner(card: int) -> str:
    """The owner a card is to its journal, `card:<n>` (Card's word: the journal is the module's, Board writes its lines too)."""
    return f"card:{card}"


def holder(agents: Assignments, board: str, told: Told) -> tuple[AssignmentView, int] | None:
    """The assignment of the board that holds the session a notice went to, and its rank among its post's births; None when none does."""
    owned = agents.owned_by([f"board:{board}"])[f"board:{board}"]
    for a in owned.assignments:
        if a.current is not None and a.current.id == told.session:
            return a, relief_rank(owned.assignments, a.key)
    return None


class StagePass:
    """Board's stage stewards: told the cards that enter their state, and the answers to what they asked."""

    def __init__(
        self,
        reading: Reading,
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        journals: Journal,
        clock: Callable[[], str],
        *,
        refused: Callable[[], None],
    ):
        """`refused`: a notice did not go, the pass that told it is not settled (`Boards.sweep`)."""
        self._reading, self._lock, self._store = reading, lock, store
        self._agents, self._journals, self._clock, self._refused = agents, journals, clock, refused

    def stage(self, board: str, caller: Caller, archivable: int) -> int:
        """Each card that entered a state naming a stage steward is told to it once per entry (born on the first), and a final state that names
        none has the instance's archivist, told at most `archivable` cards; how many it was told. A post switched off is told nothing: what is
        due stays due (its proof is written at the telling) and is told once it is back on. Nothing when Board has no cards, and nothing
        read on a board whose states name no stage steward and have no archivist."""
        cards = self._reading.cards()
        if cards is None:
            return 0
        try:
            rules, cycles = self._reading.rules(board), self._reading.cycles(board)
        except DomainError:
            return 0
        if not any(m.state for m in rules.cards._stewards()):  # `rules.cards.stage` is None for every state: none is due
            return 0
        with self._lock:
            off, told = self._store.posts_off(board), self._store.told(board, "stage")
        seen = cards.reads.signals(board)
        waiting = [(c, o) for c, o in due(seen.cards, told, rules.cards.stage, self._clock(), seen.aside) if f"stage:{c.state}" not in off]
        needed = [c.id for c, o in waiting if not o.archiving]
        came = cards.reads.signals(board, entered=needed).entered if needed else {}
        notices = noticed(waiting, seen.cards, came, cycles.cards.outcome, self._counted(board, cards, waiting))
        return self._deliver(board, rules.name, notices, caller, archivable)

    def _counted(self, board: str, cards: Cards, waiting: Sequence[tuple[Any, Posting]]) -> dict[str, int]:
        """By state, the cards the engine counts for the steward alive of a state with a relief count that has a notice waiting; no entry for a
        state whose steward is not alive (it is born at its first notice)."""
        states = {c.state for c, o in waiting if o.relieve_after and not o.archiving}
        if not states:
            return {}
        owned = self._agents.owned_by([f"board:{board}"])[f"board:{board}"]
        alive = {a.thread: a for a in owned.assignments if a.current and not a.archived}
        return {s: relief_count(cards, board, s, alive[f"stage:{s}"]) for s in states if f"stage:{s}" in alive}

    def _deliver(self, board: str, named: str, notices: Sequence[Notice], caller: Caller, budget: int) -> int:
        """The notices told in the order given, each at most once: its proof is kept only when it was told. `budget` bounds the archiving ones."""
        spent = 0
        for n in notices:
            if n.archiving and spent >= budget:
                continue
            told = self._tell(board, named, n.state, n.steward, n.text, caller)
            if told is None:
                self._refused()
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
            o = self._reading.rules(board).cards.stage(state)
            named = self._reading.rules(board).name
        except DomainError:
            return None
        return self._tell(board, named, state, o, text, caller) if o is not None else None

    def _tell(self, board: str, named: str, state: str, o: Posting, text: str, caller: Caller) -> Told | None:
        birth = Birth(
            role=o.role,
            owner=f"board:{board}",
            title=clipped_title(title_of(o, state, named or board)),
            cwd=self._reading.workdir(board),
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
        return holder(self._agents, board, told)

    def _line(self, n: Notice, told: Told, held: tuple[AssignmentView, int] | None) -> Entry:
        """The line of a notice delivered, on the card's journal: which relief received it, how, which entry it announces; `relief` when it is held
        for the relief of an assignment at its threshold (only that makes a held notice go to the next one)."""
        a, rank = held or (None, 0)
        relief = bool(a and told.outcome == "held" and (a.due or (a.current and a.current.leaving)))
        data = {"assignment": a.key if a else "", "outcome": told.outcome, "entered": n.card.state_at}
        if relief:
            data["relief"] = "1"
        text = staged_text(a.role_name if a and a.role_name else n.steward.role, rank, relief)
        return Entry(f"card:{n.card.id}", self._clock(), engine("stage"), "staged", text, data=data, state=n.card.state)


class TaskPass:
    """Board's task stewards and its figures over their targets: each card stalled or silent told to a task steward, once per stop; each card over a
    target told to the Board Steward, once per figure and entry."""

    def __init__(
        self,
        reading: Reading,
        journal: BoardJournal,
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        journals: Journal,
        clock: Callable[[], str],
        *,
        steward: Callable[[str, str, Caller], object],
        refused: Callable[[], None],
        paused: Callable[[], bool],
    ):
        """`paused`: whether Debussy is paused; `steward`: a message to the board's Board Steward (`Boards.tell`); `refused`:
        a message did not go, the pass that told it is not settled."""
        self._reading, self._journal, self._lock, self._store = reading, journal, lock, store
        self._agents, self._journals, self._clock = agents, journals, clock
        self._steward, self._refused, self._paused = steward, refused, paused

    def watch(self, board: str, caller: Caller) -> None:
        """Each card stalled or silent (ADR 0046) is told to a task steward of the board, once per stop or silence. A card finished or archived
        frees its place, the guard switched off or Debussy paused or not: off or paused, it tells nothing, asks nothing and judges nothing, what
        is due is told once it is back on (after a pause of Debussy, which the ledger does not say, within 30 s: `Settled`).
        A message, never a barrier; one that could not be told (the pause) is told by a later pass. Nothing when Board has no cards."""
        cards = self._reading.cards()
        if cards is None:
            return
        try:
            rules, cycles = self._reading.rules(board), self._reading.cycles(board)
        except DomainError:
            return
        if (o := rules.cards.watch()) is None:
            return
        with self._lock:
            off, kept = "watch" in self._store.posts_off(board), self._store.watchers(board)
        seen = cards.reads.signals(board, stops=not off)
        ends = {s.id for s in cycles.cards.states if s.end}
        alive = {c.id for c in seen.cards if c.state not in ends}
        with self._lock:
            self._store.clear_watch(ending := [id for id in kept if id not in alive])  # by the ledger, not by the page's 500
        if off:
            return
        if self._paused():
            self._ended(board, caller)
            return
        now = self._clock()  # read once: what is due and what is told are judged on the same instant
        by_id = {c.id: c for c in seen.cards}
        stalled = [(by_id[s.card], s.since, s.silent, s.waits_for, s.waits_on) for s in seen.stops if s.at <= now and s.card in by_id]
        with self._lock:
            told = self._store.told(board, "watch", (c.id for c, *_ in stalled))
        kept = {id: w for id, w in kept.items() if id not in ending}
        kinds = {c.id: q for c, *_ in stalled if (q := cycles.cards.question(Facts(type=c.type)))}
        # the last word on each stop: the call (`watch`), a questionnaire's answer (`reply`), the question or the Director's answer
        said = self._journals.last([owner(id) for id in told], {"watch", "reply", *(k for q in kinds.values() for k in q)})
        last = {c.id: line for c, *_ in stalled if (line := said.get(owner(c.id)))}
        asked = {id: q[0] for id, q in kinds.items()}
        self._deliver(board, watched(board, stalled, told, kept, o, now, asked, rules.name, last), caller)
        self._ended(board, caller)

    def _ended(self, board: str, caller: Caller) -> None:
        """The rotation of each task steward that no longer keeps a card ended (card 117): its assignment archived and a line `rotation` in the
        board's journal. One that works is kept, a later pass at rest archives it."""
        with self._lock:
            keeping = set(self._store.watchers(board).values())
        owned = self._agents.owned_by([f"board:{board}"], archived=False).get(f"board:{board}")
        names = {a.name for a in (owned.assignments if owned else []) if post_of(a.thread) == "watch"}
        for name in sorted(names - keeping):
            try:
                self._end_rotation(board, name, caller)
            except DomainError:
                continue

    def _end_rotation(self, key: str, name: str, caller: Caller) -> None:
        """The rotation of the steward `name` of the board ended: its live assignment archived at rest (`Assignments.archive`: refused
        with WORKING while it works, nothing written then), then the line `rotation` in the board's journal, its name in `data.keeper`."""
        with self._lock:
            board = self._reading.need(key).id
        owned = self._agents.owned_by([f"board:{board}"]).get(f"board:{board}")
        live = [a for a in (owned.assignments if owned else []) if a.name == name and not a.archived]
        for a in live:
            self._agents.archive(a.key, caller, "rotation finie")
        with self._lock, self._store.transaction():
            self._journal.write(board, caller, "rotation", f"{name} : rotation finie", {"keeper": name})

    def targets(self, board: str, caller: Caller) -> None:
        """Each live card over a target of its board (ADR 0078) is told to the Board Steward once per figure and entry: the data and where to read
        it. Nothing is read on a board without targets, and a card put aside is judged by a later pass, once it resumes. A board with no steward
        keeps the proof and tells no one. A message, never a barrier; one that could not be told (the pause) is told by a later pass."""
        cards = self._reading.cards()
        if cards is None:
            return
        try:
            rules, cycles = self._reading.rules(board), self._reading.cycles(board)
        except DomainError:
            return
        if not cycles.cards.targets:
            return
        seen = cards.reads.signals(board, gaps=True)
        by_id = {c.id: c for c in seen.cards}
        found: dict[int, list[Gap]] = {}
        for g in seen.gaps:
            found.setdefault(g.card, []).append(Gap(g.measure, g.state, g.value, g.target))
        with self._lock:
            told: dict[str, dict[int, tuple[str, ...]]] = {kind: self._store.told(board, kind) for kind in TARGET_PROOF.values()}
        self._deliver(board, targeted(board, [(by_id[c], gaps) for c, gaps in found.items()], told, bool(rules.steward)), caller)

    def _deliver(self, board: str, tasks: Sequence[Task], caller: Caller) -> None:
        """The tasks told in the order given, each at most once: its proof is kept only when it was told, so one that could not be (a refusal, the
        pause) stays to be told by the next pass. The proof, the lines the core writes and who keeps the card are written in one transaction."""
        for t in tasks:
            told: Told | None = None
            if not t.tell:
                sent = True
            elif t.steward is None:
                sent = self._said(board, t.text, caller)
            else:
                told = self._tell(board, t.steward, t.text, caller)
                sent = told is not None
            if not sent:
                self._refused()
                continue
            held = holder(self._agents, board, told) if told is not None and t.line else None
            with self._lock, self._store.transaction():
                if t.ask:  # the Director's question is the core's own line, written with its proof: both or neither
                    kind, text = t.ask
                    self._journals.write(Entry(f"card:{t.card.id}", self._clock(), caller, kind, text, state=t.card.state))
                if t.line:  # the round made visible (ADR 0046, D6): a line of the core's, which says nothing of why the card stopped
                    data = {"keeper": t.keeper, "try": t.key[1], "since": t.key[2]} if len(t.key) == 3 else {}
                    if held:
                        data["assignment"] = held[0].key
                    self._journals.write(Entry(f"card:{t.card.id}", self._clock(), caller, "watch", t.line, data=data, state=t.card.state))
                if t.keeper:
                    self._store.set_watch(board, t.card.id, t.keeper)
                self._store.set_told(board, t.card.id, t.kind, t.key)

    def _said(self, board: str, text: str, caller: Caller) -> bool:
        """`text` told to the Board Steward; whether it was (a refusal, the pause, is not)."""
        try:
            self._steward(board, text, caller)
        except DomainError:
            return False
        return True

    def _tell(self, board: str, s: Steward, text: str, caller: Caller) -> Told | None:
        """`text` told to the task steward `s`, born at its first message as its post says, in the board's workdir, and relieved at its threshold
        (ADR 0042, D5) by the pass; what it answered, None when it was refused (the pause)."""
        birth = Birth(
            role=s.o.role,
            owner=f"board:{board}",
            title=clipped_title(s.title),
            cwd=self._reading.workdir(board),
            brief=s.o.brief,
            threshold=s.o.threshold,
            relief=True,
            thread=s.thread,
        )
        try:
            return self._agents.tell(AssignmentTell(name=s.name, text=text, birth=birth), caller)
        except DomainError:
            return None


class BoardStewards:
    """What watches a board (card 56, moved from Card by card 410, T4), read, relieved or switched by the Director. It reads the cards by
    `BoardReads.signals`, once, and the rest by Board's own tables and the journal of each card, which Board writes."""

    def __init__(
        self,
        reading: Reading,
        handover: Handover,
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        journals: Journal,
        clock: Callable[[], str],
    ):
        self._reading, self._handover, self._lock, self._store = reading, handover, lock, store
        self._agents, self._journals, self._clock = agents, journals, clock

    def on_board(self, key: str) -> Stewards:
        """What watches a board (card 56; Board's since card 410, T4): each steward it declares, the guard's task stewards (`watch`) then each state's
        stage steward (`stage:<state>`, the archivist's among them), its post read without drawing, its assignments, the cards told and to tell,
        and the next due; the guard's figure besides, each card once: the stops due and not told yet (`unsaid`), and what it has to do with
        (`stopped`). Reading births no assignment and draws no agent. Only a board with a `[watch]` reads its cards' activity.
        Empty (but `at_work`) when the board declares none."""
        board = self._reading.need_read(key).id
        rules, cycles = self._reading.rules(board), self._reading.cycles(board)
        declared = rules.cards._stewards()
        guarded = cycles.cards.watched
        cards = self._reading.cards()
        seen = cards.reads.signals(board, stops=guarded, archived=any(m.state for m in declared)) if cards is not None else None
        every = seen.cards if seen else []
        live = [c for c in every if not c.archived]
        busy = self._agents.owned_by([f"board:{board}", *(owner(c.id) for c in live)], working=True)
        working = at_work([a for o in busy.values() for a in o.assignments])
        if not declared:
            return Stewards(board=board, at_work=working)
        theirs: dict[str, list[AssignmentView]] = {}
        for a in self._agents.owned_by([f"board:{board}"])[f"board:{board}"].assignments:  # its stewards' history
            if (post := post_of(a.thread)) is not None:
                theirs.setdefault(post, []).append(a)
        hold = self._reading.holding(board)
        off = hold.off
        ends = {s.id for s in cycles.cards.states if s.end}
        unfinished = [c for c in live if c.state not in ends] if guarded else []
        by_id = {c.id: c for c in every}
        stops = [s for s in seen.stops if s.card in by_id] if seen and guarded else []
        tries = next((m.tries for m in declared if not m.state), 0)
        asking = set(seen.asking) if seen else set()
        kept = dict(hold.kept) if guarded else {}
        watch_told = {c: k for c, k in hold.stopped.items() if c in {c.id for c in unfinished} | {s.card for s in stops}}
        stage_keys = {c.id: hold.staged[c.id] for c in every if c.id in hold.staged}
        lines = self._journals.last([owner(c.id) for c in unfinished if c.id in kept], ("watch",)) if kept else {}
        signals = self._journals.last([owner(c.id) for c in live], ("watch",)) if guarded else {}
        moves = self._journals.of_each([owner(c) for c in stage_keys], ("state",))
        ended = self._journals.of_each([f"board:{board}"], ("rotation",))[f"board:{board}"]
        rotations = {e.data["keeper"]: e.at for e in ended if "keeper" in e.data}  # the last wins: lines come in order
        keeping: dict[str, list[WatchedCard]] = {}
        for c in sorted((c for c in unfinished if c.id in kept), key=lambda c: c.id):
            said, line = watch_told.get(c.id, ()), lines.get(owner(c.id))
            keeping.setdefault(kept[c.id], []).append(
                WatchedCard(
                    id=c.id,
                    title=c.title,
                    state=c.state,
                    since=said[-1] if said else "",
                    told_at=line.at if line else "",
                    n=int(said[1]) if len(said) == 3 and said[0] == c.state_at else (1 if said else 0),
                    tries=tries,
                    asks=c.id in asking,
                )
            )
        current = {s.card: s.since for s in stops}
        now = self._clock()  # what is due is judged as the pass judges it (`TaskPass.watch`): its instant passed
        keeps = {w.id for ws in keeping.values() for w in ws if not w.asks}
        known = self._agents.agent_names({m.post.agent for m in declared})
        out = []
        for m in declared:
            key = f"stage:{m.state}" if m.state else "watch"
            if m.state:
                told = [
                    (c, c.state_at, shifted(c.state_at, m.after * 60), stage_keys.get(c.id) == (c.state, c.state_at))
                    for c in live
                    if c.state == m.state
                ]
                found = [StewardCard(card=c.id, title=c.title, since=since, at=at, told=t) for c, since, at, t in told]
            else:
                found = [
                    StewardCard(
                        card=s.card,
                        title=by_id[s.card].title,
                        since=s.since,
                        at=s.at,
                        told=stop_told(watch_told.get(s.card), s.since),
                        kept_by=kept.get(s.card, ""),
                    )
                    for s in stops
                ]
            found.sort(key=lambda x: (not x.told, x.since if x.told else x.at, x.card))
            handled: list[Handled] = []
            held: tuple[list[Relief], int] = ([], 0)
            if m.state:
                held = self._reliefs(
                    m, theirs.get(key, []), {c.id: c.title for c in every}, stage_keys, moves, [s.id for s in cycles.cards.states]
                )
            else:
                for c in live:
                    if (line := signals.get(owner(c.id))) is None:
                        continue
                    keeper, n, stop = signalled(line)
                    outcome = task_outcome(stop, current.get(c.id), c.id in asking)
                    handled.append(Handled(card=c.id, title=c.title, at=line.at, outcome=outcome, keeper=keeper, n=n, since=stop))
            handled.sort(key=lambda h: (h.at, h.card), reverse=True)
            agents = theirs.get(key, [])
            due_card = next((x for x in found if not x.told), None)
            suspended = key in off
            unsaid = [] if m.state else sorted({x.card for x in found if not x.told and x.at <= now and x.card not in asking})
            out.append(
                StewardState(
                    id=key,
                    kind="stage" if m.state else "task",
                    state=m.state,
                    post=m.post.named(known),
                    brief=m.brief,
                    after=m.after,
                    archiving=m.archiving,
                    stalled=m.stalled,
                    pool=m.pool,
                    agents=agents,
                    status="off" if suspended else steward_status(agents),
                    off_since=off.get(key, ""),
                    awaits=awaits_director(next((a.current for a in agents if a.current), None)),
                    in_charge=sum(x.told for x in found),
                    cost_usd=round(sum(a.cost_usd for a in agents), 4),
                    held=sum(not x.told for x in found) if suspended else 0,
                    keepers=self._keepers(agents, keeping if not m.state else {}, rotations if not m.state else {}),
                    cards=found,
                    unsaid=unsaid,
                    stopped=0 if m.state else len(keeps | set(unsaid)),
                    next_card=due_card.card if due_card else 0,
                    next_at=due_card.at if due_card else "",
                    handled=handled[:HANDLED],
                    reliefs=held[0] if m.state else [],
                    reliefs_out=held[1] if m.state else 0,
                )
            )
        return Stewards(board=board, stewards=out, at_work=working)

    def relieve(self, key: str, post: str, why: str, name: str = "", caller: Caller = DIRECTOR) -> Told:
        """A steward relieved by the Director (card 80, ADR 0042, D5): `post` (`watch`, `stage:<state>`), the task steward `name` (the first
        by default; a stage steward has one), passes the hand to a new one as the board's file gives it now, told the data of the cards it
        kept (`relief_text`) and why, which its former session is archived with. The Director's alone, a reason required (`why`, `LINE_MAX` at most). Refused
        while its post is switched off (`OFF`: switch it on first) or while it, or a session below it, works (`WORKING`); not found when
        the post is unknown or no steward of it is born."""
        if not is_director(caller):
            raise refused("DIRECTOR_ONLY", "seul le Directeur relève un steward")
        b, reason = self._reading.need_read(key), why.strip()
        if not reason:
            raise invalid("WHY", "une relève se motive : dis pourquoi")
        if len(reason) > LINE_MAX:
            raise invalid("TEXT", f"une raison de relève : {LINE_MAX} caractères au plus")
        found = next((m for m in self.on_board(b.id).stewards if m.id == post), None)
        if found is None:
            raise not_found("STEWARD", f"le board n'a pas de steward {post!r}")
        if found.status == "off":
            raise refused("OFF", f"le steward {post} est éteint : rallume-le d'abord")
        alive = [a for a in found.agents if not a.archived]
        keeper = next((a for a in reversed(alive) if not name or a.name == name), None)
        if keeper is None:
            raise not_found("STEWARD", f"le steward {name or post} n'est pas né" if not name else f"le board n'a pas de steward {name!r}")
        if post == "watch":
            keepers = {k.name: k.cards for k in found.keepers}
            cards = [(c.id, c.title, c.state, c.since, c.n, c.tries) for c in keepers.get(keeper.name, [])]
        else:
            cards = [(c.card, c.title, found.state, c.since, 0, 0) for c in found.cards if c.told]
        return self._handover.relieve_named(
            b.id, keeper.name, reason, relief_text(b.id, keeper.name, cards, self._reading.rules(b.id).name), caller
        )

    def switch(self, key: str, post: str, on: bool, caller: Caller = DIRECTOR) -> Stewards:
        """A steward's post (`watch`: all the guard's task stewards, `stage:<state>`: a state's stage steward, the archivist's among them)
        switched on or off on this machine, and what watches the board as it is now: off, the pass tells it nothing, a session at work goes
        on, and what is due is told once it is back on. The post is one the board's rules declare. The board's file is not touched; no journal
        keeps it."""
        b = self._reading.need_read(key)
        if post not in {f"stage:{m.state}" if m.state else "watch" for m in self._reading.rules(b.id).cards._stewards()}:
            raise not_found("STEWARD", f"le board n'a pas de steward {post!r}")
        with self._lock, self._store.transaction():
            self._store.set_post_off(b.id, post, None if on else self._clock())
        return self.on_board(b.id)

    def _reliefs(
        self,
        m: Any,
        agents: Sequence[AssignmentView],
        titles: Mapping[int, str],
        keys: Mapping[int, tuple[str, ...]],
        moves: Mapping[str, list[Entry]],
        states: Sequence[str],
    ) -> tuple[list[Relief], int]:
        """The reliefs of the stage steward `m` with their cards (`reliefs`), from the last `HANDLED` lines `staged` of the state and, for the
        cards told before the lines, the entries of `board_told`."""
        lines, _ = self._journals.lines(owners=[owner(c) for c in titles], kinds=("staged",), state=m.state, limit=HANDLED)
        notices = []
        for e in lines:
            who, _, entered, relief = staged(e)
            notices.append(Staged(int(e.owner.partition(":")[2]), e.at, who, entered, relief))
        told = {(n.card, n.entered) for n in notices}
        old = sorted(
            (
                Staged(c, shifted(k[1], m.after * 60), "", k[1])
                for c, k in keys.items()
                if c in titles and len(k) == 2 and k[0] == m.state and (c, k[1]) not in told
            ),
            key=lambda n: (n.at, n.card),
        )[-HANDLED:]
        seen = {c: [(e.at, e.text) for e in moves[owner(c)]] for c in titles if owner(c) in moves}
        shown, out = reliefs(agents, notices, seen, states, m.state, old)
        return [
            Relief(
                assignment=h.assignment,
                n=h.n,
                born_at=h.born_at,
                ended_at=h.ended_at,
                live=h.live,
                cards=[
                    Handled(
                        card=s.card,
                        title=titles[s.card],
                        at=s.at,
                        outcome=s.outcome,
                        to=s.to,
                        way=s.way,
                        came_from=s.came_from,
                        passed_to=s.passed_to,
                    )
                    for s in h.spells
                    if s.card in titles
                ],
            )
            for h in shown
        ], out

    def _keepers(
        self, agents: Sequence[AssignmentView], cards: Mapping[str, list[WatchedCard]], rotations: Mapping[str, str]
    ) -> list[Keeper]:
        """A line per steward of a post that has a live assignment or a card kept: the assignments of its current rotation sharing a name
        (a relief keeps its name and its rotation), by name, each with its current session, what they cost together, what it said last
        and the card it was told of last. A rotation ends with a line `rotation` (`rotations`: the last, by name): what is born before
        it is the past's. The newest assignment speaks (`agents`, newest first)."""
        by_name: dict[str, list[AssignmentView]] = {}
        for a in agents:
            if a.born_at >= rotations.get(a.name, ""):
                by_name.setdefault(a.name, []).append(a)
        out = []
        for name in sorted(by_name.keys() | cards.keys()):
            mine = by_name.get(name, [])
            if not cards.get(name) and all(a.archived for a in mine):
                continue
            current = next((a.current for a in mine if a.current is not None), None)
            told = cards.get(name, [])
            out.append(
                Keeper(
                    name=name,
                    session=current.id if current else "",
                    status=current.status if current else "",
                    cost_usd=round(sum(a.cost_usd for a in mine), 4),
                    last_said=self._agents.last_said(mine[0].key) if mine else "",
                    last_card=max(told, key=lambda x: (x.told_at, x.id)).id if told else 0,
                    cards=told,
                )
            )
        return out
