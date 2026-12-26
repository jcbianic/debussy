"""service: `Boards`, the deep module of the Board brick. Its files, its tables, its journal and its steward sit behind its verbs:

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
  set_pause(key, req, caller)   the board paused or resumed (ADR 0048), or one of its states (ADR 0037), kept by the ledger; paused(key)
                            and state_pause(key) read them
  hide(key, hidden, caller)   the board hidden from, or shown again in, the sidebar of the named Director who asks (card 287): theirs alone, kept
                            by the ledger under their login; refused to the anonymous one. `list(caller=)` says `hidden` for the reader
  versions(key)             the last 50 versions of its file as the instance's repository keeps them, each with who signed it and the lines
                            it changed, or why there is none (card 677); reads the history, never the definition
  test_steps(board)                the steps `debussy test` runs for the board's cards (`[[test]]`, ADR 0052), none when it declares none
  set_queue_share(key, req, caller)  how many of its jobs the queue lets run at once, the Director's (0: none); queue_share(key) reads it
  set_capacity(key, req, caller)  how many of its cards may work at once, or be at one state (`req.state`), kept by the ledger (0: no
                            limit); capacity(key) and state_capacity(key) read them
                            (a state the file no longer declares counts for nothing)
  removal(key)              what goes with it if it is deleted: its cards (`held`, handed by the composition root)
  delete(key, caller)       the board deleted whole, the Director's: its cards (`purge`, handed likewise), its sessions archived,
                            its file, its rows; a post's board is refused
  group(key, req, caller)   one of its issue groups set (a new one, or its filters changed): kept by the ledger, not by its file
  ungroup(key, group, caller)    one of its issue groups removed
  lot(key, req, caller)     one of its lots set (a new one, its goal changed, or its state, the Director's alone): kept by the ledger (card 568)
  rename_lot(key, name, to, caller)  one of its lots renamed, everywhere in one transaction (the Director's alone)
  unlot(key, name, caller)  one of its lots removed
                            a folder Debussy made for another repository is refused
  sync()                    the engine's pass: a new valid file is registered, a valid edited file adopted, a mistaken one left aside;
                            a worn relief of its posts asked for its handover, then relieved once that run is over (ADR 0042, D5 ter)

and, for the Card brick, which asks its card's board before it writes a state, a deposit or a decision:

  posts()                   every post the boards give and each agent that holds it, its weight and its share (ADR 0042): what the
                            Organisation and an agent's page show
  rules(board)              what is its own, its active definition read once from the ledger alone (no file, no session): its name,
                            its routines, what its posts give (`rules.Rules`)
  cycles(board)             its cycles, read the same way: the module Cycle's judgement, what Card reads as `cycle_for`
  repositories(key)         its repositories, the default one first, each with its clone's path and whether it is there (the Card brick tells its
                            handlers)
  workdir(board)            where its cards' handlers work: its clone's folder once there, else the instance's repository
  issue_group(board, group, kind)   one of its issue groups, or pull request groups (`kind`; "" the first of that kind) and the repository it
                            reads: what the Card brick reads GitHub by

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
to adopt it is caught up by the pass."""

from __future__ import annotations

import builtins
import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Protocol, TypedDict, TypeVar

from debussy.agent import (
    AgentPost,
    AgentRecruit,
    Answers,
    Assignments,
    AssignmentTell,
    AssignmentView,
    Attachment,
    Birth,
    Conversation,
    FromTemplate,
    Leave,
    Relief,
    Told,
)
from debussy.board import definition, grammar, poste, prompts, versions
from debussy.board import model as d
from debussy.board import preview as screens
from debussy.board.files import FOLDER, SUFFIX, BoardFiles, declared
from debussy.board.model import Lot, RoutineSwitch, confined, post_of, steward_name
from debussy.board.notices import ARCHIVED_PER_PASS
from debussy.board.records import BoardEntry, LineKind
from debussy.board.reliefs import LINE_MAX, Cause, relief_text
from debussy.board.rules import Rules, ranked
from debussy.board.stewards import StagePass, StewardsRead, TaskPass, relief_count
from debussy.board.store import BoardStore
from debussy.board.views import (
    ApplyPreset,
    ArtifactRank,
    BoardConversation,
    BoardCreated,
    BoardDetail,
    BoardLineView,
    BoardListing,
    BoardOffer,
    BoardPreview,
    BoardVersions,
    BoardView,
    CapacityView,
    CardTypeText,
    Checked,
    CloneView,
    Describe,
    FileView,
    GroupIssues,
    Holding,
    IssueGroups,
    IssueSource,
    ListedBoard,
    Lots,
    LotTalk,
    LotView,
    NewBoard,
    NewIncident,
    NewRecruit,
    NewType,
    Opened,
    Orphan,
    PauseView,
    Pending,
    QueueShareView,
    Recruit,
    Recruitable,
    RecruitPost,
    Removal,
    RepositoryClone,
    RoutineCheck,
    RoutineHeld,
    Routines,
    RoutineState,
    RoutineView,
    SetCapacity,
    SetLot,
    SetPause,
    SetQueueShare,
    Stewards,
    StewardTally,
    Synced,
    Talks,
    TestStepView,
    Unloaded,
    Workflow,
    WorkflowAgent,
    WorkflowText,
    WorkingBoard,
    issue_group_view,
)
from debussy.card import BOARD_ID, Cards, RoutineRun, checked_state, fold
from debussy.cycle import Cycles, Post
from debussy.ids import Ids
from debussy.journal import ALL, Entry, Every, Journal, Line, Reader, Role
from debussy.kernel.caller import DIRECTOR, Caller, engine, is_director, shown
from debussy.kernel.caller import key as party_key
from debussy.kernel.clock import now, shifted
from debussy.kernel.draft import Draft, Gestures, InPlace
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import Archive, Group, RoutinesLive
from debussy.kernel.signature import Revision, signers
from debussy.kernel.sqlite import Ledger, Settled
from debussy.kernel.text import checked_text, clipped_title, opening_title
from debussy.library import SHORT, Declared, Offer, Upstream
from debussy.library import Line as Pulled


def _off_why(off: RoutineSwitch | None, name: str, arms: bool) -> str:
    """Why a routine that is off is: who switched it off here and their reason, or that nothing ever switched it on."""
    if off is None:
        return "jamais allumée : " + ("une routine qui arme naît coupée" if arms else "son fichier la déclare coupée")
    if not off.by:  # switched off before switches were signed
        return "coupée sur cette machine"
    return f"coupée par {name}" + (f" : {off.why}" if off.why else "")


@lru_cache(maxsize=64)
def _parsed(text: str) -> definition.Definition:
    """A definition, read once: an active one was checked when it was adopted, though a grammar changed since may refuse it."""
    return grammar.parse(text)


def _checked(text: str, agents: Collection[str]) -> definition.Definition:
    """A definition checked whole, the agents its posts take declared by the instance or the core (`agents`, their ids): before it is
    adopted. The text is read once (`_parsed`), its agents checked each time: the instance's may have changed."""
    x = _parsed(text)
    grammar.held(x, agents)
    return x


def _problem(text: str) -> str:
    """Why a definition does not read, its first mistake; empty when it reads."""
    try:
        _parsed(text)
    except DomainError as e:
        return e.why
    return ""


def _read(b: BoardEntry) -> definition.Definition:
    """The board's active definition, or refused when it no longer reads: what its cards ask waits for its file to be repaired."""
    try:
        return _parsed(b.definition)
    except DomainError as e:
        raise refused(
            "UNREADABLE", f"le board {b.id} ne se lit plus ({e.why}) : réparez boards/{b.id}.toml, son steward peut vous y aider"
        ) from None


T = TypeVar("T")


def _engaged(talk: AssignmentView) -> bool:
    """A conversation at work, or with a message that waits to be run (held back by the machine, the quota or a runner)."""
    return talk.working or bool(talk.current and talk.current.pending)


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
        the pass reads and the Director's editor shows another thing, see `_drafted`. `files`: the instance's folder of boards (None: Debussy runs for no instance); `cwd`: the instance's repository, where its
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
        self._cards_of, self._paused, self._quota = cards, paused, quota
        self._history = history
        self._store, self._agents, self._files, self._clock = BoardStore(ledger), assignments, files, clock
        self._cwd, self._instance, self._product, self._clones = cwd, instance, product, clones_at
        self._folders = (
            folders_at  # where a board with no clone keeps its conversations' folder, `<id>` in it (ADR 0121; None: the instance's)
        )
        self._groups, self._archive, self._first, self._bound = groups, archive, first, bound
        self._lib: Declared | None = declared(upstream) if upstream is not None else None
        self._upstream = upstream
        self._lock = ledger.lock
        self._draft: Draft = draft or InPlace(files.folder.parent if files is not None else Path())
        self._ids = ids or Ids(ledger)
        self._journals = Journal(ledger)
        self._passed = Settled(ledger.mark, lambda: self._clock())  # `sweep`: the ledger and the time (ADR 0087, D7)
        self._synced = Settled(lambda: f"{ledger.mark()}.{stamp()}", lambda: self._clock())  # `sync`: the files too
        self._stewards = StagePass(
            self._lock,
            self._store,
            assignments,
            self._journals,
            lambda: self._clock(),
            self.rules,
            self.cycles,
            self.workdir,
            lambda: None if self._cards_of is None else self._cards_of(),
            self._passed.refused,
        )
        self._read = StewardsRead(
            assignments,
            self._journals,
            lambda: self._clock(),
            self.rules,
            self.cycles,
            self.holding,
            lambda: None if self._cards_of is None else self._cards_of(),
        )
        self._tasks = TaskPass(
            self._lock,
            self._store,
            assignments,
            self._journals,
            lambda: self._clock(),
            self.rules,
            self.cycles,
            self.workdir,
            lambda: None if self._cards_of is None else self._cards_of(),
            lambda board, text, caller: self.tell(board, text, caller),
            lambda board, name, caller: self._end_rotation(board, name, caller),
            self._passed.refused,
            self._paused,
        )

    def create(self, req: NewBoard, caller: Caller = DIRECTOR) -> BoardCreated:
        """A board initiated (ADR 0065, D9): its id is emitted now (ADR 0076) and its Board Steward, the agent the board owns, is born in
        the instance's repository, its first conversation told the board to write and the Director's brief. The board exists once its
        file is there and valid (the pass registers it); until then the list shows it as pending."""
        files, name = self._folder(), req.name.strip()
        if not name:
            raise invalid("NAME", "un board se crée par son nom : `debussy board create --name`")
        repository, clone = d.checked_repository(req.repository), _checked_path(req.clone)
        id = self._ids.emit("board", avoid=set(files.ids()))  # the id is the registry's, never the caller's
        brief = prompts.founding(id, name, req.brief, self._instance, "" if repository == self._product else repository)
        birth = self._steward_birth(id, None, brief, opening_title(req.brief) or clipped_title(f"Steward du board {name}"))
        told = self._agents.tell(Conversation(at=birth, director_only=False, new=True, files=list(req.files)), caller)
        with self._lock, self._store.transaction():
            self._store.designate(id, clone)  # kept by its id: the board exists once the pass registers its file
        return BoardCreated(**told.model_dump(), board=id)

    def check(self, text: str) -> Checked:
        """A definition read as a board, the agents it names declared by the instance or the core; or its first mistake."""
        x = _checked(text, self._agents.declared())
        if x.guide and self._files is not None and not (self._files.folder.parent / x.guide).is_file():
            raise invalid("DEFINITION", f"board.guide : le guide {x.guide!r} n'est pas dans l'instance")
        found = grammar.places(text)
        known = {a.id: WorkflowAgent(agent=a.id, **_read_of(a.id, a)) for a in self._agents.agents().agents}
        return Checked(
            name=x.name,
            start=x.cards.start,
            states=[s.id for s in x.cards.states],
            workflow=Workflow.of(x, found, known),
            places=found,
        )

    def offered(self) -> builtins.list[BoardOffer]:
        """Every board the plugged libraries offer in `boards/`, pulled or not (a read of the copies, never polled)."""
        lib = self._library()
        found = []
        for o in lib.offered():
            made = o.pulled
            found.append(
                BoardOffer(
                    word=o.name,
                    source=o.source,
                    state="pulled" if made else "to_pull",
                    board=made.name if made else "",
                    update=lib.moved(made) if made else "",
                )
            )
        return found

    def preview(self, word: str, source: str) -> BoardPreview:
        """The screen of trust of the board `word` of `source`, at the version its copy holds, written nowhere. NOT_FOUND (NO_SOURCE,
        NO_BOARD); INVALID (DEFINITION) for a file the grammar refuses, the agents not checked."""
        return self._load(word, source)[3]

    def pull(
        self,
        word: str,
        caller: Caller,
        source: str,
        version: str = "",
        versions: Mapping[str, str] = {},
        repositories: Mapping[str, str] = {},
    ) -> BoardOffer:
        """The board `word` of `source` pulled with its tree (ADR 0093, D5 c). The tree is computed again here, never taken from the
        caller, and checked whole before anything is written: refused to a session (DIRECTOR), when the board or a node to pull is at
        another version than the one given for its source (`version` for the board's, else `versions`, by source: MOVED), for a board
        already pulled (EXISTS), an unknown agent (MISSING_AGENT, saying why), a word two agents come from (BAD_AGENT) and a command
        an agent to pull cites that the CLI lacks (BAD_COMMAND), for a repository slot `repositories` (a slot's id to its owner/name)
        leaves empty, names wrong, or a key no slot has (INVALID SLOT, naming it), and for a text filled that no longer reads as a board
        (INVALID DEFINITION). A board with no slot works on the instance's Product. Then written from the bottom up through the verbs of Agent: the
        skills to pull, the avatars, each agent, then `boards/<id>.toml` at an id emitted now, byte for byte, and its line `[[board]]`
        (the whole commit). What the instance has already answers `instance` and is not written again: a pull broken halfway is
        done again and writes only what is left; an unknown skill or avatar is reported and blocks nothing."""
        lib = self._library()
        lib.director(caller)
        lib.writable()
        offer, commit, text, shown, told = self._load(word, source)
        if (given := version or versions.get(source, "")) and not commit.startswith(given):
            raise _moved(source, given, commit[:SHORT])
        tree = [n for n in shown.dependencies if n.answer == "à tirer"]
        for n in tree:
            if (given := versions.get(n.source, "")) and given[:SHORT] != n.version:
                raise _moved(n.source, given[:SHORT], n.version)
        if made := offer.pulled:
            raise refused("EXISTS", f"le board {made.name} ({FOLDER}/{made.name}{SUFFIX}) vient déjà de ce fichier : le fichier fait foi")
        unknown = [n for n in shown.dependencies if n.kind == "agent" and n.answer == "inconnu"]
        two = {a.word for a in told.agents if a.state == "two"}
        if lacking := [n for n in unknown if n.word not in two]:
            raise refused(
                "MISSING_AGENT", f"{word} ne se tire pas, rien n'est écrit : " + " ; ".join(f"{n.word} : {n.problem}" for n in lacking)
            )
        if unknown:
            raise invalid("BAD_AGENT", " ; ".join(n.problem for n in unknown))
        agents = [n for n in tree if n.kind == "agent"]
        if bad := [f"{n.word} : {c.command} ({c.wrong})" for n in agents if n.grants for c in n.grants.commands if c.wrong]:
            raise invalid("BAD_COMMAND", f"des commandes citées n'existent pas dans cette CLI, rien n'est tiré : {' ; '.join(bad)}")
        text = _filled(text, [s.id for s in shown.slots], repositories)
        if skills := [n.word for n in tree if n.kind == "skill"]:
            assert self._upstream is not None
            self._upstream.skills.pull(skills, caller)
        if faces := [n.word for n in tree if n.kind == "avatar"]:
            assert self._upstream is not None
            self._upstream.avatars.pull(faces, caller)
        for n in agents:
            self._agents.create(FromTemplate(word=n.word, source=n.source, version=versions.get(n.source, "")), caller)
        files = self._drafted()
        id = self._ids.emit("board", avoid=set(files.ids()) | set(self._folder().ids()))
        with Gestures(self._draft).gesture(f"board pull {id}", caller) as touched:  # the file and the lockfile's line are one gesture
            files.write(id, text)
            touched(f"{FOLDER}/{id}{SUFFIX}")
            lib.record(Pulled(id, source, offer.path, commit))
        return BoardOffer(word=word, source=source, state="pulled", board=id)

    def _library(self) -> Declared:
        if self._lib is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucune bibliothèque d'où tirer un board")
        return self._lib

    def _load(self, word: str, source: str) -> tuple[Offer, str, str, BoardPreview, Answers]:
        """(offer, version, text, screen, what Agent answered) of the board `word` of `source` at the version its copy holds."""
        offer, version, data = self._library().take(
            word,
            source,
            lambda has: not_found("NO_BOARD", f"{source} n'offre pas de board {word!r} ; elle offre : {', '.join(has) or 'aucun'}"),
        )
        try:
            text = data.decode()
        except UnicodeDecodeError:
            raise invalid("DEFINITION", f"{source} : {offer.path} n'est pas du texte UTF-8") from None
        x = grammar.parse(text, template=True)  # the agents are answered apart, by Agent; its slots are named at the pull
        told = self._agents.answers(*screens.asked(x))
        return offer, version, text, screens.screen(word, source, version[:SHORT], text, x, told, self._library().commit), told

    def edit(self, key: str, text: str, caller: Caller = DIRECTOR) -> BoardView:
        """The whole definition, checked, written to the board's file and adopted; the journal says who adopted it. Written in the draft
        (card 331), it is not adopted: what runs is what the root says, once the draft is published and the root aligned."""
        return self._edited(key, text, caller, "edit")

    def _edited(self, key: str, text: str, caller: Caller, verb: str) -> BoardView:
        x, files = _checked(text, self._agents.declared()), self._drafted()
        with self._lock:
            id = self._need(key).id
            self._one_self(id, x)
        files.write(id, text)
        self._recorded(id, verb, caller)
        live = files is self._files
        with self._lock, self._store.transaction():
            b = self._need(id)
            if live and text != b.definition:
                self._adopt(b, x, text, caller)
            b = self._need(key)
            return BoardView.of(
                b,
                x,
                self._names(b),
                self._product,
                self._store.groups(b.id),
                self._store.capacity(b.id),
                self._state_capacity(b),
                self._store.state_pause(b.id),
                bool(self._store.board_paused(b.id)),
                self._place(b.id),
                file=f"{FOLDER}/{b.id}{SUFFIX}",
            )

    def recruit(self, key: str, req: NewRecruit, caller: Caller = DIRECTOR) -> BoardView:
        """An agent recruited into the board's team (ADR 0079), as an edit is (the file checked whole, journalled; a refusal changes
        nothing): it is added to the end of `[board] recruits`, a key a file without it gets, so that the team is bounded from then on, and
        it holds no post (a post has one agent). Refused when it is of the team already or holds a post."""
        with self._lock:
            b = self._need(key)
        files = self._drafted()
        text = files.read(b.id)
        text = b.definition if text is None else text
        x = _parsed(text)
        known = {a.id: a for a in self._agents.agents().agents}
        if req.agent not in known or not known[req.agent].declared_by:
            raise not_found("AGENT", f"agent {req.agent} : l'instance n'en déclare aucun de ce nom (agents/{req.agent}.toml)")
        if any(req.agent == p.agent for _, p in x.posts()) or req.agent in (x.recruits or ()):
            raise refused("RECRUITED", f"l'agent {req.agent} est déjà de l'équipe du board {b.id}")
        return self._edited(b.id, grammar.team(text, [*(x.recruits or ()), req.agent]), caller, "recruit")

    def dismiss(self, key: str, agent: str, caller: Caller = DIRECTOR) -> BoardView:
        """An agent removed from `[board] recruits`, as an edit is: the list stays, empty if it was the last (the team is bounded still).
        Refused for a holder, who is freed from the posts' page, for one a state declares (`[[states]] recruits`: withdraw the declaration
        first), and not found when it is no recruit of the file."""
        with self._lock:
            b = self._need(key)
        files = self._drafted()
        text = files.read(b.id)
        text = b.definition if text is None else text
        x = _parsed(text)
        if post := next((d.FUNCTIONS[p.function] + (f" « {label} »" if label else "") for label, p in x.posts() if p.agent == agent), None):
            raise refused("HOLDER", f"{agent} tient le poste {post} : il se libère depuis la page Configurer")
        if agent not in (x.recruits or ()):
            raise not_found("RECRUIT", f"{agent} n'est pas de l'équipe du board {b.id}")
        if states := [i for i, ids in x.placed.items() if agent in ids]:
            raise refused("PLACED", f"{agent} est déclaré sur l'état {', '.join(states)} : retirez d'abord sa déclaration (recruits)")
        return self._edited(b.id, grammar.team(text, [r for r in x.recruits or () if r != agent]), caller, "dismiss")

    def describe(self, key: str, req: Describe, caller: Caller = DIRECTOR) -> BoardView:
        """Its name, description, icon or colour (what `req` gives) changed in the `[board]` table of its file, the rest of the file as
        it was, then adopted as an edit is: checked whole (an unknown icon or colour is refused), journalled."""
        changes = {k: v for k, v in req.model_dump().items() if v is not None}
        if not changes:
            raise invalid("NOTHING", "rien à changer : donnez un nom, une description, une icône ou une couleur")
        files = self._drafted()
        with self._lock:
            b = self._need(key)
        text = files.read(b.id)
        return self._edited(b.id, grammar.describe(b.definition if text is None else text, changes), caller, "describe")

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

        With a `lot`, to the steward of that lot (card 598, ADR 0123 D7) instead, in one of the conversations of the lot (`lot_talk`),
        chosen the same way (card 635). Refused, in this order, as not found for a lot the board has not (`LOT`), for a board whose file
        gives no post (`NO_LOT_STEWARD`), for a lot that is not open (`LOT_NOT_OPEN`: its conversations are read, they start again when it
        is reopened) and for a conversation the lot has not (`CONVERSATION`). The line `told` carries the lot's name in `data.lot` and the
        session told in `data.session`: a session whose last line says another name, or a conversation due, is told the lot's name first."""
        if lot:
            told, name = self._tell_lot(key, text, caller, lot, conversation, new, files)
        else:
            told, name = self._tell(key, text, caller, conversation, new, files), ""
        with self._lock, self._store.transaction():
            self._write(
                self._need(key).id,
                caller,
                "told",
                text.strip() or f"{len(files or [])} fichier(s) joint(s)",
                {"lot": name, "session": told.session} if name else None,
            )
        return told

    def _lot_of(self, b: BoardEntry, name: str) -> tuple[str, Lot]:
        """The board's lot `name` (found folded) with the board's id: NOT_FOUND `LOT` when it has none."""
        with self._lock:
            id = self._without_model(b)
            there = self._store.lot(id, fold(name.strip()))
        if not there:
            raise not_found("LOT", f"le board {id} n'a pas de lot {name!r}")
        return id, there

    def _tell_lot(
        self, key: str, text: str, caller: Caller, lot: str, conversation: str, new: bool, files: list[Attachment] | None
    ) -> tuple[Told, str]:
        """The message to the steward of `lot`, in one of its conversations (see `tell`); with the lot's name as the board spells it."""
        if not files:
            checked_text(text)
        with self._lock:
            b = self._need(key)
        id, there = self._lot_of(b, lot)
        x = _read(b)
        if x.lots is None:
            raise refused(
                "NO_LOT_STEWARD",
                f'le board {id} n\'a pas de steward de lot : son fichier le déclare, [lots] steward = "<agent>", dans le fichier du board',
            )
        if there.state != "open":
            why = "a atterri" if there.state == "landed" else "est abandonné"
            raise refused("LOT_NOT_OPEN", f"le lot {there.name!r} {why} : ses conversations se lisent, elles reprennent quand on le rouvre")
        preface = ""
        if not new:  # the choice is made here, among the lot's own: Agent picks by the thread, which a former lot of the name shares
            mine = self._lot_conversations(id, there)
            if not conversation:
                aimed = next((a for a in mine if not a.archived), None)
                new = aimed is None
            else:
                aimed = next((a for a in mine if a.name == conversation), None)
                if aimed is None:
                    raise not_found("CONVERSATION", f"pas de conversation {conversation!r} avec le steward du lot {there.name!r}")
            if aimed is not None and self._briefed_otherwise(id, aimed, there.name):
                preface = prompts.lot_name(there.name)
        birth = Birth(
            role=x.lots.agent,
            owner=f"board:{id}",
            title=opening_title(text) or clipped_title(f"Steward du lot {there.name}"),
            cwd=self._folder_of(id),  # the board's folder, not its clone: it reads cards, not code
            brief="\n\n".join(p for p in (x.lots.brief, prompts.lot(id, x.name, there.name)) if p),
            threshold=x.lots.threshold,
            thread=f"lot:{there.name}",
        )
        told = self._agents.tell(
            Conversation(
                text=text, at=birth, director_only=True, conversation=conversation, new=new, files=list(files or []), preface=preface
            ),
            caller,
        )
        return told, there.name

    def _briefed_otherwise(self, board: str, talk: AssignmentView, lot: str) -> bool:
        """Whether the session that will read the next message of `talk` may know the lot by another name than `lot`: one due starts a new
        session, told the name again; else what it was last told under is what the board's journal says."""
        if talk.due or talk.current is None:
            return True
        with self._lock:
            lines = self._journals.of_each([f"board:{board}"], ["told"])
        named = [e.data.get("lot") for found in lines.values() for e in found if e.data.get("session") == talk.current.id]
        return not named or named[-1] != lot

    def _lot_conversations(self, board: str, lot: Lot) -> builtins.list[AssignmentView]:
        """The conversations of the lot's steward, archived ones too, newest first: the board's assignments of the thread `lot:<name>`
        born after the lot was declared."""
        return self._of_lot(self._agents.owned_by([f"board:{board}"])[f"board:{board}"].assignments, lot)

    @staticmethod
    def _of_lot(assignments: Sequence[AssignmentView], lot: Lot) -> builtins.list[AssignmentView]:
        return [a for a in assignments if a.thread == f"lot:{lot.name}" and a.id > lot.born_after]

    def lot_talk(self, key: str, lot: str) -> LotTalk:
        """The conversations of a lot's steward, as `LotTalk` says it: what the console of the lot's page reads. NOT_FOUND `LOT` for a lot
        the board has not."""
        with self._lock:
            b = self._need(key)
        id, there = self._lot_of(b, lot)
        try:
            post = _read(b).lots
        except DomainError:
            post = None
        mine, steward = self._lot_conversations(id, there), post.agent if post else ""
        return LotTalk(conversations=mine, steward=steward, steward_name=self._agents.agent_names([steward])[steward] if steward else "")

    def note(self, key: str, text: str, caller: Caller = DIRECTOR) -> BoardLineView:
        """A line of the board's journal in the words of the session that writes it: what its steward sees or decides. Never the
        Director's: a line of his is what one of his acts leaves (ADR 0065, D6)."""
        if is_director(caller):
            raise refused("NOT_AN_ACT", "le Directeur n'écrit pas au journal d'un board : ses lignes sont ce que laissent ses actes")
        checked_text(text)
        with self._lock, self._store.transaction():
            line = self._write(self._need(key).id, caller, "note", text.strip())
        return BoardLineView.of(line, self._actors([line]))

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
            line = self._write(self._need(key).id, caller, "incident", req.text.strip(), data)
        return BoardLineView.of(line, self._actors([line]))

    def _end_rotation(self, key: str, name: str, caller: Caller) -> None:
        """The rotation of the steward `name` of the board ended: its live assignment archived at rest (`Assignments.archive`: refused
        with WORKING while it works, nothing written then), then the line `rotation` in the board's journal, its name in `data.keeper`."""
        with self._lock:
            board = self._need(key).id
        owned = self._agents.owned_by([f"board:{board}"]).get(f"board:{board}")
        live = [a for a in (owned.assignments if owned else []) if a.name == name and not a.archived]
        for a in live:
            self._agents.archive(a.key, caller, "rotation finie")
        with self._lock, self._store.transaction():
            self._write(board, caller, "rotation", f"{name} : rotation finie", {"keeper": name})

    def _tell(
        self, key: str, text: str, caller: Caller, conversation: str = "", new: bool = False, files: list[Attachment] | None = None
    ) -> Told:
        """The message to the steward, in the conversation it names, its agent born when there is none to speak to (to repair the
        board's file, if it no longer reads); refused when the board has no steward."""
        if not files:
            checked_text(text)
        with self._lock:
            b = self._need(key)
            groups = tuple(self._store.groups(b.id))
            requests = self._requests_of(b.id)
        problem = _problem(b.definition)
        x = None if problem else _parsed(b.definition)
        if x is not None and x.steward is None:
            raise refused("NO_STEWARD", f"le board {b.id} n'a pas de steward (steward = false dans son fichier) : personne à qui parler")
        name = x.name if x else b.name
        brief = prompts.brief(b.id, x, groups, requests, self.own()) if x else prompts.repair(b.id, problem)
        why = f"{prompts.unreadable(b.id, problem)}\n\n---" if problem else ""
        birth = self._steward_birth(b.id, x, brief, opening_title(text) or clipped_title(f"Steward du board {name}"))
        if (stage := self._stage_of(b.id, caller)) and not conversation and not new:
            # a stage steward (the lander) speaks in a conversation of its own post, born at its first message, then reused
            birth = birth.model_copy(update={"thread": f"{STAGE_TALK}{stage}", "relief": False})
        told = self._agents.tell(
            Conversation(
                text=text, at=birth, director_only=False, conversation=conversation, new=new, files=list(files or []), preface=why
            ),
            caller,
        )  # the conversation's own role, whatever the board names now; a conversation at its threshold holds the message
        return self._relieved_now(b, told, caller) if told.outcome == "held" else told

    def _stage_of(self, board: str, caller: Caller) -> str:
        """The state whose stage steward `caller` is a session of (thread `stage:<state>`, among the board's assignments); empty for the
        Director, the engine and any other session."""
        if caller.kind != "session":
            return ""
        owned = self._agents.owned_by([f"board:{board}"])[f"board:{board}"]
        mine = {s.owner for s in owned.sessions if s.id == caller.ref}
        return next((a.thread.removeprefix("stage:") for a in owned.assignments if a.key in mine and a.thread.startswith("stage:")), "")

    def _relieved_now(self, b: BoardEntry, told: Told, caller: Caller) -> Told:
        """A message held for the relief of its conversation (its context reached its threshold): that conversation is relieved at once,
        someone waits, so it writes no handover; what is told back is the relief that took `told`'s message. `told` itself when it is
        not (paused, or it leaves already: the pass relieves it)."""
        held = self._agents.owned_by([f"board:{b.id}"])[f"board:{b.id}"].assignments
        a = next((a for a in held if a.current and a.current.id == told.session), None)
        if a is None or a.current is None or a.current.leaving:
            return told
        cause = self._worn(b, a)
        birth = self._birth_of(b, a) if cause is not None else None
        if birth is None:
            return told
        try:
            return self._relieve(b.id, a, birth, "", caller, cause=cause)
        except DomainError:
            self._synced.refused()
            return told

    def talk(
        self,
        key: str,
        agent: str,
        text: str,
        caller: Caller = DIRECTOR,
        *,
        conversation: str = "",
        new: bool = False,
        files: Sequence[Attachment] = (),
    ) -> Told:
        """A message from the Director to a recruit of the board (card 42, ADR 0079), in one of their conversations about it: an assignment
        of the recruit owned by the board (`Assignments.converse` at a place, the one door: its refusals are its own, `DIRECTOR` and `PAUSED`), named `talk-<board>-<agent>`, working in the board's clone if it has one, else in `<runtime>/boards/<id>/` (never the instance's root), read-only, told who it speaks to and where the board is (`prompts.talk`) after its own brief. The conversation named, a new one
        if `new`, else the newest not archived. Refused for an agent that is none of the team
        (`NOT_RECRUIT`): the agent's own page still talks to it (ADR 0050). A recruit's version is its file's: nothing is made of it here."""
        with self._lock:
            b = self._need(key)
        try:
            x = _read(b)
        except DomainError:
            x = None
        team = set(x.team()) if x else set()
        if agent not in team or x is None:
            raise refused(
                "NOT_RECRUIT", f"{agent} n'est pas de l'équipe du board {b.id} : il se recrute, `board recruit`, avant qu'on lui parle"
            )
        known = {a.id: a for a in self._agents.agents().agents}
        who = (a.name if (a := known.get(agent)) else "") or agent
        clone = self._clone_of(b.id)
        where = clone or self._folder_of(b.id)
        birth = Birth(
            role=agent,
            owner=f"board:{b.id}",
            title=clipped_title(f"{who} · {x.name}"),
            cwd=where,
            brief=prompts.talk(b.id, x, clone),
            read_only=True,
        )
        return self._agents.tell(
            Conversation(agent=agent, text=text, at=birth, conversation=conversation, new=new, files=list(files)), caller
        )

    def talks(self, key: str, agent: str) -> Talks:
        """The conversations `agent` holds with the Director about the board, newest first, archived ones too, and how it is held to
        read them (`READ_ONLY`): the brick says it, the console only shows it."""
        with self._lock:
            b = self._need(key)
        mine = [a for a in self._agents.owned_by([f"board:{b.id}"])[f"board:{b.id}"].assignments if a.thread == "talk" and a.role == agent]
        return Talks(conversations=mine)

    def _steward_birth(self, board: str, x: definition.Definition | None, brief: str, title: str) -> Birth:
        """A conversation of the board's steward, a relief of its Board Steward's post (ADR 0039, 0042): its agent the post's
        (the core's, to write a file not there yet or repair one that does not read), its post's threshold."""
        post = x.steward if x else None
        role = post.agent if post else d.STEWARD_ROLE
        return Birth(
            role=role,
            owner=f"board:{board}",
            title=title,
            cwd=self._cwd,
            brief="\n\n".join(x for x in (post.brief if post else "", brief) if x),
            threshold=post.threshold if post else 0,
            relief=True,
            thread="steward",
        )

    def _relieve(
        self,
        board: str,
        a: AssignmentView,
        birth: Birth,
        text: str,
        caller: Caller,
        cause: Cause | None,
        files: list[Attachment] | None = None,
        waits: bool = False,
    ) -> Told:
        """`a`, a relief of one of the board's posts, relieved for `cause` (ADR 0042, D5): a new relief of its name, `birth`'s, is told the
        cause and the handover `a` wrote on its last run, whole, else the end of its last run that said something, then `text`, then what
        waited; once relieved, the same is written in the board's journal signed by its session. `waits`: not while the quota holds."""
        assert a.current is not None
        written = a.current.leaving == "wrote"
        said = self._agents.handover(a.key)
        if not written:
            said = d.handed_over(said)
        told = "\n\n".join(x for x in (prompts.handover(a.name, said, cause, written), text.strip()) if x)
        tell = AssignmentTell(name=a.name, text=told, birth=birth, files=files or [])
        relief = self._agents.tell(Relief(key=a.key, tell=tell, why=prompts.archived_why(a.name, cause), waits=waits), caller)
        with self._lock, self._store.transaction():  # once relieved: a relief refused (the pause, a run that goes on) writes nothing
            self._write(board, Caller("session", a.current.id), "handover", prompts.handover_line(a.name, said, written))
        return relief

    def _relieve_named(self, key: str, name: str, why: str, text: str, caller: Caller) -> Told:
        """The board's post `name` (a steward's assignment: a stage steward, a task steward or a conversation of the Board Steward)
        relieved now, whatever its threshold (ADR 0042, D5): a new one of its post as the board's file gives it, told its handover,
        then `text`, then what waited; the former is archived with `why`. Refused while it or a session below it works (WORKING):
        the relief would archive a run that goes on. Not found when it has no assignment alive or the board no longer gives its post.
        The Director's alone."""
        if not is_director(caller):
            raise refused("DIRECTOR_ONLY", "seul le Directeur relève un steward")
        with self._lock:
            b = self._need(key)
        a = next(
            (x for x in self._agents.owned_by([f"board:{b.id}"])[f"board:{b.id}"].assignments if x.name == name and not x.archived), None
        )
        birth = self._birth_of(b, a) if a is not None and a.current is not None else None
        if a is None or birth is None:
            raise not_found("STEWARD", f"le board {b.id} n'a pas de steward vivant {name!r}")
        if a.working:
            raise refused("WORKING", f"{name} travaille : arrêtez d'abord son run")
        return self._relieve(b.id, a, birth, text, caller, cause=Cause(reason=why))

    def _relieved(self) -> builtins.list[str]:
        """The pass's part (ADR 0042, D5): each relief of a board's posts whose session is worn (`_worn`) asked for its last run, then
        relieved once that run is over; the ones relieved, by name."""
        with self._lock:
            boards = self._store.listed()
        of = [f"board:{b.id}" for b in boards]
        owned = self._agents.owned_by(of, archived=False) if boards else {}  # every board's posts in one read
        return [name for b in boards for name in self._relieve_due(b, owned[f"board:{b.id}"].assignments, engine("sweep"))]

    def _relieve_due(self, b: BoardEntry, held: Sequence[AssignmentView], caller: Caller) -> builtins.list[str]:
        """The posts of the board `b` (`held`: its assignments) moved on in their relief: a worn one is asked to leave, one whose last run
        is over is relieved, whatever its cause became (what waits for it would wait for ever); the names of those relieved. A post the
        board no longer gives, or one that cannot move on now (paused, quota closed, at work), is left to the next pass. A relief writes
        only its own board's assignments: the caller may read every board's at once, before."""
        done = []
        for a in held:
            if a.current is None or a.current.leaving == "asked":
                continue
            cause = self._worn(b, a)
            if cause is None and not a.current.leaving:
                continue
            birth = self._birth_of(b, a)
            if birth is None:
                continue
            try:
                if not a.current.leaving:
                    assert cause is not None
                    self._agents.tell(Leave(key=a.key, text=prompts.leave(cause)), caller)
                else:
                    self._relieve(b.id, a, birth, "", caller, cause=cause, waits=True)
                    done.append(a.name)
            except DomainError:
                self._synced.refused()
        return done

    def _worn(self, b: BoardEntry, a: AssignmentView) -> Cause | None:
        """Why `a`, a post's session, is to be relieved now, None when it is not: a stage steward whose state says `steward_relieve_after`,
        at rest once that many cards entered the state since its birth, else at its context threshold with a message waiting (ADR 0042,
        D5 amended). The count is read first: it is the cause said when both are reached."""
        if a.archived:
            return None  # an archived one waits for no relief: what is told to it is Session's to deliver
        post = post_of(a.thread)
        leaves = a.current is not None and a.current.leaving  # asked already: what runs below it no longer hides the count
        if (leaves or not a.working) and post is not None and post.startswith("stage:") and not _problem(b.definition):
            state = next((s for s in _parsed(b.definition).cards.states if f"stage:{s.id}" == post), None)
            if state and state.steward_relieve_after:
                cards = self._read_cards(lambda c: relief_count(c, b.id, state.id, a), 0)
                if cards >= state.steward_relieve_after:
                    return Cause(cards=cards, state=state.id)
        return Cause() if a.due and a.current and a.current.pending else None

    def _birth_of(self, b: BoardEntry, a: AssignmentView) -> Birth | None:
        """The birth of the relief of `a`, by the post its thread says: a conversation of the steward, a state's stage steward or a task steward; None
        for another or a post the board no longer gives."""
        problem = _problem(b.definition)
        x = None if problem else _parsed(b.definition)
        if a.thread == "steward":
            if x is not None and x.steward is None:  # `steward = false` since its conversations began: no post to relieve
                return None
            with self._lock:
                groups = tuple(self._store.groups(b.id))
                requests = self._requests_of(b.id)
            brief = prompts.brief(b.id, x, groups, requests, self.own()) if x else prompts.repair(b.id, problem)
            return self._steward_birth(b.id, x, brief, (a.current.title if a.current else "") or a.title)
        post = post_of(a.thread) if x is not None else None
        if post is None:
            return None
        cards = self.rules(b.id).cards
        o = cards.watch() if post == "watch" else cards.stage(post.removeprefix("stage:"))
        if o is None:
            return None
        return Birth(
            role=o.role,
            owner=f"board:{b.id}",
            title=a.title,
            cwd=self.workdir(b.id),
            brief=o.brief,
            threshold=o.threshold,
            relief=True,
            thread=a.thread,
        )

    def ask_type(self, key: str, req: NewType, caller: Caller = DIRECTOR) -> Told:
        """A card type asked of the board: its steward is told to write it in the board's file, with the Director if need be (ADR 0030);
        the type exists once the pass adopts the file. Refused when the board declares it already."""
        type = checked_state(req.id)
        with self._lock:
            b = self._need(key)
        if not _problem(b.definition) and _parsed(b.definition).cards.type(type) is not None:
            raise refused("EXISTS", f"le board {b.id} a déjà un type de carte {type}")
        told = self._tell(b.id, prompts.type_prompt(b.id, type, req.label.strip() or type, req.brief), caller, files=req.files or None)
        with self._lock, self._store.transaction():
            self._write(b.id, caller, "told", f"un type de carte « {type} » à écrire dans le board")
        return told

    def designate(self, key: str, path: str, caller: Caller = DIRECTOR, repository: str = "") -> CloneView:
        """The clone of one of the board's repositories (`repository`, its id in the board; "": the default one) at `path`, an absolute
        path of this machine ("": none, Debussy's in the instance's runtime)."""
        del caller  # a path of this machine, not of the instance's history: nothing keeps who designated it
        p = _checked_path(path)
        with self._lock, self._store.transaction():
            b = self._need(key)
            self._without_model(b)
            which, id, _ = self._which(b, repository, tolerant=True)
            self._store.designate(b.id, p, which)
            where = self._clone_path(b.id, which)
        return _clone_view(where, bool(p), id)

    def set_capacity(self, key: str, req: SetCapacity, caller: Caller = DIRECTOR) -> CapacityView:
        """How many of the board's cards may work at once: 0 lifts the limit. Kept by the ledger, the machine's, not the file's: the
        Director changes it often, from the board."""
        del caller  # a setting of this machine, not of the instance's history: nothing keeps who set it
        with self._lock, self._store.transaction():
            b = self._need(key)
            if req.state:
                known = [] if _problem(b.definition) else [s.id for s in _parsed(b.definition).cards.states]
                if req.state not in known:
                    raise invalid("STATE", f"le board « {b.id} » n'a pas d'état {req.state!r} : {', '.join(known) or 'aucun'}")
                self._store.set_state_capacity(b.id, req.state, req.value)
            else:
                self._store.set_capacity(b.id, req.value)
        return CapacityView(board=b.id, capacity=req.value, state=req.state)

    def set_queue_share(self, key: str, req: SetQueueShare, caller: Caller = DIRECTOR) -> QueueShareView:
        """How many of the jobs the board's sessions ask the queue to run may run at once: 0 lifts it. Kept by the ledger, the machine's, not
        the file's (ADR 0034, D1; ADR 0052), and the Director's to set: a session that tries is refused, a guard against a mistake, never a
        boundary (ADR 0018). The queue is told it by the composition root, which Board does not call."""
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", "seul le Directeur règle la part de la file d'un board")
        with self._lock, self._store.transaction():
            b = self._need(key)
            self._store.set_queue_share(b.id, req.value)
        return QueueShareView(board=b.id, share=req.value)

    def removal(self, key: str) -> Removal:
        """What goes with the board if it is deleted: its cards, archived ones too. Nothing is removed."""
        with self._lock:
            b = self._need(key)
        return Removal(board=b.id, name=b.name, cards=self._read_cards(lambda c: c.held(b.id), 0))

    def delete(self, key: str, caller: Caller = DIRECTOR) -> Removal:
        """The board deleted, with its cards, their journals, deposits and files, its file and its own rows: the Director's
        act, and not undone. The sessions of its steward, its authors and its cards are stopped if they run and archived, never destroyed;
        one that cannot be stopped refuses before its own cards go. A card's work folder whose work is not pushed stays on the disk, and `kept` names it. A post's board (the Instance Steward's, a Board Steward's of a board
        that is there) is the core's, refused unless the instance has an own board, which holds the requests of its posts (ADR 0101); the requests of the board's own Board Steward go with it. The file goes after the work and before the board's rows, so that a failure at any step
        is repaired by asking again, and the pass never registers a board that is going."""
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", "seul le Directeur supprime un board")
        files = self._drafted()
        with self._lock:
            b = self._need(key)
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

    def queue_share(self, key: str) -> int:
        """How many of the board's jobs the queue lets run at once; 0: none. What `build.py` hands the queue."""
        with self._lock:
            return self._store.queue_share(self._need(key).id)

    def capacity(self, key: str) -> int:
        """How many of the board's cards may work at once; 0: no limit. What the Card brick holds its cards to."""
        with self._lock:
            return self._store.capacity(self._need(key).id)

    def state_capacity(self, key: str) -> dict[str, int]:
        """How many of the board's cards may be at each of its states at once, for the states with a limit, and only those its file
        declares (`_state_capacity`). What the Card brick holds its cards to."""
        with self._lock:
            return self._state_capacity(self._need(key))

    def _state_capacity(self, b: BoardEntry) -> dict[str, int]:
        """The capacities that count for the board: the ledger's, for the states its file declares. A state it no longer declares keeps
        its row and counts for nothing; it gets its capacity back if a state of the same id returns. A file that does not read gives
        all the ledger keeps: its states are unknown, and a broken file must not lift a limit the pass applies. Under the lock."""
        kept = self._store.state_capacity(b.id)
        if _problem(b.definition):
            return kept
        declared = {s.id for s in _parsed(b.definition).cards.states}
        return {state: n for state, n in kept.items() if state in declared}

    def routines(self, key: str) -> Routines:
        """The routines the board declares, each where it is (`RoutineState`), in its file's order: the account's quota is read, so
        this is a read of its own, not the console's poll of the cards."""
        b = self._need_read(key)
        return Routines(board=b.id, routines=[self._routine(b.id, r) for r in self.rules(b.id).routines])

    def switch_routine(self, key: str, id: str, on: bool, caller: Caller = DIRECTOR, why: str = "") -> RoutineState:
        """The routine switched on or off on this machine: off, the pass opens none of its cards (the Director may still run it). The
        board's file is not touched: a change of interval is a decision of design, this is for stopping one for a while. A switch off
        keeps who and `why` (one line, `LINE_MAX` at most); one already off keeps the first unless a reason is given. A routine that
        arms is switched on by the Director alone (card 670): the card that chooses would pass its bound by starting itself again."""
        why = "" if on else why.strip()
        if len(why.splitlines()) > 1 or len(why) > LINE_MAX:
            raise invalid("WHY", f"une raison de coupure : une ligne, {LINE_MAX} caractères au plus")
        b = self._need_read(key)
        r = self._declared_routine(b.id, id)
        if on and r.arms and caller.kind == "session":
            raise refused("DIRECTOR", f"la routine {r.id} arme des issues : seul le Directeur l'allume")
        with self._lock, self._store.transaction():
            found = self._store.routine_switches(b.id).get(r.id)
            if on or why or found is None or found.on:
                self._store.set_routine_switch(b.id, r.id, RoutineSwitch(on, party_key(caller), why, self._clock()))
        return self._routine(b.id, r)

    def stewards(self, key: str) -> Stewards:
        """What watches a board (card 56; Board's since card 410, T4): each steward it declares, the guard's task stewards (`watch`) then each state's
        stage steward (`stage:<state>`, the archivist's among them), its post read without drawing, its assignments, the cards told and to tell,
        and the next due; the guard's figure besides, each card once: the stops due and not told yet (`unsaid`), and what it has to do with
        (`stopped`). Reading births no assignment and draws no agent. Only a board with a `[watch]` reads its cards' activity."""
        return self._read.stewards(self._need_read(key).id)

    def relieve_steward(self, key: str, post: str, why: str, name: str = "", caller: Caller = DIRECTOR) -> Told:
        """A steward relieved by the Director (card 80, ADR 0042, D5): `post` (`watch`, `stage:<state>`), the task steward `name` (the first
        by default; a stage steward has one), passes the hand to a new one as the board's file gives it now, told the data of the cards it
        kept (`relief_text`) and why, which its former session is archived with. The Director's alone, a reason required (`why`, `LINE_MAX` at most). Refused
        while its post is switched off (`OFF`: switch it on first) or while it, or a session below it, works (`WORKING`); not found when
        the post is unknown or no steward of it is born."""
        if not is_director(caller):
            raise refused("DIRECTOR_ONLY", "seul le Directeur relève un steward")
        b, reason = self._need_read(key), why.strip()
        if not reason:
            raise invalid("WHY", "une relève se motive : dis pourquoi")
        if len(reason) > LINE_MAX:
            raise invalid("TEXT", f"une raison de relève : {LINE_MAX} caractères au plus")
        found = next((m for m in self.stewards(b.id).stewards if m.id == post), None)
        if found is None:
            raise not_found("STEWARD", f"le board n'a pas de steward {post!r}")
        if found.status == "off":
            raise refused("OFF", f"le steward {post} est éteint : rallume-le d'abord")
        alive = [a for a in found.agents if not a.archived]
        keeper = next((a for a in reversed(alive) if not name or a.name == name), None)
        if keeper is None:
            raise not_found("STEWARD", f"le steward {name or post} n'est pas né" if not name else f"le board n'a pas de steward {name!r}")
        if post == "watch":
            keepers = {k.name: k.cards for k in found.keepers}
            cards = [(c.id, c.title, c.state, c.since, c.n, c.tries) for c in keepers.get(keeper.name, [])]
        else:
            cards = [(c.card, c.title, found.state, c.since, 0, 0) for c in found.cards if c.told]
        return self._relieve_named(b.id, keeper.name, reason, relief_text(b.id, keeper.name, cards, self.rules(b.id).name), caller)

    def switch_steward(self, key: str, post: str, on: bool, caller: Caller = DIRECTOR) -> Stewards:
        """A steward's post (`watch`: all the guard's task stewards, `stage:<state>`: a state's stage steward, the archivist's among them)
        switched on or off on this machine, and what watches the board as it is now: off, the pass tells it nothing, a session at work goes
        on, and what is due is told once it is back on. The post is one the board's rules declare. The board's file is not touched; no journal
        keeps it."""
        b = self._need_read(key)
        if post not in {f"stage:{m.state}" if m.state else "watch" for m in self.rules(b.id).cards.stewards()}:
            raise not_found("STEWARD", f"le board n'a pas de steward {post!r}")
        with self._lock, self._store.transaction():
            self._store.set_post_off(b.id, post, None if on else self._clock())
        return self.stewards(b.id)

    def surveying(self) -> AbstractContextManager[None]:
        """One read that asks of many boards what each keeps on this machine (its row, its capacities, its pauses, what it told its
        stewards): each of those tables is read once for all the boards, whatever their number, and not again until the scope ends. What
        Card opens around a read of every board."""
        return self._store.surveying()

    def holding(self, key: str) -> Holding:
        """What a board has set aside on this machine for its stewards: the posts switched off, since when, what its stage stewards were told, the
        task steward that keeps each card, the stop it was told and the figures judged over their targets. The ledger alone, two reads."""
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

    def hide(self, key: str, hidden: bool, caller: Caller = DIRECTOR) -> None:
        """The board hidden from, or shown again in, the sidebar of the Director who asks (card 287). Theirs alone: the board runs as before
        and every other access stays open. Kept by the ledger under their login, so it follows them from machine to machine; a board
        already hidden keeps its first time. Refused to the anonymous Director and to a session: there is no login to keep it for."""
        login = caller.ref if is_director(caller) else ""
        if not login:
            raise refused("NO_LOGIN", "masquer un board demande un Directeur connecté sous son login")
        with self._lock, self._store.transaction():
            b = self._need(key)
            self._store.set_hidden(b.id, login, self._clock() if hidden else "")

    def entered_state(self, board: str, caller: Caller = DIRECTOR) -> None:
        """A card of `board` entered a state: the stage steward of that state is told it at once, or the archivist at a final state, as the
        pass would tell it (a message, never a barrier; idempotent). What Card asks when it moves a card (card 410, T2)."""
        self._stewards.stage(board, caller, ARCHIVED_PER_PASS)

    def tell_post(self, board: str, state: str, text: str, caller: Caller = DIRECTOR) -> Told | None:
        """`text` told to the stage steward of `state` on `board`, whoever holds it: born at this message when it has none, even switched off
        (an answer is the Director's own gesture). What it answered; None when the state no longer names a steward, or it was refused (the pause)."""
        return self._stewards.tell(board, state, text, caller)

    def sweep(self) -> Opened:
        """The board's pass (ADR 0065, D5, D6; card 410): the stage stewards are told what entered their state, the archivist at most
        `ARCHIVED_PER_PASS` cards across the boards, then, board by board, the task stewards are told the cards stalled or silent and the Board
        Steward the cards over a target, then the routines. Nothing is told, wired with no cards. The routines: on each board that declares some, each one that is
        due opens its card, one at a time, each judged on the board as the one before left it (two routines that ask the last place do
        not both open). Nothing while Debussy is paused. A routine that fails to open its card (its board edited meanwhile) is left for
        the next pass, the others go on. Idempotent. It runs only once the ledger's mark moved since its last run that nothing refused,
        or 30 s after it (`Settled`, ADR 0087, D7); else nothing is read."""
        opened: builtins.list[int] = []
        if (at := self._passed.due()) is None:
            return Opened(opened=opened)
        with self._lock:
            found = self._store.listed()
        archivable = ARCHIVED_PER_PASS
        for b in sorted(found, key=lambda b: b.id):
            archivable -= self._stewards.stage(b.id, engine("sweep"), archivable)
        for b in sorted(found, key=lambda b: b.id):
            self._tasks.watch(b.id, engine("sweep"))
            self._tasks.targets(b.id, engine("sweep"))
        for b in sorted(found, key=lambda b: b.id):
            try:
                declared = self.rules(b.id).routines
            except DomainError:
                continue
            for r in declared:
                try:
                    if self._paused() or self._routine(b.id, r, read=False).held:
                        continue
                    opened.append(self._open(b.id, r, engine("routine")))
                except DomainError:
                    self._passed.refused()
                    continue
        self._passed.ran(at)
        return Opened(opened=opened)

    def _read_cards(self, read: Callable[[Cards], T], none: T) -> T:
        """What Card says of a board's cards, by its name; `none` when this board is wired with no cards (a test of Board alone)."""
        return none if self._cards_of is None else read(self._cards_of())

    def _purged(self, board: str) -> list[str]:
        """The cards of a deleted board gone, the work folders left on the disk (Card's `purge`); none when wired with no cards."""
        none: list[str] = []
        return list(self._read_cards(lambda c: c.purge(board), none))

    def _cards(self) -> Cards:
        """The Card brick, or refused: a board wired with no cards (a test of Board alone) has no routine to run."""
        if self._cards_of is None:
            raise refused("NO_CARDS", "ce board est câblé sans cartes : ses routines ne tournent pas")
        return self._cards_of()

    def _need_read(self, key: str) -> BoardEntry:
        with self._lock:
            return self._need(key)

    def _declared_routine(self, board: str, id: str) -> RoutineView:
        """The routine the board declares under `id`, or refused."""
        declared = self.rules(board).routines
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
                x = _read(b)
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
        agents (`recruits` does, and Agent reads this): a definition that no longer reads is left out."""
        with self._lock:
            found = self._store.listed()
        held = []
        for b in found:
            try:
                x = _read(b)
            except DomainError:
                continue
            posts = {post.agent for _, post in x.posts()}
            held += [
                AgentRecruit(agent=id, scope=f"board:{b.id}", scope_name=x.name)
                for id in dict.fromkeys(x.recruits or ())
                if id not in posts
            ]
        return held

    def recruits(self, key: str) -> builtins.list[Recruit]:
        """The board's team (ADR 0079): the agents that hold the posts of its active definition, each once with all its posts, in the
        order of the file (the Board Steward's holder first, its head), then those `[board] recruits` lists that hold none, in the list's
        order: none when the definition no longer reads. The agents' files are read, the lock is not
        held for it: a read of its own, dearer than `get`."""
        with self._lock:
            b = self._need(key)
        try:
            x = _read(b)
        except DomainError:
            return []
        owned = self._agents.owned_by([f"board:{b.id}"], archived=False)[f"board:{b.id}"].assignments
        live = [a for a in owned if not _talk(b.id, a)]
        asking = {a.role for a in owned if _talk(b.id, a) and a.current is not None and a.current.awaits}
        posts: dict[str, builtins.list[RecruitPost]] = {}
        for label, post in x.posts():
            posts.setdefault(post.agent, []).append(RecruitPost(post=label, function=post.function))
        for id in x.recruits or ():
            posts.setdefault(id, [])
        known = self._agents.agent_personas(posts)  # the team's agents alone, never all of the instance's (and their assignments)
        served: Mapping[str, tuple[Sequence[int], bool]] = self._read_cards(lambda c: c.reads.served(b.id), {})
        return [
            Recruit(
                agent=id,
                agent_name=a.name,
                has_face=a.has_face,
                title=a.title,
                description=a.description,
                posts=held,
                department=a.department,
                cards=len(served.get(id, ((), False))[0]),
                reliefs=sum(1 for r in live if r.role == id),
                working=served.get(id, ((), False))[1] or any(_busy(r) for r in live if r.role == id),
                awaits=id in asking,
            )
            for id, held in posts.items()
            for a in [known[id]]
        ]

    def team(self, key: str, *, whole: bool = False) -> builtins.list[str] | None:
        """What a delegation born under the board is bounded to (ADR 0079): the agents that hold its posts, then those `[board] recruits`
        lists, by id, each once. None when the definition has no `recruits` key (nothing is bounded), no longer reads, or there is no such
        board: its cards wait on that already. With `whole`, the team whether or not it is bounded (the holders alone when the key is missing,
        card 420), None only for no board. A read of the ledger alone: the agents' files are not read."""
        try:
            with self._lock:
                b = self._need(key)
            x = _read(b)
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
                b = self._need(key)
            x = _read(b)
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

    def recruitable(self, key: str) -> builtins.list[Recruitable]:
        """The agents the instance declares that are not of the board's team (no post held, none listed in `recruits`), in the
        instance's order: none when the definition no longer reads. The agents' files are read, the lock is not held for it."""
        with self._lock:
            b = self._need(key)
        try:
            x = _read(b)
        except DomainError:
            return []
        team = set(x.team())
        return [
            Recruitable(agent=a.id, **_read_of(a.id, a))
            for a in self._agents.agents().agents
            if a.declared_by and not a.error and a.id not in team
        ]

    def set_pause(self, key: str, req: SetPause, caller: Caller = DIRECTOR) -> PauseView:
        """The board paused or resumed (ADR 0048), or one of its states (`req.state`, ADR 0037). A paused board starts no card in line
        and opens no routine, its capacity untouched; the cards at work finish. A paused state places no card that was not there when
        it was paused. Kept by the ledger, the machine's, like the capacities; pausing what is paused keeps its first time."""
        del caller  # a setting of this machine, not of the instance's history
        with self._lock, self._store.transaction():
            b = self._need(key)
            at = self._clock() if req.paused else ""
            if not req.state:
                self._store.set_board_pause(b.id, at)
                return PauseView(board=b.id, paused=req.paused)
            known = [] if _problem(b.definition) else [s.id for s in _parsed(b.definition).cards.states if not s.end]
            if req.state not in known:
                raise invalid(
                    "STATE", f"le board « {b.id} » n'a pas d'état où l'on travaille nommé {req.state!r} : {', '.join(known) or 'aucun'}"
                )
            self._store.set_state_pause(b.id, req.state, at)
        return PauseView(board=b.id, state=req.state, paused=req.paused)

    def apply_preset(self, key: str, req: ApplyPreset, caller: Caller = DIRECTOR) -> BoardView:
        """One of the board's presets (ADR 0054) applied in one transaction: it sets what it names, the board's capacity, the capacity
        of its states, its paused states (the others are resumed), and leaves the rest, the board's pause included. Kept by the ledger,
        the machine's: the file is not rewritten. Returns the board."""
        del caller  # a setting of this machine, not of the instance's history
        first = tuple(self._first())
        with self._lock, self._store.transaction():
            b = self._need(key)
            known = () if _problem(b.definition) else _parsed(b.definition).presets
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
            return self._view(
                b,
                self._names(b),
                capacity=self._store.capacity(b.id),
                by_state=self._state_capacity(b),
                paused=self._store.state_pause(b.id),
                halted=bool(self._store.board_paused(b.id)),
                applied=p.id,
                first=first,
            )

    def paused(self, key: str) -> bool:
        """Whether the board is paused. What the Card brick holds its cards and routines to."""
        with self._lock:
            return bool(self._store.board_paused(self._need(key).id))

    def state_pause(self, key: str) -> dict[str, str]:
        """The board's states that are paused, with since when. What the Card brick holds its cards to."""
        with self._lock:
            return self._store.state_pause(self._need(key).id)

    def group(self, key: str, req: GroupIssues, caller: Caller = DIRECTOR) -> IssueGroups:
        """One of the board's issue groups set: a new one comes after the others, one set again keeps its place and takes its new label
        and filters. Kept by the ledger, the machine's (ADR 0029). Returns the board's groups."""
        self._keep_label(key, req.id, caller)  # who set it is kept nowhere: the machine's setting, not the instance's history
        g = d.checked_group(
            req.id, req.label, req.state, self._assignee_of(req), req.milestone, req.status, req.repository, req.kind, req.labels
        )
        with self._lock, self._store.transaction():
            b = self._need(key)
            id = self._without_model(b)
            if any(x.id == g.id and x.kind != g.kind for x in self._store.groups(id)):
                raise invalid("GROUP", f"le groupe {g.id!r} existe, d'un autre genre (issues ou PR) : retirez-le d'abord (`board ungroup`)")
            which, _, _ = self._which(b, g.repository, tolerant=True)  # the default one is kept as '', whatever its id
            self._store.set_group(id, replace(g, repository=which))
            return self._group_views(b)

    def _keep_label(self, key: str, group: str, caller: Caller) -> None:
        """An issue group a routine arms from is the Director's to change or remove (REFUSED `DIRECTOR` to anyone else): its label is
        the Director's go for the issues that carry it."""
        if is_director(caller):
            return
        group = group.strip()
        arming = next((r for r in self.rules(self._need_read(key).id).routines if r.arms and r.arms.group == group), None)
        if arming:
            raise refused(
                "DIRECTOR", f"la routine « {arming.id} » arme les issues du groupe « {group} » : son filtre est au Directeur seul"
            )

    @staticmethod
    def _assignee_of(req: GroupIssues) -> str:
        """Whom a group is assigned to: what the caller said, else `@me` for an issue group and anyone for a pull request group."""
        return req.assignee if req.assignee is not None else "" if req.kind == "pulls" else "@me"

    def ungroup(self, key: str, group: str, caller: Caller = DIRECTOR) -> IssueGroups:
        """One of the board's issue groups removed; the cards armed from its issues stay as they are. Returns the board's groups."""
        self._keep_label(key, group, caller)
        with self._lock, self._store.transaction():
            id = self._without_model(self._need(key))
            if not self._store.drop_group(id, group.strip()):
                raise not_found("GROUP", f"le board {id} n'a pas de groupe d'issues {group!r}")
            return self._group_views(self._need(key))

    def lot(self, key: str, req: SetLot, caller: Caller = DIRECTOR) -> Lots:
        """One of the board's lots set: a new one is born open (the Director's alone when `req.state` is said), one set again, found by its
        name folded, keeps its first spelling and takes the goal said. Landing it, abandoning it or reopening it is the Director's: refused
        to a session (DIRECTOR). A lot's steward (`confined`) writes one thing here, the goal of its own open lot (card 635): the rest is
        refused to it (DIRECTOR). Each change leaves a line `lot` in the board's journal, a goal's with the former and the new. Returns the board's lots."""
        name, goal = d.checked_lot(req.name, req.goal or "")
        steward = self._is_lot_steward(caller)
        if req.state is not None and not is_director(caller):
            raise refused("DIRECTOR", "seul le Directeur fait atterrir un lot, l'abandonne ou le rouvre")
        with self._lock:
            board = self._without_model(self._need(key))
        owned = self._agents.owned_by([f"board:{board}"])[f"board:{board}"]  # read before the lock (card 635)
        born = max((a.id for a in owned.assignments), default=0)
        with self._lock, self._store.transaction():
            b = self._need(key)
            id = self._without_model(b)
            folded = fold(name)
            before = self._store.lot(id, folded)
            if steward:
                mine = {a.key for a in self._of_lot(owned.assignments, before)} if before else set()
                its = any(s.id == caller.ref and s.owner in mine for s in owned.sessions)
                if not (its and before and before.state == "open" and req.goal is not None and req.state is None):
                    raise refused("DIRECTOR", "un steward de lot n'écrit ici que l'objectif de son lot ouvert : le reste est au Directeur")
            was = before.state if before else "open"
            state = req.state or was
            now = d.Lot(before.name if before else name, goal if req.goal is not None else before.goal if before else "", state, born)
            self._store.set_lot(id, folded, now)
            acts = (["created"] if not before else ["goal"] if now.goal != before.goal else []) + (
                ["opened" if state == "open" else state] if state != was else []
            )
            for act in acts:
                text = f"{now.name} : « {before.goal} » → « {now.goal} »" if before and act == "goal" else now.name
                self._write(id, caller, "lot", text, {"act": act})
        return self._lot_views(b, self._carried(b.id))

    def rename_lot(self, key: str, name: str, to: str, caller: Caller = DIRECTOR) -> Lots:
        """The board's lot `name` (found folded), whatever its state, renamed `to`: the same lot, its goal, state, cards (archived ones
        too) and conversations following, in one transaction. An open lot's steward is then told both names (`_align`), why not being
        `untold`; no card's handler is told and the journals keep the former name. The
        Director's alone (REFUSED `DIRECTOR`); `to` follows the rule of a new lot's name; NOT_FOUND `LOT`; REFUSED `LOT_TAKEN` when
        another lot holds `to` once folded, whatever its state: two lots are never merged. The same spelling writes nothing. One line
        `lot` in the board's journal. Returns the board's lots."""
        if not is_director(caller):
            raise refused("DIRECTOR", "seul le Directeur renomme un lot")
        to, _ = d.checked_lot(to)
        with self._lock, self._store.transaction():
            b = self._need(key)
            id = self._without_model(b)
            folded = fold(name.strip())
            there = self._store.lot(id, folded)
            if not there:
                raise not_found("LOT", f"le board {id} n'a pas de lot {name!r}")
            changed = there.name != to
            if changed:
                taken = self._store.lot(id, fold(to))
                if taken and fold(to) != folded:
                    state = {"open": "ouvert", "landed": "atterri", "abandoned": "abandonné"}[taken.state]
                    raise refused("LOT_TAKEN", f"le board {id} a déjà le lot « {taken.name} » ({state}) : deux lots ne se fusionnent pas")
                self._store.rename_lot(id, folded, fold(to), to)
                self._read_cards(lambda c: c.relot(id, there.name, to), 0)
                # in this order: first the conversations a removed lot of the new name left are set aside (no lot's name has a `/`,
                # so none takes them back), then this lot's own follow it
                self._agents.rethread(f"board:{id}", f"lot:{to}", f"lot:{to}/retiré")
                self._agents.rethread(
                    f"board:{id}",
                    f"lot:{there.name}",
                    f"lot:{to}",
                    after=there.born_after,
                    rebrief=lambda brief: prompts.relotted(brief, id, b.name, to),  # a session born later starts from it
                )
                self._write(id, caller, "lot", f"{there.name} → {to}", {"act": "renamed"})
        untold = self._align(key, id, replace(there, name=to), there.name, caller) if changed and there.state == "open" else ""
        return self._lot_views(b, self._carried(id)).model_copy(update={"untold": untold})

    def _align(self, key: str, id: str, lot: Lot, former: str, caller: Caller) -> str:
        """The steward of `lot`, renamed from `former`, told to align: after its conversation at work or waiting to run, so that two alignments
        never cross, else in a new one. Why it was not told, empty when it was or the board has no such post; the renaming holds."""
        try:
            at_work = next((a.name for a in self._lot_conversations(id, lot) if _engaged(a) and not a.archived), "")
            self.tell(key, prompts.lot_renamed(former, lot.name), caller, conversation=at_work, new=not at_work, lot=lot.name)
        except DomainError as e:
            return "" if e.code == "NO_LOT_STEWARD" else e.why
        return ""

    def unlot(self, key: str, name: str, caller: Caller = DIRECTOR) -> Lots:
        """One of the board's lots removed, found by its name folded, if it carries no card (archived ones count: their history holds):
        REFUSED `CARRIED` otherwise. A lot that is not open is removed by the Director alone (REFUSED `DIRECTOR`): a session could else remove it,
        then declare it open. The cards are counted by Card, this lock released; so that no card takes the lot meanwhile (Card checks the
        lot and writes under its own lock, and the count waits for it), an open lot is shown landed for the count (one transaction), then
        removed, or opened again in its place with the goal it holds by then, a gesture of another caller in the window being kept.
        Returns the board's lots."""
        folded = fold(name.strip())
        if self._is_lot_steward(caller):
            raise refused("DIRECTOR", "un steward de lot ne retire aucun lot : c'est au Directeur")
        with self._lock, self._store.transaction():
            b = self._need(key)
            id = self._without_model(b)
            there = self._store.lot(id, folded)
            if not there:
                raise not_found("LOT", f"le board {id} n'a pas de lot {name!r}")
            if there.state != "open" and not is_director(caller):
                raise refused("DIRECTOR", "seul le Directeur retire un lot atterri ou abandonné")
            if there.state == "open":
                self._store.set_lot(id, folded, Lot(there.name, there.goal, "landed"))

        def reopen() -> None:
            if there.state == "open":
                with self._lock, self._store.transaction():
                    now = self._store.lot(id, folded)
                    if now and now.state == "landed":
                        self._store.set_lot(id, folded, Lot(now.name, now.goal, "open"))

        try:
            n = self._carried(id).get(there.name, 0)
        except BaseException:
            reopen()
            raise
        if n:
            reopen()
            raise refused("CARRIED", f"le lot {there.name!r} porte {n} carte{'s' if n > 1 else ''} : on ne retire qu'un lot vide")
        try:
            owned = self._agents.owned_by([f"board:{id}"])[f"board:{id}"].assignments
            talks = [a for a in owned if a.thread == f"lot:{there.name}" and not a.archived]  # its steward's conversations go with it
            given = self._agents.owned_by([x.key for x in talks]).values()  # and what each delegated, which an archive takes too
            if any(_engaged(x) for x in talks) or any(
                s.live or s.pending for o in given for s in o.sessions
            ):  # all asked before any is archived: nothing brings one back
                raise refused("WORKING", f"une conversation du lot {there.name!r} travaille : arrêtez d'abord son run")
            for x in talks:
                self._agents.archive(x.key, caller, "lot retiré")
        except BaseException:
            reopen()  # WORKING: the steward is at work, the lot stays as it was
            raise
        with self._lock, self._store.transaction():
            if self._store.drop_lot(id, folded):
                self._write(id, caller, "lot", there.name, {"act": "removed"})
        return self._lot_views(b, self._carried(id))

    def _is_lot_steward(self, caller: Caller) -> bool:
        """Whether the caller is a session of a confined thread (`confined`): a lot's steward, or what it delegated (card 598)."""
        return caller.kind == "session" and confined(self._agents.roots([caller.ref]).get(caller.ref, ("", False, ""))[2])

    def lots(self, board: str) -> list[LotView]:
        """The board's lots, open ones first, from the ledger alone and with no count of cards: the verb Card asks (ADR 0065, D5; ADR 0123 D5)."""
        with self._lock:
            return [LotView(name=x.name, goal=x.goal, state=x.state) for x in self._store.lots(board)]

    def _carried(self, board: str) -> dict[str, int]:
        """How many cards each lot of the board carries, archived ones too, read from Card with this brick's lock released."""
        return self._read_cards(lambda c: c.reads.lotted(board), {})

    def sync(self) -> Synced:
        """The boards' folder read into the ledger: a valid file with no board is registered (by the engine), a valid file that
        differs from its board's active definition is adopted; an invalid one is left aside, its board staying as it was. Idempotent. It
        reads only once the ledger's mark or the files' stamp moved since its last read, after a relief refused, or 30 s after it
        (`Settled`, ADR 0087, D7); else nothing is read, and nothing is said done."""
        if self._files is None or (at := self._synced.due()) is None:
            return Synced()
        registered, adopted = self._read_folder()
        if self._write_posts():  # the files just written are read by the same pass
            more, again = self._read_folder()
            registered, adopted = registered + more, adopted + again
        done = Synced(registered=registered, adopted=adopted, relieved=self._relieved())
        self._synced.ran(at)
        return done

    def _read_folder(self) -> tuple[builtins.list[str], builtins.list[str]]:
        """The folder read into the ledger: the ids registered, the ids adopted."""
        assert self._files is not None
        caller = engine("sweep")
        registered: builtins.list[str] = []
        adopted: builtins.list[str] = []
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
                    x = _checked(text, declared)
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
        if self.own():  # the instance's own board takes the requests of its posts (ADR 0101): no board of post is made, none made again
            return False
        with self._lock:
            boards = self._store.listed()
        wanted: dict[tuple[str, str], str] = {("instance", ""): "Requêtes de l'Instance Steward"}
        for b in boards:
            try:
                x = _read(b)
            except DomainError:
                continue
            if x.steward is not None:
                wanted[("steward", b.id)] = f"Requêtes du Board Steward de {x.name}"
        texts = {id: self._readable(id) for id in self._files.ids()}
        held = {to: id for id, text in texts.items() if text is not None and (to := poste.addressee_of(text)) is not None}
        registered = {to: b.id for b in boards if (to := poste.addressee_of(b.definition)) is not None}
        written = False
        missing = wanted.keys() - held.keys()
        files = self._drafted() if missing else self._files  # an engine's write is the draft's too: it waits there, and is seen there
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

    def get(self, key: str) -> BoardDetail:
        """A board as the ledger keeps it, with its clone and the tally of its steward's conversations: cheap enough to poll; its file is `file`'s, its journal the module Journal's."""
        with self._lock:
            b = self._need(key)
            kept = [(id, self._clone_path(b.id, which), bool(self._store.clone(b.id, which))) for which, id in self._clone_ids(b)]
            groups, capacity, by_state = self._store.groups(b.id), self._store.capacity(b.id), self._state_capacity(b)
            paused, halted = self._store.state_pause(b.id), bool(self._store.board_paused(b.id))
            applied = self._store.preset(b.id)
            lots = self._store.lots(b.id)
        carried = self._carried(b.id)
        live = _conversations(self._agents.owned_by([f"board:{b.id}"], archived=False)[f"board:{b.id}"].assignments, b.id)
        return BoardDetail(
            board=self._view(
                b, self._names(b), groups, capacity, by_state, paused, halted, applied, self._place(b.id), tuple(self._first()), lots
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
            b = self._need(key)
        return _conversations(self._agents.owned_by([f"board:{b.id}"])[f"board:{b.id}"].assignments, b.id)

    def reader(self) -> Reader:
        """What the module Journal reads this brick's lines with (ADR 0070): the owners `board:<id>` a scope reaches, and their lines.
        `build.py` hands it to the module."""
        return _Reader(self)

    def file(self, key: str) -> FileView:
        """The board's file beside its active definition, read with the lock released: dearer than `get`, a read of its own."""
        with self._lock:
            b = self._need(key)
        if self._files is None:
            return FileView(path="", status="missing")
        path = str(self._files.path(b.id))
        try:
            text = self._drafted().read(b.id)  # the Director's view: what was written last, in the draft when there is one
        except DomainError as e:
            return FileView(path=path, status="invalid", problem=e.why)
        if text is None:
            return FileView(path=path, status="missing")
        problem = _problem(text)
        if not problem:
            try:
                with self._lock:
                    self._one_self(b.id, _parsed(text))
            except DomainError as e:
                problem = e.why
        if text == b.definition:
            return FileView(path=path, status="same", problem=problem, text=text)
        return FileView(path=path, status="invalid" if problem else "changed", problem=problem, text=text)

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
        place, order = _places(groups), _order(groups)
        return BoardListing(
            boards=[
                ListedBoard.of(b, _problem(b.definition) or _parsed(b.definition), place(b.id), b.id in paused, b.id in hidden)
                for b in sorted(matching, key=lambda b: order(b.id))[offset : offset + limit if limit else None]
            ],
            total=len(matching),
            unloaded=self._unloaded(known),
            pending=pending,
        )

    def working(self) -> builtins.list[WorkingBoard]:
        """The boards that do work, by id: neither a post's board (ADR 0051) nor the instance's own (`self = true`). From the ledger alone, under
        its lock, no file and no agent read: what the console's Home polls (card 205), which `list` is not."""
        with self._lock:
            found = [b for b in self._store.listed() if not poste.takes_model(b.definition) and not _is_self(b.definition)]
            halted = self._store.boards_paused()  # every board's pause in one read: as many statements for ten boards as for one
        return [WorkingBoard(id=b.id, name=b.name, paused=b.id in halted, problem=_problem(b.definition)) for b in found]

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
        with self._lock:
            return next((b.id for b in self._store.listed() if _is_self(b.definition)), "")

    def rules(self, board: str) -> Rules:
        """The board's rules, its active definition read once from the ledger alone (no file, nothing started): `cards` judges a card
        on its facts. A board whose file its Board Steward still writes is not there yet, and says so; refused when its definition
        no longer reads."""
        id, x = self._active(board)
        return Rules.of(id, x, self._archive(), self.own, lambda: self._cloned(id))

    def _cloned(self, id: str) -> bool:
        with self._lock:
            return bool(self._store.clone(id))

    def cycles(self, board: str) -> Cycles:
        """The board's cycles, its active definition read once from the ledger alone, as `rules` reads it: what `build.py` hands Card
        as `cycle_for` (ADR 0065, D10), so that it judges a card without naming Board."""
        return self._active(board)[1].cycles

    def artifacts_first(self, board: str) -> builtins.list[str]:
        """The artifact types the board's cards read first in each group (`[artifacts] first`, card 556): its own list, then the instance's for
        the types it declares and has not named (`ranked`). Its active definition read from the ledger alone, the instance's list as its file
        says it now; empty when neither says one. A reading order only: no gate reads it."""
        first = self._first()
        x = _read(self._need_read(board))  # one read of the board's row: the page of a card counts its queries
        declared = {a.id for t in x.cards.types for a in t.artifacts}
        return [t for t, _ in ranked(x.artifacts_first, first, declared)]

    def versions(self, key: str) -> BoardVersions:
        """The last versions of the board's file, newest first (card 677), read with the lock released: what the instance's repository
        committed, so a gesture still waiting in the draft is not one yet. REFUSED `HISTORY` when git cannot say."""
        files = self._folder()
        with self._lock:
            b = self._need(key)
            boards = {x.id: x.name for x in self._store.listed()}
        path = f"{FOLDER}/{b.id}{SUFFIX}"
        revisions = self._history(files.folder.parent, path, versions.LAST)
        if not revisions:
            return BoardVersions(absent="no_repository" if revisions is None else "never_committed")
        signed = [signers(r.message, path) for r in revisions]
        everyone = {c for who in signed for c in who}
        players = self._agents.players((c.ref for c in everyone if c.kind == "session"), placed=True)
        names = self._agents.names(party_key(c) for c in everyone)
        return BoardVersions(
            versions=[
                versions.version(r, [versions.author(c, players, names) for c in who], boards)
                for r, who in zip(revisions, signed, strict=True)
            ]
        )

    def test_steps(self, board: str) -> builtins.list[TestStepView]:
        """The steps `debussy test` runs for the board's cards, in order (ADR 0052): its active definition's `[[test]]`, read from the ledger
        alone; none when it declares none (the caller's default steps hold). Refused as `rules` is when the definition no longer reads."""
        return [TestStepView.of(s) for s in self._active(board)[1].tests]

    def _active(self, board: str) -> tuple[str, definition.Definition]:
        """The board's id and its active definition, read from the ledger alone; refused as `rules` is."""
        with self._lock:
            b = self._store.board(d.key(board))
            if b is None and (founding := self._founding(board)):
                raise not_found("UNKNOWN", f"le board {board} est encore en création (agent {founding[0].name}) : pas encore de carte")
            b = b or self._need(board)
        return b.id, _read(b)

    def workflow(self, board: str) -> WorkflowText:
        """The board's workflow in words (its states, whence each is entered, what it takes, its card types), from its active
        definition alone: what the handler of a card reads first (`debussy board show --workflow`)."""
        id, x = self._active(board)
        agents = {s.steward.agent for s in x.cards.states if s.steward} | {t.handler.agent for t in x.cards.types if t.handler}
        agents |= {a for placed in x.placed.values() for a in placed}
        return WorkflowText(board=id, text=prompts.workflow(id, x, self._agents.agent_names(agents)))

    def card_type(self, board: str, type: str = "") -> CardTypeText:
        """A card type of the board in words (its artifacts, decisions, journal kinds), the first when `type` is empty, from its
        active definition alone; refused when the board has no such type."""
        id, x = self._active(board)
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

    def issue_groups(self) -> dict[str, builtins.list[str]]:
        """The issue groups of every board that has some, by its id, in the order of `list`: each group by its id, in the order it was set.
        Every board's in one read of the ledger, for who asks them all (the plan); what a group filters is said by the board (`get`)."""
        with self._lock:
            kept = self._store.issue_groups()
        return {board: kept[board] for board in sorted(kept, key=_order(self._groups()))}

    def issue_group(self, board: str, group: str = "", kind: str = "issues") -> IssueSource:
        """One of the board's groups of `kind` (`issues`, or `pulls`; "" the first of that kind) and the repository it reads on GitHub: what a
        card is armed from, which the Card brick reads (ADR 0065, D8). Refused when the board has no such group (a group of the other kind
        is none) or no repository."""
        with self._lock:
            b = self._need(board)
            groups = self._store.groups(b.id)
        x = _read(b)
        groups = [y for y in groups if y.kind == kind]
        g = next((y for y in groups if y.id == group.strip() or not group.strip()), None)
        if g is None:
            known = ", ".join(y.id for y in groups) or "il n'en a aucun : réglez-les dans sa configuration"
            what = "groupe de PR" if kind == "pulls" else "groupe d'issues"
            raise invalid("GROUP", f"le board « {x.name} » n'a pas de {what} {group!r} : {known}")
        found_in = definition.repositories_of(x, self._product)
        if g.repository and not any(r.id == g.repository for r in found_in):
            raise refused(
                "REPOSITORY", f"le dépôt {g.repository} n'est plus dans le board « {x.name} » : refaites ou retirez son groupe {g.id!r}"
            )
        repository = next((r.repository for r in found_in if (r.id == g.repository if g.repository else r.default)), "")
        if not repository:
            raise not_found(
                "NO_REPOSITORY", f"le board {b.id} n'a pas de dépôt : son fichier n'en nomme pas, et l'instance n'a pas de Product"
            )
        return IssueSource(board=b.id, group=issue_group_view(g, found_in), repository=repository)

    def addressee(self, board: str) -> tuple[str, str] | None:
        """Whose requests a post's board holds (ADR 0051): `("instance", "")`, or `("steward", <board>)` for a Board Steward's; None for a
        board that is no post's (its definition does not take the post model, or says no `for`)."""
        with self._lock:
            b = self._need(board)
        return poste.addressee_of(b.definition)

    def repositories(self, key: str) -> builtins.list[RepositoryClone]:
        """The board's repositories, the default one first, each with where its clone is and whether it is there (a `stat`, with the lock
        released): what its cards' handlers are told. None for a board that no longer reads or takes a model (no repository)."""
        with self._lock:
            b = self._need(key)
            if _problem(b.definition) or _parsed(b.definition).model:
                return []
            found = definition.repositories_of(_parsed(b.definition), self._product)
            ordered = [*(r for r in found if r.default), *(r for r in found if not r.default)]
            where = [self._clone_path(b.id, "" if r.default else r.id) for r in ordered]
        return [
            RepositoryClone(
                id=r.id,
                repository=r.repository,
                role=r.role,
                default=r.default,
                path=str(w or ""),
                present=w is not None and _present(w),
            )
            for r, w in zip(ordered, where, strict=True)
        ]

    def workdir(self, board: str) -> str:
        """Where the board's sessions that work on its cards work: its clone's folder once it is there (looked at with the lock
        released), else the instance's repository."""
        with self._lock:
            where = self._clone_path(self._need(board).id)
        return str(where) if where is not None and _present(where) else self._cwd

    def _clone_of(self, board: str) -> str:
        """The folder of the board's clone when it is there, else "" (looked at with the lock released)."""
        with self._lock:
            where = self._clone_path(board)
        return str(where) if where is not None and _present(where) else ""

    def _folder_of(self, board: str) -> str:
        """The folder of a board's own conversations when it has no clone, made now: `<runtime>/boards/<id>` (ADR 0121, D4), the
        instance's folder only for a brick wired without one. Never the instance's root for a board of an instance."""
        if self._folders is None:
            return self._cwd
        folder = self._folders / board
        folder.mkdir(parents=True, exist_ok=True)
        return str(folder)

    def _need(self, key: str) -> BoardEntry:
        b = self._store.board(d.key(key))
        if b is None:
            raise not_found("UNKNOWN", f"pas de board {key!r}")
        return b

    def _view(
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
        """The board as its active definition reads, or with why it no longer reads (`names`: those of its requester, `_names`;
        `groups`, `capacity`, `by_state`, `paused` (its states') and `halted` (the board itself), `place` (its group, `_place`): what the ledger keeps of it, read with the board by the caller, under the ledger's lock: the view
        reads no ledger)."""
        problem = _problem(b.definition)
        if problem:
            return BoardView.unreadable(b, problem, names, capacity, by_state, paused, halted, place, groups).with_lots(lots)
        view = BoardView.of(
            b,
            _parsed(b.definition),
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
        view.artifacts_first = [ArtifactRank(type=t, origin=o) for t, o in ranked(_parsed(b.definition).artifacts_first, first, declared)]
        return view.named(self._agents.agent_names({p.agent for p in view.posts()}))

    def _place(self, id: str) -> tuple[str, int]:
        return _places(self._groups())(id)

    def _one_self(self, id: str, x: definition.Definition) -> None:
        """Refused (INVALID) when `x`, the definition of board `id`, says `self` and another board of the instance already does: one
        board is the instance's own. Read in the ledger, under its lock."""
        if not x.is_self:
            return
        other = next((b.id for b in self._store.listed() if b.id != id and _is_self(b.definition)), "")
        if other:
            raise invalid(
                "SELF",
                f"les boards {other} et {id} se disent tous deux « self » : un seul board est celui de l'instance elle-même"
                f" ; retirez self = true de l'un des deux (boards/{id}.toml ou boards/{other}.toml)",
            )

    @staticmethod
    def _without_model(b: BoardEntry) -> str:
        """The board's id, refused when its file takes a model: the post's board has no repository (ADR 0051), so no clone nor issues."""
        if not _problem(b.definition) and _parsed(b.definition).model:
            raise refused("MODEL", f"le board {b.id} prend le modèle {_parsed(b.definition).model} : il n'a pas de dépôt")
        return b.id

    def _adopt(self, b: BoardEntry, x: definition.Definition, text: str, caller: Caller) -> None:
        """The board's new active definition, in the caller's transaction, and its line in the journal."""
        at = self._clock()
        self._store.adopt(b.id, x.name, text, at)
        before = None if _problem(b.definition) else _parsed(b.definition)
        self._journals.write(Entry(f"board:{b.id}", at, caller, "defined", definition.changed(before, x)))

    def _write(self, board: str, caller: Caller, kind: LineKind, text: str, data: dict[str, str] | None = None) -> Entry:
        return self._journals.write(Entry(f"board:{board}", self._clock(), caller, kind, text, data=data or {}))

    def _actors(self, lines: builtins.list[Entry]) -> dict[str, str]:
        """The names of those who signed these lines of the journal, which it shows by their names."""
        return self._agents.names(party_key(x.actor) for x in lines)

    def _names(self, *boards: BoardEntry) -> dict[str, str]:
        """The names of those who asked for these boards, which a view shows by their names (`kernel.caller.shown`)."""
        return self._agents.names(party_key(b.requester) for b in boards)

    def _drafted(self) -> BoardFiles:
        """The files a verb writes (and the Director's editor reads): the draft's. The pass reads the root's `_folder()`: what runs is what was
        aligned, and a gesture is not adopted until its publication has reached the root."""
        root = self._folder()
        drafted = self._draft.root / FOLDER
        return root if drafted == root.folder else BoardFiles(drafted)

    def _recorded(self, id: str, verb: str, caller: Caller) -> None:
        self._draft.record([f"{FOLDER}/{id}{SUFFIX}"], f"board {verb} {id}", caller)

    def _folder(self) -> BoardFiles:
        if self._files is None:
            raise not_found(
                "NO_INSTANCE", "Debussy tourne pour aucune instance : un board est un fichier d'une instance (boards/<id>.toml)"
            )
        return self._files

    def _founding(self, id: str) -> builtins.list[AssignmentView]:
        """The conversations of the Board Steward of `id`, not archived: of a board not registered, those writing its file."""
        return _conversations(self._agents.list(owner=f"board:{id}", named=False).assignments, id)

    def _requests_of(self, board: str) -> str:
        """The id of the board that holds the requests of `board`'s Board Steward: the instance's own board when it has one (ADR 0101), else
        the board of post whose `for` names it; empty when there is none yet."""
        if own := self.own():
            return own
        return next((b.id for b in self._store.listed() if poste.addressee_of(b.definition) == ("steward", board)), "")

    def orphans(self) -> builtins.list[Orphan]:
        """The references of the boards' files (and of `[[groups]]`) that lead nowhere: a board of post `for` a board that is not there, a
        post or `recruits` that name an agent nobody declares, a group that names an absent board. A board is there by its file,
        admitted (ADR 0076); a file that does not read, or is refused, is `list`'s to say, not an orphan. Says, corrects nothing."""
        if self._files is None:
            return []
        files = [(id, self._parsed_file(id)) for id in self._files.ids() if not self._not_emitted(id)]
        there, agents = {id for id, _ in files}, set(self._agents.declared())
        found: builtins.list[Orphan] = []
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
            return None if text is None else _parsed(text)
        except DomainError:
            return None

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

    def _clone_path(self, id: str, which: str = "") -> Path | None:
        """Where the clone of the board's repository is (`which`: "" its default one, else its id): the path designated, or Debussy's in
        the instance's runtime, `<board>` for the default repository and `<board>+<id>` for another (None without a runtime)."""
        designated = self._store.clone(id, which)
        if designated:
            return Path(designated)
        return self._clones / (f"{id}+{which}" if which else id) if self._clones else None

    def _which(self, b: BoardEntry, repository: str, tolerant: bool = False) -> tuple[str, str, str]:
        """A repository of the board by its id ("": the default one): what the ledger keys its clone by (empty for the default one,
        whatever its id), its id, its owner/name. Refused (`invalid`) when the board has no such repository; `tolerant`: a board
        that no longer reads, asked for its default one, has none to name."""
        wanted = repository.strip()
        if tolerant and not wanted and _problem(b.definition):
            return "", "", ""
        x = _read(b)
        found = definition.repositories_of(x, self._product)
        r = next((r for r in found if (r.id == wanted if wanted else r.default)), None)
        if wanted and r is None:
            known = ", ".join(r.id for r in found) or "il n'en a aucun"
            raise invalid("REPOSITORY", f"le board « {x.name} » n'a pas de dépôt {wanted!r} : {known}")
        return ("" if r is None or r.default else r.id), r.id if r else "", r.repository if r else ""

    def _lot_views(self, b: BoardEntry, carried: Mapping[str, int] | None = None) -> Lots:
        """The board's lots, open ones first, each with the cards it carries (`carried`, by name, read from Card: none given, none counted)."""
        got = carried or {}
        with self._lock:
            kept = self._store.lots(b.id)
        return Lots(board=b.id, lots=[LotView(name=x.name, goal=x.goal, state=x.state, cards=got.get(x.name, 0)) for x in kept])

    def _group_views(self, b: BoardEntry) -> IssueGroups:
        """The board's issue groups, each on the id of the repository it reads (those of the file's, none when it no longer reads)."""
        found = () if _problem(b.definition) else definition.repositories_of(_parsed(b.definition), self._product)
        return IssueGroups(board=b.id, groups=[issue_group_view(x, found) for x in self._store.groups(b.id)])

    def _clone_ids(self, b: BoardEntry) -> builtins.list[tuple[str, str]]:
        """The repositories whose clones a board shows: the default one first; (what the ledger keys it by, its id)."""
        if _problem(b.definition):
            return [("", "")]
        found = definition.repositories_of(_parsed(b.definition), self._product)
        return [("", r.id) for r in found if r.default] + [(r.id, r.id) for r in found if not r.default] or [("", "")]

    def _unloaded(self, known: set[str]) -> builtins.list[Unloaded]:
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
                x = _checked(self._files.read(id) or "", self._agents.declared())
                with self._lock:
                    self._one_self(id, x)
            except DomainError as e:
                found.append(Unloaded(id=id, path=path, problem=e.why))
                continue
            found.append(Unloaded(id=id, path=path, problem="valide : la prochaine passe du moteur l'enregistre"))
        return found


NOT_EMITTED = "id non émis par Debussy : un board se crée par `debussy board create --name`"  # why a file at a word, not at the form of an emitted id, is left aside


def _moved(source: str, shown: str, now: str) -> DomainError:
    return refused(
        "MOVED",
        f"{source} est passée de {shown} à {now} depuis l'écran : ce qui a été montré n'est plus ce que la source tient, rien n'est tiré",
    )


def _filled(text: str, slots: Sequence[str], values: Mapping[str, str]) -> str:
    """The text of a board template with its repository slots (`slots`, their ids) named by `values`, read again as a board of the instance
    (ADR 0093, D5 b). INVALID SLOT for a slot left empty or named wrong and for a key no slot has; INVALID DEFINITION when it no longer reads."""
    if unknown := [k for k in values if k not in slots]:
        raise invalid("SLOT", f"le board n'a pas d'emplacement de dépôt {unknown[0]!r} ; ses emplacements : {', '.join(slots) or 'aucun'}")
    for id in slots:
        if not d.REPOSITORY.fullmatch(values.get(id, "").strip()):
            raise invalid("SLOT", f"l'emplacement {id!r} attend un dépôt owner/name, pas {values.get(id, '')!r} : rien n'est tiré")
    filled = grammar.slots_filled(text, {k: v.strip() for k, v in values.items()})
    grammar.parse(filled)
    return filled


def _places(groups: Sequence[Group]) -> Callable[[str], tuple[str, int]]:
    """Where each board stands among the instance's `groups`: its group's name ("" for none) and its rank. A board no group names is in
    the one after them all; a group of no board still holds its rank."""
    named = {id: (name, n) for n, (name, ids) in enumerate(groups) for id in ids}
    return lambda id: named.get(id, ("", len(groups)))


def _order(groups: Sequence[Group]) -> Callable[[str], tuple[int, int, str]]:
    """What sorts boards, by their ids, as the instance's `groups` say: by group, then in the order of its list, then by id."""
    order = {id: n for _, ids in groups for n, id in enumerate(ids)}
    place = _places(groups)
    return lambda id: (place(id)[1], order.get(id, 0), id)


def _is_self(text: str) -> bool:
    """Whether an active definition says `self`; one that no longer reads does not."""
    try:
        return _parsed(text).is_self
    except DomainError:
        return False


def _clone_view(where: Path | None, designated: bool, repository: str = "") -> CloneView:
    """The clone at `where`, looked at with the lock released (a stat of the folder)."""
    return CloneView(path=str(where or ""), designated=designated, present=where is not None and _present(where), repository=repository)


def _present(where: Path) -> bool:
    """Whether the folder of a clone is there: who makes it (an agent, a person) and how is not Debussy's."""
    return where.is_dir()


def _checked_path(text: str) -> str:
    """A path designated for a clone: absolute (`~` is the home), or "" for none."""
    text = text.strip()
    if not text:
        return ""
    path = Path(text).expanduser()
    if not path.is_absolute():
        raise invalid("PATH", f"le chemin d'un clone est absolu, pas {text!r}")
    return str(path)


def _for(to: tuple[str, str]) -> str:
    """What a post's board says in `for` to hold the requests of `to`."""
    return "instance" if to[0] == "instance" else f"steward:{to[1]}"


def _conversations(assignments: Sequence[AssignmentView], board: str) -> list[AssignmentView]:
    """The board's conversations with its steward, newest first: its assignments born with the thread `steward`."""
    return [a for a in assignments if a.thread == "steward"]


STAGE_TALK = "stage-talk:"


class _Persona(Protocol):
    """What an `AgentView` gives of an agent (Board does not import the brick's views)."""

    name: str
    face: str
    title: str
    description: str


class _Read(TypedDict):
    agent_name: str
    has_face: bool
    title: str
    description: str


def _read_of(id: str, a: _Persona | None) -> _Read:
    """What a person reads of an agent (its name, else its id; its face; its title and description, empty when its file writes none): said once,
    for the recruits and the recruitable."""
    return {
        "agent_name": (a.name if a else "") or id,
        "has_face": bool(a and a.face),
        "title": a.title if a else "",
        "description": a.description if a else "",
    }


def _talk(board: str, a: AssignmentView) -> bool:
    """Whether `a`, an assignment the board owns, is a conversation of the Director with a recruit (born with the thread `talk`), not a
    relief of one of its posts: what the counts of the team and the sessions of the board leave out."""
    return a.thread == "talk"


def _busy(a: AssignmentView) -> bool:
    """Whether its current session runs, or has a sub-session that does or a message waiting."""
    s = a.current
    return s is not None and s.busy


def _on_duty(x: definition.Definition, post: Post, live: Sequence[AssignmentView]) -> set[str]:
    """The agents on duty at `post`, one of `x`'s: those of its reliefs not archived (`live`), known by the thread they were born
    with (`_birth_of` reads them the same way): a conversation of its steward, a state's stage steward. Another post has no relief."""
    if post.function == d.BOARD_STEWARD:
        return {a.role for a in live if a.thread == "steward"}
    stage = next((s.id for s in x.cards.states if s.steward is post), None)
    return {a.role for a in live if stage is not None and a.thread == f"stage:{stage}"}


_ROLES: dict[str, Role] = {
    "created": "opens",
    "defined": "edits",
    "told": "says",
    "note": "says",
    "handover": "hands",
    "incident": "flags",
    "rotation": "closes",
}
CAUSE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
CARD = re.compile(r"[1-9][0-9]*")


class _Reader:
    """Board's reader for the module Journal: the lines of the owners `board:<id>`, as a person reads them (the board's name, who
    signed them, their role). It never reads a board's definition."""

    kind = "board"

    def __init__(self, boards: Boards):
        self._boards = boards

    def owners(self, scope: str) -> Iterable[str] | Every:
        """The boards a scope reaches: that one at `board:<id>` (refused when there is none), all of them at `*`; none at another."""
        if scope == "*":
            return ALL
        kind, _, ref = scope.partition(":")
        if kind != "board":
            return []
        with self._boards._lock:
            return [f"board:{self._boards._need(ref).id}"]

    def read(self, entries: Sequence[Entry]) -> builtins.list[Line]:
        b = self._boards
        with b._lock:
            named = {e.owner: x.name for e in entries if (x := b._store.board(e.owner.partition(":")[2]))}
        names = b._actors(builtins.list(entries))
        played = b._agents.players(e.actor.ref for e in entries if e.actor.kind == "session")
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
