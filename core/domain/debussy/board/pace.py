"""pace: `BoardPace`, how much of a board's work this machine lets go on at once, what `Boards.pace` is. The ledger keeps it, the board's
file does not (ADR 0034): the Director changes it often, from the board. It is not the quota's pace (`account.Pacing`).

    set_capacity(key, req, caller)      how many of its cards may work at once, or be at one state (`req.state`); 0: no limit
    capacity(key), state_capacity(key)  read them (a state the file no longer declares counts for nothing)
    set_pause(key, req, caller)         the board paused or resumed (ADR 0048), or one of its states (ADR 0037)
    paused(key), state_pause(key)       read them
    set_queue_share(key, req, caller)   how many of its jobs the queue lets run at once, the Director's (0: none); queue_share(key) reads it
    apply_preset(key, req, caller)      a preset of its file applied at once to the capacities and the paused states it names (ADR 0054)

Card holds its cards to the capacities and the pauses (`card.board.Pace`); the composition root hands the queue its share."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from debussy.board import reading as rd
from debussy.board.reading import Reading
from debussy.board.store import BoardStore
from debussy.board.views import (
    ApplyPreset,
    BoardView,
    CapacityView,
    PauseView,
    QueueShareView,
    SetCapacity,
    SetPause,
    SetQueueShare,
)
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import invalid, not_found, refused


class BoardPace:
    def __init__(self, reading: Reading, lock: Any, store: BoardStore, clock: Callable[[], str], *, first: Callable[[], Sequence[str]]):
        """`first`: the instance's `[artifacts] first`, read at each ask, which the board a preset answers says."""
        self._reading, self._lock, self._store, self._clock = reading, lock, store, clock
        self._first = first

    def set_capacity(self, key: str, req: SetCapacity, caller: Caller = DIRECTOR) -> CapacityView:
        """How many of the board's cards may work at once: 0 lifts the limit. Kept by the ledger, the machine's, not the file's: the
        Director changes it often, from the board."""
        del caller  # a setting of this machine, not of the instance's history: nothing keeps who set it
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            if req.state:
                known = [] if rd.problem(b.definition) else [s.id for s in rd.parsed(b.definition).cards.states]
                if req.state not in known:
                    raise invalid("STATE", f"le board « {b.id} » n'a pas d'état {req.state!r} : {', '.join(known) or 'aucun'}")
                self._store.set_state_capacity(b.id, req.state, req.value)
            else:
                self._store.set_capacity(b.id, req.value)
        return CapacityView(board=b.id, capacity=req.value, state=req.state)

    def capacity(self, key: str) -> int:
        """How many of the board's cards may work at once; 0: no limit. What the Card brick holds its cards to."""
        with self._lock:
            return self._store.capacity(self._reading.need(key).id)

    def state_capacity(self, key: str) -> dict[str, int]:
        """How many of the board's cards may be at each of its states at once, for the states with a limit, and only those its file
        declares (`Reading.state_capacity`). What the Card brick holds its cards to."""
        with self._lock:
            return self._reading.state_capacity(self._reading.need(key))

    def set_pause(self, key: str, req: SetPause, caller: Caller = DIRECTOR) -> PauseView:
        """The board paused or resumed (ADR 0048), or one of its states (`req.state`, ADR 0037). A paused board starts no card in line
        and opens no routine, its capacity untouched; the cards at work finish. A paused state places no card that was not there when
        it was paused. Kept by the ledger, the machine's, like the capacities; pausing what is paused keeps its first time."""
        del caller  # a setting of this machine, not of the instance's history
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            at = self._clock() if req.paused else ""
            if not req.state:
                self._store.set_board_pause(b.id, at)
                return PauseView(board=b.id, paused=req.paused)
            known = [] if rd.problem(b.definition) else [s.id for s in rd.parsed(b.definition).cards.states if not s.end]
            if req.state not in known:
                raise invalid(
                    "STATE", f"le board « {b.id} » n'a pas d'état où l'on travaille nommé {req.state!r} : {', '.join(known) or 'aucun'}"
                )
            self._store.set_state_pause(b.id, req.state, at)
        return PauseView(board=b.id, state=req.state, paused=req.paused)

    def paused(self, key: str) -> bool:
        """Whether the board is paused. What the Card brick holds its cards and routines to."""
        with self._lock:
            return bool(self._store.board_paused(self._reading.need(key).id))

    def state_pause(self, key: str) -> dict[str, str]:
        """The board's states that are paused, with since when. What the Card brick holds its cards to."""
        with self._lock:
            return self._store.state_pause(self._reading.need(key).id)

    def set_queue_share(self, key: str, req: SetQueueShare, caller: Caller = DIRECTOR) -> QueueShareView:
        """How many of the jobs the board's sessions ask the queue to run may run at once: 0 lifts it. Kept by the ledger, the machine's, not
        the file's (ADR 0034, D1; ADR 0052), and the Director's to set: a session that tries is refused, a guard against a mistake, never a
        boundary (ADR 0018). The queue is told it by the composition root, which Board does not call."""
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", "seul le Directeur règle la part de la file d'un board")
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            self._store.set_queue_share(b.id, req.value)
        return QueueShareView(board=b.id, share=req.value)

    def queue_share(self, key: str) -> int:
        """How many of the board's jobs the queue lets run at once; 0: none. What `build.py` hands the queue."""
        with self._lock:
            return self._store.queue_share(self._reading.need(key).id)

    def apply_preset(self, key: str, req: ApplyPreset, caller: Caller = DIRECTOR) -> BoardView:
        """One of the board's presets (ADR 0054) applied in one transaction: it sets what it names, the board's capacity, the capacity
        of its states, its paused states (the others are resumed), and leaves the rest, the board's pause included. Kept by the ledger,
        the machine's: the file is not rewritten. Returns the board."""
        del caller  # a setting of this machine, not of the instance's history
        first = tuple(self._first())
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            known = () if rd.problem(b.definition) else rd.parsed(b.definition).presets
            p = next((x for x in known if x.id == req.preset), None)
            if p is None:
                raise not_found(
                    "PRESET", f"le board « {b.id} » n'a pas de preset {req.preset!r} : {', '.join(x.id for x in known) or 'aucun'}"
                )
            if p.capacity is not None:
                self._store.set_capacity(b.id, p.capacity)
            for state, n in p.states:
                self._store.set_state_capacity(b.id, state, n)
            if p.paused is not None:
                now, held = self._clock(), self._store.state_pause(b.id)
                for state in held.keys() - set(p.paused):
                    self._store.set_state_pause(b.id, state, "")
                for state in p.paused:
                    self._store.set_state_pause(b.id, state, now)
            self._store.set_preset(b.id, p.id)
            return self._reading.view(
                b,
                self._reading.names(b),
                capacity=self._store.capacity(b.id),
                by_state=self._reading.state_capacity(b),
                paused=self._store.state_pause(b.id),
                halted=bool(self._store.board_paused(b.id)),
                applied=p.id,
                first=first,
            )
