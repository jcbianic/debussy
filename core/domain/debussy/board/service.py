"""service: `Boards`, the deep module of the Board brick. Its files, its table and its master sit behind its verbs:

  create(req, caller)       a new board asked for: a session (`board:<id>` owns it, role `board-author`) starts in the instance's
                            repository, writes `boards/<id>.toml` from the Director's brief, checks it and commits it; the pass
                            registers the board once its file is there. In an instance only.
  check(text)               a definition read as a board, or its first mistake refused (what the author session runs)
  edit(key, text, caller)   its definition replaced: checked whole, written to its file and adopted; a mistake is refused, nothing changes
  get(key)                  a board: its active definition, its file beside it, the sessions it owns and its master among them
  list(query=)              the boards, by id, those being created, and the files of the folder that are no board yet (and why)
  tell(key, text, caller)   a message to the board's master, started on the first one (`board:<id>` owns it, role `board-master`)
  designate(key, path, caller)   the path of its clone on this machine ("": none, Debussy's in the instance's runtime)
  clone(key, caller)        its clone made, if none is there: `git clone` of its repository (its file's, or the instance's Product)
  sync()                    the engine's pass: a new valid file is registered, a valid edited file adopted, a mistaken one left aside

and, for the Card brick, which asks its card's board before it writes a state:

  first(board)              the state a card of the board is born in
  targets(board, state)     the states a card there may be moved to, by `from` alone
  admit(board, facts, to)   a card with these facts may enter `to`, or the refusal says why (`model.admit`)

Without an instance there is no folder of boards: nothing can be created or edited, and the pass reads nothing. The file is what the
Director edits; the ledger keeps the active definition, the last valid text of the file, so a file edited into a
mistake never leaves a board without its states, and the path designated for its clone, which is this machine's, not the file's. Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE)."""

from __future__ import annotations

import builtins
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from debussy.board import clones
from debussy.board import model as d
from debussy.board.files import BoardFiles
from debussy.board.store import BoardEntry, BoardStore
from debussy.board.views import BoardDetail, BoardListing, BoardView, Checked, CloneView, FileView, NewBoard, Pending, Synced, Unloaded
from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions, SessionView, Start, Tell, Told


@lru_cache(maxsize=64)
def _parsed(text: str) -> d.Definition:
    """An active definition, read once: it was checked when it was adopted."""
    return d.parse(text)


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
        clones: Path | None = None,
        remote: Callable[[str], str] = clones.github,
        clock: Callable[[], str] = now,
    ):
        """`files`: the instance's folder of boards (None: Debussy runs for no instance); `cwd`: the instance's repository, where its
        sessions work; `instance`: its name; `product`: its Product (owner/name), a board's repository by default; `clones`: where
        Debussy makes a board's clone when no path is designated (`<runtime>/clones`); `remote`: a repository's URL."""
        self._store, self._sessions, self._files, self._clock = BoardStore(ledger), sessions, files, clock
        self._cwd, self._instance, self._product, self._clones, self._remote = cwd, instance, product, clones, remote
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def create(self, req: NewBoard, caller: Caller = DIRECTOR) -> Told:
        """A board asked for: its author session starts in the instance's repository, told what to write. The board exists once its
        file is there and valid (the pass registers it); until then the list shows it as pending."""
        id, files = d.checked_id(req.id), self._folder()
        name, repository, clone = req.name.strip() or id, d.checked_repository(req.repository), _checked_path(req.clone)
        with self._lock:
            if self._store.board(id) is not None or files.read(id) is not None:
                raise invalid("EXISTS", f"le board {id} existe déjà ({files.path(id)})")
            if authors := self._authors(id):
                raise invalid("CREATING", f"le board {id} est déjà en création : session {authors[0].name}")
            start = Start(owner=f"board:{id}", role=d.AUTHOR_ROLE, title=f"Création du board {name}", cwd=self._cwd)
            prompt = d.author_prompt(id, name, req.brief, self._instance, "" if repository == self._product else repository)
            told = self._sessions.tell(Tell(name=f"author-{id}", text=prompt, start=start), caller)
            with self._store.transaction():
                self._store.designate(id, clone)  # kept by its id: the board exists once its file is registered
            return told

    @staticmethod
    def check(text: str) -> Checked:
        x = d.parse(text)
        return Checked(name=x.name, start=x.start, states=[s.id for s in x.states])

    def edit(self, key: str, text: str, caller: Caller = DIRECTOR) -> BoardView:
        del caller  # who edits is kept by the instance's repository, which versions the file
        x, files = d.parse(text), self._folder()
        with self._lock, self._store.transaction():
            b = self._need(key)
            files.write(b.id, text)
            if text != b.definition:
                self._store.adopt(b.id, x.name, text, self._clock())
            return BoardView.of(self._need(key), x, self._product)

    def tell(self, key: str, text: str, caller: Caller = DIRECTOR) -> Told:
        """A message to the board's master: the session the board owns in the role `board-master`, woken even archived; the first
        message starts it, with the board's instructions and a brief of the board before the message."""
        with self._lock:
            b = self._need(key)
            master = self._master(self._owned(b.id))
            if master is not None:
                return self._sessions.tell(Tell(name=master.id, text=text), caller)
            x = _parsed(b.definition)
            start = Start(owner=f"board:{b.id}", role=d.MASTER_ROLE, title=f"Master du board {x.name}", model=x.master.model, cwd=self._cwd)
            return self._sessions.tell(Tell(name=f"master-{b.id}", text=f"{d.brief(b.id, x)}\n\n---\n\n{text}", start=start), caller)

    def designate(self, key: str, path: str, caller: Caller = DIRECTOR) -> CloneView:
        """The board's clone at `path`, an absolute path of this machine ("": none, Debussy's in the instance's runtime)."""
        del caller  # nothing keeps who designated it: a path of this machine, not of the instance's history
        p = _checked_path(path)
        with self._lock, self._store.transaction():
            b = self._need(key)
            self._store.designate(b.id, p)
            return self._clone(b.id)

    def clone(self, key: str, caller: Caller = DIRECTOR) -> CloneView:
        """The board's clone made where it belongs, if no git clone is there: `git clone` of its repository, with the lock released."""
        del caller
        with self._lock:
            b = self._need(key)
            repository, path = _parsed(b.definition).repository or self._product, self._clone_path(b.id)
        if not repository:
            raise invalid(
                "NO_REPOSITORY", f"le board {b.id} n'a pas de dépôt : son fichier n'en nomme pas, et l'instance n'a pas de Product"
            )
        if path is None:
            raise not_found("NO_INSTANCE", "Debussy tourne pour aucune instance : désignez un chemin pour le clone du board")
        if not clones.present(path):
            clones.make(self._remote(repository), path)
        with self._lock:
            return self._clone(b.id)

    def sync(self) -> Synced:
        """The boards' folder read into the ledger: a valid file with no board is registered (by the engine), a valid file that
        differs from its board's active definition is adopted; an invalid one is left aside, its board staying as it was. Idempotent."""
        caller = engine("sweep")
        registered: builtins.list[str] = []
        adopted: builtins.list[str] = []
        if self._files is None:
            return Synced()
        with self._lock, self._store.transaction():
            for id in self._files.ids():
                text, b = self._files.read(id), self._store.board(id) if d.ID.fullmatch(id) else None
                if text is None or not d.ID.fullmatch(id) or (b is not None and text == b.definition):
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
            owned = self._owned(b.id)
            return BoardDetail(
                board=BoardView.of(b, _parsed(b.definition), self._product),
                definition=b.definition,
                file=self._file(b),
                clone=self._clone(b.id),
                master=self._master(owned),
                sessions=owned,
            )

    def list(self, *, query: str = "", limit: int = 0, offset: int = 0) -> BoardListing:
        """The boards, by id, narrowed by `query` (a text searched in the id and the name). A page: `limit` boards (0: all) after
        `offset` skipped; `total` says how many match. `pending`: the boards being created (their author session, until the pass
        registers them); `unloaded`: the files of the folder that are no board (yet), and why."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"limit and offset are counts of boards: {limit}, {offset}")
        with self._lock:
            found, known = self._store.listed(query=query, limit=limit, offset=offset), self._store.ids()
            return BoardListing(
                boards=[BoardView.of(b, _parsed(b.definition), self._product) for b in found],
                total=self._store.counted(query=query),
                unloaded=self._unloaded(),
                pending=[
                    Pending(id=board, session=s.name, status=s.status)
                    for s in self._sessions.list(role=d.AUTHOR_ROLE).sessions
                    if (board := s.owner.removeprefix("board:")) not in known
                ],
            )

    def first(self, board: str) -> str:
        with self._lock:
            return _parsed(self._need(board).definition).start

    def targets(self, board: str, state: str) -> builtins.list[str]:
        """The states a card at `state` may be moved to on `board`, by `from` alone (`admit` judges the rest)."""
        with self._lock:
            return builtins.list(d.targets(_parsed(self._need(board).definition), state))

    def admit(self, board: str, facts: d.Facts, to: str) -> None:
        with self._lock:
            d.admit(_parsed(self._need(board).definition), facts, to)

    # --------------------------------------------------------------------------------------------------------------- internals

    def _need(self, key: str) -> BoardEntry:
        b = self._store.board(d.key(key))
        if b is None:
            raise not_found("UNKNOWN", f"pas de board {key!r}")
        return b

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

    def _clone(self, id: str) -> CloneView:
        path = self._clone_path(id)
        return CloneView(path=str(path or ""), designated=bool(self._store.clone(id)), present=path is not None and clones.present(path))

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

    def _unloaded(self) -> builtins.list[Unloaded]:
        if self._files is None:
            return []
        known, found = self._store.ids(), []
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


def _checked_path(text: str) -> str:
    """A path designated for a clone: absolute (`~` is the home), or "" for none."""
    text = text.strip()
    if not text:
        return ""
    path = Path(text).expanduser()
    if not path.is_absolute():
        raise invalid("PATH", f"le chemin d'un clone est absolu, pas {text!r}")
    return str(path)
