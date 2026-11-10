"""service: `Lanes`, the deep module of the Lane brick. Everything else (the ledger, the journal, the board's rules) sits behind its verbs:

  open(req, caller)       a new lane, the Director's act: its id (which names its branch), board, title and brief; of a type its board
                          declares (the first by default), born in the first state of that type's path, landing in the trunk or in a
                          lane of its board that lands in none; its branch named `<prefix>/<id>`; the journal says who opened it
  get(key)                a lane: its journal, its type as its board declares it now (none while its definition no longer reads), and
                          where it can go: each other state with its label and why its board refuses it now (none when archived)
  list(board=, include_archived=)  the lanes not archived (the archived ones too, when asked), newest first; those of one board come
                          with its lane types and the lanes that can be a destination (an archived lane is none)
  set_state(key, to, caller)  its state becomes `to` if its board admits it (a refusal says why); the journal says who and when; a
                          session does it too, its orchestrator makes the lane advance; an archived lane's state no longer changes
  archive(key, caller, reason)  the Director's act: out of the default lists, its state no longer changes; kept with its journal, which
                          says who and why. Idempotent: the first archiving stays

Every view of a lane says its state's `state_label`, what its board calls it now (the id while its definition no longer reads).
The core gives a state no meaning: a lane's board does, by its rules (`Boards.rules(board).lanes`). A board that declares no lane type
opens none, and says so (`NO_TYPE`). Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE) under the
ledger's lock."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace

from debussy.board import Boards, Facts, MoveView, Rules, checked_id, checked_state
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_title
from debussy.lane import model as d
from debussy.lane.model import Entry, LaneEntry
from debussy.lane.store import LaneStore
from debussy.lane.views import LaneDetail, LaneLine, LaneListing, LaneView, NewLane
from debussy.session import Sessions


class Lanes:
    def __init__(self, ledger: Ledger, sessions: Sessions, boards: Boards, *, clock: Callable[[], str] = now):
        self._store, self._sessions, self._boards, self._clock = LaneStore(ledger), sessions, boards, clock
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def open(self, req: NewLane, caller: Caller = DIRECTOR) -> LaneView:
        """A new lane, in one transaction: of a type its board declares (the one named, else its first), born at the first state of that
        type's path, its branch named. The journal says who opened it."""
        d.director_only(caller, "ouvre une lane")
        id, title, board = d.checked_id(req.id), checked_title(req.title, required=True), checked_id(req.board)
        with self._lock, self._store.transaction():
            rules = self._boards.rules(board)
            t = rules.lanes.type(req.type)
            if self._store.lane(id) is not None:
                raise refused("EXISTS", f"la lane {id} existe déjà : un id n'est pris qu'une fois, archivée ou non")
            to = d.checked_destination(board, req.destination, self._store.lane)
            at = self._clock()
            lane = LaneEntry(id, board, t.id, title, at, brief=req.brief, destination=to, branch=d.branch(t.branch, id), state=t.birth)
            self._store.add_lane(lane)
            self._store.write(Entry(id, at, caller, "opened", title))
        return LaneView.of(lane, _labels(rules))

    def set_state(self, key: str, to: str, caller: Caller = DIRECTOR) -> LaneView:
        """The lane's state becomes `to` if its board admits it (`Boards.rules(board).lanes`), in one transaction with the journal's line
        that says who and when; else the board's refusal says why. Asked for the state it is at, it stays. Not the Director's alone: the
        lane's orchestrator makes it advance. Refused on an archived lane, and while its board's definition no longer reads."""
        state = checked_state(to)
        with self._lock, self._store.transaction():
            lane = self._need(key)
            d.movable(lane)
            if lane.state == state:
                return self._view(lane)
            rules = self._boards.rules(lane.board)
            rules.lanes.admit(self._facts(lane), state)
            self._store.set_state(lane.id, state)
            self._store.write(Entry(lane.id, self._clock(), caller, "state", state))
            return LaneView.of(replace(lane, state=state), _labels(rules))

    def archive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> LaneView:
        """Out of the default lists, its state no longer changing; the lane and its journal are kept, and the journal says who archived
        it and why. The Director's act (ADR 0024, D6). Idempotent: the first archiving stays."""
        d.director_only(caller, "archive une lane")
        with self._lock, self._store.transaction():
            lane = self._need(key)
            if lane.archived_at is None:
                at = self._clock()
                self._store.archive(lane.id, at)
                self._store.write(Entry(lane.id, at, caller, "archived", reason.strip()))
            return self._view(self._need(key))

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> LaneDetail:
        with self._lock:
            lane = self._need(key)
            journal = self._store.journal(lane.id)
            names = self._sessions.names(e.actor.ref for e in journal if e.actor.kind == "session")  # a party is shown by its name
        rules = self._rules(lane.board)
        type = rules.lanes.type_of(Facts(type=lane.type)) if rules else None
        moves: list[MoveView] = []
        if rules and lane.archived_at is None:  # its board's judgement, while it is not archived and the board reads
            with self._lock:
                facts = self._facts(lane)
            moves = rules.lanes.moves(facts)
        return LaneDetail(lane=LaneView.of(lane, _labels(rules)), type=type, journal=[LaneLine.of(e, names) for e in journal], moves=moves)

    def list(self, *, board: str = "", include_archived: bool = False) -> LaneListing:
        """The lanes not archived (`include_archived`: the archived ones too), newest first, each with its state as its board labels it
        (one read of each board's rules, whatever the lanes). Of one `board`: with its lane types (the first is the default) and the
        lanes that can be where a new lane lands (`model.landing_refused`: an archived lane is none), which the form that opens a lane
        offers."""
        with self._lock:
            found = self._store.listed(board=board, include_archived=include_archived)
        read = {b: self._rules(b) for b in ({board} if board else {x.board for x in found})}
        names = {b: _labels(rules) for b, rules in read.items()}
        rules = read.get(board)
        return LaneListing(
            lanes=[LaneView.of(x, names[x.board]) for x in found],
            types=rules.lanes.types if rules else [],
            destinations=[x.id for x in found if board and not d.landing_refused(board, x)],
        )

    # ------------------------------------------------------------------------------------------------------------------ helpers

    def _facts(self, lane: LaneEntry) -> Facts:
        """What its board reads of the lane: where it is, its type, and the state of each lane not archived that lands in it. It has no
        card, artifact or decision yet, so a state guarded by `{ cards }` is admitted (true with nothing to wait for) and one guarded by
        `{ artifact }` or `{ decision }` is refused with the board's reason: a transitory state of the skeleton (ADR 0024, D3). Under
        the ledger's lock."""
        return Facts(state=lane.state, type=lane.type, lanes=tuple(self._store.landing_in(lane.id)))

    def _view(self, lane: LaneEntry) -> LaneView:
        """The lane as the Director reads it, its state labelled by its board's rules, read once (the id while it no longer reads)."""
        return LaneView.of(lane, _labels(self._rules(lane.board)))

    def _need(self, key: str) -> LaneEntry:
        lane = self._store.lane(d.key(key))
        if lane is None:
            raise not_found("UNKNOWN", f"pas de lane {key!r}")
        return lane

    def _rules(self, board: str) -> Rules | None:
        """The board's rules, read once; None while its definition no longer reads (the lane's words are shown as it carries them)."""
        try:
            return self._boards.rules(board)
        except DomainError:
            return None


def _labels(rules: Rules | None) -> Mapping[str, str]:
    """What its board calls the states of its lanes, by id; none while its definition no longer reads (the ids are shown as they are)."""
    return {s.id: s.label for s in rules.lanes.states} if rules else {}
