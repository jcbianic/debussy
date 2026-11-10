"""service: `Lanes`, the deep module of the Lane brick. Everything else (the ledger, the journal, the board's rules) sits behind its verbs:

  open(req, caller)       a new lane, the Director's act: its id (which names its branch), board, title and brief; of a type its board
                          declares (the first by default), born in the first state of that type's path, landing in the trunk or in a
                          lane of its board that lands in none; its branch named `<prefix>/<id>`; the journal says who opened it
  get(key)                a lane: its journal, and its type as its board declares it now (none while its definition no longer reads)
  list(board=)            the lanes, newest first; those of one board come with its lane types and the lanes that can be a destination

The core gives a state no meaning: a lane's board does, by its rules (`Boards.rules(board).lanes`). A board that declares no lane type
opens none, and says so (`NO_TYPE`). Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE) under the
ledger's lock."""

from __future__ import annotations

from collections.abc import Callable

from debussy.board import Boards, Facts, Rules, checked_id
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
            t = self._boards.rules(board).lanes.type(req.type)
            if self._store.lane(id) is not None:
                raise refused("EXISTS", f"la lane {id} existe déjà : un id n'est pris qu'une fois, archivée ou non")
            to = d.checked_destination(board, req.destination, self._store.lane)
            at = self._clock()
            lane = LaneEntry(id, board, t.id, title, at, brief=req.brief, destination=to, branch=d.branch(t.branch, id), state=t.birth)
            self._store.add_lane(lane)
            self._store.write(Entry(id, at, caller, "opened", title))
        return LaneView.of(lane)

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> LaneDetail:
        with self._lock:
            lane = self._need(key)
            journal = self._store.journal(lane.id)
            names = self._sessions.names(e.actor.ref for e in journal if e.actor.kind == "session")  # a party is shown by its name
        rules = self._rules(lane.board)
        type = rules.lanes.type_of(Facts(type=lane.type)) if rules else None
        return LaneDetail(lane=LaneView.of(lane), type=type, journal=[LaneLine.of(e, names) for e in journal])

    def list(self, *, board: str = "") -> LaneListing:
        """The lanes, newest first. Of one `board`: with its lane types (the first is the default) and the lanes that can be where a new
        lane lands (`model.landing_refused`), which the form that opens a lane offers."""
        with self._lock:
            found = self._store.listed(board=board)
        rules = self._rules(board) if board else None
        return LaneListing(
            lanes=[LaneView.of(x) for x in found],
            types=rules.lanes.types if rules else [],
            destinations=[x.id for x in found if board and not d.landing_refused(board, x)],
        )

    # ------------------------------------------------------------------------------------------------------------------ helpers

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
