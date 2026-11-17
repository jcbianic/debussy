"""service: `Lanes`, the deep module of the Lane brick. Everything else (the ledger, the journal, the board's cycles) sits behind its verbs:

  open(req, caller)       a new lane, the Director's act: its id (which names its branch), board, title and brief; of a type its board
                          declares (the first by default), born in the first state of that type's path, landing in the trunk or in a
                          lane of its board that lands in none; its branch named `<prefix>/<id>`; the journal says who opened it
  get(key)                a lane: its journal, its type as its board declares it now (none while its definition no longer reads), and
                          where it can go: each other state with its label and why its board refuses it now (none when archived)
  list(board=, include_archived=)  the lanes not archived (the archived ones too, when asked), newest first; those of one board come
                          with its lane types and the lanes that can be a destination (an archived lane is none)
  set_state(key, to, caller)  its state becomes `to` if its board admits it (a refusal says why); the journal says who and when; a
                          session does it too, its orchestrator makes the lane advance; an archived lane's state no longer changes
  join(key, cards, caller, move=False)  the Director's act: cards of the lane's board join it, several at once, all or none; one in another lane
                          not archived joins only with `move`, which takes it out of there by the same act; each card's orchestrator is
                          told, a refusal of the telling does not undo the join
  leave(key, cards, caller)  the Director's act: cards leave it, even an archived lane; their orchestrators are told
  cards(key)              the cards it holds, placed in the columns of its board (`Cards.on_board(board, only=…)`)
  archive(key, caller, reason)  the Director's act: out of the default lists, its state no longer changes; kept with its journal, which
                          says who and why. Idempotent: the first archiving stays; its orchestrator is told, if it has one
  progress(key, text, caller)  where the lane is, in a few words on one line: a line of the core's kind `progress` in its journal, the last
                          one shown with its activity; refused on an archived lane
  tell(key, text, caller) a message to the lane's orchestrator, an agent the lane owns (`lane:<id>`, named `lane-<id>`); when it has none,
                          the message makes it born, if the lane's type declares one, and starts it on what it is told first: its board's
                          words, the lane, its cards and the commands (`model.briefed`). Nothing else starts it: a lane opened to park
                          cards costs nothing (`open` takes a first message)
  sweep()                 the engine's pass: each lane's orchestrator, if it has one, is told in one message what its cards and the lanes
                          landing in it did (a card in a state its type wakes it for, or archived; a lane in any state, or archived);
                          `seen` is what was settled, told or not woken for, and moves with no orchestrator too. It waits under PAUSE and
                          lets no error of the domain out

Every view of a lane says its state's `state_label`, what its board calls it now (the id while its definition no longer reads).
The core gives a state no meaning: a lane's board does, by the cycle of its lanes (`cycle_for(board).lanes`, the module Cycle's judgement
of its active definition, which the composition root hands Lane: ADR 0065, D10). A board that declares no lane type
opens none, and says so (`NO_TYPE`). Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE) under the
ledger's lock."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Birth
from debussy.board import Boards, Orchestration, checked_id, checked_state
from debussy.card import Cards, CardsOnBoard, CardView
from debussy.cycle import Cycles, Facts, MoveView, Works
from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_text, checked_title
from debussy.lane import model as d
from debussy.lane.model import Entry, Held, LaneEntry
from debussy.lane.store import LaneStore
from debussy.lane.views import CardTold, LaneActivity, LaneDetail, LaneLine, LaneListing, LaneRoster, LaneView, NewLane, Woken
from debussy.session import Attachment, Sessions, SessionView, Told


class Lanes:
    def __init__(
        self,
        ledger: Ledger,
        sessions: Sessions,
        boards: Boards,
        cards: Cards,
        agents: Assignments,
        *,
        cycle_for: Callable[[str], Cycles],
        paused: Callable[[], bool] = lambda: False,
        clock: Callable[[], str] = now,
    ):
        """`cycle_for`: the cycles of a board, what its lanes are judged by (`Boards.cycles`, handed by the composition root: ADR 0065,
        D10); `paused`: whether Debussy is paused (what its pass waits for)."""
        self._cycle_for = cycle_for
        self._store, self._sessions, self._boards, self._cards, self._agents = LaneStore(ledger), sessions, boards, cards, agents
        self._paused, self._clock = paused, clock
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def open(self, req: NewLane, caller: Caller = DIRECTOR) -> LaneView:
        """A new lane, in one transaction: of a type its board declares (the one named, else its first), born at the first state of that
        type's path, its branch named. The journal says who opened it. A first message (`req.message`) is told to its orchestrator once
        it is committed, which starts it; a type that gives none refuses it before the lane is opened."""
        d.director_only(caller, "ouvre une lane")
        id, title, board = d.checked_id(req.id), checked_title(req.title, required=True), checked_id(req.board)
        with self._lock, self._store.transaction():
            cycles = self._cycle_for(board)
            t = cycles.lanes.type(req.type)
            if req.message and t.orchestrator is None:
                raise self._none(board, t.label)
            if self._store.lane(id) is not None:
                raise refused("EXISTS", f"la lane {id} existe déjà : un id n'est pris qu'une fois, archivée ou non")
            to = d.checked_destination(board, req.destination, self._store.lane)
            at = self._clock()
            lane = LaneEntry(
                id, board, t.id, title, at, brief=req.brief, destination=to, branch=d.branch(t.branch, id), state=t.birth, seen=t.birth
            )
            self._store.add_lane(lane)
            self._store.write(Entry(id, at, caller, "opened", title))
        if req.message:
            try:
                self.tell(id, req.message, caller)
            except DomainError as err:
                raise refused("TELL", f"la lane {id} est ouverte, mais son orchestrateur n'a pas reçu le message : {err.why}") from None
        return LaneView.of(lane, _labels(cycles))

    def set_state(self, key: str, to: str, caller: Caller = DIRECTOR) -> LaneView:
        """The lane's state becomes `to` if its board admits it (`cycle_for(board).lanes`), in one transaction with the journal's line
        that says who and when; else the board's refusal says why. Asked for the state it is at, it stays. Not the Director's alone: the
        lane's orchestrator makes it advance. Refused on an archived lane, and while its board's definition no longer reads."""
        state = checked_state(to)
        with self._lock, self._store.transaction():
            lane = self._need(key)
            d.movable(lane)
            if lane.state == state:
                return self._view(lane)
            cycles = self._cycle_for(lane.board)
            cycles.lanes.admit(self._facts(lane), state)
            self._store.set_state(lane.id, state)
            self._store.write(Entry(lane.id, self._clock(), caller, "state", state))
            return LaneView.of(replace(lane, state=state), _labels(cycles))

    def archive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> LaneView:
        """Out of the default lists, its state no longer changing; the lane and its journal are kept, and the journal says who archived
        it and why. The Director's act (ADR 0024, D6). Idempotent: the first archiving stays."""
        d.director_only(caller, "archive une lane")
        with self._lock, self._store.transaction():
            lane = self._need(key)
            first = lane.archived_at is None
            if first:
                at = self._clock()
                self._store.archive(lane.id, at)
                self._store.write(Entry(lane.id, at, caller, "archived", reason.strip()))
            archived = self._need(key)
        if first:  # the first archiving only, once it is committed: a refusal (the pause) does not undo it
            self._tell_orchestrator(archived, d.archived_text(archived, reason.strip()), caller)
        return self._view(archived)

    def held(self, board: str) -> int:
        """How many lanes the board has, archived ones too: what goes with it when it is deleted."""
        with self._lock:
            return self._store.counted(board)

    def purge(self, board: str) -> int:
        """Every lane of a board that is deleted removed, archived ones too, with its journal and its roster, and its orchestrator's
        sessions stopped and archived first (never destroyed): how many lanes went. The board's own act, handed down by the composition
        root; a lane of another board is not touched."""
        with self._lock:
            ids = [x.id for x in self._store.listed(board=board, include_archived=True)]
        self._agents.retire([d.owner(i) for i in ids], DIRECTOR, f"son board {board} est supprimé")  # before any row goes
        with self._lock, self._store.transaction():
            return len(self._store.purge(board))

    def progress(self, key: str, text: str, caller: Caller = DIRECTOR) -> LaneLine:
        """Where the lane is, in a few words on one line: a line of the core's kind `progress` (ADR 0023), the last one shown with its
        activity. Refused on an archived lane."""
        said = checked_title(text, required=True)
        with self._lock, self._store.transaction():
            lane = self._need(key)
            d.movable(lane)
            e = self._store.write(Entry(lane.id, self._clock(), caller, "progress", said))
            names = self._sessions.names(x.ref for x in [caller] if x.kind == "session")
        return LaneLine.of(e, names)

    def join(self, key: str, cards: Sequence[int], caller: Caller = DIRECTOR, move: bool = False) -> LaneRoster:
        """Cards of the lane's board join it, in one transaction with a `joined` line each: all or none (a card of another board, an
        archived one, one that is none, or one in another lane without `move` refuses the whole). With `move`, a card of another lane
        not archived leaves it by the same act (a `left` line there). A card already in the lane stays as it is, told nothing. Then each
        new card's orchestrator is told its branch (ADR 0024, D8), after the transaction, since `Cards.tell` opens its own."""
        d.director_only(caller, "fait entrer des cartes dans une lane")
        wanted = d.checked_cards(cards)
        entered: list[tuple[CardView, str]] = []
        with self._lock, self._store.transaction():
            lane = self._need(key)
            d.joinable(lane)
            found = {c.id: c for c in self._cards.list(ids=wanted, archived=None).cards}
            if missing := [c for c in wanted if c not in found]:
                raise not_found("UNKNOWN", f"pas de carte {missing[0]!r}")
            holding = set(self._store.holds(lane.id))
            new = [c for c in wanted if c not in holding]
            elsewhere = self._store.lanes_of(new)
            for c in new:
                d.entering(lane, c, found[c].board, found[c].archived_at is not None, elsewhere.get(c, ""), move)
            at = self._clock()
            for c in new:
                if source := elsewhere.get(c, ""):
                    self._store.remove_card(source, c)
                    self._store.write(Entry(source, at, caller, "left", str(c)))
                self._store.add_card(lane.id, c, found[c].state)  # settled at the state the lane's orchestrator is told it is at
                self._store.write(Entry(lane.id, at, caller, "joined", str(c)))
                entered.append((found[c], source))
            held = self._store.holds(lane.id)
        told = [self._told(c.id, d.joined_text(lane, c.id, c.title, source), caller) for c, source in entered]
        for joined, source in entered:
            self._tell_orchestrator(lane, d.entered_text(lane, Held(joined.id, joined.title, joined.state), source), caller)
        return LaneRoster(lane=self._view(lane), cards=held, told=told)

    def leave(self, key: str, cards: Sequence[int], caller: Caller = DIRECTOR) -> LaneRoster:
        """Cards leave the lane, in one transaction with a `left` line each: all or none (a card the lane does not hold refuses the
        whole). An archived lane lets them go. Then each one's orchestrator is told to aim at the default branch again."""
        d.director_only(caller, "fait sortir des cartes d'une lane")
        wanted = d.checked_cards(cards)
        with self._lock, self._store.transaction():
            lane = self._need(key)
            holding = self._store.holds(lane.id)
            if outside := [c for c in wanted if c not in holding]:
                raise not_found("NOT_IN_LANE", f"la carte {outside[0]} n'est pas dans la lane {lane.id}")
            titles = {c.id: c.title for c in self._cards.list(ids=wanted, archived=None).cards}
            at = self._clock()
            for c in wanted:
                self._store.remove_card(lane.id, c)
                self._store.write(Entry(lane.id, at, caller, "left", str(c)))
            held = self._store.holds(lane.id)
        told = [self._told(c, d.left_text(lane, c, titles.get(c, "")), caller) for c in wanted]
        for c in wanted:
            self._tell_orchestrator(lane, d.left_lane_text(lane, c, titles.get(c, "")), caller)
        return LaneRoster(lane=self._view(lane), cards=held, told=told)

    def tell(self, key: str, text: str, caller: Caller = DIRECTOR, files: list[Attachment] | None = None) -> Told:
        """A message to the lane's orchestrator, an agent the lane owns, woken even archived; when it has none, it is born, if the lane's
        type declares one, its first session told what it is told first before the message. Files may go with it, and then the text may be
        empty."""
        text = text.strip() if files else checked_text(text)
        with self._lock:
            lane = self._need(key)
        if (orchestrator := self._orchestrator(lane.id)) is not None:  # one it has, whatever its board says now
            return self._agents.tell(AssignmentTell(name=orchestrator.key, text=text, files=files or []), caller)
        o = self._boards.rules(lane.board).lanes.orchestration(lane.type)
        if o is None:
            raise self._none(lane.board, self._cycle_for(lane.board).lanes.type(lane.type).label)
        return self._agents.tell(self._address(lane, o, text).model_copy(update={"files": files or []}), caller)

    def sweep(self) -> Woken:
        """The engine's pass, idempotent: each lane's orchestrator, if it has one, is told in one message what its cards did (entered a
        state its type wakes it for, or were archived) and what the lanes landing in it did (changed state, or were archived); what is
        settled (told, or not woken for) is kept in `seen`, which moves with no orchestrator too. A message refused is told again by the
        next pass. It waits while PAUSE is there, without writing, and lets no error of the domain out (one lane's does not stop the rest)."""
        if self._paused():
            return Woken()
        with self._lock:
            lanes = {x.id: x for x in self._store.listed()}
            held, landed = self._store.held(), self._store.landed()
        wanted = sorted({c for cards in held.values() for c in cards})
        found = {c.id: c for c in self._cards.list(ids=wanted, archived=None).cards} if wanted else {}
        cards: dict[str, dict[int, str]] = {}  # per lane: the cards settled, at the state they are settled at
        lands: dict[str, str] = {}  # per lane that lands in another: the state settled
        due: dict[str, tuple[list[Held], list[tuple[str, str, str]]]] = {}  # per lane: what its orchestrator is told
        for id, lane in lanes.items():
            if (cycles := self._cycles(lane.board)) is None:  # its board no longer reads: it waits for it
                continue
            under = [Held(c, found[c].title, found[c].state, found[c].archived_at is not None) for c in held.get(id, {}) if c in found]
            told, cards[id] = d.settle(under, held.get(id, {}), next((t.wake for t in cycles.lanes.types if t.id == lane.type), []))
            news = [(x.id, x.title, d.at(x)) for x in landed if x.destination == id and d.at(x) != x.seen]
            if told or news:
                due[id] = (told, news)
        for x in landed:
            if x.destination not in lanes and d.at(x) != x.seen:  # it lands where no lane lives: nobody to tell
                lands[x.id] = d.at(x)
        woken: list[str] = []
        owned = self._agents.owned_by([d.owner(i) for i in due]) if due else {}
        for id, (told, news) in due.items():
            if (orchestrator := owned[d.owner(id)].assignment()) is not None:
                try:
                    self._agents.tell(AssignmentTell(name=orchestrator.key, text=d.woke_text(lanes[id], told, news)), engine("sweep"))
                except DomainError:  # not settled: told again by the next pass
                    del cards[id]
                    continue
                woken.append(id)
            lands.update({x[0]: x[2] for x in news})
        with self._lock, self._store.transaction():
            for id, changed in cards.items():
                self._store.set_seen(id, changed)
            self._store.set_lane_seen(lands)
        return Woken(told=woken)

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> LaneDetail:
        with self._lock:
            lane = self._need(key)
            journal = self._store.journal(lane.id)
            names = self._sessions.names(e.actor.ref for e in journal if e.actor.kind == "session")  # a party is shown by its name
            direct = self._sessions.find(owner=d.owner(lane.id), archived=None)  # given to it by hand, outside an agent
        owned = self._agents.owned(d.owner(lane.id))
        sessions = sorted([*direct, *owned.sessions], key=lambda s: s.started_at, reverse=True)
        cycles = self._cycles(lane.board)
        type = cycles.lanes.type_of(Facts(type=lane.type)) if cycles else None
        moves: list[MoveView] = []
        with self._lock:
            facts = self._facts(lane)
            held = self._store.holds(lane.id)
        if cycles and lane.archived_at is None:  # its board's judgement, while it is not archived and the board reads
            moves = cycles.lanes.moves(facts)
        return LaneDetail(
            lane=LaneView.of(lane, _labels(cycles)),
            activity=self._activity(
                lane, journal, facts, sessions, owned.current(), cycles, type is not None and type.orchestrator is not None
            ),
            sessions=sessions,
            orchestrator=owned.current(),
            type=type,
            journal=[LaneLine.of(e, names) for e in journal],
            moves=moves,
            cards=held,
        )

    def cards(self, key: str) -> CardsOnBoard:
        """The cards the lane holds, placed in the columns of its board (`Cards.on_board(board, only=…)`: those not archived, no cap), with
        what the board's page shows of each. One read of the ledger: the console polls it."""
        with self._lock:
            lane = self._need(key)
            held = self._store.holds(lane.id)
        return self._cards.on_board(lane.board, only=held)

    def list(self, *, board: str = "", include_archived: bool = False) -> LaneListing:
        """The lanes not archived (`include_archived`: the archived ones too), newest first, each with its state as its board labels it
        (one read of each board's cycles, whatever the lanes). Of one `board`: with its lane types (the first is the default) and the
        lanes that can be where a new lane lands (`model.landing_refused`: an archived lane is none), which the form that opens a lane
        offers."""
        with self._lock:
            found = self._store.listed(board=board, include_archived=include_archived)
        read = {b: self._cycles(b) for b in ({board} if board else {x.board for x in found})}
        names = {b: _labels(cycles) for b, cycles in read.items()}
        cycles = read.get(board)
        return LaneListing(
            lanes=[LaneView.of(x, names[x.board]) for x in found],
            types=cycles.lanes.types if cycles else [],
            destinations=[x.id for x in found if board and not d.landing_refused(board, x)],
        )

    # ------------------------------------------------------------------------------------------------------------------ helpers

    def _facts(self, lane: LaneEntry) -> Facts:
        """What its board reads of the lane: where it is, its type, the state of each of its cards not archived (`Cards.list(ids=…)`) and
        of each lane not archived that lands in it. It has no artifact or decision yet, so a state guarded by `{ artifact }` or
        `{ decision }` is refused with the board's reason: a transitory state of the skeleton (ADR 0024, D3). Under the ledger's lock."""
        held = self._store.holds(lane.id)
        states = tuple(c.state for c in self._cards.list(ids=held).cards) if held else ()
        return Facts(state=lane.state, type=lane.type, cards=states, lanes=tuple(self._store.landing_in(lane.id)))

    def _activity(
        self,
        lane: LaneEntry,
        journal: Sequence[Entry],
        facts: Facts,
        owned: Sequence[SessionView],
        orchestrator: SessionView | None,
        cycles: Cycles | None,
        orchestrated: bool,
    ) -> LaneActivity:
        """What the lane is doing now (ADR 0023): its orchestrator, its sessions and their trees, and its progress, given to its board's
        cycles, which weigh it as they weigh a card (`cycles.lanes.doing`). Nothing in its journal yet makes it await the Director."""
        active = sum(s.status in ("starting", "running") for s in owned) + sum(s.tree_active for s in owned)
        waiting = orchestrator is not None and orchestrator.status in ("failed", "lost") and orchestrator.pending > 0
        works = Works(
            orchestrated=orchestrated,
            orchestrator_status="held" if waiting else orchestrator.status if orchestrator is not None else "",
            started_at=orchestrator.started_at if orchestrator is not None else "",
            ended_at=(orchestrator.ended_at or "") if orchestrator is not None else "",
            active=active,
        )
        entered = next((e.at for e in reversed(journal) if e.kind in ("state", "opened")), lane.created_at)
        doing = (cycles if cycles is not None else Cycles.none()).lanes.doing(
            facts, [], [], works, at={}, entered=entered, now=self._clock()
        )
        said = next((e for e in reversed(journal) if e.kind == "progress"), None)
        return LaneActivity(
            word=doing.word,
            since=doing.since,
            late=doing.late,
            orchestrator=orchestrator.id if orchestrator is not None else "",
            orchestrator_name=orchestrator.name if orchestrator is not None else "",
            active=active,
            cost_usd=round(sum(s.tree_cost_usd for s in owned), 6),
            progress=said.text if said is not None else "",
            progress_at=said.at if said is not None else "",
        )

    def _orchestrator(self, lane: str) -> AssignmentView | None:
        """The lane's orchestrator: the agent it owns, whatever its role, the one not archived first."""
        return self._agents.owned(d.owner(lane)).assignment()

    def _address(self, lane: LaneEntry, o: Orchestration, text: str = "") -> AssignmentTell:
        """A message to the lane's orchestrator, born with it when it has none: its role for the lane, its sessions working in its
        board's `workdir`, and its brief, what its board says and its lane with its cards."""
        with self._lock:
            held = self._store.holds(lane.id)
        cards = [Held(c.id, c.title, c.state, c.archived_at is not None) for c in self._cards.list(ids=held, archived=None).cards]
        birth = Birth(
            role=o.role,
            owner=d.owner(lane.id),
            title=f"Orchestrateur de la lane {lane.id}",
            cwd=self._boards.workdir(lane.board),
            brief=d.briefed(lane, o.brief, cards),
            over=o.over,
        )
        return AssignmentTell(name=d.orchestrator(lane.id), text=text, birth=birth)

    def _tell_orchestrator(self, lane: LaneEntry, text: str, caller: Caller) -> None:
        """`text` told to the lane's orchestrator, with the lock released: nothing when it has none (the act it follows does not start
        it) or is the caller, and a refusal (the pause) does not undo that act: the journal and the cards stay the truth."""
        orchestrator = self._orchestrator(lane.id)
        if orchestrator is None or (caller.kind == "session" and orchestrator.current and caller.ref == orchestrator.current.id):
            return
        try:
            self._agents.tell(AssignmentTell(name=orchestrator.key, text=text), caller)
        except DomainError:
            return

    @staticmethod
    def _none(board: str, label: str) -> DomainError:
        return not_found(
            "NO_ORCHESTRATOR", f"le board {board} ne donne pas d'orchestrateur à ses lanes « {label} » ([lanes.types.orchestrator])"
        )

    def _told(self, card: int, text: str, caller: Caller) -> CardTold:
        """`text` told to the card's orchestrator, with the lock released. A refusal (it has none, it waits in line, Debussy is paused)
        does not undo what the Director did: it comes back as `why`."""
        try:
            told = self._cards.tell(str(card), text, caller)
        except DomainError as err:
            return CardTold(card=card, why=err.why)
        return CardTold(card=card, outcome=told.outcome, why=told.why)

    def _view(self, lane: LaneEntry) -> LaneView:
        """The lane as the Director reads it, its state labelled by its board's cycles, read once (the id while it no longer reads)."""
        return LaneView.of(lane, _labels(self._cycles(lane.board)))

    def _need(self, key: str) -> LaneEntry:
        lane = self._store.lane(d.key(key))
        if lane is None:
            raise not_found("UNKNOWN", f"pas de lane {key!r}")
        return lane

    def _cycles(self, board: str) -> Cycles | None:
        """The board's cycles, read once; None while its definition no longer reads (the lane's words are shown as it carries them)."""
        try:
            return self._cycle_for(board)
        except DomainError:
            return None


def _labels(cycles: Cycles | None) -> Mapping[str, str]:
    """What its board calls the states of its lanes, by id; none while its definition no longer reads (the ids are shown as they are)."""
    return {s.id: s.label for s in cycles.lanes.states} if cycles else {}
