"""reading: `Reading`, what every part of the brick reads of one board: its row, its active definition and its place on this machine.
Private to the brick: `Boards` and the modules beside it share the one it builds.

  need(key), need_read(key)       the board's row, refused when there is none: the first under the caller's lock, the second takes it
  active(board)                   its id and its active definition; refused when there is none, still in creation, or no longer read
  own(), rules(board), cycles(board), holding(key), workdir(board)    what the verbs of `Boards` of these names answer
  state_capacity(b)               the capacities of its states that count, under the caller's lock
  names(*boards), place(id)       who asked for them, by their names; where it stands among the instance's groups
  view(b, names, …)               the board as its active definition reads, with what the caller read of it in the ledger: reads none itself
  repository_of(b, id)            one of its repositories by its id in the board: what the ledger keys it by, its id, its owner/name
  clone_path(id, which)           where the clone of one of its repositories is, there or not, under the caller's lock
  clone_of(board), folder_of(board)    the folder of its clone when it is there; the folder of its own conversations, made now
  cards(), read_cards(read, none), carried(board)    the Card brick when there is one, what it says of a board, the cards of each lot

and, of a definition's text or of a board's row, what each reads alone: `parsed`, `checked`, `problem`, `read`, `is_self`, `without_model`;
`places` and `order` (where the instance's groups put the boards), `present` (a clone's folder) and `conversations` (those with a board's steward).

It holds no `Boards`: it is given the store, the ledger's lock, the assignments, and what the composition root answers. The lock is
re-entrant, so a read made under it may open it again; a folder is looked at, or made, with it released."""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any, TypeVar

from debussy.agent import Assignments, AssignmentView
from debussy.board import definition, grammar
from debussy.board import model as d
from debussy.board.files import FOLDER, SUFFIX
from debussy.board.model import steward_name
from debussy.board.records import BoardEntry
from debussy.board.rules import Rules, ranked
from debussy.board.store import BoardStore
from debussy.board.views import ArtifactRank, BoardView, Holding
from debussy.card import Cards
from debussy.cycle import Cycles
from debussy.kernel.caller import key as party_key
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import Archive, Group


@lru_cache(maxsize=64)
def parsed(text: str) -> definition.Definition:
    """A definition, read once: an active one was checked when it was adopted, though a grammar changed since may refuse it."""
    return grammar.parse(text)


def checked(text: str, agents: Collection[str]) -> definition.Definition:
    """A definition checked whole, the agents its posts take declared by the instance or the core (`agents`, their ids): before it is
    adopted. The text is read once (`parsed`), its agents checked each time: the instance's may have changed."""
    x = parsed(text)
    grammar.held(x, agents)
    return x


def problem(text: str) -> str:
    """Why a definition does not read, its first mistake; empty when it reads."""
    try:
        parsed(text)
    except DomainError as e:
        return e.why
    return ""


def read(b: BoardEntry) -> definition.Definition:
    """The board's active definition, or refused when it no longer reads: what its cards ask waits for its file to be repaired."""
    try:
        return parsed(b.definition)
    except DomainError as e:
        raise refused(
            "UNREADABLE", f"le board {b.id} ne se lit plus ({e.why}) : réparez boards/{b.id}.toml, son steward peut vous y aider"
        ) from None


def without_model(b: BoardEntry) -> str:
    """The board's id, refused when its file takes a model: the post's board has no repository (ADR 0051), so no clone nor issues."""
    if not problem(b.definition) and parsed(b.definition).model:
        raise refused("MODEL", f"le board {b.id} prend le modèle {parsed(b.definition).model} : il n'a pas de dépôt")
    return b.id


def is_self(text: str) -> bool:
    """Whether an active definition says `self`; one that no longer reads does not."""
    try:
        return parsed(text).is_self
    except DomainError:
        return False


def places(groups: Sequence[Group]) -> Callable[[str], tuple[str, int]]:
    """Where each board stands among the instance's `groups`: its group's name ("" for none) and its rank. A board no group names is in
    the one after them all; a group of no board still holds its rank."""
    named = {id: (name, n) for n, (name, ids) in enumerate(groups) for id in ids}
    return lambda id: named.get(id, ("", len(groups)))


def order(groups: Sequence[Group]) -> Callable[[str], tuple[int, int, str]]:
    """What sorts boards, by their ids, as the instance's `groups` say: by group, then in the order of its list, then by id."""
    order = {id: n for _, ids in groups for n, id in enumerate(ids)}
    place = places(groups)
    return lambda id: (place(id)[1], order.get(id, 0), id)


def present(where: Path) -> bool:
    """Whether the folder of a clone is there: who makes it (an agent, a person) and how is not Debussy's."""
    return where.is_dir()


def conversations(assignments: Sequence[AssignmentView], board: str) -> list[AssignmentView]:
    """The board's conversations with its steward, newest first: its assignments born with the thread `steward`."""
    return [a for a in assignments if a.thread == "steward"]


T = TypeVar("T")


class Reading:
    def __init__(
        self,
        lock: Any,
        store: BoardStore,
        agents: Assignments,
        *,
        cwd: str,
        product: str,
        clones_at: Path | None,
        folders_at: Path | None,
        groups: Callable[[], Sequence[Group]],
        archive: Callable[[], Archive | None],
        cards: Callable[[], Cards] | None,
    ):
        """`lock`: the ledger's; `cwd`: the instance's repository; `product`: its Product, a board's repository by default; `clones_at`: where a
        board's clone is when no path is designated; `folders_at`: where a board with no clone keeps its conversations' folder, `<id>` in it
        (ADR 0121; None: the instance's); `groups`, `archive`: the instance's `[[groups]]` and `[archive]`, read at each ask; `cards`: the Card
        brick, handed late (None: a board wired with no cards)."""
        self._lock, self._store, self._agents = lock, store, agents
        self._cwd, self._product, self._clones, self._folders = cwd, product, clones_at, folders_at
        self._groups, self._archive, self._cards_of = groups, archive, cards

    def need(self, key: str) -> BoardEntry:
        b = self._store.board(d.key(key))
        if b is None:
            raise not_found("UNKNOWN", f"pas de board {key!r}")
        return b

    def need_read(self, key: str) -> BoardEntry:
        with self._lock:
            return self.need(key)

    def active(self, board: str) -> tuple[str, definition.Definition]:
        """The board's id and its active definition, read from the ledger alone; refused as `rules` is."""
        with self._lock:
            b = self._store.board(d.key(board))
            if b is None and (founding := self._founding(board)):
                raise not_found("UNKNOWN", f"le board {board} est encore en création (agent {founding[0].name}) : pas encore de carte")
            b = b or self.need(board)
        return b.id, read(b)

    def _founding(self, id: str) -> list[AssignmentView]:
        """The conversations of the Board Steward of `id`, not archived: of a board not registered, those writing its file."""
        return conversations(self._agents.list(owner=f"board:{id}", named=False).assignments, id)

    def own(self) -> str:
        """The id of the instance's own board, or "" when none says `self` (`Boards.own`)."""
        with self._lock:
            return next((b.id for b in self._store.listed() if is_self(b.definition)), "")

    def rules(self, board: str) -> Rules:
        """The board's rules, its active definition read once (`Boards.rules`)."""
        id, x = self.active(board)
        return Rules.of(id, x, self._archive(), self.own, lambda: self._cloned(id))

    def _cloned(self, id: str) -> bool:
        with self._lock:
            return bool(self._store.clone(id))

    def cycles(self, board: str) -> Cycles:
        """The board's cycles, read the same way (`Boards.cycles`)."""
        return self.active(board)[1].cycles

    def holding(self, key: str) -> Holding:
        """What a board has set aside on this machine for its stewards (`Boards.holding`): the ledger alone, two reads."""
        with self._lock:
            proofs, off, kept = self._store.proofs(key), self._store.posts_off(key), self._store.watchers(key)
        told = proofs.get("stage", {})
        return Holding(
            off=off,
            staged=told,
            handed={c: (steward_name(key, k[0]), *k) for c, k in told.items() if len(k) == 2 and f"stage:{k[0]}" not in off},
            kept=kept,
            stopped=proofs.get("watch", {}),
            judged={k: v for k, v in proofs.items() if k.startswith("target-")},
        )

    def state_capacity(self, b: BoardEntry) -> dict[str, int]:
        """The capacities that count for the board: the ledger's, for the states its file declares. A state it no longer declares keeps
        its row and counts for nothing; it gets its capacity back if a state of the same id returns. A file that does not read gives
        all the ledger keeps: its states are unknown, and a broken file must not lift a limit the pass applies. Under the lock."""
        kept = self._store.state_capacity(b.id)
        if problem(b.definition):
            return kept
        declared = {s.id for s in parsed(b.definition).cards.states}
        return {state: n for state, n in kept.items() if state in declared}

    def names(self, *boards: BoardEntry) -> dict[str, str]:
        """The names of those who asked for these boards, which a view shows by their names (`kernel.caller.shown`)."""
        return self._agents.names(party_key(b.requester) for b in boards)

    def place(self, id: str) -> tuple[str, int]:
        return places(self._groups())(id)

    def view(
        self,
        b: BoardEntry,
        names: Mapping[str, str],
        groups: Sequence[d.IssueGroup] = (),
        capacity: int = 0,
        by_state: Mapping[str, int] | None = None,
        paused: Mapping[str, str] | None = None,
        halted: bool = False,
        applied: str = "",
        place: tuple[str, int] = ("", 0),
        first: Sequence[str] = (),
        lots: Sequence[d.Lot] = (),
    ) -> BoardView:
        """The board as its active definition reads, or with why it no longer reads (`names`: those of its requester, `Reading.names`;
        `groups`, `capacity`, `by_state`, `paused` (its states') and `halted` (the board itself), `place` (its group, `Reading.place`): what the ledger keeps of it, read with the board by the caller, under the ledger's lock: the view
        reads no ledger)."""
        why = problem(b.definition)
        if why:
            return BoardView.unreadable(b, why, names, capacity, by_state, paused, halted, place, groups).with_lots(lots)
        view = BoardView.of(
            b,
            parsed(b.definition),
            names,
            self._product,
            groups,
            capacity,
            by_state,
            paused,
            halted,
            place,
            applied,
            f"{FOLDER}/{b.id}{SUFFIX}",
        )
        declared = {a.id for t in view.types for a in t.artifacts}
        view.with_lots(lots)
        view.artifacts_first = [ArtifactRank(type=t, origin=o) for t, o in ranked(parsed(b.definition).artifacts_first, first, declared)]
        return view.named(self._agents.agent_names({p.agent for p in view.posts()}))

    def workdir(self, board: str) -> str:
        """Where the board's sessions that work on its cards work, looked at with the lock released (`Boards.workdir`)."""
        with self._lock:
            where = self.clone_path(self.need(board).id)
        return str(where) if where is not None and present(where) else self._cwd

    def clone_of(self, board: str) -> str:
        """The folder of the board's clone when it is there, else "" (looked at with the lock released)."""
        with self._lock:
            where = self.clone_path(board)
        return str(where) if where is not None and present(where) else ""

    def folder_of(self, board: str) -> str:
        """The folder of a board's own conversations when it has no clone, made now: `<runtime>/boards/<id>` (ADR 0121, D4), the
        instance's folder only for a brick wired without one. Never the instance's root for a board of an instance."""
        if self._folders is None:
            return self._cwd
        folder = self._folders / board
        folder.mkdir(parents=True, exist_ok=True)
        return str(folder)

    def clone_path(self, id: str, which: str = "") -> Path | None:
        """Where the clone of the board's repository is (`which`: "" its default one, else its id): the path designated, or Debussy's in
        the instance's runtime, `<board>` for the default repository and `<board>+<id>` for another (None without a runtime)."""
        designated = self._store.clone(id, which)
        if designated:
            return Path(designated)
        return self._clones / (f"{id}+{which}" if which else id) if self._clones else None

    def repository_of(self, b: BoardEntry, repository: str, tolerant: bool = False) -> tuple[str, str, str]:
        """A repository of the board by its id ("": the default one): what the ledger keys its clone by (empty for the default one,
        whatever its id), its id, its owner/name. Refused (`invalid`) when the board has no such repository; `tolerant`: a board
        that no longer reads, asked for its default one, has none to name."""
        wanted = repository.strip()
        if tolerant and not wanted and problem(b.definition):
            return "", "", ""
        x = read(b)
        found = definition.repositories_of(x, self._product)
        r = next((r for r in found if (r.id == wanted if wanted else r.default)), None)
        if wanted and r is None:
            known = ", ".join(r.id for r in found) or "il n'en a aucun"
            raise invalid("REPOSITORY", f"le board « {x.name} » n'a pas de dépôt {wanted!r} : {known}")
        return ("" if r is None or r.default else r.id), r.id if r else "", r.repository if r else ""

    def cards(self) -> Cards | None:
        """The Card brick; None when this board is wired with no cards."""
        return None if self._cards_of is None else self._cards_of()

    def read_cards(self, read: Callable[[Cards], T], none: T) -> T:
        """What Card says of a board's cards, by its name; `none` when this board is wired with no cards (a test of Board alone)."""
        return none if self._cards_of is None else read(self._cards_of())

    def carried(self, board: str) -> dict[str, int]:
        """How many cards each lot of the board carries, archived ones too, read from Card with this brick's lock released."""
        return self.read_cards(lambda c: c.reads.lotted(board), {})
