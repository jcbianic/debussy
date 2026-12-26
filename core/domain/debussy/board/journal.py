"""journal: `BoardJournal`, the board's lines in the module Journal, written at the owner `board:<id>` and read back as a person reads them.
Private to the brick.

  write(board, caller, kind, text, data)   a line, in the transaction of who decides it (it opens none)
  actors(lines)                            the names of those who signed them
  kind, owners(scope), read(entries)       the module Journal's port `Reader`, which `Boards.reader` gives `build.py`

A line whose stamp is its row's own (a board registered, a definition adopted) is written where the row is."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from typing import Any

from debussy.agent import Assignments
from debussy.board.reading import Reading
from debussy.board.records import LineKind
from debussy.board.store import BoardStore
from debussy.journal import ALL, Entry, Every, Journal, Line, Role
from debussy.kernel.caller import Caller, shown
from debussy.kernel.caller import key as party_key

_ROLES: dict[str, Role] = {
    "created": "opens",
    "defined": "edits",
    "told": "says",
    "note": "says",
    "handover": "hands",
    "incident": "flags",
    "rotation": "closes",
}


class BoardJournal:
    """Board's lines, and its reader for the module Journal: the lines of the owners `board:<id>`, as a person reads them (the board's name, who
    signed them, the agent that plays that session, their role). It never reads a board's definition."""

    kind = "board"

    def __init__(self, reading: Reading, lock: Any, store: BoardStore, agents: Assignments, journals: Journal, clock: Callable[[], str]):
        self._reading, self._lock, self._store = reading, lock, store
        self._agents, self._journals, self._clock = agents, journals, clock

    def write(self, board: str, caller: Caller, kind: LineKind, text: str, data: dict[str, str] | None = None) -> Entry:
        """A line of the board's journal signed by `caller`, in the caller's transaction."""
        return self._journals.write(Entry(f"board:{board}", self._clock(), caller, kind, text, data=data or {}))

    def actors(self, lines: list[Entry]) -> dict[str, str]:
        """The names of those who signed these lines of the journal, which it shows by their names."""
        return self._agents.names(party_key(x.actor) for x in lines)

    def owners(self, scope: str) -> Iterable[str] | Every:
        """The boards a scope reaches: that one at `board:<id>` (refused when there is none), all of them at `*`; none at another."""
        if scope == "*":
            return ALL
        kind, _, ref = scope.partition(":")
        if kind != "board":
            return []
        with self._lock:
            return [f"board:{self._reading.need(ref).id}"]

    def read(self, entries: Sequence[Entry]) -> list[Line]:
        with self._lock:
            named = {e.owner: x.name for e in entries if (x := self._store.board(e.owner.partition(":")[2]))}
        names = self.actors(list(entries))
        played = self._agents.chains.players(e.actor.ref for e in entries if e.actor.kind == "session")
        players = {id: p.persona for id, p in played.items()}
        return [
            Line(
                id=e.id or 0,
                at=e.at,
                actor=party_key(e.actor),
                actor_name=shown(e.actor, names),
                owner=e.owner,
                owner_name=named.get(e.owner, e.owner.partition(":")[2]),
                kind=e.kind,
                text=e.text,
                note=e.data.get("cause", "") if e.kind == "incident" else e.data.get("act", "") if e.kind == "lot" else "",
                about=f"card:{e.data['card']}" if e.kind == "incident" and e.data.get("card") else "",
                role=_ROLES.get(e.kind, "says"),
                player=p.id if p else "",
                player_name=p.name if p else "",
                has_face=p.has_face if p else False,
            )
            for e in entries
            for p in [players.get(e.actor.ref) if e.actor.kind == "session" else None]
        ]
