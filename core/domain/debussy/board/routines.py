"""routines: `BoardRoutines`, the cards a board opens by itself when their conditions hold (ADR 0041), what `Boards.routines` is.

    on_board(key)                      the routines the board declares, each where it is: its last card, when it is due, what holds it back
    switch(key, id, on, caller, why)   a routine switched on or off on this machine, the board's file untouched

The pass opens the cards of those that are due (`_open_due`, asked by `Boards.sweep` alone). What a routine's cards say is Card's to read,
before the lock is taken; the instance's bound, the account's quota and the names are asked with it released."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from debussy.agent import Assignments
from debussy.board.model import RoutineSwitch
from debussy.board.reading import Reading
from debussy.board.records import BoardEntry
from debussy.board.reliefs import LINE_MAX
from debussy.board.store import BoardStore
from debussy.board.views import RoutineCheck, RoutineHeld, Routines, RoutineState, RoutineView
from debussy.card import Cards, RoutineRun
from debussy.kernel.caller import DIRECTOR, Caller, engine, is_director
from debussy.kernel.caller import key as party_key
from debussy.kernel.clock import shifted
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import RoutinesLive


def _off_why(off: RoutineSwitch | None, name: str, arms: bool) -> str:
    """Why a routine that is off is: who switched it off here and their reason, or that nothing ever switched it on."""
    if off is None:
        return "jamais allumée : " + ("une routine qui arme naît coupée" if arms else "son fichier la déclare coupée")
    if not off.by:  # switched off before switches were signed
        return "coupée sur cette machine"
    return f"coupée par {name}" + (f" : {off.why}" if off.why else "")


class BoardRoutines:
    def __init__(
        self,
        reading: Reading,
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        clock: Callable[[], str],
        *,
        paused: Callable[[], bool],
        quota: Callable[[str], bool],
        bound: Callable[[], RoutinesLive],
        refused: Callable[[], None],
    ):
        """`paused`: whether Debussy is paused; `quota`: whether the account's quota is at worst the level it is asked; `bound`: the instance's
        `[routines] live`, asked at each judging of a routine that arms; `refused`: a routine did not open its card, the pass that judged it is
        not settled (`Boards.sweep`)."""
        self._reading, self._lock, self._store, self._agents, self._clock = reading, lock, store, agents, clock
        self._paused, self._quota, self._bound, self._refused = paused, quota, bound, refused

    def on_board(self, key: str) -> Routines:
        """The routines the board declares, each where it is (`RoutineState`), in its file's order: the account's quota is read, so
        this is a read of its own, not the console's poll of the cards."""
        b = self._reading.need_read(key)
        return Routines(board=b.id, routines=[self._routine(b.id, r) for r in self._reading.rules(b.id).routines])

    def switch(self, key: str, id: str, on: bool, caller: Caller = DIRECTOR, why: str = "") -> RoutineState:
        """The routine switched on or off on this machine: off, the pass opens none of its cards (the Director may still run it). The
        board's file is not touched: a change of interval is a decision of design, this is for stopping one for a while. A switch off
        keeps who and `why` (one line, `LINE_MAX` at most); one already off keeps the first unless a reason is given. A routine that
        arms is switched on by the Director alone (card 670): the card that chooses would pass its bound by starting itself again."""
        why = "" if on else why.strip()
        if len(why.splitlines()) > 1 or len(why) > LINE_MAX:
            raise invalid("WHY", f"une raison de coupure : une ligne, {LINE_MAX} caractères au plus")
        b = self._reading.need_read(key)
        r = self._declared_routine(b.id, id)
        if on and r.arms and caller.kind == "session":
            raise refused("DIRECTOR", f"la routine {r.id} arme des issues : seul le Directeur l'allume")
        with self._lock, self._store.transaction():
            found = self._store.routine_switches(b.id).get(r.id)
            if on or why or found is None or found.on:
                self._store.set_routine_switch(b.id, r.id, RoutineSwitch(on, party_key(caller), why, self._clock()))
        return self._routine(b.id, r)

    def _open_due(self, found: Sequence[BoardEntry]) -> list[int]:
        """The pass's part over the boards `found` (`Boards.sweep`): each routine that is due opens its card, one at a time, by board then in the
        order of its file, each judged once the one before has opened; the cards opened. A board whose rules do not read has no routine to
        judge; a routine that is refused is left for the next pass, the others go on."""
        opened: list[int] = []
        for b in sorted(found, key=lambda b: b.id):
            try:
                declared = self._reading.rules(b.id).routines
            except DomainError:
                continue
            for r in declared:
                try:
                    if self._paused() or self._routine(b.id, r, read=False).held:
                        continue
                    opened.append(self._open(b.id, r, engine("routine")))
                except DomainError:
                    self._refused()
                    continue
        return opened

    def _cards(self) -> Cards:
        """The Card brick, or refused: a board wired with no cards (a test of Board alone) has no routine to run."""
        cards = self._reading.cards()
        if cards is None:
            raise refused("NO_CARDS", "ce board est câblé sans cartes : ses routines ne tournent pas")
        return cards

    def _declared_routine(self, board: str, id: str) -> RoutineView:
        """The routine the board declares under `id`, or refused."""
        declared = self._reading.rules(board).routines
        if (r := next((x for x in declared if x.id == id), None)) is None:
            known = ", ".join(x.id for x in declared) or "aucune"
            raise not_found("ROUTINE", f"le board n'a pas de routine {id!r} : {known}")
        return r

    def _open(self, board: str, r: RoutineView, caller: Caller) -> int:
        """A routine's card, born as any card of its board (Card's verb), of the routine's type, title and brief: its number."""
        return self._cards().create(RoutineRun(board, r.id), caller).id

    def _routine(self, board: str, r: RoutineView, read: bool = True) -> RoutineState:
        """Where a routine is now: its last card, when it is due, and the first thing that holds it back, in the order the Director
        would ask: the switch, the pause, the issue group it arms from, its card in flight, its interval, the board not empty (if it
        asks it empty: its own card counts), the instance's bound of live cards (if it arms: its own cards do not count), the quota, the
        places. `read`: a read, which says every condition of `checks`; the pass (`read` false) asks the quota, which is read outside
        the ledger, only if nothing else holds the routine. What its cards say is Card's to read (`cards.reads.routined`)."""
        cards = self._cards().reads.routined(board)
        with self._lock:
            switch = self._store.routine_switches(board).get(r.id)
            halted, capacity = bool(self._store.board_paused(board)), self._store.capacity(board)
            groups = {g.id for g in self._store.groups(board) if g.kind == "issues"} if r.arms else set()
        last = cards.last.get(r.id)
        due = shifted(last.at, r.every * 60) if last else ""
        spare = 0 if halted else max(0, capacity - cards.taken) if capacity else None
        others = cards.live - cards.opened.get(r.id, 0)
        bound = self._bound() if r.arms else None
        over = bound is not None and (not bound.live or others >= bound.live)
        full = bool(r.places) and spare is not None and spare < r.places
        held: RoutineHeld = ""
        why = ""
        # one that arms is on by the Director's gesture alone: a line a session posed, before the file said `arms`, does not count
        on = switch.on and (not r.arms or is_director(switch.by)) if switch else r.on
        off = None if on or (switch and switch.on) else switch
        by = off.by if off else ""
        name = self._agents.names([by]).get(by, by.removeprefix("director:")) if by else ""
        if not on:
            held, why = "off", _off_why(off, name, bool(r.arms))
        elif self._paused():
            held, why = "paused", "Debussy est en pause"
        elif halted:
            held, why = "paused", "le board est en pause"
        elif r.arms and r.arms.group not in groups:
            held, why = "group", f"le board n'a pas de groupe d'issues « {r.arms.group} »"
        elif last is not None and last.live:
            held, why = "running", f"la carte {last.card} de cette routine travaille encore"
        elif due > self._clock():
            held, why = "waiting", f"prochaine à {due}"
        elif r.empty and cards.live:
            held, why = (
                "nonempty",
                f"le board compte {cards.live} {'carte ni finie ni archivée' if cards.live == 1 else 'cartes ni finies ni archivées'}",
            )
        elif bound is not None and over:
            held, why = "live", f"{others} / {bound.live} cartes vivantes" if bound.live else bound.problem
        within = self._quota(r.quota) if r.quota and (read or not held) else True
        if not held and not within:
            held, why = "quota", f"le quota dépasse « {r.quota} »"
        elif not held and full:
            held, why = "places", f"il faut {r.places} {'place libre' if r.places == 1 else 'places libres'}, il en reste {spare}"
        checks = [
            *([RoutineCheck(id="live", held=over, have=others, need=bound.live or None)] if bound is not None else []),
            *([RoutineCheck(id="places", held=full, have=spare, need=r.places)] if r.places else []),
            *([RoutineCheck(id="quota", held=not within)] if r.quota else []),
        ]
        return RoutineState(
            routine=r,
            on=on,
            off_by=by,
            off_by_name=name,
            off_why=off.why if off else "",
            off_at=off.since if off else "",
            card=last.card if last else 0,
            last_at=last.at if last else "",
            next_at=due,
            held=held,
            why=why,
            checks=checks,
        )
