"""service: `Boards`, the deep module of the Board brick. Its files, its table and its master sit behind its verbs:

  create(req, caller)       a new board asked for: a session (`board:<id>` owns it, role `board-author`) starts in the instance's
                            repository, writes `boards/<id>.toml` from the Director's brief, checks it and commits it; the pass
                            registers the board once its file is there. In an instance only.
  check(text)               a definition read as a board, or its first mistake refused (what the author session runs)
  edit(key, text, caller)   its definition replaced: checked whole, written to its file and adopted; a mistake is refused, nothing changes
  get(key)                  a board: its active definition, its file beside it, the sessions it owns and its master among them
  list(query=)              the boards, by id, those being created, and the files of the folder that are no board yet (and why)
  active()                  every board as its active definition says, read from the ledger alone: cheap enough to poll
  tell(key, text, caller)   a message to the board's master, started on the first one (`board:<id>` owns it, role `board-master`)
  designate(key, path, caller)   the path of its clone on this machine ("": none, Debussy's in the instance's runtime)
  clone(key, caller)        its clone made where it belongs, if none is there: `git clone` of its repository (its file's, or the Product)
  ask_type(key, req, caller)   a card type asked for: the board's author session (`author-<id>`) is told to write it in its file
  sync()                    the engine's pass: a new valid file is registered, a valid edited file adopted, a mistaken one left aside

and, for the Card brick, which asks its card's board before it writes a state or a type (`type`: the card's; one the board does
not declare, or "", is a card off its type, moved by the board alone):

  birth(board, type="")              the type a new card is of (`type`, else the board's first) and the state it is born in
  admit(board, type, state, to)      a card at `state` may enter `to`, or the refusal says why (`model.admit`)
  moves(board, type, state)          each other state of the board, and why a card at `state` may not enter it now, by `admit`
  retype(board, type, state, to)     a card at `state` may become a `to`, or the refusal says why (`model.retype`)
  retypes(board, type, state)        each other type of the board, and why a card at `state` may not take it now, by `retype`
  outcome(board, state)              where a card at `state` stands: "success", "failure", or "" (in progress)

A board whose active definition no longer reads (the grammar changed since it was adopted) is listed and shown with why; it takes no
card and moves none until its file reads and is adopted.

Without an instance there is no folder of boards: nothing can be created or edited, and the pass reads nothing. The file is what the
Director edits; the ledger keeps the active definition, the last valid text of the file, so a file edited into a
mistake never leaves a board without its states, and the path designated for its clone, which is this machine's, not the file's.
Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE).

The ledger's lock guards its connection, nothing else: the folder is read and written, and `Sessions.tell` called (it launches a
process once its own transaction is committed), with the lock released. A file is read before the transaction that decides on it,
and the ledger it is compared with is read inside; a file is written before the transaction that adopts it, so a ledger that failed
to adopt it is caught up by the pass."""

from __future__ import annotations

import builtins
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from debussy.board import clones
from debussy.board import model as d
from debussy.board.files import BoardFiles
from debussy.board.store import BoardEntry, BoardStore
from debussy.board.views import (
    BoardDetail,
    BoardListing,
    BoardView,
    Checked,
    CloneView,
    FileView,
    MoveView,
    NewBoard,
    NewType,
    Pending,
    RetypeView,
    Synced,
    Unloaded,
)
from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions, SessionView, Start, Tell, Told


@lru_cache(maxsize=64)
def _read(text: str) -> tuple[d.Definition, str]:
    """An active definition, read once, and "" ; or, when the grammar no longer reads it, an empty board and why."""
    try:
        return d.parse(text), ""
    except DomainError as e:
        return d.Definition(name="", states=(), columns=()), e.why


def _parsed(b: BoardEntry) -> d.Definition:
    """A board's active definition, or refused when it no longer reads: nothing is decided on a board that cannot be read."""
    x, problem = _read(b.definition)
    if problem:
        raise refused("UNREADABLE", f"la définition active du board {b.id} ne se lit plus ({problem}) : corrigez son fichier")
    return x


def _shown(b: BoardEntry, product: str) -> BoardView:
    """A board as the lists and its page show it, readable or not."""
    x, problem = _read(b.definition)
    return BoardView.of(b, x if not problem else d.Definition(name=b.name, states=(), columns=()), product, problem)


class Boards:
    def __init__(
        self,
        ledger: Ledger,
        sessions: Sessions,
        files: BoardFiles | None,
        *,
        cwd: str = "",
        instance: str = "",
        product: str = "",
        clones_at: Path | None = None,
        remote: Callable[[str], str] = clones.github,
        clock: Callable[[], str] = now,
    ):
        """`files`: the instance's folder of boards (None: Debussy runs for no instance); `cwd`: the instance's repository, where its
        sessions work; `instance`: its name; `product`: its Product (owner/name), a board's repository by default; `clones_at`: where
        Debussy makes a board's clone when no path is designated (`<runtime>/clones`); `remote`: a repository's URL."""
        self._store, self._sessions, self._files, self._clock = BoardStore(ledger), sessions, files, clock
        self._cwd, self._instance, self._product, self._clones, self._remote = cwd, instance, product, clones_at, remote
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def create(self, req: NewBoard, caller: Caller = DIRECTOR) -> Told:
        """A board asked for: its author session starts in the instance's repository, told what to write. The board exists once its
        file is there and valid (the pass registers it); until then the list shows it as pending."""
        id, files = d.checked_id(req.id), self._folder()
        repository, clone = d.checked_repository(req.repository), _checked_path(req.clone)
        name, on_file = req.name.strip() or id, files.read(id) is not None
        with self._lock:
            if self._store.board(id) is not None or on_file:
                raise refused("EXISTS", f"le board {id} existe déjà ({files.path(id)})")
            if authors := self._authors(id):
                raise refused("CREATING", f"le board {id} est déjà en création : session {authors[0].name}")
        start = Start(owner=f"board:{id}", role=d.AUTHOR_ROLE, title=f"Création du board {name}", cwd=self._cwd)
        prompt = d.author_prompt(id, name, req.brief, self._instance, "" if repository == self._product else repository)
        told = self._sessions.tell(Tell(name=f"author-{id}", text=prompt, start=start), caller)  # a second author is refused there
        with self._lock, self._store.transaction():
            self._store.designate(id, clone)  # kept by its id: the board exists once the pass registers its file
        return told

    @staticmethod
    def check(text: str) -> Checked:
        x = d.parse(text)
        return Checked(name=x.name, states=[s.id for s in x.states], types=[t.id for t in x.types])

    def edit(self, key: str, text: str, caller: Caller = DIRECTOR) -> BoardView:
        del caller  # who edits is kept by the instance's repository, which versions the file
        x, files = d.parse(text), self._folder()
        with self._lock:
            id = self._need(key).id
        files.write(id, text)
        with self._lock, self._store.transaction():
            b = self._need(id)
            if text != b.definition:
                self._store.adopt(b.id, x.name, text, self._clock())
            return BoardView.of(self._need(key), x, self._product)

    def tell(self, key: str, text: str, caller: Caller = DIRECTOR) -> Told:
        """A message to the board's master: the session the board owns in the role `board-master`, woken even archived; the first
        message starts it, with the board's instructions and a brief of the board before the message."""
        b, master = self._master_of(key)
        if master is None:
            x = _parsed(b)
            start = Start(owner=f"board:{b.id}", role=d.MASTER_ROLE, title=f"Master du board {x.name}", model=x.master.model, cwd=self._cwd)
            try:
                return self._sessions.tell(Tell(name=f"master-{b.id}", text=f"{d.brief(b.id, x)}\n\n---\n\n{text}", start=start), caller)
            except DomainError as e:  # EXISTS: another message started it between the lookup and the start
                if e.code != "EXISTS" or (master := self._master_of(key)[1]) is None:
                    raise
        return self._sessions.tell(Tell(name=master.id, text=text), caller)

    def ask_type(self, key: str, req: NewType, caller: Caller = DIRECTOR) -> Told:
        """A card type asked of the board: its author session (`author-<id>`, owned by the board, role `board-author`), woken even
        archived, or started if the board was written by hand, is told to write it in the board's file. The type exists once the pass
        adopts the file. Refused if the board already declares it."""
        type = d.checked_type(req.id)
        self._folder()  # in an instance only: the author writes in its repository
        with self._lock:
            b = self._need(key)
            x = _parsed(b)
        if x.card_type(type) is not None:
            raise refused("EXISTS", f"le board {b.id} a déjà un type {type}")
        prompt = d.type_prompt(b.id, type, req.label.strip() or type, req.brief)
        with self._lock:
            authors = sorted((s for s in self._owned(b.id) if s.role == d.AUTHOR_ROLE), key=lambda s: s.archived)
        if authors:  # the one that wrote the board, woken even archived
            return self._sessions.tell(Tell(name=authors[0].id, text=prompt), caller)
        start = Start(owner=f"board:{b.id}", role=d.AUTHOR_ROLE, title=f"Création du board {x.name}", cwd=self._cwd)
        return self._sessions.tell(Tell(name=f"author-{b.id}", text=prompt, start=start), caller)

    def designate(self, key: str, path: str, caller: Caller = DIRECTOR) -> CloneView:
        """The board's clone at `path`, an absolute path of this machine ("": none, Debussy's in the instance's runtime)."""
        del caller  # a path of this machine, not of the instance's history: nothing keeps who designated it
        p = _checked_path(path)
        with self._lock, self._store.transaction():
            id = self._need(key).id
            self._store.designate(id, p)
            where = self._clone_path(id)
        return _clone_view(where, bool(p))

    def clone(self, key: str, caller: Caller = DIRECTOR) -> CloneView:
        """The board's clone made where it belongs, if no git clone is there: `git clone` of its repository, with the lock released."""
        del caller
        with self._lock:
            b = self._need(key)
            repository, where, designated = (
                _parsed(b).repository or self._product,
                self._clone_path(b.id),
                bool(self._store.clone(b.id)),
            )
        if not repository:
            raise not_found(
                "NO_REPOSITORY", f"le board {b.id} n'a pas de dépôt : son fichier n'en nomme pas, et l'instance n'a pas de Product"
            )
        if where is None:
            raise not_found("NO_INSTANCE", "Debussy tourne pour aucune instance : désignez un chemin pour le clone du board")
        if not clones.present(where):
            clones.make(self._remote(repository), where)
        return _clone_view(where, designated)

    def sync(self) -> Synced:
        """The boards' folder read into the ledger: a valid file with no board is registered (by the engine), a valid file that
        differs from its board's active definition is adopted; an invalid one is left aside, its board staying as it was. Idempotent."""
        caller = engine("sweep")
        registered: builtins.list[str] = []
        adopted: builtins.list[str] = []
        if self._files is None:
            return Synced()
        found = [(id, self._files.read(id)) for id in self._files.ids() if d.ID.fullmatch(id)]
        with self._lock, self._store.transaction():
            for id, text in found:
                b = self._store.board(id)
                if text is None or (b is not None and text == b.definition):
                    continue
                try:
                    x = d.parse(text)
                except DomainError:
                    continue
                at = self._clock()
                if b is None:
                    self._store.add(BoardEntry(id, x.name, text, at, at, caller))
                    registered.append(id)
                else:
                    self._store.adopt(id, x.name, text, at)
                    adopted.append(id)
        return Synced(registered=registered, adopted=adopted)

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> BoardDetail:
        with self._lock:
            b = self._need(key)
            owned, where, designated = self._owned(b.id), self._clone_path(b.id), bool(self._store.clone(b.id))
        return BoardDetail(
            board=_shown(b, self._product),
            definition=b.definition,
            file=self._file(b),
            clone=_clone_view(where, designated),
            master=self._master(owned),
            sessions=owned,
        )

    def list(self, *, query: str = "", limit: int = 0, offset: int = 0) -> BoardListing:
        """The boards, by id, narrowed by `query` (a text searched in the id and the name). A page: `limit` boards (0: all) after
        `offset` skipped; `total` says how many match. `pending`: the boards being created (their author session, until the pass
        registers them); `unloaded`: the files of the folder that are no board (yet), and why."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des boards, pas {limit}, {offset}")
        with self._lock:
            found, known, total = (
                self._store.listed(query=query, limit=limit, offset=offset),
                self._store.ids(),
                self._store.counted(query=query),
            )
            pending = [
                Pending(id=board, session=s.name, status=s.status)
                for s in self._sessions.list(role=d.AUTHOR_ROLE).sessions
                if (board := s.owner.removeprefix("board:")) not in known
            ]
        return BoardListing(
            boards=[_shown(b, self._product) for b in found],
            total=total,
            unloaded=self._unloaded(known),
            pending=pending,
        )

    def active(self) -> builtins.list[BoardView]:
        """Every board as its active definition says, by id, read from the ledger alone (no file, no clone, no session)."""
        with self._lock:
            found = self._store.listed()
        return [_shown(b, self._product) for b in found]

    def birth(self, board: str, type: str = "") -> tuple[str, str]:
        """The type a new card of `board` is of (`type`, else the board's first) and the state it is born in; a board still being
        written by its author session is not there yet, and says so."""
        with self._lock:
            b = self._store.board(d.key(board))
            if b is None and (authors := self._authors(board)):
                raise not_found("UNKNOWN", f"le board {board} est encore en création (session {authors[0].name}) : pas encore de carte")
            t, state = d.birth(_parsed(self._need(board)), type)
            return t.id, state

    def admit(self, board: str, type: str, state: str, to: str) -> None:
        with self._lock:
            d.admit(_parsed(self._need(board)), type, state, to)

    def moves(self, board: str, type: str, state: str) -> builtins.list[MoveView]:
        """Each state of `board` but `state`, with why a card of `type` at `state` may not enter it now (`refused`; empty: it may):
        what the console offers is what `admit` then lets through."""
        with self._lock:
            x = _parsed(self._need(board))
        return [MoveView(state=s.id, label=s.label, refused=why) for s, why in d.moves(x, type, state)]

    def retype(self, board: str, type: str, state: str, to: str) -> None:
        with self._lock:
            d.retype(_parsed(self._need(board)), type, state, to)

    def retypes(self, board: str, type: str, state: str) -> builtins.list[RetypeView]:
        """Each type of `board` but `type`, with why a card at `state` may not take it now (`refused`; empty: it may), by `retype`."""
        with self._lock:
            x = _parsed(self._need(board))
        return [RetypeView(type=t.id, label=t.label, refused=why) for t, why in d.retypes(x, type, state)]

    def outcome(self, board: str, state: str) -> d.Outcome:
        with self._lock:
            return d.outcome(_read(self._need(board).definition)[0], state)

    # --------------------------------------------------------------------------------------------------------------- internals

    def _need(self, key: str) -> BoardEntry:
        b = self._store.board(d.key(key))
        if b is None:
            raise not_found("UNKNOWN", f"pas de board {key!r}")
        return b

    def _master_of(self, key: str) -> tuple[BoardEntry, SessionView | None]:
        with self._lock:
            b = self._need(key)
            return b, self._master(self._owned(b.id))

    def _folder(self) -> BoardFiles:
        if self._files is None:
            raise not_found(
                "NO_INSTANCE", "Debussy tourne pour aucune instance : un board est un fichier d'une instance (boards/<id>.toml)"
            )
        return self._files

    def _authors(self, id: str) -> builtins.list[SessionView]:
        """The sessions writing the board `id`, not archived."""
        return self._sessions.list(owner=f"board:{id}", role=d.AUTHOR_ROLE).sessions

    def _owned(self, id: str) -> builtins.list[SessionView]:
        return self._sessions.list(owner=f"board:{id}", archived=None).sessions

    @staticmethod
    def _master(owned: builtins.list[SessionView]) -> SessionView | None:
        """The board's master: its session in the role `board-master`, the one not archived first."""
        masters = sorted((s for s in owned if s.role == d.MASTER_ROLE), key=lambda s: s.archived)
        return masters[0] if masters else None

    def _clone_path(self, id: str) -> Path | None:
        """Where the board's clone is: the path designated, or Debussy's in the instance's runtime (None without one)."""
        designated = self._store.clone(id)
        return Path(designated) if designated else self._clones / id if self._clones else None

    def _file(self, b: BoardEntry) -> FileView:
        if self._files is None:
            return FileView(path="", status="missing")
        path, text = str(self._files.path(b.id)), self._files.read(b.id)
        if text is None:
            return FileView(path=path, status="missing")
        if text == b.definition:
            return FileView(path=path, status="same", text=text)
        try:
            d.parse(text)
        except DomainError as e:
            return FileView(path=path, status="invalid", problem=e.why, text=text)
        return FileView(path=path, status="changed", text=text)

    def _unloaded(self, known: set[str]) -> builtins.list[Unloaded]:
        """The files of the folder that are no board of `known` (read with the lock released), and why."""
        if self._files is None:
            return []
        found = []
        for id in self._files.ids():
            if id in known:
                continue
            path = str(self._files.path(id))
            if not d.ID.fullmatch(id):
                found.append(Unloaded(id=id, path=path, problem="ce nom de fichier n'est pas un id de board (minuscules, chiffres, . _ -)"))
                continue
            try:
                d.parse(self._files.read(id) or "")
            except DomainError as e:
                found.append(Unloaded(id=id, path=path, problem=e.why))
                continue
            found.append(Unloaded(id=id, path=path, problem="valide : la prochaine passe du moteur l'enregistre"))
        return found


def _clone_view(where: Path | None, designated: bool) -> CloneView:
    """The clone at `where`, looked at with the lock released (a stat of the folder)."""
    return CloneView(path=str(where or ""), designated=designated, present=where is not None and clones.present(where))


def _checked_path(text: str) -> str:
    """A path designated for a clone: absolute (`~` is the home), or "" for none."""
    text = text.strip()
    if not text:
        return ""
    path = Path(text).expanduser()
    if not path.is_absolute():
        raise invalid("PATH", f"le chemin d'un clone est absolu, pas {text!r}")
    return str(path)
