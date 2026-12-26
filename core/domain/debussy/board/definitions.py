"""definitions: `Definitions`, the boards' files kept in step with the definitions the ledger runs. Private to the brick.

  folder()                           the instance's folder of boards, refused (NO_INSTANCE) when Debussy runs for none
  drafted()                          the folder a verb writes and the Director's editor reads: the draft's when there is one
  edited(key, text, caller, verb)    a whole definition checked, written to the board's file, and adopted when that file is the root's
  taken_in()                         the pass over the folder: a new valid file registered, a valid edited one adopted, a mistaken one left
                                     aside, the file of a post's board written when it is missing; the ids registered, the ids adopted
  versions(key)                      the last versions of a board's file as the instance's repository keeps them, each with who signed it
  file(key), unloaded(known), orphans()    a board's file beside its active definition, the files that are no board and why, the
                                     references that lead nowhere

A file is read with the lock released, before the transaction that decides on it, and the ledger it is compared with is read inside. A
row and its line in the journal carry one stamp, so the line is written here, beside the row, not by `BoardJournal`, which stamps its own."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from debussy.agent import Assignments
from debussy.board import definition, poste, versions
from debussy.board import reading as rd
from debussy.board.files import FOLDER, SUFFIX, BoardFiles
from debussy.board.reading import Reading
from debussy.board.records import BoardEntry
from debussy.board.store import BoardStore
from debussy.board.views import BoardVersions, BoardView, FileView, Orphan, Unloaded
from debussy.card import BOARD_ID
from debussy.ids import Ids
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, engine
from debussy.kernel.caller import key as party_key
from debussy.kernel.draft import Draft
from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.kernel.instance import Group
from debussy.kernel.signature import Revision, signers

NOT_EMITTED = "id non émis par Debussy : un board se crée par `debussy board create --name`"  # why a file at a word, not at the form of an emitted id, is left aside


def _for(to: tuple[str, str]) -> str:
    """What a post's board says in `for` to hold the requests of `to`."""
    return "instance" if to[0] == "instance" else f"steward:{to[1]}"


class Definitions:
    def __init__(
        self,
        reading: Reading,
        lock: Any,
        store: BoardStore,
        files: BoardFiles | None,
        draft: Draft,
        ids: Ids,
        agents: Assignments,
        journals: Journal,
        *,
        clock: Callable[[], str],
        product: str,
        groups: Callable[[], Sequence[Group]],
        history: Callable[[Path, str, int], list[Revision] | None],
    ):
        """`files`: the instance's folder of boards (None: Debussy runs for no instance); `draft`: where the verbs write, and say what they did;
        `product`: the instance's, a board's repository by default; `groups`: the instance's `[[groups]]`, read at each ask; `history`: the commits of one file of a
        repository (`git.history`, handed by the composition root: Board names no Git)."""
        self._reading, self._lock, self._store = reading, lock, store
        self._files, self._draft, self._ids = files, draft, ids
        self._agents, self._journals, self._clock = agents, journals, clock
        self._product, self._groups, self._history = product, groups, history

    def folder(self) -> BoardFiles:
        if self._files is None:
            raise not_found(
                "NO_INSTANCE", "Debussy tourne pour aucune instance : un board est un fichier d'une instance (boards/<id>.toml)"
            )
        return self._files

    def drafted(self) -> BoardFiles:
        """The files a verb writes (and the Director's editor reads): the draft's. The pass reads the root's `folder()`: what runs is what was
        aligned, and a gesture is not adopted until its publication has reached the root."""
        root = self.folder()
        drafted = self._draft.root / FOLDER
        return root if drafted == root.folder else BoardFiles(drafted)

    def edited(self, key: str, text: str, caller: Caller, verb: str) -> BoardView:
        x, files = rd.checked(text, self._agents.declared()), self.drafted()
        with self._lock:
            id = self._reading.need(key).id
            self._one_self(id, x)
        files.write(id, text)
        self._recorded(id, verb, caller)
        live = files is self._files
        with self._lock, self._store.transaction():
            b = self._reading.need(id)
            if live and text != b.definition:
                self._adopt(b, x, text, caller)
            b = self._reading.need(key)
            return BoardView.of(
                b,
                x,
                self._reading.names(b),
                self._product,
                self._store.groups(b.id),
                self._store.capacity(b.id),
                self._reading.state_capacity(b),
                self._store.state_pause(b.id),
                bool(self._store.board_paused(b.id)),
                self._reading.place(b.id),
                file=f"{FOLDER}/{b.id}{SUFFIX}",
            )

    def _recorded(self, id: str, verb: str, caller: Caller) -> None:
        self._draft.record([f"{FOLDER}/{id}{SUFFIX}"], f"board {verb} {id}", caller)

    def _adopt(self, b: BoardEntry, x: definition.Definition, text: str, caller: Caller) -> None:
        """The board's new active definition, in the caller's transaction, and its line in the journal."""
        at = self._clock()
        self._store.adopt(b.id, x.name, text, at)
        before = None if rd.problem(b.definition) else rd.parsed(b.definition)
        self._journals.write(Entry(f"board:{b.id}", at, caller, "defined", definition.changed(before, x)))

    def _one_self(self, id: str, x: definition.Definition) -> None:
        """Refused (INVALID) when `x`, the definition of board `id`, says `self` and another board of the instance already does: one
        board is the instance's own. Read in the ledger, under its lock."""
        if not x.is_self:
            return
        other = next((b.id for b in self._store.listed() if b.id != id and rd.is_self(b.definition)), "")
        if other:
            raise invalid(
                "SELF",
                f"les boards {other} et {id} se disent tous deux « self » : un seul board est celui de l'instance elle-même"
                f" ; retirez self = true de l'un des deux (boards/{id}.toml ou boards/{other}.toml)",
            )

    def taken_in(self) -> tuple[list[str], list[str]]:
        """The folder's part of the pass (`Boards.sync`): the files read into the ledger, and read again once the file of a post's board
        that was missing is written; the ids registered, the ids adopted."""
        registered, adopted = self._read_folder()
        if self._write_posts():  # the files just written are read by the same pass
            more, again = self._read_folder()
            registered, adopted = registered + more, adopted + again
        return registered, adopted

    def _read_folder(self) -> tuple[list[str], list[str]]:
        """The folder read into the ledger: the ids registered, the ids adopted."""
        assert self._files is not None
        caller = engine("sweep")
        registered: list[str] = []
        adopted: list[str] = []
        with self._lock:  # before the files: a board deleted since, whose file goes before its rows, is known here
            known = {b.id: b.definition for b in self._store.listed()}
        found = [(id, self._readable(id)) for id in self._files.ids() if BOARD_ID.fullmatch(id)]
        unknown = {id for id, _ in found if id not in known}
        removed = (
            self._draft.removed() if unknown else set()
        )  # the sweep reads the root: only a deletion that waits in the draft keeps a file out
        gone = {id for id in unknown if f"{FOLDER}/{id}{SUFFIX}" in removed}
        found = [(id, text) for id, text in found if text is not None and text != known.get(id) and id not in gone]
        if not found:  # every file is its board's definition: no agent file read, no write transaction (SQLite's write lock) taken
            return registered, adopted
        declared = self._agents.declared()
        with self._lock, self._store.transaction():  # decided again inside, on what the ledger holds now
            for id, text in found:
                b = self._store.board(id)
                if text is None or (b is not None and text == b.definition) or (b is None and (id in known or self._not_emitted(id))):
                    continue
                if id in gone:  # not born again from the root's file while its deletion waits in the draft
                    continue
                try:
                    x = rd.checked(text, declared)
                    self._one_self(id, x)
                except DomainError:
                    continue
                if b is None:
                    at = self._clock()
                    self._store.add(BoardEntry(id, x.name, text, at, at, caller))
                    self._journals.write(Entry(f"board:{id}", at, caller, "created", x.name))
                    registered.append(id)
                else:
                    self._adopt(b, x, text, caller)
                    adopted.append(id)
        return registered, adopted

    def _write_posts(self) -> bool:
        """The file of each post's board that has none, written from the model (ADR 0051, D5): the Instance Steward's, and the Board Steward's
        of each board that has one; none when the instance has an own board (ADR 0101). A file says whose requests it holds (`for`), whatever its id: a post with such a file gets no other.
        A file that is there is never written over; one that went
        while its board stays is written again at the board's id, and a post with none gets an id emitted (ADR 0076)."""
        assert self._files is not None
        # the instance's own board takes the requests of its posts (ADR 0101): no board of post is made, none made again
        if self._reading.own():
            return False
        with self._lock:
            boards = self._store.listed()
        wanted: dict[tuple[str, str], str] = {("instance", ""): "Requêtes de l'Instance Steward"}
        for b in boards:
            try:
                x = rd.read(b)
            except DomainError:
                continue
            if x.steward is not None:
                wanted[("steward", b.id)] = f"Requêtes du Board Steward de {x.name}"
        texts = {id: self._readable(id) for id in self._files.ids()}
        held = {to: id for id, text in texts.items() if text is not None and (to := poste.addressee_of(text)) is not None}
        registered = {to: b.id for b in boards if (to := poste.addressee_of(b.definition)) is not None}
        written = False
        missing = wanted.keys() - held.keys()
        files = self.drafted() if missing else self._files  # an engine's write is the draft's too: it waits there, and is seen there
        if files is not self._files:
            for id in files.ids():  # what the draft holds already is not written again at each pass
                if id not in texts and (to := poste.addressee_of(files.read(id) or "")) is not None:
                    missing.discard(to)
                    texts[id] = ""
        for to in missing:
            with self._lock:
                if to[1] and self._store.board(to[1]) is None:  # deleted since the boards were read, its requests' board with it
                    continue
            if to in registered:  # its file went, its board stays (its cards with it): made again at its own id
                id = registered[to]
            else:
                id = self._ids.emit("board", avoid=set(texts))  # a board of post is a board: its id is emitted too
                texts[id] = ""
            files.write(id, poste.stub(wanted[to], _for(to)))
            if files is not self._files:
                self._draft.record([f"{FOLDER}/{id}{SUFFIX}"], f"board stub {id}", engine("sweep"))
            written = written or files is self._files
        return written

    def _not_emitted(self, id: str) -> bool:
        """Whether a file's id is refused (ADR 0076, D1 amended by card 322): a word (`livraison`). A file at the form of an emitted id is
        adopted by the first read. Asked only of a file present."""
        with self._lock:
            return not self._ids.admits(id, "board")

    def _readable(self, id: str) -> str | None:
        """The text of the board's file, None when there is none or it is no text (the pass leaves it aside, the list says why)."""
        assert self._files is not None
        try:
            return self._files.read(id)
        except DomainError:
            return None

    def versions(self, key: str) -> BoardVersions:
        """The last versions of the board's file, newest first (card 677), read with the lock released: what the instance's repository
        committed, so a gesture still waiting in the draft is not one yet. REFUSED `HISTORY` when git cannot say."""
        files = self.folder()
        with self._lock:
            b = self._reading.need(key)
            boards = {x.id: x.name for x in self._store.listed()}
        path = f"{FOLDER}/{b.id}{SUFFIX}"
        revisions = self._history(files.folder.parent, path, versions.LAST)
        if not revisions:
            return BoardVersions(absent="no_repository" if revisions is None else "never_committed")
        signed = [signers(r.message, path) for r in revisions]
        everyone = {c for who in signed for c in who}
        players = self._agents.chains.players((c.ref for c in everyone if c.kind == "session"), placed=True)
        names = self._agents.names(party_key(c) for c in everyone)
        return BoardVersions(
            versions=[
                versions.version(r, [versions.author(c, players, names) for c in who], boards)
                for r, who in zip(revisions, signed, strict=True)
            ]
        )

    def file(self, key: str) -> FileView:
        """The board's file beside its active definition, read with the lock released (`Boards.file`)."""
        with self._lock:
            b = self._reading.need(key)
        if self._files is None:
            return FileView(path="", status="missing")
        path = str(self._files.path(b.id))
        try:
            text = self.drafted().read(b.id)  # the Director's view: what was written last, in the draft when there is one
        except DomainError as e:
            return FileView(path=path, status="invalid", problem=e.why)
        if text is None:
            return FileView(path=path, status="missing")
        problem = rd.problem(text)
        if not problem:
            try:
                with self._lock:
                    self._one_self(b.id, rd.parsed(text))
            except DomainError as e:
                problem = e.why
        if text == b.definition:
            return FileView(path=path, status="same", problem=problem, text=text)
        return FileView(path=path, status="invalid" if problem else "changed", problem=problem, text=text)

    def unloaded(self, known: set[str]) -> list[Unloaded]:
        """The files of the folder that are no board of `known` (read with the lock released), and why."""
        if self._files is None:
            return []
        found = []
        for id in self._files.ids():
            if id in known:
                continue
            path = str(self._files.path(id))
            if not BOARD_ID.fullmatch(id):
                found.append(Unloaded(id=id, path=path, problem="ce nom de fichier n'est pas un id de board (minuscules, chiffres, . _ -)"))
                continue
            if self._not_emitted(id):
                found.append(Unloaded(id=id, path=path, problem=NOT_EMITTED))
                continue
            try:
                x = rd.checked(self._files.read(id) or "", self._agents.declared())
                with self._lock:
                    self._one_self(id, x)
            except DomainError as e:
                found.append(Unloaded(id=id, path=path, problem=e.why))
                continue
            found.append(Unloaded(id=id, path=path, problem="valide : la prochaine passe du moteur l'enregistre"))
        return found

    def orphans(self) -> list[Orphan]:
        """The references of the boards' files, and of `[[groups]]`, that lead nowhere (`Boards.orphans`)."""
        if self._files is None:
            return []
        files = [(id, self._parsed_file(id)) for id in self._files.ids() if not self._not_emitted(id)]
        there, agents = {id for id, _ in files}, set(self._agents.declared())
        found: list[Orphan] = []
        for id, x in files:
            if x is None:
                continue
            at = f"{FOLDER}/{id}{SUFFIX}"
            if x.addressee and x.addressee[0] == "steward" and x.addressee[1] not in there:
                found.append(Orphan(file=at, key="for", target=x.requests_for))
            found += [
                Orphan(file=at, key=f"posts.{p.function} {label}".rstrip(), target=p.agent)
                for label, p in x.posts()
                if p.agent not in agents
            ]
            found += [Orphan(file=at, key="recruits", target=r) for r in dict.fromkeys(x.recruits or ()) if r not in agents]
        found += [
            Orphan(file="debussy.toml", key="[[groups]] boards", target=id) for _, ids in self._groups() for id in ids if id not in there
        ]
        return found

    def _parsed_file(self, id: str) -> definition.Definition | None:
        """The board's file read, None when there is none or it does not read."""
        text = self._readable(id)
        try:
            return None if text is None else rd.parsed(text)
        except DomainError:
            return None
