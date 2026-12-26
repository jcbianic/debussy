"""service: `Boards`, the deep module of the Board brick: a board from its birth to its deletion, its file and its active definition, what is
told to its steward, and what the other bricks read of it. Its files, its tables, its journal and its steward sit behind its verbs:

  create(req, caller)       a board initiated: its Board Steward (`board:<id>` owns it, conversation `steward-<id>`) is born in the
                            instance's repository, told the Director's brief, and writes `boards/<id>.toml`; the pass registers
                            the board once its file is there. In an instance only.
  check(text)               a definition read as a board, or its first mistake refused (what its Board Steward runs on its file)
  edit(key, text, caller)   its definition replaced: checked whole, written to its file and adopted; a mistake is refused, nothing changes
  describe(key, req, caller)  its name, description, icon or colour changed alone, in the `[board]` table of its file; then as `edit`
  get(key)                  a board: its active definition, its clone, its assignments' sessions and its steward's among them, its journal;
                            what the console polls, so it reads no file
  steward_conversations(key)   the conversations with its steward, archived ones too, newest first; `get` only tallies them
  file(key)                 its file beside its active definition (`same`, `changed`, `invalid`, `missing`): a read of the folder,
                            a verb of its own, read when it is shown rather than on every tick
  list(query=)              the boards, by id, those being created, and the files of the folder that are no board yet (and why)
  tell(key, text, caller, conversation=, new=)   a message to the board's steward, in one of its conversations: each is an agent
                            (`board:<id>` owns it, role `board-steward`); by default the newest not archived, born if there is none
  ask_type(key, req, caller)   a card type asked of the board: its steward is told to write it in the board's file
  note(key, text, caller)   a line of its journal in the words of who writes it (its steward, the Director)
  incident(key, req, caller)   a snag of the frame a session met (a cause, a card), in its journal; never the Director's
  designate(key, path, caller, repository)   the path of the clone of one of its repositories (its id; "": the default one) on this machine
                            ("": none, Debussy's in the instance's runtime)
  hide(key, hidden, caller)   the board hidden from, or shown again in, the sidebar of the named Director who asks (card 287): theirs alone, kept
                            by the ledger under their login; refused to the anonymous one. `list(caller=)` says `hidden` for the reader
  versions(key)             the last 50 versions of its file as the instance's repository keeps them, each with who signed it and the lines
                            it changed, or why there is none (card 677); reads the history, never the definition
  test_steps(board)                the steps `debussy test` runs for the board's cards (`[[test]]`, ADR 0052), none when it declares none
  removal(key)              what goes with it if it is deleted: its cards (`held`, handed by the composition root)
  delete(key, caller)       the board deleted whole, the Director's: its cards (`purge`, handed likewise), its sessions archived,
                            its file, its rows; a post's board is refused
  sync()                    the engine's pass: a new valid file is registered, a valid edited file adopted, a mistaken one left aside;
                            a worn relief of its posts asked for its handover, then relieved once that run is over (ADR 0042, D5 ter)

what has another reason to change than the board itself, each an interface of its own that it holds:

  templates                 the board templates a library offers, shown then pulled as boards of the instance (`BoardTemplates`, templates.py)
  stewards                  what watches a board: each steward it declares, read as it is now, relieved or switched by the Director
                            (`BoardStewards`, stewards.py)
  routines                  the cards a board opens by itself when their conditions hold (ADR 0041), each routine read where it is, switched on
                            or off on this machine (`BoardRoutines`, routines.py)
  recruits                  its team (ADR 0079): the agents that hold its posts and those it lists, chosen by the Director and spoken with
                            (`BoardRecruits`, recruits.py)
  lots                      its lots (ADR 0123), kept by the ledger, not by its file: set, renamed, removed, each with a steward to speak to
                            (`BoardLots`, lots.py), of which Card asks `on_board`
  issue_groups              the groups of issues and of pull requests its cards are armed from (ADR 0029), kept by the ledger, not by its file:
                            set, removed, and read with the repository each reads (`BoardIssueGroups`, issue_groups.py), of which Card asks
                            `source`; not `[[groups]]`, by which the instance ranges its boards
  pace                      how much of its work this machine lets go on at once, kept by the ledger, not by its file: its capacity and its
                            states', its pause and theirs, its share of the queue, and a preset that sets several (ADR 0034, 0037, 0048, 0054;
                            `BoardPace`, pace.py), whose capacities and pauses Card asks

and, for the Card brick, which asks its card's board before it writes a state, a deposit or a decision:

  posts()                   every post the boards give and each agent that holds it, its weight and its share (ADR 0042): what the
                            Organisation and an agent's page show
  rules(board)              what is its own, its active definition read once from the ledger alone (no file, no session): its name,
                            its routines, what its posts give (`rules.Rules`)
  cycles(board)             its cycles, read the same way: the module Cycle's judgement, what Card reads as `cycle_for`
  repositories(key)         its repositories, the default one first, each with its clone's path and whether it is there (the Card brick tells its
                            handlers)
  workdir(board)            where its cards' handlers work: its clone's folder once there, else the instance's repository

Its **journal** is what happened to the board, each line signed by who declared it, kept by the module Journal as the owner
`board:<id>` with no state (ADR 0065, D7), written in the transaction that decides it: registered (`created`), a definition adopted,
by an edit or by the pass (`defined`, with the states it gained and lost), a message told to its steward (`told`), a note (`note`), a
relief's handover (`handover`).

Without an instance there is no folder of boards: nothing can be created or edited, and the pass reads nothing. The file is what the
Director edits; the ledger keeps the active definition, the last valid text of the file, so a file edited into a
mistake never leaves a board without its states, and the path designated for its clone, which is this machine's, not the file's.
An active definition may no longer read once Debussy's grammar changes: the board is still read, listed and edited, with why
(`BoardView.problem`), its steward is told why and started to repair its file with the Director, and what a card asks of it is
refused (UNREADABLE) until its file reads again and is adopted.
Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE).

The ledger's lock guards its connection, nothing else: the folder is read and written, and an agent told (`Assignments.tell` launches a
process once its own transaction is committed), with the lock released. A file is read before the transaction that decides on it,
and the ledger it is compared with is read inside; a file is written before the transaction that adopts it, so a ledger that failed
to adopt it is caught up by the pass.

What every part of the brick reads of one board (its row, its active definition, its place on this machine) is `reading.py`'s, the
board's lines, written and read back, are `journal.py`'s, the folder of files kept in step with the ledger is `definitions.py`'s, and the
conversations that hold its posts, from their birth to their relief, are `handover.py`'s."""

from __future__ import annotations

import builtins
import re
from collections.abc import Callable, Iterable, Sequence
from contextlib import AbstractContextManager
from pathlib import Path

from debussy.agent import (
    AgentPost,
    AgentRecruit,
    Assignments,
    AssignmentView,
    Attachment,
    Conversation,
    Told,
)
from debussy.board import definition, grammar, poste, prompts
from debussy.board import model as d
from debussy.board import reading as rd
from debussy.board.definitions import Definitions
from debussy.board.files import FOLDER, SUFFIX, BoardFiles
from debussy.board.handover import Handover
from debussy.board.issue_groups import BoardIssueGroups
from debussy.board.journal import BoardJournal
from debussy.board.lots import BoardLots
from debussy.board.notices import ARCHIVED_PER_PASS
from debussy.board.pace import BoardPace
from debussy.board.reading import Reading
from debussy.board.records import BoardEntry
from debussy.board.recruits import BoardRecruits, read_of
from debussy.board.routines import BoardRoutines
from debussy.board.rules import Rules, ranked
from debussy.board.stewards import BoardStewards, StagePass, TaskPass
from debussy.board.store import BoardStore
from debussy.board.templates import BoardTemplates
from debussy.board.views import (
    BoardConversation,
    BoardCreated,
    BoardDetail,
    BoardLineView,
    BoardListing,
    BoardVersions,
    BoardView,
    CardTypeText,
    Checked,
    CloneView,
    Describe,
    FileView,
    Holding,
    ListedBoard,
    NewBoard,
    NewIncident,
    NewType,
    Opened,
    Orphan,
    Pending,
    Removal,
    RepositoryClone,
    StewardTally,
    Synced,
    TestStepView,
    Workflow,
    WorkflowAgent,
    WorkflowText,
    WorkingBoard,
)
from debussy.card import Cards, checked_state
from debussy.cycle import Cycles, Post
from debussy.ids import Ids
from debussy.journal import Journal, Reader
from debussy.kernel.caller import DIRECTOR, Caller, engine, is_director
from debussy.kernel.clock import now
from debussy.kernel.draft import Draft, InPlace
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import Archive, Group, RoutinesLive
from debussy.kernel.signature import Revision
from debussy.kernel.sqlite import Ledger, Settled
from debussy.kernel.text import checked_text, clipped_title, opening_title
from debussy.library import Upstream


class Boards:
    def __init__(
        self,
        ledger: Ledger,
        assignments: Assignments,
        files: BoardFiles | None,
        *,
        cwd: str = "",
        instance: str = "",
        product: str = "",
        clones_at: Path | None = None,
        folders_at: Path | None = None,
        groups: Callable[[], Sequence[Group]] = lambda: (),
        archive: Callable[[], Archive | None] = lambda: None,
        first: Callable[[], Sequence[str]] = lambda: (),
        bound: Callable[[], RoutinesLive] = lambda: RoutinesLive(problem="[routines] live n'est pas réglée"),
        cards: Callable[[], Cards] | None = None,
        paused: Callable[[], bool] = lambda: False,
        quota: Callable[[str], bool] = lambda worst: True,
        stamp: Callable[[], str] = lambda: "",
        clock: Callable[[], str] = now,
        ids: Ids | None = None,
        upstream: Upstream | None = None,
        draft: Draft | None = None,
        history: Callable[[Path, str, int], builtins.list[Revision] | None] = lambda repo, path, limit: None,
    ):
        """`draft`: where the verbs that write a board's file write it, and say what they did (card 331): the instance's draft, else the folder itself (`InPlace`);
        the pass reads and the Director's editor shows another thing, see `Definitions.drafted`. `files`: the instance's folder of boards (None: Debussy runs for no instance); `cwd`: the instance's repository, where its
        sessions work; `instance`: its name; `product`: its Product (owner/name), a board's repository by default; `folders_at`: where a board with no clone has the folder of its conversations (`<id>` in it; ADR 0121); `clones_at`: where
        a board's clone is when no path is designated (`<runtime>/clones`), made there by whoever works on its cards; `groups`: the instance's `[[groups]]`,
        read at each ask so that a change applies at once (default: none); `first`: the instance's `[artifacts] first`, read at each ask the same way (card 556; default: none); `bound`: the instance's `[routines] live`, asked at each judging of a routine that arms (card 670; default:
        none, so none opens on its own); `archive`: the instance's `[archive]` (ADR 0055), whose archivist
        holds the stage steward's post at the final states (default: none); `cards`: the Card brick, below
        (ADR 0065, D1), asked when a routine is read or opens its card, handed late by the composition root, which wires Card after
        Board; `paused`: whether Debussy is paused (what a routine waits for); `quota`: whether the account's quota is at worst the
        level it is asked (`Accounts.within`, the composition root's: Board names no Account); `stamp`: where the instance's files stand
        (`Keeper.stamp`, the composition root's), what tells `sync` a file was written; Board reads its cards by their brick's names
        (`held`: how many a board has, archived ones too, `purge`: how they go with it when it is deleted, `served`: what each agent serves,
        `entered`: how many entered a state since an instant, what a stage steward's relief by the count reads): wired with no cards, it has
        none (0, nothing, none served, none entered); `ids`: the registry that emits a board's id (ADR 0076; default: the ledger's own); `upstream`: the instance's library, where a board is offered and pulled (ADR 0093; default: none).
        `history`: the commits of one file of a repository (`git.history`, handed by the composition root: Board names no Git).
        A file at the form of an emitted id is adopted when it is read (`Ids.admits`, ADR 0076 amended by card 322)."""
        self._store, self._agents, self._files, self._clock = BoardStore(ledger), assignments, files, clock
        self._instance, self._product = instance, product
        self._groups, self._first = groups, first
        self._lock = ledger.lock
        self._draft: Draft = draft or InPlace(files.folder.parent if files is not None else Path())
        self._ids = ids or Ids(ledger)
        self._journals = Journal(ledger)
        self._passed = Settled(ledger.mark, lambda: self._clock())  # `sweep`: the ledger and the time (ADR 0087, D7)
        self._synced = Settled(lambda: f"{ledger.mark()}.{stamp()}", lambda: self._clock())  # `sync`: the files too
        self._reading = Reading(
            self._lock,
            self._store,
            assignments,
            cwd=cwd,
            product=product,
            clones_at=clones_at,
            folders_at=folders_at,
            groups=groups,
            archive=archive,
            cards=cards,
        )
        self._journal = BoardJournal(self._reading, self._lock, self._store, assignments, self._journals, clock)
        self._definitions = Definitions(
            self._reading,
            self._lock,
            self._store,
            files,
            self._draft,
            self._ids,
            assignments,
            self._journals,
            clock=clock,
            product=product,
            groups=groups,
            history=history,
        )
        self._handover = Handover(self._reading, self._journal, self._lock, self._store, assignments, cwd=cwd, refused=self._synced.refused)
        self._stages = StagePass(self._reading, self._lock, self._store, assignments, self._journals, clock, refused=self._passed.refused)
        self._tasks = TaskPass(
            self._reading,
            self._journal,
            self._lock,
            self._store,
            assignments,
            self._journals,
            clock,
            steward=lambda board, text, caller: self.tell(board, text, caller),
            refused=self._passed.refused,
            paused=paused,
        )
        self.templates = BoardTemplates(self._definitions, self._agents, self._ids, self._draft, upstream)
        self.stewards = BoardStewards(self._reading, self._handover, self._lock, self._store, self._agents, self._journals, clock)
        self.routines = BoardRoutines(
            self._reading,
            self._lock,
            self._store,
            self._agents,
            clock,
            paused=paused,
            quota=quota,
            bound=bound,
            refused=self._passed.refused,
        )
        self.recruits = BoardRecruits(self._reading, self._definitions, self._lock, self._agents)
        self.issue_groups = BoardIssueGroups(self._reading, self._lock, self._store, product=product, board_groups=groups)
        self.pace = BoardPace(self._reading, self._lock, self._store, clock, first=first)
        self.lots = BoardLots(self._reading, self._journal, self._lock, self._store, self._agents, self._journals, message=self.tell)

    def create(self, req: NewBoard, caller: Caller = DIRECTOR) -> BoardCreated:
        """A board initiated (ADR 0065, D9): its id is emitted now (ADR 0076) and its Board Steward, the agent the board owns, is born in
        the instance's repository, its first conversation told the board to write and the Director's brief. The board exists once its
        file is there and valid (the pass registers it); until then the list shows it as pending."""
        files, name = self._definitions.folder(), req.name.strip()
        if not name:
            raise invalid("NAME", "un board se crée par son nom : `debussy board create --name`")
        repository, clone = d.checked_repository(req.repository), _checked_path(req.clone)
        id = self._ids.emit("board", avoid=set(files.ids()))  # the id is the registry's, never the caller's
        brief = prompts.founding(id, name, req.brief, self._instance, "" if repository == self._product else repository)
        birth = self._handover.steward_birth(id, None, brief, opening_title(req.brief) or clipped_title(f"Steward du board {name}"))
        told = self._agents.tell(Conversation(at=birth, director_only=False, new=True, files=list(req.files)), caller)
        with self._lock, self._store.transaction():
            self._store.designate(id, clone)  # kept by its id: the board exists once the pass registers its file
        return BoardCreated(**told.model_dump(), board=id)

    def check(self, text: str) -> Checked:
        """A definition read as a board, the agents it names declared by the instance or the core; or its first mistake."""
        x = rd.checked(text, self._agents.declared())
        if x.guide and self._files is not None and not (self._files.folder.parent / x.guide).is_file():
            raise invalid("DEFINITION", f"board.guide : le guide {x.guide!r} n'est pas dans l'instance")
        found = grammar.places(text)
        known = {a.id: WorkflowAgent(agent=a.id, **read_of(a.id, a)) for a in self._agents.agents().agents}
        return Checked(
            name=x.name,
            start=x.cards.start,
            states=[s.id for s in x.cards.states],
            workflow=Workflow.of(x, found, known),
            places=found,
        )

    def edit(self, key: str, text: str, caller: Caller = DIRECTOR) -> BoardView:
        """The whole definition, checked, written to the board's file and adopted; the journal says who adopted it. Written in the draft
        (card 331), it is not adopted: what runs is what the root says, once the draft is published and the root aligned."""
        return self._definitions.edited(key, text, caller, "edit")

    def describe(self, key: str, req: Describe, caller: Caller = DIRECTOR) -> BoardView:
        """Its name, description, icon or colour (what `req` gives) changed in the `[board]` table of its file, the rest of the file as
        it was, then adopted as an edit is: checked whole (an unknown icon or colour is refused), journalled."""
        changes = {k: v for k, v in req.model_dump().items() if v is not None}
        if not changes:
            raise invalid("NOTHING", "rien à changer : donnez un nom, une description, une icône ou une couleur")
        files = self._definitions.drafted()
        with self._lock:
            b = self._reading.need(key)
        text = files.read(b.id)
        return self._definitions.edited(b.id, grammar.describe(b.definition if text is None else text, changes), caller, "describe")

    def tell(
        self,
        key: str,
        text: str,
        caller: Caller = DIRECTOR,
        *,
        conversation: str = "",
        new: bool = False,
        files: list[Attachment] | None = None,
        lot: str = "",
    ) -> Told:
        """A message to the board's steward, in one of its conversations (an agent the board owns in the role `board-steward`): the one
        named, woken even archived; a new one if `new`; by default the newest not archived. A conversation is born when there is none
        to speak to, its first session told the board's instructions and a brief of the board before the message. While the board's definition
        does not read, the steward is told why before each message, and the first starts it to repair the file with the Director. The
        journal keeps who told it what. Files may go with the message, and then the text may be empty.

        With a `lot`, to the steward of that lot (card 598, ADR 0123 D7) instead, in one of the conversations of the lot (`lots.talk`),
        chosen the same way (card 635). Refused, in this order, as not found for a lot the board has not (`LOT`), for a board whose file
        gives no post (`NO_LOT_STEWARD`), for a lot that is not open (`LOT_NOT_OPEN`: its conversations are read, they start again when it
        is reopened) and for a conversation the lot has not (`CONVERSATION`). The line `told` carries the lot's name in `data.lot` and the
        session told in `data.session`: a session whose last line says another name, or a conversation due, is told the lot's name first."""
        if lot:
            told, name = self.lots._tell(key, text, caller, lot, conversation, new, files)
        else:
            told, name = self._handover.tell(key, text, caller, conversation, new, files), ""
        with self._lock, self._store.transaction():
            self._journal.write(
                self._reading.need(key).id,
                caller,
                "told",
                text.strip() or f"{len(files or [])} fichier(s) joint(s)",
                {"lot": name, "session": told.session} if name else None,
            )
        return told

    def note(self, key: str, text: str, caller: Caller = DIRECTOR) -> BoardLineView:
        """A line of the board's journal in the words of the session that writes it: what its steward sees or decides. Never the
        Director's: a line of his is what one of his acts leaves (ADR 0065, D6)."""
        if is_director(caller):
            raise refused("NOT_AN_ACT", "le Directeur n'écrit pas au journal d'un board : ses lignes sont ce que laissent ses actes")
        checked_text(text)
        with self._lock, self._store.transaction():
            line = self._journal.write(self._reading.need(key).id, caller, "note", text.strip())
        return BoardLineView.of(line, self._journal.actors([line]))

    def incident(self, key: str, req: NewIncident, caller: Caller = DIRECTOR) -> BoardLineView:
        """A snag of the frame (board, environment, instance) in the board's journal, written by the session that met it: its text, its
        `cause` (one word) and the `card` it met it on, both optional and kept as `data`. Never the Director's (ADR 0065, D6, D7)."""
        if is_director(caller):
            raise refused(
                "NOT_AN_ACT", "le Directeur n'écrit pas au journal d'un board : il signale le problème au steward, qui le consigne"
            )
        checked_text(req.text)
        if req.cause and not CAUSE.fullmatch(req.cause):
            raise invalid("CAUSE", "une cause est un seul mot (a-z, 0-9, tirets), de 40 caractères au plus")
        if req.card and not CARD.fullmatch(req.card):
            raise invalid("CARD", "une carte est un entier d'au moins 1")
        data = {k: v for k, v in (("cause", req.cause), ("card", req.card)) if v}
        with self._lock, self._store.transaction():
            line = self._journal.write(self._reading.need(key).id, caller, "incident", req.text.strip(), data)
        return BoardLineView.of(line, self._journal.actors([line]))

    def ask_type(self, key: str, req: NewType, caller: Caller = DIRECTOR) -> Told:
        """A card type asked of the board: its steward is told to write it in the board's file, with the Director if need be (ADR 0030);
        the type exists once the pass adopts the file. Refused when the board declares it already."""
        type = checked_state(req.id)
        with self._lock:
            b = self._reading.need(key)
        if not rd.problem(b.definition) and rd.parsed(b.definition).cards.type(type) is not None:
            raise refused("EXISTS", f"le board {b.id} a déjà un type de carte {type}")
        told = self._handover.tell(
            b.id, prompts.type_prompt(b.id, type, req.label.strip() or type, req.brief), caller, files=req.files or None
        )
        with self._lock, self._store.transaction():
            self._journal.write(b.id, caller, "told", f"un type de carte « {type} » à écrire dans le board")
        return told

    def designate(self, key: str, path: str, caller: Caller = DIRECTOR, repository: str = "") -> CloneView:
        """The clone of one of the board's repositories (`repository`, its id in the board; "": the default one) at `path`, an absolute
        path of this machine ("": none, Debussy's in the instance's runtime)."""
        del caller  # a path of this machine, not of the instance's history: nothing keeps who designated it
        p = _checked_path(path)
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            rd.without_model(b)
            which, id, _ = self._reading.repository_of(b, repository, tolerant=True)
            self._store.designate(b.id, p, which)
            where = self._reading.clone_path(b.id, which)
        return _clone_view(where, bool(p), id)

    def removal(self, key: str) -> Removal:
        """What goes with the board if it is deleted: its cards, archived ones too. Nothing is removed."""
        with self._lock:
            b = self._reading.need(key)
        return Removal(board=b.id, name=b.name, cards=self._reading.read_cards(lambda c: c.held(b.id), 0))

    def delete(self, key: str, caller: Caller = DIRECTOR) -> Removal:
        """The board deleted, with its cards, their journals, deposits and files, its file and its own rows: the Director's
        act, and not undone. The sessions of its steward, its authors and its cards are stopped if they run and archived, never destroyed;
        one that cannot be stopped refuses before its own cards go. A card's work folder whose work is not pushed stays on the disk, and `kept` names it. A post's board (the Instance Steward's, a Board Steward's of a board
        that is there) is the core's, refused unless the instance has an own board, which holds the requests of its posts (ADR 0101); the requests of the board's own Board Steward go with it. The file goes after the work and before the board's rows, so that a failure at any step
        is repaired by asking again, and the pass never registers a board that is going."""
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", "seul le Directeur supprime un board")
        files = self._definitions.drafted()
        with self._lock:
            b = self._reading.need(key)
            to = poste.addressee_of(b.definition)
            if to is not None and (to[0] == "instance" or self._store.board(to[1]) is not None) and not self.own():
                raise refused("POSTE", f"le board {b.id} est celui d'un poste : il ne se supprime pas, il tient les requêtes de son poste")
        gone = self.removal(b.id)
        self._agents.retire([f"board:{b.id}"], caller, f"le board {b.id} est supprimé")
        kept = self._purged(b.id)
        files.delete(b.id)
        gone_files = [b.id]
        with self._lock, self._store.transaction():
            self._journals.purge([f"board:{b.id}"])
            self._store.purge(b.id)
        with self._lock:
            requests = [x.id for x in self._store.listed() if poste.addressee_of(x.definition) == ("steward", b.id)]
        for id in requests:  # its Board Steward's requests, the boards whose `for` names it, have no board to be made of: they go with it
            self._agents.retire([f"board:{id}"], caller, f"le board {b.id} est supprimé")
            kept += self._purged(id)
            files.delete(id)
            gone_files.append(id)
            with self._lock, self._store.transaction():
                self._journals.purge([f"board:{id}"])
                self._store.purge(id)
        self._draft.record([f"{FOLDER}/{id}{SUFFIX}" for id in gone_files], f"board delete {b.id}", caller)
        return gone.model_copy(update={"kept": kept})

    def surveying(self) -> AbstractContextManager[None]:
        """One read that asks of many boards what each keeps on this machine (its row, its capacities, its pauses, what it told its
        stewards): each of those tables is read once for all the boards, whatever their number, and not again until the scope ends. What
        Card opens around a read of every board."""
        return self._store.surveying()

    def holding(self, key: str) -> Holding:
        """What a board has set aside on this machine for its stewards: the posts switched off, since when, what its stage stewards were told, the
        task steward that keeps each card, the stop it was told and the figures judged over their targets. The ledger alone, two reads."""
        return self._reading.holding(key)

    def hide(self, key: str, hidden: bool, caller: Caller = DIRECTOR) -> None:
        """The board hidden from, or shown again in, the sidebar of the Director who asks (card 287). Theirs alone: the board runs as before
        and every other access stays open. Kept by the ledger under their login, so it follows them from machine to machine; a board
        already hidden keeps its first time. Refused to the anonymous Director and to a session: there is no login to keep it for."""
        login = caller.ref if is_director(caller) else ""
        if not login:
            raise refused("NO_LOGIN", "masquer un board demande un Directeur connecté sous son login")
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            self._store.set_hidden(b.id, login, self._clock() if hidden else "")

    def entered_state(self, board: str, caller: Caller = DIRECTOR) -> None:
        """A card of `board` entered a state: the stage steward of that state is told it at once, or the archivist at a final state, as the
        pass would tell it (a message, never a barrier; idempotent). What Card asks when it moves a card (card 410, T2)."""
        self._stages.stage(board, caller, ARCHIVED_PER_PASS)

    def tell_post(self, board: str, state: str, text: str, caller: Caller = DIRECTOR) -> Told | None:
        """`text` told to the stage steward of `state` on `board`, whoever holds it: born at this message when it has none, even switched off
        (an answer is the Director's own gesture). What it answered; None when the state no longer names a steward, or it was refused (the pause)."""
        return self._stages.tell(board, state, text, caller)

    def sweep(self) -> Opened:
        """The board's pass (ADR 0065, D5, D6; card 410): the stage stewards are told what entered their state, the archivist at most
        `ARCHIVED_PER_PASS` cards across the boards, then, board by board, the task stewards are told the cards stalled or silent and the Board
        Steward the cards over a target, then the routines. Nothing is told, wired with no cards. The routines: on each board that declares some, each one that is
        due opens its card, one at a time, each judged on the board as the one before left it (two routines that ask the last place do
        not both open). Nothing while Debussy is paused. A routine that fails to open its card (its board edited meanwhile) is left for
        the next pass, the others go on. Idempotent. It runs only once the ledger's mark moved since its last run that nothing refused,
        or 30 s after it (`Settled`, ADR 0087, D7); else nothing is read."""
        if (at := self._passed.due()) is None:
            return Opened(opened=[])
        with self._lock:
            found = self._store.listed()
        archivable = ARCHIVED_PER_PASS
        for b in sorted(found, key=lambda b: b.id):
            archivable -= self._stages.stage(b.id, engine("sweep"), archivable)
        for b in sorted(found, key=lambda b: b.id):
            self._tasks.watch(b.id, engine("sweep"))
            self._tasks.targets(b.id, engine("sweep"))
        opened = self.routines._open_due(found)
        self._passed.ran(at)
        return Opened(opened=opened)

    def _purged(self, board: str) -> list[str]:
        """The cards of a deleted board gone, the work folders left on the disk (Card's `purge`); none when wired with no cards."""
        none: list[str] = []
        return list(self._reading.read_cards(lambda c: c.purge(board), none))

    def posts(self) -> builtins.list[AgentPost]:
        """Every post the boards give and each agent that holds it, by board, then in the order its definition says them, from their
        active definitions in the ledger alone (one that no longer reads is left out): each with its agent. What the Agent brick shows of the organisation, and of each agent."""
        with self._lock:
            found = self._store.listed()
        own = self.own()
        asked = {to[1]: b.id for b in found if (to := poste.addressee_of(b.definition)) is not None and to[0] == "steward"}
        if own:  # no board of post: a Board Steward's requests are the own board's cards
            asked = {b.id: own for b in found}
        held = []
        owned = self._agents.owned_by([f"board:{b.id}" for b in found], archived=False)  # every board's in one read, not one a board
        for b in found:
            try:
                x = rd.read(b)
            except DomainError:
                continue
            live = owned[f"board:{b.id}"].assignments
            for n, (label, post) in enumerate(x.posts()):
                duty = _on_duty(x, post, live)
                requests = asked.get(b.id, "") if x.steward is not None and n == 0 else ""
                held.append(
                    AgentPost(
                        agent=post.agent,
                        scope=f"board:{b.id}",
                        scope_name=x.name,
                        post=label,
                        function=post.function,
                        on_duty=post.agent in duty,
                        requests=requests,
                    )
                )
        return held

    def recruited(self) -> builtins.list[AgentRecruit]:
        """Where each agent a board's `[board] recruits` lists is recruited (ADR 0079): by board, then in the list's order, those that hold
        no post on that board (a post wins over the team). From the active definitions in the ledger alone, never asking Agent for its
        agents (`recruits.on_board` does, and Agent reads this): a definition that no longer reads is left out."""
        with self._lock:
            found = self._store.listed()
        held = []
        for b in found:
            try:
                x = rd.read(b)
            except DomainError:
                continue
            posts = {post.agent for _, post in x.posts()}
            held += [
                AgentRecruit(agent=id, scope=f"board:{b.id}", scope_name=x.name)
                for id in dict.fromkeys(x.recruits or ())
                if id not in posts
            ]
        return held

    def team(self, key: str, *, whole: bool = False) -> builtins.list[str] | None:
        """What a delegation born under the board is bounded to (ADR 0079): the agents that hold its posts, then those `[board] recruits`
        lists, by id, each once. None when the definition has no `recruits` key (nothing is bounded), no longer reads, or there is no such
        board: its cards wait on that already. With `whole`, the team whether or not it is bounded (the holders alone when the key is missing,
        card 420), None only for no board. A read of the ledger alone: the agents' files are not read."""
        try:
            with self._lock:
                b = self._reading.need(key)
            x = rd.read(b)
        except DomainError:
            return None
        if x.recruits is None and not whole:
            return None
        return list(x.team())

    def guidance(self, key: str, agent: str) -> str:
        """What the board tells `agent` of its team (ADR 0121): its guide, what a lot means on it (ADR 0123, D8), then the member's
        instructions, a blank line apart. Empty for a board that no longer reads, that does not exist, or that says none. The guide's file is read outside the lock; one that cannot
        be read is left out, the instructions stay."""
        try:
            with self._lock:
                b = self._reading.need(key)
            x = rd.read(b)
        except DomainError:
            return ""
        guide = ""
        if x.guide and self._files is not None:
            try:
                guide = (self._files.folder.parent / x.guide).read_text(encoding="utf-8").strip()
            except OSError, UnicodeDecodeError:
                guide = ""
        member = x.members.get(agent)
        lots = f"## Ce qu'un lot veut dire sur ce board\n\n{x.lots_meaning}" if x.lots_meaning else ""
        return "\n\n".join(t for t in (guide, lots, member.instructions.strip() if member else "") if t)

    def sync(self) -> Synced:
        """The boards' folder read into the ledger: a valid file with no board is registered (by the engine), a valid file that
        differs from its board's active definition is adopted; an invalid one is left aside, its board staying as it was. Idempotent. It
        reads only once the ledger's mark or the files' stamp moved since its last read, after a relief refused, or 30 s after it
        (`Settled`, ADR 0087, D7); else nothing is read, and nothing is said done."""
        if self._files is None or (at := self._synced.due()) is None:
            return Synced()
        registered, adopted = self._definitions.taken_in()
        done = Synced(registered=registered, adopted=adopted, relieved=self._handover.relieved())
        self._synced.ran(at)
        return done

    def get(self, key: str) -> BoardDetail:
        """A board as the ledger keeps it, with its clone and the tally of its steward's conversations: cheap enough to poll; its file is `file`'s, its journal the module Journal's."""
        with self._lock:
            b = self._reading.need(key)
            kept = [(id, self._reading.clone_path(b.id, which), bool(self._store.clone(b.id, which))) for which, id in self._clone_ids(b)]
            groups, capacity, by_state = self._store.groups(b.id), self._store.capacity(b.id), self._reading.state_capacity(b)
            paused, halted = self._store.state_pause(b.id), bool(self._store.board_paused(b.id))
            applied = self._store.preset(b.id)
            lots = self._store.lots(b.id)
        carried = self._reading.carried(b.id)
        live = rd.conversations(self._agents.owned_by([f"board:{b.id}"], archived=False)[f"board:{b.id}"].assignments, b.id)
        return BoardDetail(
            board=self._reading.view(
                b,
                self._reading.names(b),
                groups,
                capacity,
                by_state,
                paused,
                halted,
                applied,
                self._reading.place(b.id),
                tuple(self._first()),
                lots,
            ).with_lots(lots, carried),
            definition=b.definition,
            clones=[_clone_view(where, designated, id) for id, where, designated in kept],
            steward=live[0].current if live else None,
            tally=StewardTally(open=len(live), yours=sum(1 for t in live if t.current is not None and t.current.awaits)),
        )

    def steward_conversations(self, key: str) -> builtins.list[AssignmentView]:
        """The conversations with the board's steward, archived ones too, newest first: the ledger alone, one read, for the console to ask
        when its thread opens (`get` only tallies them)."""
        with self._lock:
            b = self._reading.need(key)
        return rd.conversations(self._agents.owned_by([f"board:{b.id}"])[f"board:{b.id}"].assignments, b.id)

    def reader(self) -> Reader:
        """What the module Journal reads this brick's lines with (ADR 0070): the owners `board:<id>` a scope reaches, and their lines.
        `build.py` hands it to the module."""
        return self._journal

    def file(self, key: str) -> FileView:
        """The board's file beside its active definition, read with the lock released: dearer than `get`, a read of its own."""
        return self._definitions.file(key)

    def versions(self, key: str) -> BoardVersions:
        """The last versions of the board's file, newest first (card 677), as the instance's repository committed them, or why there is none; the
        definition is not read. REFUSED `HISTORY` when git cannot say. A read of its own, made when it is shown."""
        return self._definitions.versions(key)

    def list(self, *, query: str = "", limit: int = 0, offset: int = 0, caller: Caller = DIRECTOR) -> BoardListing:
        """The boards as lists draw them (`ListedBoard`), in the order of the instance's groups (by id without any), narrowed by `query` (a text searched in the id and the name). A page: `limit` boards (0: all) after
        `offset` skipped; `total` says how many match. `hidden` on each board is the `caller`'s own choice (card 287); the anonymous one hides nothing. `pending`: the boards being created (their Board Steward writing their file,
        until the pass registers them); `unloaded`: the files of the folder that are no board (yet), and why. Every page of the console reads it: it asks the ledger the same few times whatever the number of boards."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des boards, pas {limit}, {offset}")
        with self._agents.naming():  # the boards being created and the files that are no board name agents: one `stat` of their files
            return self._listing(query, limit, offset, caller)

    def _listing(self, query: str, limit: int, offset: int, caller: Caller) -> BoardListing:
        with self._lock:
            matching, known = self._store.listed(query=query), self._store.ids()
            pending = [
                Pending(
                    id=board,
                    session=a.current.id if a.current else "",
                    session_name=a.current.label if a.current else a.label,
                    status=a.current.status if a.current else "held",
                )
                for a in self._agents.list(role=d.STEWARD_ROLE, named=False).assignments
                if a.owner.startswith("board:") and (board := a.owner.removeprefix("board:")) not in known
            ]
            paused = self._store.boards_paused()
            hidden = self._store.hidden(caller.ref) if is_director(caller) and caller.ref else set()
        groups = self._groups()
        place, order = rd.places(groups), rd.order(groups)
        return BoardListing(
            boards=[
                ListedBoard.of(b, rd.problem(b.definition) or rd.parsed(b.definition), place(b.id), b.id in paused, b.id in hidden)
                for b in sorted(matching, key=lambda b: order(b.id))[offset : offset + limit if limit else None]
            ],
            total=len(matching),
            unloaded=self._definitions.unloaded(known),
            pending=pending,
        )

    def working(self) -> builtins.list[WorkingBoard]:
        """The boards that do work, by id: neither a post's board (ADR 0051) nor the instance's own (`self = true`). From the ledger alone, under
        its lock, no file and no agent read: what the console's Home polls (card 205), which `list` is not."""
        with self._lock:
            found = [b for b in self._store.listed() if not poste.takes_model(b.definition) and not rd.is_self(b.definition)]
            halted = self._store.boards_paused()  # every board's pause in one read: as many statements for ten boards as for one
        return [WorkingBoard(id=b.id, name=b.name, paused=b.id in halted, problem=rd.problem(b.definition)) for b in found]

    def conversations(self, archived: bool | None = None) -> builtins.list[BoardConversation]:
        """The conversations of every working board (`working`) with its steward and with its recruits, archived ones too unless `archived=False`,
        newest first within a board: no relief of a stage or a task steward, none for a post's board. Told by the thread each was born with, from
        the ledger alone, the agents' files not read (`named=False`): what the Home polls (card 205, T4a)."""
        found: builtins.list[BoardConversation] = []
        working = self.working()
        owned = self._agents.owned_by([f"board:{b.id}" for b in working], archived=archived)  # every board's in one read, not one a board
        for b in working:
            found += [
                BoardConversation(kind="steward" if a.thread == "steward" else "recruit", board=b.id, board_name=b.name, assignment=a)
                for a in owned[f"board:{b.id}"].assignments
                if a.thread in ("steward", "talk")
            ]
        return found

    def named(self, owners: Iterable[str]) -> dict[str, str]:
        """The name of each board among these owners (`board:<id>`), read from the ledger alone; any other owner, or a board there is
        none of, is left out. What Agent shows of the owner of an assignment (card 89): the console polls it, so no file is read."""
        asked = set(owners)
        with self._lock:
            return {k: b.name for b in self._store.listed() if (k := f"board:{b.id}") in asked}

    def own(self) -> str:
        """The id of the instance's own board, the one whose active definition says `self = true`, or "" when none does (a definition
        that no longer reads does not count): read from the ledger alone, under its lock, no file."""
        return self._reading.own()

    def rules(self, board: str) -> Rules:
        """The board's rules, its active definition read once from the ledger alone (no file, nothing started): `cards` judges a card
        on its facts. A board whose file its Board Steward still writes is not there yet, and says so; refused when its definition
        no longer reads."""
        return self._reading.rules(board)

    def cycles(self, board: str) -> Cycles:
        """The board's cycles, its active definition read once from the ledger alone, as `rules` reads it: what `build.py` hands Card
        as `cycle_for` (ADR 0065, D10), so that it judges a card without naming Board."""
        return self._reading.cycles(board)

    def artifacts_first(self, board: str) -> builtins.list[str]:
        """The artifact types the board's cards read first in each group (`[artifacts] first`, card 556): its own list, then the instance's for
        the types it declares and has not named (`ranked`). Its active definition read from the ledger alone, the instance's list as its file
        says it now; empty when neither says one. A reading order only: no gate reads it."""
        first = self._first()
        x = rd.read(self._reading.need_read(board))  # one read of the board's row: the page of a card counts its queries
        declared = {a.id for t in x.cards.types for a in t.artifacts}
        return [t for t, _ in ranked(x.artifacts_first, first, declared)]

    def test_steps(self, board: str) -> builtins.list[TestStepView]:
        """The steps `debussy test` runs for the board's cards, in order (ADR 0052): its active definition's `[[test]]`, read from the ledger
        alone; none when it declares none (the caller's default steps hold). Refused as `rules` is when the definition no longer reads."""
        return [TestStepView.of(s) for s in self._reading.active(board)[1].tests]

    def workflow(self, board: str) -> WorkflowText:
        """The board's workflow in words (its states, whence each is entered, what it takes, its card types), from its active
        definition alone: what the handler of a card reads first (`debussy board show --workflow`)."""
        id, x = self._reading.active(board)
        agents = {s.steward.agent for s in x.cards.states if s.steward} | {t.handler.agent for t in x.cards.types if t.handler}
        agents |= {a for placed in x.placed.values() for a in placed}
        return WorkflowText(board=id, text=prompts.workflow(id, x, self._agents.agent_names(agents)))

    def card_type(self, board: str, type: str = "") -> CardTypeText:
        """A card type of the board in words (its artifacts, decisions, journal kinds), the first when `type` is empty, from its
        active definition alone; refused when the board has no such type."""
        id, x = self._reading.active(board)
        if not type.strip():
            if not x.cards.types:
                raise not_found("TYPE", f"le board « {x.name} » n'a pas encore de type de carte")
            t = x.cards.types[0]
        else:
            found = next((y for y in x.cards.types if y.id == type.strip()), None)
            if found is None:
                known = ", ".join(y.id for y in x.cards.types) or "aucun"
                raise not_found("TYPE", f"le board « {x.name} » n'a pas de type de carte {type.strip()!r} : {known}")
            t = found
        return CardTypeText(board=id, type=t.id, text=prompts.card_type(t, x.recipes))

    def addressee(self, board: str) -> tuple[str, str] | None:
        """Whose requests a post's board holds (ADR 0051): `("instance", "")`, or `("steward", <board>)` for a Board Steward's; None for a
        board that is no post's (its definition does not take the post model, or says no `for`)."""
        with self._lock:
            b = self._reading.need(board)
        return poste.addressee_of(b.definition)

    def repositories(self, key: str) -> builtins.list[RepositoryClone]:
        """The board's repositories, the default one first, each with where its clone is and whether it is there (a `stat`, with the lock
        released): what its cards' handlers are told. None for a board that no longer reads or takes a model (no repository)."""
        with self._lock:
            b = self._reading.need(key)
            if rd.problem(b.definition) or rd.parsed(b.definition).model:
                return []
            found = definition.repositories_of(rd.parsed(b.definition), self._product)
            ordered = [*(r for r in found if r.default), *(r for r in found if not r.default)]
            where = [self._reading.clone_path(b.id, "" if r.default else r.id) for r in ordered]
        return [
            RepositoryClone(
                id=r.id,
                repository=r.repository,
                role=r.role,
                default=r.default,
                path=str(w or ""),
                present=w is not None and rd.present(w),
            )
            for r, w in zip(ordered, where, strict=True)
        ]

    def workdir(self, board: str) -> str:
        """Where the board's sessions that work on its cards work: its clone's folder once it is there (looked at with the lock
        released), else the instance's repository."""
        return self._reading.workdir(board)

    def orphans(self) -> builtins.list[Orphan]:
        """The references of the boards' files (and of `[[groups]]`) that lead nowhere: a board of post `for` a board that is not there, a
        post or `recruits` that name an agent nobody declares, a group that names an absent board. A board is there by its file,
        admitted (ADR 0076); a file that does not read, or is refused, is `list`'s to say, not an orphan. Says, corrects nothing."""
        return self._definitions.orphans()

    def _clone_ids(self, b: BoardEntry) -> builtins.list[tuple[str, str]]:
        """The repositories whose clones a board shows: the default one first; (what the ledger keys it by, its id)."""
        if rd.problem(b.definition):
            return [("", "")]
        found = definition.repositories_of(rd.parsed(b.definition), self._product)
        return [("", r.id) for r in found if r.default] + [(r.id, r.id) for r in found if not r.default] or [("", "")]


def _clone_view(where: Path | None, designated: bool, repository: str = "") -> CloneView:
    """The clone at `where`, looked at with the lock released (a stat of the folder)."""
    return CloneView(path=str(where or ""), designated=designated, present=where is not None and rd.present(where), repository=repository)


def _checked_path(text: str) -> str:
    """A path designated for a clone: absolute (`~` is the home), or "" for none."""
    text = text.strip()
    if not text:
        return ""
    path = Path(text).expanduser()
    if not path.is_absolute():
        raise invalid("PATH", f"le chemin d'un clone est absolu, pas {text!r}")
    return str(path)


def _on_duty(x: definition.Definition, post: Post, live: Sequence[AssignmentView]) -> set[str]:
    """The agents on duty at `post`, one of `x`'s: those of its reliefs not archived (`live`), known by the thread they were born
    with (`Handover._birth_of` reads them the same way): a conversation of its steward, a state's stage steward. Another post has no relief."""
    if post.function == d.BOARD_STEWARD:
        return {a.role for a in live if a.thread == "steward"}
    stage = next((s.id for s in x.cards.states if s.steward is post), None)
    return {a.role for a in live if stage is not None and a.thread == f"stage:{stage}"}


CAUSE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
CARD = re.compile(r"[1-9][0-9]*")
