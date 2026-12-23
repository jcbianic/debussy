"""stewards: what Board does for its stewards (card 410, T2 and T3; ADR 0065 amended): each card that entered a state naming a stage steward is
told to it once per entry, a final state that names none has the instance's archivist (ADR 0056), and an answer to a question one asked is told
to its post (`StagePass`); each card stalled or silent is told to a task steward of the board, which keeps it until it ends, and each card over a
target to the Board Steward (`TaskPass`).
Internal to Board: `Boards` says it by `sweep`, `entered_state` and `tell_post`, and holds the proof of each telling in `board_told`, who keeps
which card in `board_watch`. What is told and to whom is due is `notices.py`'s, pure.

The steward is an agent the board owns, born at its first message in the board's workdir, relieved at its threshold by the pass. A message,
never a barrier: one the pause refused stays to be told by the next pass. The proof and the line `staged` of the card's journal are written in
one transaction, once the steward was told."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth, Told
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
from debussy.board.reliefs import (
    HANDLED,
    Staged,
    at_work,
    awaits_director,
    relief_rank,
    reliefs,
    signalled,
    staged,
    steward_status,
    task_outcome,
)
from debussy.board.rules import Rules
from debussy.board.store import BoardStore
from debussy.board.views import Handled, Holding, Keeper, Relief, StewardCard, Stewards, StewardState, WatchedCard
from debussy.card import TARGET_PROOF, Cards, stop_told
from debussy.cycle import Cycles, Facts, Gap
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, engine
from debussy.kernel.clock import shifted
from debussy.kernel.errors import DomainError
from debussy.kernel.text import clipped_title

__all__ = ["ARCHIVED_PER_PASS", "StagePass", "StewardsRead", "TaskPass"]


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


def relief_count(cards: Cards, board: str, state: str, a: AssignmentView) -> int:
    """The cards that entered `state` of `board` since the birth of `a`, its stage steward: the count its relief reads (`steward_relieve_after`)
    and its notices say. The only place that reads it."""
    return cards.entered(board, state, a.born_at)


class StagePass:
    """Board's stage stewards: told the cards that enter their state, and the answers to what they asked."""

    def __init__(
        self,
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        journals: Journal,
        clock: Callable[[], str],
        rules: Callable[[str], Rules],
        cycles: Callable[[str], Cycles],
        workdir: Callable[[str], str],
        cards: Callable[[], Cards | None],
        refused: Callable[[], None],
    ):
        """`refused`: a notice did not go, the pass that told it is not settled (`Boards.sweep`)."""
        self._lock, self._store, self._agents, self._journals, self._clock = lock, store, agents, journals, clock
        self._rules, self._cycles, self._workdir, self._cards, self._refused = rules, cycles, workdir, cards, refused

    def stage(self, board: str, caller: Caller, archivable: int) -> int:
        """Each card that entered a state naming a stage steward is told to it once per entry (born on the first), and a final state that names
        none has the instance's archivist, told at most `archivable` cards; how many it was told. A post switched off is told nothing: what is
        due stays due (its proof is written at the telling) and is told once it is back on. Nothing when Board has no cards, and nothing
        read on a board whose states name no stage steward and have no archivist."""
        cards = self._cards()
        if cards is None:
            return 0
        try:
            rules, cycles = self._rules(board), self._cycles(board)
        except DomainError:
            return 0
        if not any(m.state for m in rules.cards.stewards()):  # `rules.cards.stage` is None for every state: none is due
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
            o = self._rules(board).cards.stage(state)
            named = self._rules(board).name
        except DomainError:
            return None
        return self._tell(board, named, state, o, text, caller) if o is not None else None

    def _tell(self, board: str, named: str, state: str, o: Posting, text: str, caller: Caller) -> Told | None:
        birth = Birth(
            role=o.role,
            owner=f"board:{board}",
            title=clipped_title(title_of(o, state, named or board)),
            cwd=self._workdir(board),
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
        relief = bool(a and told.outcome == "held" and a.due)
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
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        journals: Journal,
        clock: Callable[[], str],
        rules: Callable[[str], Rules],
        cycles: Callable[[str], Cycles],
        workdir: Callable[[str], str],
        cards: Callable[[], Cards | None],
        steward: Callable[[str, str, Caller], object],
        end_rotation: Callable[[str, str, Caller], None],
        refused: Callable[[], None],
        paused: Callable[[], bool],
    ):
        """`paused`: whether Debussy is paused; `steward`: a message to the board's Board Steward (`Boards.tell`); `end_rotation`: a task steward's rotation ended (`Boards._end_rotation`);
        `refused`: a message did not go, the pass that told it is not settled."""
        self._lock, self._store, self._agents, self._journals, self._clock = lock, store, agents, journals, clock
        self._rules, self._cycles, self._workdir, self._cards = rules, cycles, workdir, cards
        self._steward, self._end_rotation, self._refused, self._paused = steward, end_rotation, refused, paused

    def watch(self, board: str, caller: Caller) -> None:
        """Each card stalled or silent (ADR 0046) is told to a task steward of the board, once per stop or silence. A card finished or archived
        frees its place, the guard switched off or Debussy paused or not: off or paused, it tells nothing, asks nothing and judges nothing, what
        is due is told once it is back on.
        A message, never a barrier; one that could not be told (the pause) is told by a later pass. Nothing when Board has no cards."""
        cards = self._cards()
        if cards is None:
            return
        try:
            rules, cycles = self._rules(board), self._cycles(board)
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
            self._refused()  # the pause is not in the ledger: the pass is not settled, the first one once it resumes judges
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

    def targets(self, board: str, caller: Caller) -> None:
        """Each live card over a target of its board (ADR 0078) is told to the Board Steward once per figure and entry: the data and where to read
        it. Nothing is read on a board without targets, and a card put aside is judged by a later pass, once it resumes. A board with no steward
        keeps the proof and tells no one. A message, never a barrier; one that could not be told (the pause) is told by a later pass."""
        cards = self._cards()
        if cards is None:
            return
        try:
            rules, cycles = self._rules(board), self._cycles(board)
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
            cwd=self._workdir(board),
            brief=s.o.brief,
            threshold=s.o.threshold,
            relief=True,
            thread=s.thread,
        )
        try:
            return self._agents.tell(AssignmentTell(name=s.name, text=text, birth=birth), caller)
        except DomainError:
            return None


class StewardsRead:
    """What watches a board (card 56, moved from Card by card 410, T4): each steward it declares, the guard's task stewards (`watch`) then each state's
    stage steward (`stage:<state>`, the archivist's among them), its post read without drawing, its assignments, the cards told and to tell,
    and the next due. It reads the cards by `Cards.signals`, once, and the rest by Board's own tables and the journal of each card, which Board
    writes. Reading births no assignment and draws no agent."""

    def __init__(
        self,
        agents: Assignments,
        journals: Journal,
        clock: Callable[[], str],
        rules: Callable[[str], Rules],
        cycles: Callable[[str], Cycles],
        holding: Callable[[str], Holding],
        cards: Callable[[], Cards | None],
    ):
        self._agents, self._journals, self._clock = agents, journals, clock
        self._rules, self._cycles, self._holding, self._cards = rules, cycles, holding, cards

    def stewards(self, board: str) -> Stewards:
        """What watches `board`: each steward, the guard's first, then its states' in the cycle's order; the guard's figure besides, each card
        once: the stops due and not told yet (`unsaid`), and what it has to do with (`stopped`). Only a board with a `[watch]` reads its cards'
        activity. Empty (but `at_work`) when the board declares none."""
        rules, cycles = self._rules(board), self._cycles(board)
        declared = rules.cards.stewards()
        guarded = cycles.cards.watched
        cards = self._cards()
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
        hold = self._holding(board)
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
