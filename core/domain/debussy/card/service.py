"""service: `Cards`, the deep module of the Card brick. Everything else (the ledger, the journal, the assignments a card owns) sits behind
its verbs:

  create(req, caller)           a new card: its title, brief, board and first state; the journal's first line says who created it;
                                its board's handler started for it, if the board gives one
  learn(agent, req, caller)     an agent made to learn: a card of the instance's own board, `learning_brief` its brief, the agent kept on it;
                                one open per agent (ADR 0042, D8)
  arm(req, caller)              a new card armed from an issue of one of its board's groups: its title and text the issue's, which
                                it keeps; an issue arms one card not archived at most
  armable(board, group)         the issues of one of a board's groups, read on GitHub now, each with the card armed from it
  deposited(key, type)          the last version of a type of artifact as it was deposited: the text of each file, a link's address (card 55)
  get(key)                      a card, archived or not: its journal, its assignments' sessions and its handler's, its artifacts and
                                decisions, and on a board the states it may be moved to and the decisions it awaits
  list(board=, state=, query=, archived=)  the cards not archived (by default), newest first, a page of them and how many match
  set_state(key, to, caller)    the card's state becomes `to` (a word its board admits), and the journal says so; the same word again
                                changes nothing; refused on an archived card
  set_type(key, to, caller)     the card's type becomes `to`, one its board declares whose path holds the card's state (framing chooses
                                it, ADR 0030); the journal says so and its handler is told; the same type again changes nothing
  split(key, req, caller)       the card cut into 2 to 20 sub-cards, born together on its board, in one transaction (ADR 0069): each has the
                                card as its parent for good; the Director's and its handler's alone, once, while it is at its birth state
  measure(key, tree, caller, report, timings)    the card's tree (a `Tree`, read where the tests ran) measured: a line `measured` of its journal, with the named numbers of
                                the repository's report kept as they are; told to no one (ADR 0070)
  archive(key, caller, reason)  out of the default lists and off its board, kept with its journal, which says who and why; nothing is
                                stopped, its assignments stay its own
  pause(key, caller, reason)    the card put aside, the Director's alone (ADR 0059): nothing started or told for it, a run under way
                                finishes, what is told meanwhile is kept; the journal says who and why
  resume(key, caller)           back at work: its handler told what was kept, in one message; its turn is by its number
  unarchive(key, caller, reason)  back in the lists and on its board (at its state: a stray if its board no longer declares it), its
                                state free to change again; the journal says who and why
  deposit(key, type, file, caller, url=, title=)   a file, or a link (an https address, a pull request) deposited on the card, of a type its
                                board declares: a file is kept in the media, a link's address stays in its journal line
  links(key)                    what GitHub says now of the links deposited on the card, read on demand, never by `get`
  decide(key, req, caller)      a decision its board declares taken on the card, written in the journal and told to its handler
  comment(key, req, caller)     a comment on a capture deposited on the card, written in the journal and told to its handler
  review(key, req, caller)      comments on lines of the card's branch diff, a line of the journal each, all or none, told to its
                                handler in one message; it moves nothing
  answer(key, req, caller)      an answer, or a batch of them, to questions of a questionnaire deposited on the card, a line each in the
                                journal, told to its handler in one message; it moves nothing
  artifact(key, n)              where the file of the artifact at line `n` of its journal is kept
  write(key, req, caller)       a line of a kind its type declares written to its journal, told to its handler; a line of a kind
                                that answers another names the line it answers (`to`)
  tell(key, text, caller)       a message to its handler, started on it if it has none (and its type gives one)
  relaunch(key, caller)         its handler asked, in the brick's words, where the card is; started if it has none
  progress(key, text, caller)   where the card is, a line of the core's kind `progress`: the last one is shown with its activity
  on_board(board)               a board's cards not archived in its columns, each with the states it may be moved to (and why not)
                                and what it is doing now (its activity, ADR 0023); and who works and who waits for a place (`turns`)
  counts()                      every board's cards not archived, counted by state: the ledger alone, the console's sidebar polls it
  sweep()                       the engine's pass: the cards that wait their turn started, the oldest first, while their board has a
                                place (its capacity, `Boards.capacity`; none: no limit; none at all while it is paused, `Boards.paused`); then the card of each routine of the boards
                                that is due opened (ADR 0041)
  stewards(board)                what watches a board: each task steward and stage steward (the archivist among them), its post read without
                                drawing, its assignments, the cards told and to tell, the next due (card 56); reads no card's activity without a [watch]
  routines(board)               the routines a board declares, each where it is: when it last opened a card and when it is due, and
                                what holds it back (the switch, the pause, its card in flight, its interval, the quota, the places)
  run_routine(board, id, caller)  a routine's card opened now, whatever holds it back: the caller's, the Director's by default
  switch(board, id, on, caller) a routine switched off or on again on this machine (the ledger's, never the board's file)
  switch_steward(board, post, on, caller)  a steward's post (`watch`, `stage:<state>`) switched off or on again on this machine: off, it is
                                told nothing, what is due is told once it is back on; what watches the board, as it is then (card 56)
  cost(key)                     what it cost and how that splits: by who worked (its handler, each agent it delegated to), by model
                                and family, by phase; each adding up to its total; from the ledger alone
  timeline(key)                 its journal told as time (`timeline`): a phase per state it went through, its time in five parts
                                (work, the execution of its jobs, their wait in line, the Director's wait, the system), what happened in each; from the ledger alone
  recap(key, text, caller)      what a finished or archived card keeps of itself: the words, then the figures Debussy computes from its
                                timeline and journal, a file of the media (the runtime, no repository), a line `recap` in the journal
  recap_of(key)                 the last recap, its file read apart from `get` (which polls); None when there is none
  journal(card=, board=, state=, actor=, before=, limit=)   a journal at a scope: a card's, a board's, a state's, the instance's; its
                                last lines, as a person reads them
  works(agent)                  the work of each handler post an agent holds (ADR 0042, D9): a card type of a board,
                                and each card of that type with its outcome and the Director's interventions

A session whose home is a card (`home`) writes on that card alone: any other write verb is refused (`NOT_YOURS`, ADR 0047); reading,
creating a card and the engine's own writes are free.

The core gives a state no meaning (`model`): a card's board does, by its cycle (`cycle_for(board)`, the module Cycle's judgement of its
active definition, read once a verb, which the composition root hands Card: ADR 0065, D10). A card on a board is born in the board's
first state and enters another only when its board admits it (`cycles.cards.admit`: a state it declares, from where the card is, what
it takes to enter holding on what the card gathered from its journal, its deposits and its decisions); the moves a card is shown are its
board's judgement of each state (`cycles.cards.moves`), the same rule; its activity is weighed by its board's cycle
(`cycles.cards.doing`: its end states, how the board weighs it). What the board's posts give (a handler, a stage steward, a task
steward) and its routines are its own (`Boards.rules`). A board's capacity is how many of its
cards work at once: a card whose handler works (a run, a gate, a sub-session, a message to read) holds a place; one whose handler rests holds none; a card born when the board is
full is written whole but its handler waits, in the order of the cards' numbers, for the pass to start it (`Turns`); a board paused waits all of them (ADR 0048). Its
handler works where its board says (`Boards.workdir`). The core moves no card of itself: its handler does (ADR 0021). Every
line of a card's journal is kept by the module Journal (`debussy.journal`, `self._journals`: the owner `card:<n>`, ADR 0062) and
read through Card's own `journal` (`j`: its kinds, what each says), which folds it into what the card shows. A card on no board takes any well-formed word. Each write reads what it
decides on and writes in ONE transaction (BEGIN IMMEDIATE) under the ledger's lock, shared with the other bricks wired on the same
ledger."""

from __future__ import annotations

import builtins
import contextlib
import os
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any, Literal, Protocol

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Learning, OwnerWork, PostWork
from debussy.artifact import Artifact, ArtifactFile, Artifacts, ArtifactSource, ArtifactView, address, applicable, link_kind, versions
from debussy.board import Boards, IssueGroupView, IssueSource, RoutineView, Rules, checked_id, checked_state, post_of, steward_name
from debussy.card import boxes, prune, recap
from debussy.card import branches as bs
from debussy.card import journal as j
from debussy.card import measure as ms
from debussy.card import model as d
from debussy.card import relations as rel
from debussy.card import stats as st
from debussy.card import timeline as tl
from debussy.card.journal import Words, declared_type
from debussy.card.model import HANDLED, MAX_SUB_CARDS, CardEntry, Choice, Job, Lent, Reply, clipped, in_order, task_outcome
from debussy.card.pass_ import ARCHIVED_PER_PASS, ASIDE, MAX_DELEGATION_DEPTH, Pass
from debussy.card.store import CardStore
from debussy.card.views import (
    AgentAtWork,
    AgentWork,
    Answer,
    Answered,
    AnsweredCard,
    AnswerReceipt,
    Arm,
    ArmableIssue,
    ArmableIssues,
    Ask,
    AwaitingBoard,
    AwaitingCard,
    AwaitingCards,
    BoardLine,
    BoardLines,
    BoardStats,
    BoardStays,
    Branch,
    Branched,
    CardActivity,
    CardAgent,
    CardChange,
    CardColumn,
    CardCost,
    CardCounts,
    CardDetail,
    CardDiff,
    CardInstruments,
    CardJob,
    CardLinks,
    CardListing,
    CardRelations,
    CardsAtState,
    CardsOnBoard,
    CardSplit,
    CardView,
    ColumnDrain,
    Comment,
    Commented,
    CostFamily,
    CostModel,
    CostPart,
    CostPhase,
    Decide,
    Decided,
    DepositCount,
    Deposited,
    DepositedFile,
    DriftView,
    FoundCard,
    FoundCards,
    GapView,
    Handled,
    IssueView,
    JournalLine,
    Keeper,
    LinkState,
    LiveServer,
    NewCard,
    NewRequest,
    PlacedCard,
    Produced,
    Pruned,
    QualityTrend,
    RecapView,
    RecipeRun,
    Released,
    Relief,
    Requested,
    ReviewComment,
    Reviewed,
    Routines,
    RoutineState,
    ServersView,
    ServerView,
    SessionHome,
    Split,
    SplitGroup,
    StateLineView,
    StateStays,
    StewardCard,
    Stewards,
    StewardState,
    SubCardView,
    Timeline,
    TurnsView,
    TypeStats,
    WaitingCard,
    WaitingCards,
    WaitReason,
    WatchedCard,
    WorkCard,
    WorkSession,
    Write,
    Written,
)
from debussy.cycle import (
    DIRECTOR_ONLY,
    DIRECTOR_WORDS,
    ArtifactTypeView,
    CardTypeView,
    Cycles,
    DecisionView,
    Facts,
    Gap,
    Sort,
    WaitingView,
    Works,
)
from debussy.cycle import Wait as CycleWait
from debussy.git import Gh, Issue, Pull, is_pull, locate
from debussy.git import Tree as GitTree
from debussy.journal import ALL, Entry, Every, Journal, Line, Reader, Wait
from debussy.kernel.caller import DIRECTOR, Caller, shown
from debussy.kernel.clock import now, seconds, shifted
from debussy.kernel.errors import DomainError, Kind, invalid, not_found, refused
from debussy.kernel.media import Media
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_text, checked_title, clipped_title, opening_title
from debussy.session import Attachment, Sessions, SessionView, Told, Tree, TreeNode, check_files, with_files
from debussy.worksite import Changes, Server, Worksites

TEXT_MAX = 4000  # a line written to a journal: a few paragraphs at most
RECAP_MAX = 50_000  # a recap, a file: a few pages at most
RECIPES = "recipes"  # where a recipe's `{out}` folders are made, in the card's worksite home (ADR 0099)


@dataclass(frozen=True)
class _Reach:
    """What works for a card: what each cost (`spends`), the sessions that hold the work (a tree each), and the owners they have (the
    card, then each assignment of it and of its delegations)."""

    spends: list[d.Spend]
    sessions: list[SessionView]
    owners: list[str]
    direct: list[SessionView]  # the sessions given to the card by hand
    assigned: list[tuple[int, AssignmentView, list[SessionView]]]  # each assignment, its depth and its sessions
    own: _OwnWork  # what the card has through its own assignments (depth 0)


@dataclass(frozen=True)
class _ActivityRead:
    """What the cards read are doing (`Cards._read_activity`), the one reading of activity: their activity, the facts, the weighed lines
    and the decisions that wait that it was made from, when each last said where it is, and the board's lines of state.
    `turns`, the board's capacity held against its whole line, and `lines` are read for the board's header only when asked (`whole`): none
    otherwise, so that no partial count leaves."""

    activity: dict[int, CardActivity]
    facts: dict[int, Facts]
    weighed: dict[str, builtins.list[Entry]]
    awaited: dict[int, builtins.list[DecisionView]]
    asked: dict[int, builtins.list[WaitingView]]
    spoke: dict[int, str]
    lines: dict[str, d.StateLine] | None
    turns: d.Turns | None


@dataclass(frozen=True)
class _Drawn:
    """The splits a board's page may draw (`Cards._splits_to_draw`): the parent cards `shown`, with their cards, and `beyond` the cards
    read, those of the splits drawn that the page does not hold."""

    shown: builtins.list[int]
    mothers: dict[int, CardEntry]
    by_parent: dict[int, builtins.list[CardEntry]]
    beyond: builtins.list[CardEntry]


class _OwnWork(Protocol):
    """What a card has through its own assignments, as `Assignments.owned_by` reads it."""

    sessions: list[SessionView]

    def assignment(self, role: str = "", *, name: str = "") -> AssignmentView | None: ...

    def current(self, role: str = "", *, name: str = "") -> SessionView | None: ...


Awake = Callable[
    [str, str], Callable[[str, Caller], bool] | None
]  # (board, state) -> whom a card entering it is told to: text, caller -> told


def _busy(session: Lent | None) -> bool:
    """Whether a session runs, or has a sub-session that does or a message waiting: an agent is at work through it."""
    return session is not None and bool(session.status in ("held", "starting", "running") or session.tree_active or session.tree_pending)


def _by_wait(word: str, since: str, card: int) -> tuple[int, str, int]:
    """How what waits for the Director is read, for the Accueil, the badge and the board's line alike: an answer before a verdict, the
    longest wait first."""
    return (DIRECTOR_WORDS.index(word) if word in DIRECTOR_WORDS else len(DIRECTOR_WORDS), since, card)


def _yours(on: CardsOnBoard) -> builtins.list[PlacedCard]:
    """The cards a board shows that wait for the Director (`DIRECTOR_WORDS`), in the order he reads them."""
    return sorted(
        (p for p in _every_placed(on) if p.activity.word in DIRECTOR_WORDS),
        key=lambda p: _by_wait(p.activity.word, p.activity.since, p.card.id),
    )


class Cards:
    ENDED_SHOWN = (
        10  # the cards of each end state a board's page draws, the first of the state's order; the cards in progress are all drawn
    )

    def __init__(
        self,
        ledger: Ledger,
        sessions: Sessions,
        assignments: Assignments,
        boards: Boards,
        *,
        cycle_for: Callable[[str], Cycles],
        media: Path,
        clock: Callable[[], str] = now,
        paused: Callable[[], bool] = lambda: False,
        quota: Callable[[str], bool] = lambda worst: True,
        wake: Awake = lambda board, state: None,
        jobs: Callable[[], Sequence[Job]] = lambda: (),
        history: Callable[[Sequence[str]], Sequence[Job]] = lambda owners: (),
        github: Callable[[str, IssueGroupView, bool], tuple[Issue, ...]] | None = None,
        pulls: Callable[[str, bool], Pull | None] | None = None,
        folders: Path | None = None,
        env: Callable[[], Mapping[str, str]] = lambda: dict(os.environ),
        copies: Path | None = None,
        where: Callable[[str], str] = lambda key: "",
        copy_url: Callable[[str], str] | None = None,
    ):
        """`cycle_for`: the cycles of a board, what its cards are judged by (`Boards.cycles`, handed by the composition root: ADR 0065,
        D10); `media`: where the cards' files are kept (`<runtime>/media/cards`, a folder per card: its artifacts' by the module Artefact,
        its recaps'); `paused`: whether Debussy is paused (what a routine waits for); `quota`: whether the account's quota is at worst the level it is asked (`Accounts.within`, handed by the
        composition root: Card names no Account); `wake`: whom a card entering a state of a board is told to, if anyone (a post, the
        composition root's: Card names no post); `jobs`: the live jobs of the queue (the composition root's: Card names no Queue), read once a read with the lock released; `history`: every job some sessions asked, live or ended, read for a timeline with the lock released; `github`: the issues of a board's group in a repository, read on GitHub by its filters
        (default: `git.Gh().issues`, the `gh` of this machine; its second argument is `fresh`); `pulls`: the state of a pull request at an address (default: `Gh().pull`, same); `folders`: where each card has its worksite, its handler's folder and its work folders
        (`<runtime>/cards`, ADR 0075, 0083; None: its handler works in the board's clone, as before); `env`: the environment a card's server
        is launched with (`Work.apart`, ADR 0097); `copies`: where the seat keeps its copies of the repositories it reads (`<runtime>/copies`,
        card 226), `where`: the atelier a card's key works at, empty for the seat (the composition root's), `copy_url`: where a copy comes from
        (default: GitHub's)."""
        self._wake, self._cycle_for, self._jobs_of, self._history = wake, cycle_for, jobs, history
        gh = Gh()
        self._github = github or issues_by(gh)
        self._worksite = Worksites(
            folders, pulls or gh.pull, env, copies=copies, where=where, copy_url=copy_url
        )  # where each card works (ADR 0083)
        self._store, self._sessions, self._agents, self._boards, self._clock = CardStore(ledger), sessions, assignments, boards, clock
        self._paused, self._quota = paused, quota
        self._media = Media(media)  # a recap's file (ADR 0055); an artifact's are its module's
        self._artifacts = Artifacts(ledger, media=media)
        self._journals = Journal(ledger)  # its journal: the module's, as the owner `card:<n>` (ADR 0062)
        self._lock = ledger.lock
        self._pass = Pass(
            self._store,
            self._lock,
            assignments,
            boards,
            self._journals,
            cycle_for=cycle_for,
            wake=wake,
            stalled=self._stalled,
            gaps=self._live_gaps,
            open=self._open,
            clock=clock,
            paused=paused,
            quota=quota,
            media=media,
            worksite=self._worksite,
        )

    # ------------------------------------------------------------------------------------------------------------------ writes

    def create(self, req: NewCard, caller: Caller = DIRECTOR) -> CardView:
        title = checked_title(req.title)
        derived = not title
        if derived and not (title := opening_title(req.brief, at=d.PROVISIONAL_MAX)):
            raise invalid("TITLE", "une carte se crée avec un titre ou une demande")
        board = checked_id(req.board) if req.board.strip() else ""
        state = checked_state(req.state) if req.state.strip() else ""
        if req.type.strip() and not board:
            raise invalid("TYPE", "une carte sur aucun board n'a pas de type : c'est son board qui déclare ses types de carte")
        check_files([len(f.data) for f in req.files])  # refused before anything is written
        return self._add(
            CardEntry(title, "", brief=req.brief.strip(), board=board, state=state, requester=caller),
            req.type,
            caller,
            req.ask,
            provisional=derived,
            files=req.files,
        )

    def arm(self, req: Arm, caller: Caller = DIRECTOR) -> CardView:
        """A card armed from an issue of one of its board's groups, read on GitHub now with the lock released (`_issues`): the
        issue must be in the group now and arm no other card not archived. Its title (one line, clipped) and its text become the card's,
        which keeps the issue it comes from; the card is then born as any card of its board, its handler started."""
        board = checked_id(req.board)
        source, issues = self._issues(board, req.group, fresh=True)
        found = next((i for i in issues if i.number == req.issue), None)
        if found is None:
            g = source.group
            raise refused(
                "NOT_IN_GROUP",
                f"l'issue #{req.issue} de {source.repository} n'est pas dans le groupe « {g.label} » ({g.criteria}) : fermée, réassignée ?",
            )
        ref = d.issue_ref(source.repository, found.number)
        title = clipped_title(found.title) or ref
        return self._add(CardEntry(title, "", brief=found.body.strip(), board=board, requester=caller, issue=ref), req.type, caller)

    def learn(self, agent: str, req: Learning, caller: Caller = DIRECTOR) -> CardView:
        """The agent `agent` made to learn from the assignments `req` chooses (ADR 0042, D8): a card of the instance's own board
        (`Boards.own`), at the type it is born in, asked by the Director, its brief `Assignments.learning_brief` (data only), its handler
        started, the agent kept on it (`learns`) and the card asked from it (`agent:<id>`, as `request` does: ADR 0101). The Director's act alone; refused without a board `self` (NO_SELF_BOARD) and while a
        card of that agent's learning is open (LEARNING); the refusals of `learning_brief` pass as they are (UNKNOWN, NOTHING)."""
        if caller.kind != "director":
            raise refused("DIRECTOR", "seul le Directeur fait apprendre un agent, depuis sa page (ADR 0042, D8)")
        board = self._self_board("un apprentissage")
        brief = self._agents.learning_brief(agent, req)
        title = clipped_title(f"Apprendre : {self._agents.agent_names([agent])[agent]}")
        return self._add(
            CardEntry(title, "", brief=brief, board=board, requester=caller, learns=agent, asked_from=f"agent:{agent}"), "", caller
        )

    def request(self, req: NewRequest, caller: Caller = DIRECTOR) -> Requested:
        """A request for an evolution (ADR 0101): a card of the instance's own board (`Boards.own`), at the type it is born in, its text
        its brief (its title provisional, from the text), its files kept, where it was asked from kept on it and in the line `created` of
        its journal, its handler started. Open to any caller (creating a card is free, ADR 0047, D4)."""
        brief = req.text.strip()
        if not brief:
            raise invalid("TEXT", "une demande d'évolution se dit en quelques mots : son texte est vide")
        kind, ref = d.asked_from(req.asked_from)
        board = self._self_board("une demande d'évolution")
        self._origin_exists(kind, ref, req.asked_from)
        card = self._add(
            CardEntry(
                opening_title(brief, at=d.PROVISIONAL_MAX), "", brief=brief, board=board, requester=caller, asked_from=req.asked_from
            ),
            "",
            caller,
            provisional=True,
            files=req.files,
        )
        return Requested(card=card, session=self._handler_session(card.id))

    def _self_board(self, what: str) -> str:
        """The instance's own board, or refused (NO_SELF_BOARD) when it has none: what `learn` and `request` share."""
        if not (board := self._boards.own()):
            raise refused(
                "NO_SELF_BOARD",
                f"l'instance n'a pas de board self : {what} est une carte de ce board ; "
                "déclarez `self = true` dans le `boards/<id>.toml` d'un board",
            )
        return board

    def _origin_exists(self, kind: str, ref: str, text: str) -> None:
        """The place a request is asked from exists, as the brick that knows it says (a card, a board, an agent): else NOT_FOUND (ORIGIN)."""
        if kind == "board":
            try:
                self._boards.get(ref)
            except DomainError as e:
                if e.kind != Kind.NOT_FOUND:
                    raise
                found = False
            else:
                found = True
        elif kind == "agent":
            found = self._agents.known(ref)
        elif kind == "card":
            with self._lock:
                found = self._store.card(int(ref)) is not None
        else:
            found = True
        if not found:
            raise not_found("ORIGIN", f"origine {text!r} : {kind} {ref} n'existe pas")

    def _handler_session(self, card: int) -> str:
        """The id of the session of the card's handler, empty while it has none."""
        handler = self._pass.handler(card)
        return handler.current.id if handler and handler.current else ""

    def set_state(self, key: str, to: str, caller: Caller = DIRECTOR) -> CardView:
        self._own(key, caller)
        state = checked_state(to)
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is not None:
                raise refused("ARCHIVED", f"carte {c.id} archivée : son état ne change plus")
            if c.state != state:
                if c.board:
                    kids = self._store.sub_states([c.id]).get(c.id, [])
                    self._cycle_for(c.board).cards.admit(self._facts(c, *self._journal(c.id), kids=kids), state)
                at = self._clock()
                self._store.set_state(c.id, state, at)
                self._journals.write(Entry(d.owner(c.id), at, caller, "state", state, state=state))
            moved = self._need(key)
        if c.board and c.state != state:
            self._pass.announce(c.board, caller)
            self._pass.stage(c.board, caller, ARCHIVED_PER_PASS)
            self._pass.wakes(c.board, caller)
            if c.parent:
                self._pass.reunions(c.board, caller)  # the last sub-card to end tells its parent card's handler
        return self._view(moved)

    def set_type(self, key: str, to: str, caller: Caller = DIRECTOR) -> CardView:
        """The card's type becomes `to`: one its board declares whose path holds the card's state, any for a card off its type (its
        board's rules, `retype`). What it carries already stays (never rewritten); its new type says what may be added. Told to its
        handler, unless it changed it itself."""
        self._own(key, caller)
        to = checked_state(to)
        with self._lock, self._store.transaction():
            c = self._live(key)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'a pas de type")
            if (c.type or self._cycle_for(c.board).cards.type().id) == to:
                return self._view(c)
            t = self._cycle_for(c.board).cards.retype(self._facts(c, *self._journal(c.id)), to)
            at = self._clock()
            self._retype(c, t.id, at, caller)
            c = self._need(key)
        self._pass.tell_handler(c, f"Ta carte {c.id} « {c.title} » est désormais une carte « {t.label} » (`{t.id}`).", caller)
        return self._view(c)

    def _retype(self, c: CardEntry, to: str, at: str, caller: Caller) -> None:
        """The card's type is `to`, and its journal says `type`: the one write of a change of type, in the caller's transaction."""
        self._store.set_type(c.id, to, at)
        self._journals.write(Entry(d.owner(c.id), at, caller, "type", to, state=c.state))

    def split(self, key: str, req: Split, caller: Caller = DIRECTOR) -> builtins.list[CardView]:
        """The card cut into two to twenty sub-cards (ADR 0069), in one transaction, all or none: each is born on its board, of the type it
        names (else its board's first), at its type's birth state, with this card as its parent for good, and takes the next number, in
        order. The journal says `split` on this card and `created` on each sub-card. Refused: a card that has a parent (one level), that
        was cut already (archived sub-cards count), that is archived, on no board, or past its birth state; and any caller but the
        Director and the card's own handler. When its board declares a type for its parent cards (`[split] parent`), this card takes it
        in the same transaction, a `type` line before the `split` one, and is refused (`PATH`) when that type's path misses its state.
        Then each sub-card's handler is started in order, and this card's is told, unless it did it itself."""
        self._own(key, caller)
        pieces = req.cards
        if not 2 <= len(pieces) <= MAX_SUB_CARDS:
            raise invalid("SPLIT_COUNT", f"un découpage donne de 2 à {MAX_SUB_CARDS} sous-cartes, pas {len(pieces)}")
        titles = [checked_title(p.title, required=True) for p in pieces]
        born: builtins.list[tuple[CardEntry, Cycles | None]] = []
        with self._lock, self._store.transaction():
            m = self._live(key)
            self._splitter(m, caller)
            if not m.board:
                raise refused("NO_BOARD", f"carte {m.id} : sur aucun board, elle ne se découpe pas")
            if m.parent:
                raise refused("HAS_PARENT", f"carte {m.id} : née du découpage de la carte {m.parent}, elle ne se découpe pas à son tour")
            if self._store.sub_cards(m.id):
                raise refused("ALREADY_SPLIT", f"carte {m.id} : déjà découpée, elle ne se découpe qu'une fois")
            birth = self._cycle_for(m.board).cards.type(m.type).birth
            if m.state != birth:
                raise refused("NOT_AT_BIRTH", f"carte {m.id} : à {m.state}, elle ne se découpe plus ; elle se découpe à {birth}")
            mother = self._cycle_for(m.board).cards.parent_type(self._facts(m, *self._journal(m.id)))
            if mother is not None:
                self._retype(m, mother.id, self._clock(), caller)
            for title, p in zip(titles, pieces, strict=True):
                new = CardEntry(title, "", brief=p.brief.strip(), board=m.board, requester=caller, parent=m.id)
                born.append(self._born(new, p.type, caller, text=f"née du découpage de la carte {m.id}"))
            numbers = [c.id for c, _ in born]
            at = self._clock()
            self._journals.write(
                Entry(
                    d.owner(m.id),
                    at,
                    caller,
                    "split",
                    f"découpée en {len(numbers)} sous-cartes : {', '.join(map(str, numbers))}",
                    data={"cards": ",".join(map(str, numbers))},
                    state=m.state,
                )
            )
            m = self._need(key)
        told = f"Ta carte {m.id} « {m.title} » a été découpée en {len(born)} sous-cartes : {', '.join(map(str, numbers))}."
        if mother is not None:
            told += f" Elle est désormais une carte « {mother.label} » (`{mother.id}`)."
        self._pass.tell_handler(m, told, caller)
        rules = self._boards.rules(m.board)
        for c, cycles in born:
            if cycles is not None:
                self._hand(c, rules, cycles, caller)
        return [self._card(c, self._names([caller])) for c, _ in born]

    def rename(self, key: str, title: str, caller: Caller = DIRECTOR) -> CardView:
        """The card's title becomes `title`, one line (as at its creation); the journal keeps the old one in its `renamed` line, and its
        `created` line is never rewritten. The title is a label: nothing is derived from it. Told to its handler, unless it renamed it."""
        self._own(key, caller)
        title = checked_title(title, required=True)
        with self._lock, self._store.transaction():
            c = self._live(key)
            if caller != DIRECTOR and j.directors_title(self._journals.last([d.owner(c.id)], j.TITLED).get(d.owner(c.id))):
                raise refused("DIRECTOR_TITLE", "le Directeur a donné ce titre : lui seul le change")
            if c.title == title:
                return self._view(c)
            at = self._clock()
            self._store.set_title(c.id, title, at)
            self._journals.write(Entry(d.owner(c.id), at, caller, "renamed", title, data={"from": c.title}, state=c.state))
            old, c = c.title, self._need(key)
        self._pass.tell_handler(c, f"Ta carte {c.id} a été renommée : « {old} » devient « {c.title} ».", caller)
        return self._view(c)

    def archive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> CardView:
        """Out of the default lists and off its board; the card and its journal are kept, and the journal says who archived it and why.
        Idempotent: the first archiving stays. Its assignments and their sessions stay its own and run on; its servers (ADR 0097) are
        stopped, `archive`, once the archiving is made, the lock released."""
        self._own(key, caller)
        with self._lock, self._store.transaction():
            c = self._need(key)
            fresh = c.archived_at is None
            if fresh:
                at = self._clock()
                self._store.archive(c.id, at, at)
                self._journals.write(Entry(d.owner(c.id), at, caller, "archived", reason.strip(), state=c.state))
            view = self._view(self._need(key))
        if fresh:
            self._worksite.stop(str(c.id), why="archive")
        return view

    def unarchive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> CardView:
        """Back in the default lists and on its board, at the state it was archived at (a stray if its board no longer declares it), and
        its state may change again; the journal says who brought it back and why. Idempotent: a card not archived is left as it is."""
        self._own(key, caller)
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is not None:
                at = self._clock()
                self._store.archive(c.id, None, at)
                self._journals.write(Entry(d.owner(c.id), at, caller, "unarchived", reason.strip(), state=c.state))
            return self._view(self._need(key))

    def _walk(self, board: str, *, with_board: bool = False) -> tuple[builtins.list[CardEntry], dict[str, Any]]:
        """The one walk of the registry `served` and `agent_work` share: the board's cards neither archived nor at an end state, and what
        their owners (plus the board's, if `with_board`) reach, at any depth, in one grouped read then one per level of delegations."""
        ends = [s.id for s in self._cycle_for(board).cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
        owners = [*([f"board:{board}"] if with_board else []), *(d.owner(c.id) for c in live)]
        return live, (self._agents.reach(owners, MAX_DELEGATION_DEPTH) if owners else {})

    def served(self, board: str) -> dict[str, tuple[builtins.list[int], bool]]:
        """What each agent serves on the board (card 42): the cards neither archived nor at an end state that it handles (its
        assignments of the card, archived ones too) or that it serves by a delegation, at any depth; each card once, and whether a
        session of those assignments runs. One walk of the registry, shared with `agent_work`."""
        return self._served(*self._walk(board))

    @staticmethod
    def _served(live: Sequence[CardEntry], reached: Mapping[str, Any]) -> dict[str, tuple[builtins.list[int], bool]]:
        links = [
            (c.id, a.role, _busy(a.current) if a.depth == 0 else any(_busy(s) for s in a.sessions))
            for c in live
            for a in reached[d.owner(c.id)].assignments
        ]
        return d.served(links)

    def agent_work(self, board: str, agent: str) -> AgentWork:
        """What `agent` does on the board (card 171): the cards it serves (exactly `served`'s, in the order of the first line that cites
        them), the sessions it holds there not archived (`model.work_lines`), and how many it holds off this board. A read of the ledger:
        an agent with no work gets empty lists."""
        board = checked_id(board)
        live, reached = self._walk(board, with_board=True)
        found = [(o, r.assignments) for o, r in reached.items()]
        lines = d.work_lines(found, agent, _busy)
        cycles = self._cycle_for(board)
        with self._lock:
            by_id = {c.id: c for c in live}
            words = self._words(live, {board: cycles})
        served = self._served(live, reached).get(agent, ([], False))[0]

        def label(c: CardEntry) -> str:
            return words.get((c.board, c.type), Words()).states.get(c.state, c.state)

        cards: builtins.list[WorkCard] = []
        for n in dict.fromkeys([*(x.card for x in lines if x.kind == "card"), *served]):
            if n in served:
                c = by_id[n]
                cards.append(
                    WorkCard(
                        id=n,
                        title=c.title,
                        state=c.state,
                        state_label=label(c),
                        working=any(x.working for x in lines if x.card == n),
                    )
                )
        sessions = [
            WorkSession(
                session=x.session,
                kind=x.kind,
                card=x.card,
                what=by_id[x.card].title if x.kind == "card" and x.card in by_id else x.post,
                state_label=label(by_id[x.card]) if x.card in by_id else "",
                delegated=x.delegated,
                working=x.working,
                awaits=x.awaits,
                since=x.since,
                said=x.said,
            )
            for x in lines
        ]
        here = {a.key for _, assignments in found for a in assignments if a.role == agent}
        mine = self._sessions.find(role=agent)
        elsewhere = sum(1 for s in mine if s.owner.startswith("assignment:") and s.owner not in here)
        return AgentWork(board=board, agent=agent, cards=cards, sessions=sessions, elsewhere=elsewhere)

    def named(self, owners: Sequence[str]) -> dict[str, str]:
        """The title of each card among these owners (`card:<n>`), read at once; any other owner, or a card there is none of, is left out.
        What Agent shows of the owner of an assignment (card 89)."""
        numbers = {o: int(ref) for o in owners if o.startswith("card:") and (ref := o.partition(":")[2]).isdigit()}
        with self._lock:
            found = self._store.cards(numbers.values()) if numbers else {}
        return {o: found[n].title for o, n in numbers.items() if n in found}

    def aside(self, owner: str) -> bool:
        """Whether `owner` (`card:<n>`) is a card the Director put aside (ADR 0059); any other owner is not. What Agent says of an
        assignment's launch, so that Session does not resume a session of a card put aside after a quota cut (ADR 0094, D5)."""
        kind, _, ref = owner.partition(":")
        if kind != "card" or not ref.isdigit():
            return False
        with self._lock:
            return int(ref) in self._store.paused([int(ref)])

    def held(self, board: str) -> int:
        """How many cards the board has, archived ones too: what goes with it when it is deleted."""
        with self._lock:
            return self._store.counted(board=board, archived=None)

    def entered(self, board: str, state: str, since: str) -> int:
        """How many cards of the board entered `state` at `since` or later, archived ones too, a card that came back counted at each
        entry: what a stage steward's relief by the count reads (ADR 0042, D5 amended)."""
        with self._lock:
            owners = [d.owner(c.id) for c in self._store.listed(board=board, archived=None)]
        moves = self._journals.of_each(owners, ("state",)) if owners else {}
        return sum(e.state == state and e.at >= since for found in moves.values() for e in found)

    def purge(self, board: str) -> tuple[int, list[str]]:
        """Every card of a board that is deleted removed, archived ones too, with its journal, its deposits' rows and files, and what
        Card kept of it; its sessions (and its assignments' and delegations') stopped if they run and archived first, never destroyed:
        one that cannot be stopped refuses and nothing is removed. The board's own act, handed down by the
        composition root; a card of another board is not touched, and what the pass would have told is not told. How many cards went, and
        the work folders kept because their work is not pushed (`Worksites.clear`)."""
        if not board:
            raise invalid("BOARD", "pas de board nommé : aucune carte n'est supprimée")
        with self._lock:
            ids = [c.id for c in self._store.listed(board=board, archived=None)]
        owners = [d.owner(i) for i in ids]
        self._agents.retire(owners, DIRECTOR, f"son board {board} est supprimé")  # the process is a thing to stop, before any row goes
        with self._lock, self._store.transaction():
            self._journals.purge(owners)
            self._artifacts.purge(owners)
            self._store.purge(board)
        kept: list[str] = []
        for i in ids:  # the files of the deposits and of the recap, once the rows that name them are gone; its worksite with them
            self._media.clear(i)
            kept += self._worksite.clear(str(i))
        return len(ids), kept

    def serve(self, key: str, type: str, caller: Caller = DIRECTOR) -> ServerView:
        """The server of the artifact `type` launched on the card's worksite (ADR 0097), the Director's alone: the command its board
        declares (`run`, in its `cwd` of the repository's work folder) at a port the OS gives, on 127.0.0.1. Refused on a card that is
        archived, on no board, or whose `type` is no server of its type; `NOT_DEPOSITED` until the agent has deposited it; not found without
        a worksite or a folder (`SERVER_CWD`). One that is `starting` or `up` is given back, never a second. The module Chantier is
        called with the lock released."""
        self._director(caller, "lancer un serveur")
        c, a, deposited = self._server_of(key, type)
        if deposited is None:
            raise refused(
                "NOT_DEPOSITED",
                f"« {a.label} » n'est pas déposé : l'agent dépose « prêt à regarder » (un commit) avant qu'on lance le serveur",
            )
        return self._server_view(
            a, deposited, self._worksite.serve(str(c.id), a.id, a.run, self._at(c, a), within=a.ready or None), self._drift(c, a, deposited)
        )

    def _at(self, c: CardEntry, a: ArtifactTypeView) -> str:
        """Where a server of type `a` runs, relative to the card's folder: its repository's work folder (`work` for one with no id) and its
        `cwd`. Not found `SERVER_CWD` when the board no longer declares the repository; the Chantier checks that the folder is there."""
        ids = [r.id for r in self._boards.repositories(c.board)]
        if self._worksite.open(str(c.id), ids) is None:
            raise not_found("WORKSITE", f"carte {c.id} : pas de dossier de travail, rien n'y tourne")
        if a.repository and a.repository not in ids:
            raise not_found("SERVER_CWD", f"« {a.label} » tourne dans le dépôt {a.repository!r}, que le board ne déclare plus")
        work = (a.repository or ids[0] if ids else a.repository) or "work"
        return f"{work}/{a.cwd}" if a.cwd else work

    def _where(self, c: CardEntry, a: ArtifactTypeView, code: str) -> tuple[str, Path, Path]:
        """Where the command of artifact type `a` runs on card `c`: the home of its worksite, the work folder of the type's repository (the
        tree's root) and its `cwd` in it. Not found: `WORKSITE` with no worksite, `code` when the repository is gone from the board or the
        folder is not there (a server's `SERVER_CWD`, a recipe's `RECIPE_CWD`). Called with the lock released."""
        ids = [r.id for r in self._boards.repositories(c.board)]
        place = self._worksite.open(str(c.id), ids)
        if place is None:
            raise not_found("WORKSITE", f"carte {c.id} : pas de dossier de travail, rien n'y tourne")
        if a.repository and a.repository not in ids:
            raise not_found(code, f"« {a.label} » tourne dans le dépôt {a.repository!r}, que le board ne déclare plus")
        work = Path(place.works[ids.index(a.repository) if a.repository else 0])
        folder = work / a.cwd if a.cwd else work
        if not folder.is_dir():
            raise not_found(code, f"le dossier {folder} n'existe pas : le worktree de la carte est-il là ?")
        return place.home, work, folder

    def server(self, key: str, type: str) -> ServerView:
        """The server of the artifact `type` as it is now (a free read): its process and its port are looked at, and a transition
        (up, failed, lost) is written as it is read; `off` when it was never launched. Reads the disk and the port: never with the lock."""
        c, a, deposited = self._server_of(key, type, live=False)
        return self._server_view(a, deposited, self._worksite.server(str(c.id), a.id), self._drift(c, a, deposited))

    def stop_server(self, key: str, type: str, caller: Caller = DIRECTOR) -> ServerView:
        """The server of the artifact `type` told to end (the group, then killed after a grace), the Director's alone: `off`, `manual`.
        A server that is not running stays as it is."""
        self._director(caller, "arrêter un serveur")
        c, a, deposited = self._server_of(key, type, live=False)
        found = self._worksite.stop(str(c.id), a.id)
        return self._server_view(a, deposited, next((s for s in found if s.name == a.id), Server(a.id)), self._drift(c, a, deposited))

    def servers(self) -> ServersView:
        """The servers that live in the instance, the oldest first, each with its card's number and title and its type's label: what
        the ceiling counts and what a refusal `SERVERS` is read against. Reads the disk and the ports: never with the lock."""
        return self._named_servers(self._worksite.servers())

    def halt(self) -> ServersView:
        """Every server of the instance told to end, `stop` (the gateway going down: `debussy stop`, a restart, an update); the servers
        that were stopped, as they are. What a gateway that fell leaves is the pass's."""
        live = {(key, s.name) for key, s in self._worksite.servers()}
        stopped = [(k, s) for k in dict.fromkeys(k for k, _ in live) for s in self._worksite.stop(k, why="stop") if (k, s.name) in live]
        return self._named_servers(stopped)

    def _named_servers(self, found: builtins.list[tuple[str, Server]]) -> ServersView:
        """Servers of the Chantier with the card each serves, read under the lock (a card gone, a type no longer declared, is named by
        what is left: the number, the type's id)."""
        out = []
        for key, s in found:
            with self._lock:
                c = self._store.card(d.key(key))
                label = s.name
                if c is not None and c.board:
                    with suppress(DomainError):
                        label = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), s.name).label
            out.append(
                LiveServer(
                    card=int(key),
                    title=c.title if c else "",
                    type=s.name,
                    label=label,
                    state=s.state,
                    port=s.port,
                    started_at=s.started_at,
                    until=s.until,
                    why=s.why,
                )
            )
        return ServersView(servers=out)

    def _server_of(self, key: str, type: str, live: bool = True) -> tuple[CardEntry, ArtifactTypeView, Artifact | None]:
        """The card, its artifact type `type` (of the form `server`), and the last deposit of it (None: none), read under the lock."""
        with self._lock:
            c = self._live(key) if live else self._need(key)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de serveur (son board en déclare les types)")
            a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type)
            if a.form != "server":
                raise invalid("SERVER", f"« {a.label} » n'est pas un serveur : le board le déclare de la forme {a.form}")
            held = [x for _, x in sorted(self._held(c.id).items()) if x.deposit.type == a.id]
        return c, a, held[-1] if held else None

    def _drift(self, c: CardEntry, a: ArtifactTypeView, deposited: Artifact | None) -> DriftView | None:
        """How far the card's worktree (the repository's work folder, its root, not the `cwd`) is from the commit deposited; None with no
        deposit, no worksite or no worktree there. Read by the module Git: never with the lock."""
        if deposited is None or not deposited.deposit.commit:
            return None
        ids = [r.id for r in self._boards.repositories(c.board)]
        place = self._worksite.open(str(c.id), ids)
        if place is None or (a.repository and a.repository not in ids):
            return None
        d = self._worksite.drift(Path(place.works[ids.index(a.repository) if a.repository else 0]), deposited.deposit.commit)
        if d is None:
            return None
        return DriftView(gap=d.gap, ahead=d.ahead, modified=d.modified, deposited=deposited.deposit.commit[:7], head=d.head)

    @staticmethod
    def _server_view(a: ArtifactTypeView, deposited: Artifact | None, s: Server, drift: DriftView | None = None) -> ServerView:
        d = deposited.deposit if deposited else None
        return ServerView(
            name=s.name,
            state=s.state,
            port=s.port,
            started_at=s.started_at,
            up_at=s.up_at,
            until=s.until,
            why=s.why,
            code=s.code,
            tail=list(s.tail),
            commit=d.commit if d else "",
            path=d.path if d else "",
            run=list(a.run),
            cwd=a.cwd,
            within=s.within,
            drift=drift,
        )

    def pause(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> CardView:
        """The card put aside by the Director (ADR 0059), and the journal says why: no run starts for it and Card tells its handler
        nothing until `resume` (what it is told is kept and told then, in one message); a run under way finishes, nothing is killed, and
        Session, which knows no card, holds nothing back. It holds no place of its board, and is neither asked of the Director nor late.
        The Director's alone; idempotent: a card already put aside keeps its first pause. Refused on an archived card."""
        self._director(caller, "mettre une carte en pause")
        why = reason.strip()
        if len(why) > TEXT_MAX:
            raise invalid("TEXT", f"une raison de pause : {TEXT_MAX} caractères au plus")
        with self._lock, self._store.transaction():
            c = self._live(key)
            if c.id not in self._store.paused([c.id]):
                at = self._clock()
                self._store.set_pause(c.id, at, why)
                self._journals.write(Entry(d.owner(c.id), at, caller, "paused", why, state=c.state))
            return self._view(c)

    def resume(self, key: str, caller: Caller = DIRECTOR) -> CardView:
        """The card back at work: its handler is told, in one message, what was said to it while it was put aside, and a card that
        waited for a place takes its turn by its number, never the place it had. The Director's alone; idempotent. Refused on an
        archived card."""
        self._director(caller, "reprendre une carte")
        held: builtins.list[str] = []
        with self._lock, self._store.transaction():
            c = self._live(key)
            if c.id in self._store.paused([c.id]):
                held = self._store.clear_pause(c.id)
                self._journals.write(Entry(d.owner(c.id), self._clock(), caller, "resumed", "", state=c.state))
        if text := d.resumed(c, held):
            self._pass.tell_handler(c, text, caller)
        return self._view(c)

    def relieve(self, key: str, why: str, caller: Caller = DIRECTOR) -> Told:
        """The card's handler relieved by the Director (ADR 0042, D5): a new one is born of its type's handler as its board
        gives it now (its agent's file as it is, not as the former one's was), under the same name; it is told whose place it takes, then
        what waited for the former one, which is archived with `why`, and the journal says it in a line `relieved` (the Director's lever
        to have a card at work adopt a new version of an agent: an intervention, not a line of life). Refused, and nothing born, when the
        caller is not the Director, the card is archived, at an end or put aside, has no handler its board still gives, or when the
        handler or one of its delegations is at work (the relief would archive a session whose run goes on, and wake the former
        one when a delegation ends): the Director stops it first."""
        self._director(caller, "relever le handler d'une carte")
        reason = why.strip()
        if len(reason) > TEXT_MAX:
            raise invalid("TEXT", f"une raison de relève : {TEXT_MAX} caractères au plus")
        with self._lock:
            c = self._live(key)
            aside = c.id in self._store.paused([c.id])
        if aside:
            raise refused("PAUSED", f"carte {c.id} en pause : reprends la carte d'abord")
        cycles = self._cycle_for(c.board) if c.board else None
        if cycles and cycles.cards.outcome(c.state):
            raise refused("FINISHED", f"carte {c.id} terminée : il n'y a plus de handler à relever")
        old = self._pass.handler(c.id)
        o = self._boards.rules(c.board).cards.handler(c.type) if c.board else None
        if old is None or o is None:
            where = "la carte n'a pas de handler" if old is None else f"le board {c.board} n'en donne plus à ses cartes ([handler])"
            raise not_found("NO_HANDLER", f"carte {c.id} : {where}")
        below = self._agents.reach([f"card:{c.id}"], MAX_DELEGATION_DEPTH)[f"card:{c.id}"].below()
        if old.working or any(
            s.live or s.status == "held" or s.tree_active or s.tree_pending for s in below
        ):  # a session of the handler that waits for a place has no run to cut: the relief hands it over
            raise refused("WORKING", f"carte {c.id} : son handler ou une de ses délégations travaille, arrête d'abord le run")
        cwd, repositories = self._pass.workplace(c)
        tell = self._pass.address(c, o, cwd, d.relieving(c), repositories)
        told = self._agents.relieve(old.key, tell, reason, caller)
        new = self._pass.handler(c.id)
        with self._lock, self._store.transaction():
            data = {"former": old.key, "new": new.key if new else ""}
            self._journals.write(Entry(d.owner(c.id), self._clock(), caller, "relieved", reason, data=data, state=c.state))
        return told

    def recap(self, key: str, text: str, caller: Caller = DIRECTOR) -> RecapView:
        """The recap of a finished (or archived) card, written: `text`, then the figures Debussy computes (`card.recap`), kept in the
        media, which lives in the runtime and in no repository; a line `recap` of the journal says who and when, with its first line. Each
        one is kept, the last one stands. Read the figures and write the file with the lock released."""
        self._own(key, caller)
        words = checked_text(text)
        if len(words) > RECAP_MAX:
            raise invalid("RECAP", f"un récap d'au plus {RECAP_MAX} caractères, pas {len(words)}")
        with self._lock:
            c = self._need(key)
            journal, held = self._journal(c.id)
            cycles = self._cycles(c)
        if c.archived_at is None and not (cycles and cycles.cards.outcome(c.state)):
            raise refused("NOT_FINISHED", f"carte {c.id} en cours : un récap se garde d'une carte finie, ou archivée")
        said = self._words([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
        rendered = recap.render(words, recap.figures(self.timeline(key), journal, held, said))
        kept = self._media.write(c.id, "recap.md", rendered.encode())
        first = clipped_title(words.lstrip().splitlines()[0].lstrip("#")) or "récap"
        try:
            with self._lock, self._store.transaction():
                c = self._need(key)
                line = self._journals.write(Entry(d.owner(c.id), self._clock(), caller, "recap", first, data={"file": kept}, state=c.state))
        except BaseException:
            self._media.drop(c.id, kept)
            raise
        return RecapView.of(c.id, rendered, line, self._names([caller]))

    def prune(self, key: str, caller: Caller = DIRECTOR) -> Pruned:
        """The files of the card's earlier versions dropped, each type of artifact keeping its last version (`card.prune`: a link has no
        file, and a deposit the Director commented is kept). Irreversible, so it takes a card finished or archived, and its recap. A line
        `pruned` of the journal says which, by whom and when; pruning again drops nothing and writes nothing. The files go once the line
        is written, the lock released. A gesture free of the instance's `[archive] prune`, which only says whether the archivist is told
        to do it by itself (ADR 0056, D4)."""
        self._own(key, caller)
        with self._lock, self._store.transaction():
            c = self._need(key)
            journal, held = self._journal(c.id)
            cycles = self._cycles(c)
            if c.archived_at is None and not (cycles and cycles.cards.outcome(c.state)):
                raise refused("NOT_FINISHED", f"carte {c.id} en cours : on n'élague que les artefacts d'une carte finie, ou archivée")
            if _last_recap(journal) is None:
                raise refused(
                    "NO_RECAP", f"carte {c.id} sans récap : il se garde d'abord (`debussy card recap`), l'élagage ne se défait pas"
                )
            words = self._words([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
            plan = prune.droppable([t for g in j.groups(journal, held, words, {}) for t in g.types])
            if plan.dropped:
                text = f"{len(plan.dropped)} fichier{'s' * (len(plan.dropped) > 1)} retiré{'s' * (len(plan.dropped) > 1)}"
                text += f", {len(plan.kept)} gardé{'s' * (len(plan.kept) > 1)} : commenté{'s' * (len(plan.kept) > 1)}" if plan.kept else ""
                data = {"lines": ",".join(map(str, plan.dropped))}
                said = self._journals.write(Entry(d.owner(c.id), self._clock(), caller, "pruned", text, data=data, state=c.state))
                self._artifacts.prune(f"card:{c.id}", plan.dropped, said.id or 0)
        self._artifacts.drop(f"card:{c.id}", plan.dropped)
        return Pruned(card=c.id, dropped=plan.dropped, kept=plan.kept)

    def recap_of(self, key: str) -> RecapView | None:
        """The last recap written to the card, its file read now (apart from `get`, which polls: a file); None when it has none. Its file
        gone is not found, as an artifact's is."""
        with self._lock:
            c = self._need(key)
            line = _last_recap(self._journals.of(d.owner(c.id)))
        if line is None:
            return None
        path = self._media.path(c.id, line.data["file"])
        if not path.is_file():
            raise not_found("RECAP", f"carte {c.id} : le fichier du récap n'est plus là ({path})")
        return RecapView.of(c.id, _text(path), line, self._names([line.actor]))

    def deposit(
        self,
        key: str,
        type: str,
        file: Path | None = None,
        caller: Caller = DIRECTOR,
        *,
        url: str = "",
        title: str = "",
        interactive: bool = False,
        commit: str = "",
        path: str = "",
    ) -> ArtifactView:
        """One file, one link or one server, deposited: a version of its type (see `deposit_set`)."""
        return self.deposit_set(
            key, type, [file] if file else [], caller, url=url, title=title, interactive=interactive, commit=commit, path=path
        )[0]

    def deposit_set(
        self,
        key: str,
        type: str,
        files: Sequence[Path],
        caller: Caller = DIRECTOR,
        *,
        url: str = "",
        title: str = "",
        interactive: bool = False,
        commit: str = "",
        path: str = "",
    ) -> list[ArtifactView]:
        """`files`, or the link `url`, deposited on the card as artifacts of `type`, which its board declares: one version of that type.
        The type's form says which: a link takes an address (https, `URL_MAX` characters at most) and a title for its line (default:
        the address), a server (ADR 0097) a `commit` it is ready at and a `path` it opens on, no file, the other forms files. The module Artefact checks them by the form and copies each file into its media (with the
        lock released, `Artifacts.prepare`), then all are written, a line in the journal and a row in its table each, or none. A deposit
        replaces nothing; the last version of a type is the one the card shows. `interactive`: the deposit suspends the verdict until it
        is answered, which its type allows (`interactive` optional or always; an always type is interactive with no flag), or it is
        refused."""
        self._own(key, caller)
        with self._lock:
            c = self._live(key)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas d'artefact (son board en déclare les types)")
        a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type)
        if a.recipe and a.form != "server":
            raise refused(
                "RECIPE",
                f"« {a.label} » est produit par sa recette : Debussy la lance et dépose ce qu'elle écrit, il ne se dépose pas à la main",
            )
        interactive = self._interactive(a, interactive)
        if a.form == "link" and (files or not url.strip()):
            raise invalid("ARTIFACT", f"« {a.label} » est un lien : donnez --url, pas --file")
        if a.form not in ("link", "server") and (url.strip() or title.strip()):
            raise invalid("ARTIFACT", f"« {a.label} » se dépose comme un fichier : donnez --file, ni --url ni --title")
        with self._artifacts.prepare(
            f"card:{c.id}", declared_type(a), files, url=url, title=title, interactive=interactive, commit=commit, path=path
        ) as ready:
            return self._put(key, a, ready, caller)

    def _put(
        self, key: str, a: ArtifactTypeView, ready: Sequence[tuple[str, Any]], caller: Caller, made: Mapping[str, str] = {}
    ) -> builtins.list[ArtifactView]:
        """What a deposit prepared (`ready`) writes, in one transaction: a line of the journal and a row of the table each, or none. The one
        write of a deposit, by hand (`deposit_set`) or by a recipe (`produce`, whose `made` the lines carry)."""
        added = []
        with self._lock, self._store.transaction():
            c = self._live(key)
            if a.form == "dag":  # `reopen` and `dropped` against the version current under the lock, not the one a send has just changed
                lines, rows = self._journal(c.id)
                for name, what in ready:
                    boxes.rewrites(rows, j.box_given(lines, rows), Artifact(0, "", caller, name, what))
            for name, what in ready:
                e = self._journals.write(j.deposit(c.id, self._clock(), caller, name, a.id, c.state, made))
                assert e.id is not None  # written: placed
                added.append(self._artifacts.add(f"card:{c.id}", e.id, e.at, e.actor, e.text, what))
        return j.artifacts([], {x.place: x for x in added}, Words(types=(a,)), self._names([caller]))

    def recipe(self, key: str, type: str, caller: Caller = DIRECTOR) -> RecipeRun:
        """What to submit to run the recipe of the artifact `type` (ADR 0099): its command with `{out}` replaced by a folder made for this
        run in the card's worksite, out of the repository's tree (it does not dirty it, and goes with the card), the folder it runs in. The
        queue is the CLI's to ask: the recipe takes minutes. Refused `RECIPE` on a type with no recipe or a server, which the Director
        launches; `NO_BOARD`; not found without a worksite or a folder (`RECIPE_CWD`)."""
        self._own(key, caller)
        c, a = self._recipe_of(key, type)
        home, _, folder = self._where(c, a, "RECIPE_CWD")
        parent = Path(home) / RECIPES
        parent.mkdir(parents=True, exist_ok=True)
        out = tempfile.mkdtemp(prefix=f"{a.id}-", dir=parent)
        return RecipeRun(recipe=a.recipe, label=a.label, argv=[w.replace("{out}", out) for w in a.run], cwd=str(folder), out=out)

    def _recipe_of(self, key: str, type: str) -> tuple[CardEntry, ArtifactTypeView]:
        """The live card and its artifact type `type`, which has a recipe and is captures or a file, read under the lock."""
        with self._lock:
            c = self._live(key)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de recette (son board en déclare les types)")
            a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type)
        if not a.recipe or a.form not in ("captures", "file"):
            why = "c'est le Directeur qui le lance" if a.form == "server" else "il n'a pas de recette qui produise"
            raise refused("RECIPE", f"« {a.label} » : {why}")
        return c, a

    def produce(self, key: str, type: str, job: int, caller: Caller = DIRECTOR) -> Produced:
        """What the recipe of `type` wrote, deposited (ADR 0099): a version of the type at the commit Debussy reads of the tree now, with the
        recipe and the job on its line. Checks, in order, each refused with nothing written: the job is one of the sessions of the card and
        its delegations and has ended (`JOB`), with 0 (`FAILED`); its command is the recipe's as the board says it now, its `{out}` under the
        card's recipes and its folder the recipe's (`MOVED`); the tree is read (`TREE`) and clean (`DIRTY`); then the form's checks, which
        include the manifest's commit (`COMMIT`). Git and the media are read with the lock released."""
        self._own(key, caller)
        c, a = self._recipe_of(key, type)
        _, jobs = self._work(self._reach(c.id).sessions)
        ran = next((x for x in jobs if x.id == job), None)
        if ran is None:
            raise refused("JOB", f"carte {c.id} : pas de job {job} parmi ceux de ses sessions")
        if not ran.ended:
            raise refused("JOB", f"le job {job} n'est pas fini : attendez-le")
        if ran.ending != "ok" or ran.code != 0:
            raise refused("FAILED", f"le job {job} a échoué ({ran.ending}, code {ran.code}) : rien n'est déposé")
        home, work, folder = self._where(c, a, "RECIPE_CWD")
        out = d.recipe_out(a.run, ran.command)
        if out is None or Path(out).parent != Path(home) / RECIPES or ran.cwd != str(folder):
            raise refused("MOVED", f"le job {job} n'est pas la recette « {a.label} » telle que le board la dit : relancez-la")
        found = self._worksite.tree(work)
        if found is None:
            raise not_found("TREE", f"{work} : git ne répond pas, rien à déposer")
        if found.dirty:
            raise refused("DIRTY", f"{work} a des modifications non commitées : commitez, puis relancez la recette")
        made = {"recipe": a.recipe, "job": str(job), "commit": found.commit}
        with self._artifacts.prepare(
            f"card:{c.id}", declared_type(a), url="", title="", commit=found.commit if a.form == "captures" else "", folder=Path(out)
        ) as ready:
            added = self._put(key, a, ready, caller, made)
            taken = {n for n, _ in ready}
        with self._lock:
            version = len({x.deposit.set for x in self._held(c.id).values() if x.deposit.type == a.id})
        aside = sorted(f.name for f in Path(out).iterdir() if f.name not in taken and f.suffix != ".toml")
        return Produced(type=a.id, version=version, commit=found.commit, recipe=a.recipe, job=job, artifacts=len(added), ignored=aside)

    def _held(self, card: int) -> dict[int, Artifact]:
        """What a card's deposits hold: their rows in the module Artefact's table, by place (ADR 0060). The lock held."""
        return self._artifacts.of(f"card:{card}")

    def _journal(self, card: int) -> tuple[builtins.list[Entry], dict[int, Artifact]]:
        """A card's journal and what its deposits hold (`_held`), read together. The lock held."""
        return self._journals.of(d.owner(card)), self._held(card)

    def _interactive(self, a: ArtifactTypeView, flag: bool) -> bool:
        """Whether a deposit of type `a` is interactive: always for an `always` type, when flagged for an `optional` one, and the flag is
        refused on a type that is never interactive."""
        if flag and a.interactive == "never":
            raise invalid(
                "INTERACTIVE", f"« {a.label} » n'est pas interactif : le board ne le déclare pas (interactive = optional ou always)"
            )
        return a.interactive == "always" or flag

    def comment(self, key: str, req: Comment | Sequence[Comment], caller: Caller = DIRECTOR) -> Commented:
        """Comments on artifacts deposited on the card, written in the journal, a line each, all or none, then told to its handler
        in one message that sums them up, unless it commented itself. On a capture (`line` 0): a text, a mark `mark` (`conform` or `adjust`), or both
        (the Director alone marks; the last mark of a key and config holds for the capture's commit, and a batch holds one at most for each). `line` 0 on any other artifact but a questionnaire (a link, an image, a prototype, a dag, a file): a text on the artifact as a whole, no mark. On a line of the text of a file (`line` from 1, `end_line` the last of a range: its form
        `file`, its text as `source` numbers it, read with the lock released): a text, and the first line's text is kept with it. A batch is `COMMENT_MAX` at most. A comment moves nothing."""
        self._own(key, caller)
        batch = [req] if isinstance(req, Comment) else list(req)
        if not batch:
            raise invalid("COMMENT", "un envoi de retours en porte au moins un")
        if len(batch) > d.COMMENT_MAX:
            raise invalid("COMMENT", f"un envoi de retours : {d.COMMENT_MAX} commentaires au plus, pas {len(batch)}")
        for r in batch:
            if len(r.text.strip()) > d.TEXT_MAX:
                raise invalid("TEXT", f"un commentaire : {d.TEXT_MAX} caractères au plus")
            if not r.text.strip() and not r.mark:
                raise invalid("COMMENT", "un retour porte un texte, une appréciation, ou les deux")
            if r.mark and caller.kind != "director":
                raise refused("NOT_YOURS", "seul le Directeur donne une appréciation sur une clé et sa config")
            if r.mark and r.line:
                raise invalid("COMMENT", "on n'apprécie pas une ligne : une appréciation porte sur une capture")
            if r.zone and (r.mark or r.line or r.end_line or r.box or not r.text.strip()):
                raise invalid("COMMENT", "le commentaire d'une zone est un texte : ni appréciation, ni ligne, ni boîte")
            if r.box and (r.mark or r.line or r.end_line or not r.text.strip()):
                raise invalid("COMMENT", "le commentaire d'une boîte est un texte : ni appréciation, ni ligne")
            if (r.end_line is not None and r.end_line < r.line) or (r.end_line is not None and not r.line):
                raise invalid("COMMENT_LINE", "une plage va d'une ligne de départ (à partir de 1) à une ligne de fin qui ne la précède pas")
        marked = [r.artifact for r in batch if r.mark]
        if len(marked) != len(set(marked)):  # the capture of one place is one key and config at one commit
            raise invalid("COMMENT", "un envoi porte une appréciation au plus pour une même capture")
        sources = {r.artifact: self._source(key, r.artifact) for r in batch if r.line}  # read with the lock released
        with self._lock, self._store.transaction(), self._keeping() as keep:
            c = self._live(key)
            said: list[str] = []
            spoken: list[str] = []  # each of `said`, then where its files are
            entries = []
            held = self._held(c.id)
            boxed = 0
            adjusted = False
            for r in batch:
                a = held.get(r.artifact)
                text = r.text.strip()
                names = keep(c.id, r.files)
                if r.box:
                    node = next((n for n in a.deposit.nodes if n.id == r.box), None) if a else None
                    if node is None:
                        raise invalid("COMMENT_BOX", f"carte {c.id} : pas de boîte {r.box!r} dans l'artefact {r.artifact} (un DAG)")
                    said.append(f"Commentaire, boîte `{node.id}` « {node.label} » : {text}")
                    entries.append(j.commented(c.id, self._clock(), caller, text, r.artifact, None, c.state, box=node.id, files=names))
                    spoken.append(self._with_paths(c, said[-1], names))
                    boxed += 1
                    continue
                if r.line:
                    lines = sources[r.artifact]
                    end = r.end_line or r.line
                    if end > len(lines):
                        raise invalid(
                            "COMMENT_LINE", f"carte {c.id} : l'artefact {r.artifact} n'a pas de ligne {end} ({len(lines)} lignes)"
                        )
                    anchor = lines[r.line - 1][: d.TEXT_MAX]
                    name = a.name if a else ""
                    said.append(j.line_said(name, r.line, anchor, text, end))
                    entries.append(
                        j.commented(
                            c.id, self._clock(), caller, text, r.artifact, None, c.state, r.line, anchor, files=names, end=end, name=name
                        )
                    )
                    spoken.append(self._with_paths(c, said[-1], names))
                    continue
                if a is None:
                    raise not_found("CAPTURE", f"carte {c.id} : pas d'artefact à la ligne {r.artifact}")
                x = a.deposit.shot
                if r.zone and x is None:
                    raise invalid(
                        "COMMENT_FORM", f"carte {c.id} : l'artefact {r.artifact} n'est pas une capture, il n'a pas de zone à commenter"
                    )
                if x is None:  # line 0 on anything but a capture: the artifact as a whole, a text and no verdict
                    if r.mark:
                        raise invalid("COMMENT", "une appréciation porte sur une capture : on n'apprécie pas un autre artefact")
                    if self._form(c, a.deposit.type) == "questionnaire":
                        raise invalid(
                            "COMMENT_FORM",
                            f"carte {c.id} : l'artefact {r.artifact} est un questionnaire : on y répond, on ne le commente pas",
                        )
                    name = a.name
                    said.append(j.whole_said(name, a.deposit.url, text))
                    entries.append(j.commented(c.id, self._clock(), caller, text, r.artifact, None, c.state, files=names, name=name))
                    spoken.append(self._with_paths(c, said[-1], names))
                    continue
                if r.zone:  # a place on a capture: side and commit read from the capture, its path told beside the place
                    where = (x.key, x.config, a.deposit.commit, x.side, r.zone, text)
                    said.append(j.zone_said(*where))
                    line = j.zone_said(*where, quote=False)
                    entries.append(
                        j.commented(c.id, self._clock(), caller, text, r.artifact, None, c.state, files=names, zone=r.zone, said=line)
                    )
                    shot_path = self._artifacts.path(f"card:{c.id}", a)
                    spoken.append(self._with_paths(c, f"{said[-1]}\n  capture : {shot_path}", names))
                    continue
                said.append(j.mark_said(x.key, x.config, a.deposit.commit, r.mark, x.expect, text))
                adjusted = adjusted or r.mark == "adjust"
                entries.append(j.commented(c.id, self._clock(), caller, text, r.artifact, r.mark, c.state, files=names))
                spoken.append(self._with_paths(c, said[-1], names))
            for e in entries:
                self._journals.write(e)
        body = "Retour :\n" + "\n".join(f"- {t}" for t in spoken)
        if adjusted:
            body += "\n\n" + j.ADJUST_NOTE
        if boxed == len(said):  # boxes only: each line already says whose it is and where
            body = "\n".join(spoken)
        told, why = self._pass.tell_handler(c, body, caller)
        return Commented(text="\n".join(said), count=len(said), told=told, why=why)

    def source(self, key: str, n: str) -> ArtifactSource:
        """The text of the file of the artifact at line `n` of the card's journal, line by line (what a comment's `line` counts), read
        with the lock released. Only a file of the form `file` has one, and only a text."""
        return ArtifactSource(lines=self._source(key, int(n) if n.isdigit() else -1))

    def _source(self, key: str, n: int) -> list[str]:
        with self._lock:
            c = self._need(key)
            a = self._held(c.id).get(n)
        if a is None:
            raise not_found("ARTIFACT", f"carte {c.id} : pas d'artefact {n}")
        dep = a.deposit
        if dep.url or dep.shot or self._form(c, dep.type) != "file":
            raise invalid("COMMENT_FORM", f"carte {c.id} : l'artefact {n} n'est pas un fichier de texte, il n'a pas de ligne à commenter")
        f = self.artifact(key, str(n))  # a pruned file, a file gone: not found
        try:
            return j.source_lines(Path(f.path).read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            raise invalid("COMMENT_FORM", f"carte {c.id} : l'artefact {n} n'est pas du texte") from None

    def review(self, key: str, req: ReviewComment | Sequence[ReviewComment], caller: Caller = DIRECTOR) -> Reviewed:
        """Comments on lines of the card's diff (ADR 0053), a line of the journal each (the core's kind `comment`), all or none, then told to
        its handler in one message grouped by file, unless it reviewed itself. Each file and line must be in the diff of the card's
        branch as read now (`git`, with the lock released); a review moves nothing: no gate, no change of the card's activity."""
        self._own(key, caller)
        batch = [req] if isinstance(req, ReviewComment) else list(req)
        if not batch:
            raise invalid("REVIEW", "un lot de revue porte au moins un commentaire")
        if len(batch) > d.REVIEW_MAX:
            raise invalid("REVIEW", f"un lot de revue : {d.REVIEW_MAX} commentaires au plus, pas {len(batch)}")
        with self._lock:
            c = self._live(key)
            journal, held = self._journal(c.id)
        wants, changes = self._branch(c, journal, held)
        branch, files, commit = changes.branch, changes.files, changes.commit
        if not branch:
            raise invalid("DIFF_FILE", f"carte {c.id} : {self._nothing(wants, changes) or 'pas de branche'}, rien à relire")
        found = []  # each comment with its place in the diff, and where it stands in the batch
        for n, x in enumerate(batch, 1):
            text = x.text.strip()
            if not text or len(text) > d.TEXT_MAX:
                raise invalid("TEXT", f"commentaire {n} : un texte de 1 à {d.TEXT_MAX} caractères")
            if x.path not in {f.path for f in files}:
                lacking = f" ({gap})" if (gap := self._nothing(wants, changes)) else ""
                raise invalid("DIFF_FILE", f"commentaire {n} : {x.path} n'est pas dans le diff de la branche {branch}{lacking}")
            end = x.end_line or x.line
            if (at := locate(files, x.path, x.side, x.line, end)) is None:
                what = f"de ligne {x.line}" if end == x.line else f"les lignes {x.line} à {end}"
                raise invalid("DIFF_LINE", f"commentaire {n} : {x.path} n'a pas {what} ({x.side}) dans le diff de la branche")
            found.append((at, j.Spot(x.path, x.line, x.side, j.anchor(r.text for r in at[1]), commit, end), text, x.files))
        spoken: list[tuple[tuple[int, int], j.Spot, str]] = []  # each comment with its files' paths, in the diff's order
        with self._lock, self._store.transaction(), self._keeping() as keep:
            c = self._live(key)
            for at, spot, text, sent in found:
                names = keep(c.id, sent)
                self._journals.write(j.diff_commented(c.id, self._clock(), caller, text, spot, c.state, names))
                spoken.append((at[0], spot, self._with_paths(c, text, names)))
        spoken.sort(key=lambda f: f[0])  # by place, the diff's order
        message = j.review_message(branch, commit, [(spot, text) for _, spot, text in spoken])
        told, why = self._pass.tell_handler(c, message, caller)
        return Reviewed(count=len(found), told=told, why=why)

    def branch(self, key: str, req: Branch, caller: Caller = DIRECTOR) -> Branched:
        """The card declares the head and the base its diff is read on in one repository (ADR 0099): a line `branch` of its journal, the
        last of a repository winning whole (no base: the default one). Names are exact branch names, checked as names only; a head that is
        not pushed yet is no refusal. The answer says how the repository is read now, git asked with the lock released."""
        self._own(key, caller)
        head = d.checked_ref(req.head)
        base = d.checked_ref(req.base) if req.base.strip() else ""
        if base == head:
            raise invalid("BRANCH", "la base et la tête sont la même branche : il n'y aurait rien à comparer")
        with self._lock, self._store.transaction():
            c = self._live(key)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sans board, elle n'a pas de dépôt")
            repositories = self._boards.repositories(c.board)
            ids = [r.id for r in repositories]
            repo = req.repository.strip() or next((r.id for r in repositories if r.default), "")
            if repo not in ids:
                raise invalid(
                    "REPOSITORY", f"carte {c.id} : pas de dépôt {repo!r} sur son board ; ses dépôts : {', '.join(ids) or 'aucun'}"
                )
            e = self._journals.write(j.branch_declared(c.id, self._clock(), caller, repo, head, base, c.state))
            journal, held = self._journal(c.id)
        wants, changes = self._branch(c, journal, held, only=repo)
        line = j.read([e], {c.id: c}, self._names([caller]), self._words([c]))[0]
        return Branched(line=line, source=bs.said(wants[0], changes.reads[0], changes.copied[0]))

    def _branch(
        self, c: CardEntry, journal: Sequence[Entry], held: Mapping[int, Artifact], only: str | None = None
    ) -> tuple[list[bs.Want], Changes]:
        """What the card's diff is read on and what it read, now, in its worksite: for the board's clones, the default repository's, where
        its cards work (the instance's repository while it has no clone), then each connected repository's that is cloned (`only`: just that one), the `Want` of
        each (`branches.wanted`, from what the card declared in `journal`) and what was read there. Its files are named by the repository's id (`api/src/x.py`)."""
        if not c.board:
            return [], Changes()
        repositories = self._boards.repositories(c.board)
        default_id = next((r.id for r in repositories if r.default), "")
        clones = [
            (default_id, True, self._boards.workdir(c.board)),
            *((r.id, False, r.path) for r in repositories if not r.default and r.present),
        ]
        clones = [x for x in clones if only is None or x[0] == only]
        names = {r.id: r.repository for r in repositories}  # a copy is the repository's `owner/name`, empty when the board declares none
        declared = j.declared(journal)
        urls = [a.deposit.url for _, a in sorted(held.items()) if is_pull(a.deposit.url)]
        tied = bs.pulls_of(urls, {r.id: r.repository for r in repositories})
        pulls = {
            repo: (url, self._worksite.pull(url) if not all(declared.get(repo, ("", ""))) else None)
            for repo, _, _ in clones
            if (url := tied.get(repo))
        }
        wants = bs.wanted(c.id, clones, declared, pulls)
        found = self._worksite.changes(str(c.id), [(w.prefix, names.get(w.repository, ""), Path(w.clone), w.head, w.base) for w in wants])
        return wants, found

    @staticmethod
    def _nothing(wants: list[bs.Want], changes: Changes) -> str:
        """What stops a diff, as a refusal says it: the first thing missing in the clones read, and where it was looked for; empty when nothing is."""
        for w, read, copied in zip(wants, changes.reads, changes.copied, strict=True):
            if (s := bs.said(w, read, copied)).missing:
                at = f"clone {s.clone}" if s.missing == "clone" else f"{', '.join(s.looked)} dans {s.clone} ({s.missing_from})"
                return {"clone": f"clone illisible : {s.clone}", "base": f"base introuvable : {at}", "head": f"tête introuvable : {at}"}[
                    s.missing
                ]
        return ""

    def links(self, key: str, fresh: bool = False) -> CardLinks:
        """Every link deposited on the card, with its source read from its address (a pull request by the module Git's rule, the
        others by the module Artefact's) and, for each pull request's address, what GitHub says of it, read on demand with the
        lock released (`pull`): no other address leaves Debussy, and a pull request GitHub cannot say (no `gh`) comes with no state.
        Neither is kept in the ledger: the source is read from its address at each look; what GitHub says is the module Git's, kept a minute in memory and read anew when the Director asks (`fresh`)."""
        with self._lock:
            c = self._need(key)
            held = self._held(c.id)
        deposits = [(n, a.deposit) for n, a in held.items() if a.deposit.url]
        read: dict[str, Pull | None] = {}  # each pull request asked once
        links = []
        for n, x in deposits:
            kind = "pull" if is_pull(x.url) else link_kind(x.url)
            p = None
            if kind == "pull":
                if x.url not in read:
                    read[x.url] = self._worksite.pull(x.url, fresh)
                p = read[x.url]
            links.append(LinkState(id=n, kind=kind, state=p.state if p else "", title=p.title if p else ""))
        return CardLinks(links=links)

    def decide(self, key: str, req: Decide, caller: Caller = DIRECTOR) -> Decided:
        """A decision the Director takes on the card, if its board's rules allow it, written in the journal; then told to its
        handler. A session asks for one, never takes it (ADR 0065, D6). The journal is the truth; the message wakes it, and a
        refused message leaves the decision taken."""
        self._own(key, caller)
        if caller.kind != "director":
            raise refused("DIRECTOR_ONLY", "une décision est prise par le Directeur seul : une session la demande")
        with self._lock, self._store.transaction(), self._keeping() as keep:
            c = self._live(key)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de décision (son board les déclare)")
            facts = self._facts(c, *self._journal(c.id))
            ok = self._cycle_for(c.board).cards.allow(facts, req.decision, req.option, req.note)
            note = req.note.strip()
            choice = Choice(ok.decision, ok.option, note, ok.green)
            names = keep(c.id, req.files)
            e = self._journals.write(j.decision(c.id, self._clock(), caller, f"{ok.label} : {ok.option_label}", choice, c.state, names))
            asked = self._ask(c, req.ask, caller) if req.ask is not None else None
        self._worksite.stop(str(c.id), why="verdict")  # any decision ends the card's servers: starting one again costs nothing
        taken = j.taken(e, self._names([caller]))
        text = f"Décision, {taken.text}" + (" (verte)" if ok.green else "") + "."
        text += f"\nNote : {note}" if note else ""
        text += f"\nDemande, {asked.text}." if asked else ""
        told, why = self._pass.tell_handler(c, self._with_paths(c, text, names), caller)
        return Decided(taken=taken, told=told, why=why)

    def demand(self, key: str, req: Ask, caller: Caller = DIRECTOR) -> Written:
        """What the Director asks for a step ahead of the card (the next one by default): artifacts of its type, each required or
        optional, written in the journal as a line of the core's kind `demand` (the Director alone, and refused by its board when the step
        or a type is not one it serves). The board then keeps the card out of the step until the required ones are deposited after the
        demand. Told to its handler."""
        with self._lock, self._store.transaction():
            c = self._live(key)
            e = self._ask(c, req, caller)
            words = self._words([c])
        told, why = self._pass.tell_handler(c, f"Demande, {e.text}.", caller)
        return Written(entry=j.read([e], {c.id: c}, self._names([caller]), words)[0], told=told, why=why)

    def _ask(self, c: CardEntry, req: Ask, caller: Caller) -> Entry:
        """A demand written to the card's journal, in the caller's transaction: the Director's only, on a card of a board, judged by the
        board's rules on the card's facts (the step, the types)."""
        if caller.kind != "director":
            raise refused("DIRECTOR_ONLY", "une demande d'artefacts se pose par le Directeur seul")
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de demande (son board en déclare les types d'artefact)")
        cycle = self._cycle_for(c.board).cards
        facts = self._facts(c, *self._journal(c.id))
        step = cycle.demand(facts, req.to.strip(), req.required, req.optional)
        labels = {a.id: a.label for a in cycle.type_of(facts).artifacts}
        words = [f"« {labels[a]} » (obligatoire)" for a in step.required] + [f"« {labels[a]} » (facultatif)" for a in step.optional]
        text = "\n".join([f"pour « {step.label} » : {', '.join(words)}", *step.briefs])
        return self._journals.write(j.demand(c.id, self._clock(), caller, text, step.state, step.required, step.optional, c.state))

    def write(self, key: str, req: Write, caller: Caller = DIRECTOR) -> Written:
        """A line written to the card's journal, of a kind its type declares and lets this caller write (its board's rules,
        `allow_write`); the core's own kinds are its verbs'. Told to its handler, unless it wrote it itself (as a decision), or it
        answers a line: then told to whom asked (`_asker`), the line keeping its decision (`for`)."""
        self._own(key, caller)
        text = req.text.strip()
        if not text or len(text) > TEXT_MAX:
            raise invalid("TEXT", f"une ligne de journal : un texte de 1 à {TEXT_MAX} caractères")
        route = self._asker(key, req.to)
        with self._lock, self._store.transaction(), self._keeping() as keep:
            c = self._live(key)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, son journal ne prend que ce que le core écrit")
            cycles = self._cycle_for(c.board)
            before = self._facts(c, *self._journal(c.id))
            k = cycles.cards.allow_write(before, req.kind, caller.kind, req.to)
            names = keep(c.id, req.files)
            kept = {"for": route.key} if route.key else {}
            e = self._journals.write(j.written(c.id, self._clock(), caller, k.id, text, req.to, c.state, kept, names))
            after = self._after_answers(c) if self._facts(c, *self._journal(c.id)).interactive_at != before.interactive_at else ""
        body = d.line_told(k.label, req.to, text) + (f"\n{after}" if after else "")
        told, why = self._pass.tell_asker(c, route, self._with_paths(c, body, names), caller)
        words = self._words([c], {c.board: cycles})
        return Written(entry=j.read([e], {c.id: c}, self._names([caller]), words)[0], told=told, why=why)

    def _asker(self, key: str, line: int) -> d.Route:
        """To whom the answer to the line `line` of the card's journal goes (`model.answer_route`); the handler for no line. Read before
        the lock, the sessions and the agents read apart: the author of the line is its session's, then its assignment's."""
        if not line:
            return d.Route()
        with self._lock:
            c = self._need(key)
            author = next((e.actor for e in self._journals.of(d.owner(c.id)) if e.id == line), None)
        if author is None or author.kind != "session":
            return d.Route()
        state = self._sessions.states([author.ref]).get(author.ref)
        if state is None or not state.owner.startswith("assignment:"):
            return d.Route()
        a = self._agents.get(state.owner, named=False).assignment
        reach = {s.id for s in self._reach(c.id).sessions}
        return d.answer_route(author.ref, reach, (a.key, a.name, a.owner, a.thread), c.board)

    def answer(
        self, key: str, req: Answer | Sequence[Answer], caller: Caller = DIRECTOR, closing: str = "", files: Sequence[Attachment] = ()
    ) -> Answered:
        """Answers to questions of questionnaires deposited on the card (an option of each, a note, or both: a note alone is a free
        answer, valid for any question), written in the journal, a line each, all or none, then told to its handler in one
        message, unless it answered itself. A `closing` word (not blank) is written after them, a line of its own, and ends that message.
        `files`: one list for the whole send, kept by the card and carried by the closing line, which a send with files writes even with no
        word, told with the message (ADR 0080). The last answer to a question counts; an answer moves nothing."""
        self._own(key, caller)
        batch = [req] if isinstance(req, Answer) else list(req)
        if not batch:
            raise invalid("ANSWER", "un envoi de réponses en porte au moins une")
        with self._lock, self._store.transaction(), self._keeping() as keep:
            c = self._live(key)
            said: list[tuple[str, str]] = []  # each answer's text, and its note when an option came with it
            entries = []
            journal, held = self._journal(c.id)
            sent = None
            if any((x := held.get(a.artifact)) and x.deposit.nodes for a in batch):  # a box of a dag: the whole box, one, the Director's
                sent = boxes.sendable(
                    held, j.box_given(journal, held), [(a.artifact, a.question, a.option) for a in batch], caller.kind == "director"
                )
                batch = [a.model_copy(update={"artifact": sent.place}) for a in batch]  # written on the version now current
            chosen = {a.artifact: j.options_chosen(journal, a.artifact) for a in batch}
            for a in batch:  # the batch's own answers say which questions are asked
                chosen[a.artifact][a.question] = a.option
            for a in batch:
                text, note = self._answered(c, a, chosen[a.artifact], held)
                said.append((text, note))
                entries.append(
                    j.answer(c.id, self._clock(), caller, text, Reply(a.artifact, a.question, a.option, a.note.strip()), c.state)
                )
            word = closing.strip()
            names = keep(c.id, files)
            if word or names:
                entries.append(j.closing(c.id, self._clock(), caller, word, c.state, names))
            for e in entries:
                self._journals.write(e)
            due = self._after_answers(c)
            if sent:
                after = j.box_states(*self._journal(c.id), sent.type)
        texts = [t for t, _ in said]
        if sent:
            before = j.box_states(journal, held, sent.type)
            body = boxes.message(sent, said, word, before, after)
        elif len(said) == 1:
            body = f"Réponse, {texts[0]}." + (f"\nNote : {said[0][1]}" if said[0][1] else "")
        else:
            lines = (f"- {t}" + (f"\n  Note : {n}" if n else "") for t, n in said)
            body = "Réponses :\n" + "\n".join(lines)
        if due:
            body += f"\n{due}"
        if word and not sent:
            body += f"\nMessage du Directeur : {word}"
        told, why = self._pass.tell_handler(c, self._with_paths(c, body, names), caller)
        return Answered(text="\n".join(texts), count=len(said), told=told, why=why)

    def _after_answers(self, c: CardEntry) -> str:
        """What the card's decisions will be taken on, read after an answer was written (the lock held): for each decision it is due
        whose pieces are all deposited, hence before the answers, the line that says they will be taken on those pieces deposited after
        them. A fact, not an order. Empty while an interactive deposit still waits (nothing is due) or when no decision is on such pieces."""
        if not c.board:
            return ""
        cycle = self._cycle_for(c.board).cards
        facts = self._facts(c, *self._journal(c.id))
        labels = {a.id: a.label for a in cycle.type_of(facts).artifacts}
        lines = []
        for x in cycle.due(facts):
            if x.on and all(a in facts.deposits for a in x.on):
                pieces = [f"« {labels.get(a, a)} »" for a in x.on]
                what = pieces[0] if len(pieces) == 1 else f"{', '.join(pieces[:-1])} et {pieces[-1]}"
                lines.append(f"Le « {x.label} » se prendra sur {what} déposé{'s' if len(pieces) > 1 else ''} après ces réponses.")
        return "\n".join(lines)

    def _answered(self, c: CardEntry, req: Answer, chosen: dict[str, str], held: Mapping[int, Artifact]) -> tuple[str, str]:
        """An answer checked against its questionnaire: what it says in words, and its note when an option came with it (else empty).
        A question whose condition is not met, given the answers `chosen` (the batch's with the earlier ones), is refused."""
        note = req.note.strip()
        questions = x.deposit.every_question if (x := held.get(req.artifact)) else ()
        if not questions:
            raise not_found("QUESTIONNAIRE", f"carte {c.id} : pas de questionnaire à la ligne {req.artifact}")
        q = next((x for x in questions if x.id == req.question), None)
        if q is None:
            raise invalid("QUESTION", f"le questionnaire n'a pas de question {req.question!r} : {', '.join(x.id for x in questions)}")
        if q.id not in {x.id for x in applicable(questions, chosen)}:
            parent, option = q.after or ("", "")
            raise invalid("QUESTION", f"la question « {q.text} » n'est posée que si « {parent} » a pour réponse {option!r}")
        label = q.option(req.option) if req.option else ""
        if label is None:
            raise invalid("OPTION", f"la question « {q.text} » n'a pas d'option {req.option!r} : {', '.join(o for o, _ in q.options)}")
        if not label and not note:
            raise invalid("ANSWER", "une réponse choisit une option, écrit une note, ou les deux")
        return f"{q.text} : {label or note}", note if label else ""

    def attachment(self, key: str, name: str) -> Path:
        """Where a file the card carries is, for the gateway to serve (its brief's, or one of its journal's lines'); not found for any
        other name, a path among them."""
        with self._lock:
            c = self._need(key)
            carried = {
                *c.brief_files.splitlines(),
                *(n for e in self._journals.of(d.owner(c.id)) for n in e.data.get("attached", "").splitlines()),
            }
        if name not in carried:
            raise not_found("FILE", f"la carte {c.id} ne porte pas de fichier {name!r}")
        return self._media.path(c.id, name)

    @contextmanager
    def _keeping(self) -> Iterator[Callable[[int, Sequence[Attachment]], builtins.list[str]]]:
        """The one seam through which a text the Director sends keeps its files (ADR 0080): inside the caller's transaction, `keep(card,
        files)` applies Session's bounds (nothing is written when they refuse), writes the files in the card's media and gives their names;
        whatever is raised afterwards, the files written are dropped, so a refused send leaves none in the card's folder."""
        written: builtins.list[tuple[int, str]] = []

        def keep(card: int, files: Sequence[Attachment]) -> builtins.list[str]:
            check_files([len(f.data) for f in files])
            names = []
            for f in files:
                names.append(self._media.write(card, f.name, f.data))
                written.append((card, names[-1]))
            return names

        try:
            yield keep
        except BaseException:
            for card, name in written:
                self._media.drop(card, name)
            raise

    def _with_paths(self, c: CardEntry, text: str, names: Sequence[str]) -> str:
        """`text` with where the files kept for it are (`with_files`), for the handler to read at their paths, held as written when the card is aside."""
        return with_files(text, [str(self._media.path(c.id, n)) for n in names])

    def tell(self, key: str, text: str, caller: Caller = DIRECTOR, files: list[Attachment] | None = None, line: int = 0) -> Told:
        """A message to the card's handler, an agent the card owns, woken even archived; when it has none, it is born, if its board
        gives one, its first session told its brief before the message. Files may go with it, and then the text may be empty. With `line`,
        the answer of that place is told again to whom asked (`_retell`), no file with it, and nothing is written to the journal."""
        self._own(key, caller)
        if line:
            return self._retell(key, line, text.strip(), caller, files)
        return self._tell(key, text if files else checked_text(text), caller, files)

    def _retell(self, key: str, line: int, text: str, caller: Caller, files: list[Attachment] | None) -> Told:
        """The answer at `line` of the card's journal, told again as `write` composed it (with what the line attached, and `text` after
        it when there is one) to whom asked its question, the holder of the post now (`_asker`). Refused (`LINE`) when that line is not
        an answer told to whom asked (it keeps no `for`: the handler's own answers are told as they were)."""
        with self._lock:
            c = self._need(key)
            e = next((e for e in self._journals.of(d.owner(c.id)) if e.id == line), None)
        if e is None or not e.data.get("for"):
            raise invalid("LINE", f"la ligne {line} n'est pas une réponse remise à qui avait posé la question : rien à lui redire")
        if files:
            raise invalid("FILES", "une réponse redite ne porte pas de fichier : ceux de la ligne partent avec elle")
        words = self._words([c], {c.board: self._cycle_for(c.board)})
        names = [n for n in e.data.get("attached", "").split("\n") if n]
        label = words.get((c.board, c.type), Words()).kinds.get(e.kind, e.kind)
        body = self._with_paths(c, d.line_told(label, j.answered(e), e.text), names) + (f"\n{text}" if text else "")
        route = self._asker(key, j.answered(e))
        if route.kind == "assignment":
            return self._agents.tell(AssignmentTell(name=route.name, text=body), caller)
        if route.kind == "post" and (told := self._pass.tell_post(c, route, body, caller)):
            return told
        raise refused(
            "NOT_TOLD",
            f"la réponse de la ligne {line} n'a personne à qui être redite : son poste ne nomme plus de steward, ou il est en pause",
        )

    def _tell(self, key: str, text: str, caller: Caller, files: list[Attachment] | None = None) -> Told:
        """`tell` without the text rule: `relaunch` starts a handler with nothing to add to what it is told first. A card put
        aside starts nothing: what is told is kept for its resumption (`held`), and its files cannot be."""
        with self._lock:
            c = self._need(key)
            aside = c.id in self._store.paused([c.id])
        if aside:
            handler = self._pass.handler(c.id)
            if files or handler is None:  # nothing to keep a file for, and nobody born to keep the message for
                what = "un message gardé ne porte pas de fichier" if files else "son handler n'est pas encore né"
                raise refused("PAUSED", f"carte {c.id} en pause : {what}, reprends la carte d'abord")
            self._pass.hold(c, text)
            return Told(outcome="held", session=handler.current.id if handler.current else "", name=handler.name, why=ASIDE)
        if (handler := self._pass.handler(c.id)) is not None:  # one it has, whatever its board says now
            return self._agents.tell(AssignmentTell(name=handler.key, text=text, files=files or []), caller)
        o = self._boards.rules(c.board).cards.handler(c.type) if c.board else None
        if c.board and (rank := self._pass.line(c.board, self._cycle_for(c.board))[0].rank(c.id)):
            raise refused(
                "QUEUED", f"carte {c.id} : elle attend son tour (n° {rank}), son handler part dès qu'une place se libère sur le board"
            )
        if o is None:
            where = f"le board {c.board} n'en donne pas à ses cartes ([handler])" if c.board else "elle n'est sur aucun board"
            raise not_found("NO_HANDLER", f"carte {c.id} : pas de handler, {where}")
        cwd, told = self._pass.workplace(c)
        return self._agents.tell(
            self._pass.address(c, o, cwd, text, told, self._pass.mother(c), self._pass.provisional(c)).model_copy(
                update={"files": files or []}
            ),
            caller,
        )

    def relaunch(self, key: str, caller: Caller = DIRECTOR) -> Told:
        """The card's handler asked, in the brick's words, where the card is, then to go on (ADR 0023); when it has no session
        yet (none was born, or the pause refused its first), its first is started, told what it is told first."""
        self._own(key, caller)
        with self._lock:
            c = self._need(key)
        o = self._pass.handler(c.id)
        return self._tell(key, d.relaunched(c) if o is not None and o.current is not None else "", caller)

    def progress(self, key: str, text: str, caller: Caller = DIRECTOR) -> JournalLine:
        """Where the card is, in a few words on one line: a line of the core's kind `progress` (ADR 0023), the last one shown with its
        activity. Refused on an archived card."""
        self._own(key, caller)
        said = d.checked_progress(text)
        with self._lock, self._store.transaction():
            c = self._live(key)
            e = self._journals.write(Entry(d.owner(c.id), self._clock(), caller, "progress", said, state=c.state))
        return j.read([e], {c.id: c}, self._names([caller]), self._words([c]))[0]

    def measure(
        self,
        key: str,
        found: GitTree,
        caller: Caller = DIRECTOR,
        report: str | None = None,
        timings: Mapping[str, float] | None = None,
    ) -> JournalLine:
        """The card's tree measured: one line `measured` of its journal (ADR 0070), written from `found`, the tree its caller read where the
        tests ran (pure data, no path), and told to no one. A session measures its own card alone; refused on an archived card.
        `report` is the text of the repository's report of named numbers: kept without being interpreted, a value
        that is no finite number ignored, a text that cannot be read noted on the line. `timings` are the seconds each step of the suite took,
        by step, and `total`: kept as `time.<name>`, the one figure two measures of the same tree do not share."""
        self._own(key, caller)
        with self._lock:
            self._live(key)
        with self._lock, self._store.transaction():
            c = self._live(key)
            m = ms.measure(found, report, timings, self._ended_measures(c))
            e = self._journals.write(j.measured(c.id, self._clock(), caller, m, c.state))
        return j.read([e], {c.id: c}, self._names([caller]), self._words([c]))[0]

    def _ended_measures(self, card: CardEntry) -> builtins.list[ms.Measure]:
        """The last measure of each card of the board, but this one, that ended in success (as its cycle says), the last to end first and
        no more than the window of the hot spots: what a measure is compared with. Read in the transaction that writes it."""
        return [j.measurement(e) for _, e in self._final_measures(card.board, card.id)]

    def _final_measures(self, board: str, but: int = 0) -> builtins.list[tuple[CardEntry, Entry]]:
        """The cards of the board (not `but`) that ended in success and have a measure, the last to end first, no more than the window of
        the hot spots, each with the line of its last measure: its final one."""
        if not board:
            return []
        outcome = self._cycle_for(board).cards.outcome
        ended = [x for x in self._store.listed(board=board, archived=None) if x.id != but and outcome(x.state) == "success"]
        ended.sort(key=lambda x: (x.state_at, x.id), reverse=True)
        found = self._journals.last([d.owner(x.id) for x in ended], ["measured"])
        return [(x, found[o]) for x in ended if (o := d.owner(x.id)) in found][: ms.WINDOW]

    def trend(self, board: str) -> QualityTrend:
        """What the board's repository did over its cards (`QualityTrend`, ADR 0070): the final measures of its cards that ended in
        success, in the order of their end, and the median duration of `debussy test` over the measures of the last 7 days. Read from
        the ledger alone, no run and no file; NOT_FOUND on a board that does not exist."""
        self._cycle_for(board)
        with self._lock:
            ended = self._final_measures(board)
            every = self._journals.of_each([d.owner(x.id) for x in self._store.listed(board=board, archived=None)], ["measured"])
        now_ = self._clock()
        times = [
            m.report[f"{ms.TIME}total"]
            for lines in every.values()
            for e in lines
            if seconds(e.at, now_) <= st.WEEK and f"{ms.TIME}total" in (m := j.measurement(e)).report
        ]
        return j.quality(board, ended, times)

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> CardDetail:
        with self._lock:
            c = self._need(key)
            journal, held = self._journal(c.id)
            kids = self._store.sub_states([c.id]).get(c.id, [])
        reach = self._reach(c.id)
        below = [s for depth, _, mine in reach.assigned if depth for s in mine]  # in no session's tree
        handler = reach.own.current()  # the agent it owns, of the role its type named at its birth
        facts, cycles = self._facts(c, journal, held, kids=kids), self._cycle_for(c.board) if c.board else None  # read once
        split = self._split_members(c)
        read = self._read_activity(c.board, cycles, [c, *(split[1] if split else [])])  # the one reading of activity, the line whole
        doing = read.activity[c.id]
        t = cycles.cards.type_of(facts) if cycles else None
        cycle_rules = cycles.cards if cycles and c.archived_at is None else None  # its board's, while it is on it (not archived)
        names = self._names([c.requester, *(e.actor for e in journal)])
        words, now = self._words([c], {c.board: cycles} if cycles else {}), self._clock()
        w = words.get((c.board, c.type), Words())
        awaited = cycle_rules.awaited(facts) if cycle_rules else []
        ahead = cycle_rules.ahead(facts) if cycle_rules else []
        asked = cycle_rules.waiting(facts) if cycle_rules else []
        working = handler is not None and handler.status in ("starting", "running")  # a box sent is being taken in
        shown = sorted([*reach.direct, *reach.own.sessions, *below], key=lambda s: s.started_at, reverse=True)  # `below` counts once
        return CardDetail(
            card=self._card(c, names),
            title_provisional=j.provisional(j.titled(journal)),
            board_name=board.name if (board := self._boards.rules(c.board) if cycles else None) else "",
            board_icon=board.icon if board else "",
            activity=doing,
            journal=j.read(journal, {c.id: c}, names, words),
            sessions=shown,
            handler=handler,
            type=t,
            outcome=cycles.cards.outcome(c.state) if cycles else "",
            stray=cycle_rules is not None and not cycle_rules.on_path(facts),
            retypes=cycle_rules.retypes(facts) if cycle_rules else [],
            writable=cycle_rules.writable(facts, "director") if cycle_rules else [],
            artifacts=j.artifacts(journal, held, w, names, working),
            decisions=j.decisions(journal, names),
            ask_steps=cycle_rules.ask_steps(facts) if cycle_rules else [],
            demands=cycle_rules.demands(facts) if cycle_rules else [],
            moves=cycle_rules.moves(facts) if cycle_rules else [],
            awaited=j.awaiting(awaited, journal, held, w, names, now),
            ahead=j.awaiting(ahead, journal, held, w, names, now),
            waiting=j.waiting(asked, journal, names),
            course=j.course(journal, w, cycle_rules.course(facts) if cycle_rules else [], c.state, now, [x.id for x in awaited]),
            since=j.since(journal),
            groups=j.groups(journal, held, w, names, awaited, working),
            waited=j.waited(journal, w),
            agents=self._intervened(c.id, journal, doing.handler_agent),
            recapped_at=last.at if (last := _last_recap(journal)) else "",
            measure=j.measure_rows(j.measurement(m) if (m := _last_measured(journal)) else None),
            split=self._split_view(split[0], split[1], read.activity, cycles) if split and cycles else None,
            targets=self._gaps(c, cycles, doing.cost_usd, now),
        )

    def _gaps(self, c: CardEntry, cycles: Cycles | None, cost: float, now: str) -> builtins.list[GapView]:
        """The gaps of `c`, as its page shows them: each with its state's label."""
        labels = {x.id: x.label for x in cycles.cards.states} if cycles else {}
        return [GapView.of(g, labels.get(g.state, g.state) if g.state else "") for g in self._figures(c, cycles, cost, now)]

    def _figures(self, c: CardEntry, cycles: Cycles | None, cost: float, now: str) -> tuple[Gap, ...]:
        """The targets of `c`'s board that apply to it, read at `now` (ADR 0078): the one definition of its three figures. Its cost is
        `cost`; its lead runs from its birth to now while it is under way, to its success when it has succeeded, and none when it failed;
        its stay, under way alone, is the time in its state, and, when that is above the target, its net time (`Split.net`, read from
        the open phase of its journal: no session is read): waiting for a place counts. Nothing is read when no target applies, or off
        the board (archived)."""
        if cycles is None or c.archived_at is not None or not (targets := cycles.cards.targets):
            return ()
        outcome = cycles.cards.outcome(c.state)
        lead = None if outcome == "failure" else round(seconds(c.created_at, c.state_at if outcome else now))
        stay, limit = None, dict(targets.stay).get(c.state)
        if not outcome and limit is not None:
            stay = round(seconds(c.state_at or c.created_at, now))
            with self._lock:
                journal, held = self._journal(c.id)
            if stay > limit and (phase := next((p for p in self._phases(c, journal, held, cycles, now) if p.open), None)):
                stay = phase.split.net
        return targets.gaps(c.type, c.state, cost=cost, lead_s=lead, stay_s=stay)

    def _live_gaps(self, cards: Sequence[CardEntry], cycles: Cycles) -> builtins.list[tuple[CardEntry, tuple[Gap, ...]]]:
        """The gaps of live cards of one board, read at one instant for the pass (`Pass.targets`): their costs in one read, a card's
        journal only when its stay is over its target."""
        costs, now = self._costs(cards), self._clock()
        return [(c, self._figures(c, cycles, costs[c.id], now)) for c in cards]

    def _phases(
        self, c: CardEntry, journal: Sequence[Entry], held: Mapping[int, Artifact], cycles: Cycles | None, now: str
    ) -> tuple[tl.Phase, ...]:
        """The phases of `c`'s timeline told from its journal alone, no run read: the split between work and system is not right, but
        the net time (`Split.net`) does not depend on it. Its end is `now`, or when it was archived."""
        end, live = c.archived_at or now, c.archived_at is None
        return tl.timeline(journal, (), self._awaits(c, journal, held, cycles), end=end, live=live).phases

    def stays(self, board: str) -> BoardStays:
        """The stays of a board's cards in each state that is not an end, over the 30 days before now and, for a comparison, the 30
        before (`stats.stays`, ADR 0078, D11): the cards, archived ones too, that moved within the last 60 days, their journals read
        under one lock and no session read. A read of its own, on demand: it replays each journal, so it is never polled with `stats`."""
        cycles, now = self._cycle_for(board), self._clock()
        since = shifted(now, -st.MONTH)
        with self._lock:
            every = self._store.listed(board=board, archived=None)
            mothers = set(self._store.children(c.id for c in every))  # a parent card counts for none of its sub-cards' work (ADR 0069)
            recent = [c for c in every if (c.state_at or c.created_at) >= shifted(now, -2 * st.MONTH) and c.id not in mothers]
            standing = Counter(c.state for c in every if c.archived_at is None and c.id not in mothers)  # whatever its age
            owners = [d.owner(c.id) for c in recent]
            journals, deposits = self._journals.of_each(owners), self._artifacts.of_each(owners)  # every card's at once, not one by one
            read = [(c, journals[d.owner(c.id)], deposits[d.owner(c.id)]) for c in recent]
        phases = [
            [st.Span(p.state, p.start, p.end, p.split.net, p.split.wait) for p in self._phases(c, journal, held, cycles, now)]
            for c, journal, held in read
        ]
        asked = [(col.id, col.states) for col in cycles.columns if col.drain]
        if asked:  # the drain counts what the sessions did: read for the cards that left a column of it in the window, no other
            wanted = [set(states) for _, states in asked]
            for i, (c, journal, held) in enumerate(read):
                if any(st.passages(phases[i], states, now) for states in wanted):
                    phases[i] = self._worked(c, journal, held, cycles, now)
        states = [x for x in cycles.cards.states if not x.end]
        limits = dict(cycles.cards.targets.stay)
        rows = st.stays(phases, [x.id for x in states], limits, now)
        label = {x.id: x.label for x in states}
        name = self._board_names([board]).get(board, board)
        stock = {col: sum(standing[s] for s in held) for col, held in asked}
        places = self._places(board, asked)
        return BoardStays(
            board=board,
            board_name=name,
            since=since,
            until=now,
            states=[StateStays.of(r, label[r.state]) for r in rows],
            drains=[ColumnDrain.of(x) for x in st.drains(phases, asked, stock, now, places)],
        )

    def _worked(
        self, c: CardEntry, journal: Sequence[Entry], held: Mapping[int, Artifact], cycles: Cycles | None, now: str
    ) -> builtins.list[st.Span]:
        """`c`'s phases as the stays read them, with the time its sessions were active in each (`Split.active`): its timeline told with
        its runs and jobs, which the lock released lets `_work` read."""
        nodes, jobs = self._work(self._reach(c.id).sessions)
        t = tl.timeline(
            journal,
            self._runs(nodes, {}),
            self._awaits(c, journal, held, cycles),
            jobs=jobs,
            end=c.archived_at or now,
            live=c.archived_at is None,
        )
        return [st.Span(p.state, p.start, p.end, p.split.net, p.split.wait, p.split.active) for p in t.phases]

    def _places(self, board: str, columns: Sequence[tuple[str, Sequence[str]]]) -> dict[str, int]:
        """Where cards work at once in each column, at most (0: no limit): the capacity of its state, or the sum of its states', none
        when one has no limit; and the board's, whichever is the least."""
        by_state, whole = self._boards.state_capacity(board), self._boards.capacity(board)
        out = {}
        for column, states in columns:
            caps = [by_state.get(s, 0) for s in states]
            own = 0 if 0 in caps else sum(caps)
            out[column] = min(x for x in (own, whole) if x) if own or whole else 0
        return out

    def _missed(self, cards: Sequence[CardEntry], cycles: Cycles | None) -> dict[int, builtins.list[str]]:
        """What the pass judged over their targets, by card (`d.missed`), from the ledger alone; none on a board without targets. Under the lock."""
        if cycles is None or not cycles.cards.targets:
            return {}
        told = {kind: self._store.told(kind, (c.id for c in cards)) for kind in d.TARGET_PROOF.values()}
        return {c.id: d.missed(c, {k: t[c.id] for k, t in told.items() if c.id in t}) for c in cards}

    def _split_members(self, c: CardEntry) -> tuple[CardEntry, builtins.list[CardEntry]] | None:
        """The split `c` belongs to, as its parent card or as a sub-card (ADR 0069): the parent card and her sub-cards not archived, in
        order, from the ledger alone; None for a card in none, or whose parent card is on no board (a sub-card is born on its parent's
        board)."""
        with self._lock:
            mother = self._store.card(c.parent) if c.parent else c
            ids = self._store.sub_cards(mother.id) if mother else []
            found = self._store.listed(board=mother.board, ids=ids)[::-1] if ids and mother and mother.board else []  # not archived
        return (mother, found) if mother is not None and ids and mother.board else None

    @staticmethod
    def _split_view(
        mother: CardEntry, members: Sequence[CardEntry], activity: Mapping[int, CardActivity], cycles: Cycles
    ) -> CardSplit:
        """The split of `mother` and her `members` (not archived, in order), each as `activity` says, counted."""
        cards = [
            SubCardView(
                id=x.id,
                title=x.title,
                state=x.state,
                column=next((col.id for col in cycles.columns if x.state in col.states), ""),
                outcome=cycles.cards.outcome(x.state),
                word=activity[x.id].word,
            )
            for x in members
        ]
        done, total, waiting = d.split_counts((x.outcome, x.word) for x in cards)
        return CardSplit(parent=mother.id, title=mother.title, cards=cards, done=done, total=total, waiting=waiting)

    def diff(self, key: str) -> CardDiff:
        """What the card's branch changed, and nothing else: no branch, no diff. Read apart from `get`: it asks `git`, with the lock released."""
        with self._lock:
            c = self._need(key)
            journal, held = self._journal(c.id)
        wants, changes = self._branch(c, journal, held)
        branch, files = changes.branch, changes.files
        where = {
            f"{w.prefix}/{f.path}" if w.prefix else f.path: w.repository for w, r in zip(wants, changes.reads, strict=True) for f in r.files
        }
        with self._lock:
            reviewed = j.reviews(journal, files, self._names(e.actor for e in journal))
        return CardDiff(
            card=c.id,
            branch=branch,
            files=[
                CardChange.model_validate(
                    {**vars(f), "comments": reviewed[f.path], "repository": where[f.path], "nature": ms.nature_of(f.path)}
                )
                for f in files
            ],
            sources=[bs.said(w, read, copied) for w, read, copied in zip(wants, changes.reads, changes.copied, strict=True)],
        )

    def artifact(self, key: str, n: str) -> ArtifactFile:
        """Where the file of the artifact at line `n` of the card's journal is kept, and the name it was deposited with."""
        with self._lock:
            c = self._need(key)
            a = self._held(c.id).get(int(n)) if n.isdigit() else None
        if a is None:
            raise not_found("ARTIFACT", f"carte {c.id} : pas d'artefact {n!r}")
        if a.pruned:
            raise not_found("ARTIFACT", f"carte {c.id} : le fichier de l'artefact {n} a été retiré par l'élagage")
        if not a.deposit.file:
            raise not_found("ARTIFACT", f"carte {c.id} : l'artefact {n} est un lien, pas un fichier")
        path = self._artifacts.path(f"card:{c.id}", a)
        if not path.is_file():
            raise not_found("ARTIFACT", f"carte {c.id} : le fichier de l'artefact {n} n'est plus là ({path})")
        return ArtifactFile(path=str(path), name=a.name, form=self._form(c, a.deposit.type))

    def tree(self, key: str) -> Tree:
        """The card's tree: its handler's family, with the sessions of its delegations drawn under the current session of the
        assignment that owns each (a delegation is owned by an assignment, in no session's tree). A read of the ledger alone."""
        with self._lock:
            c = self._need(key)
        owner = f"card:{c.id}"
        reach = self._agents.reach([owner], MAX_DELEGATION_DEPTH)[owner]
        handler = reach.current()
        if handler is None:
            raise not_found("NO_HANDLER", f"carte {c.id} : la carte n'a pas de handler")
        current = {a.key: a.current.id for a in reach.assignments if a.current is not None}
        under = {s.id: current[a.parent] for a in reach.assignments if a.depth and a.parent in current for s in a.sessions}
        return self._sessions.tree(handler.id, under=under)

    def deposited(self, key: str, type: str) -> Deposited:
        """The last version of the type `type` as it was deposited: the text of each of its files (a capture: where it is kept). A link has
        no last version: each of its addresses is one, and all of them are given, a line each (`versions`). The rows are read under the lock, the files with it released. Nothing deposited, or a file gone (pruned, removed
        by hand), is not found."""
        with self._lock:
            c = self._need(key)
            journal, held = self._journal(c.id)
            words = self._words([c]).get((c.board, c.type), Words())
        found = versions([a for a in held.values() if a.deposit.type == type], j.seals(journal, words)).get(type, [])
        if not found:
            raise not_found("ARTIFACT", f"carte {c.id} : rien n'est déposé sous le type {type!r}")
        form = self._form(c, type)
        files = []
        for a in [v.artifacts[-1] for v in found] if form == "link" else found[-1].artifacts:
            if not a.deposit.file:
                files.append(DepositedFile(name=a.name, url=a.deposit.url))
                continue
            path = self._artifacts.path(f"card:{c.id}", a)
            if a.pruned or not path.is_file():
                raise not_found("ARTIFACT", f"carte {c.id} : le fichier {a.name} n'est plus là (élagué ou retiré)")
            if form == "captures":
                files.append(DepositedFile(name=a.name, path=str(path)))
                continue
            try:
                files.append(DepositedFile(name=a.name, text=path.read_text(encoding="utf-8")))
            except UnicodeDecodeError:
                files.append(DepositedFile(name=a.name, path=str(path)))  # not text: where it is kept
            except OSError as e:
                raise not_found("ARTIFACT", f"carte {c.id} : le fichier {a.name} ne se lit pas ({e.strerror})") from None
        return Deposited(card=c.id, type=type, label=words.artifacts.get(type, type), form=form, version=len(found), files=files)

    def _form(self, c: CardEntry, artifact: str) -> str:
        """The form of an artifact's type on the card's board; a file when the board no longer declares it."""
        try:
            return self._cycle_for(c.board).cards.artifact(Facts(type=c.type), artifact).form if c.board else "file"
        except DomainError:
            return "file"

    def list(
        self,
        *,
        board: str = "",
        state: str = "",
        query: str = "",
        archived: bool | None = False,
        ids: Sequence[int] | None = None,
        agent: str = "",
        asked_from: str = "",
        open: bool = False,
        limit: int = 0,
        offset: int = 0,
        activity: bool = False,
    ) -> CardListing:
        """The cards, newest first, narrowed by what is given (`query`: a text searched in the title and the brief; `archived`: by
        default the cards not archived, True the archived ones, None all; `ids`: only these numbers, none named is none; `agent`: only the cards that agent serves on the `board`, what `served`
        counts, which asks for a board; `asked_from`: only the requests asked from that place, a key (ADR 0101), refused (ORIGIN) when its form is wrong;
        `open`: only the cards neither archived nor at an end state of their board, what `_is_open` says; it reads every matching card before it paginates). A page:
        `limit` cards (0: all) after `offset` skipped; `total` says how many match, whatever the page. With `activity`, what each card
        of the page is doing (`CardListing.activity`), read as its board reads it (`on_board`); an archived card, one without a board
        or whose board no longer reads has none."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des cartes, pas {limit}, {offset}")
        if agent and not board:
            raise invalid("BOARD", "--agent demande un board : ce qu'un agent sert se compte board par board")
        if asked_from:
            d.asked_from(asked_from)
        ids = self._only(board, ids, agent)
        by: Literal["newest", "entered"] = "newest"
        label = ""
        if board and state:  # a state's list follows its order, as its column does (newest if its board does not read)
            try:
                cycles = self._cycle_for(board)
                by = cycles.cards.sort(state).by
                label = next((s.label for s in cycles.cards.states if s.id == state), state)
            except DomainError:
                pass
        with self._lock:
            if open:  # the end states are the boards', so the page is cut here, after the cards that are open are known
                every = self._store.listed(board=board, state=state, query=query, archived=False, ids=ids, asked_from=asked_from, by=by)
                every = [c for c in every if self._is_open(c)]
                total, found = len(every), every[offset : offset + limit if limit else None]
            else:
                found = self._store.listed(
                    board=board,
                    state=state,
                    query=query,
                    archived=archived,
                    ids=ids,
                    asked_from=asked_from,
                    limit=limit,
                    offset=offset,
                    by=by,
                )
                total = self._store.counted(board=board, state=state, query=query, archived=archived, ids=ids, asked_from=asked_from)
            names, boards = self._names(c.requester for c in found), self._board_names([*(c.board for c in found), board])
        learned, asked = self._learned(found), self._asked(found)
        shown = CardListing(cards=[self._card(c, names, boards, learned, asked) for c in found], total=total)
        if board:
            shown.board_name, shown.state_label = boards[board], label
        if activity:
            shown.activity = self._activities(found)
        return shown

    def search(self, text: str, limit: int = 8) -> FoundCards:
        """The cards that match `text` (a number, `99` or `#99`, words of the title or the brief; case and accents ignored), every
        board, the archived ones last, `limit` of them (1 to 50; the best first: `CardStore.search`). No text: the latest cards not
        archived. The ledger alone, one query: no activity, no count, no journal."""
        if not 1 <= limit <= 50:
            raise invalid("PAGE", f"une recherche rend de 1 à 50 cartes, pas {limit}")
        with self._lock:
            found = self._store.search(text, limit)
            boards = self._board_names(c.board for c in found)
            words = self._words(found)
        return FoundCards(
            cards=[
                FoundCard(
                    id=c.id,
                    title=c.title,
                    board=c.board,
                    board_name=boards.get(c.board) or c.board,
                    state=c.state,
                    state_label=words.get((c.board, c.type), Words()).states.get(c.state, c.state),
                    archived=c.archived_at is not None,
                )
                for c in found
            ]
        )

    def _activities(self, found: Sequence[CardEntry]) -> dict[int, CardActivity]:
        """What each of `found` is doing, by number: the board's reading of its cards, one per board."""
        by_board: dict[str, list[int]] = {}
        for c in found:
            if c.board and not c.archived_at:
                by_board.setdefault(c.board, []).append(c.id)
        doing: dict[int, CardActivity] = {}
        for board, ids in by_board.items():
            try:
                on = self.on_board(board, only=ids)
            except DomainError:
                continue
            doing |= {p.card.id: p.activity for p in [*(p for col in on.columns for s in col.states for p in s.cards), *on.strays]}
        return doing

    def armable(self, board: str, group: str = "", fresh: bool = False) -> ArmableIssues:
        """The issues of one of the board's groups ("" its first), read on GitHub now with the lock released (`_issues`: a read
        of its own, never polled), each with the card not archived armed from it."""
        source, issues = self._issues(board, group, fresh)
        found = [IssueView.of(source.repository, i) for i in issues]
        with self._lock:
            armed = self._store.armed(i.ref for i in found)
        return ArmableIssues(
            board=source.board,
            group=source.group,
            repository=source.repository,
            statuses=d.statuses(issues),
            issues=[ArmableIssue(issue=i, card=armed.get(i.ref)) for i in found],
        )

    def _only(self, board: str, ids: Sequence[int] | None, agent: str) -> Sequence[int] | None:
        """`ids` narrowed to the cards `agent` serves on the board (the same `served` as its count); `ids` itself when no agent is named."""
        if not agent:
            return ids
        mine = self.served(board).get(agent, ([], False))[0]
        return mine if ids is None else [i for i in mine if i in set(ids)]

    def on_board(self, board: str, query: str = "", only: Sequence[int] | None = None, agent: str = "") -> CardsOnBoard:
        """A board's cards not archived (all those in progress, and the first `ENDED_SHOWN` of each end state in its order, which `total` counts; `only` names the cards wanted, those of the board among them, none cut), placed in its columns at their state, each with the states it may be moved to
        and why its board refuses the others (`moves`, asked for each card on what its journal holds) and the decisions it awaits
        (`awaited`); those off their type's path (a state it does not go through, or the board does not declare) or off their type
        are `strays`, which the board's steward puts back. Its board's cycles are asked once (`cycle_for`), from
        the ledger alone: the console polls it. `query` keeps only the cards whose title, brief or number it matches (`total` counts them);
        `agent`, only the cards that agent serves (`only` narrowed to what `served` says, before the query and the count)."""
        return self._reading(board, query, only, agent, receipts=True)

    def _reading(
        self, board: str, query: str = "", only: Sequence[int] | None = None, agent: str = "", live: bool = False, receipts: bool = False
    ) -> CardsOnBoard:
        """`on_board`; `live`, its cards at an end left out, unplaced: what waits and what awaits the Director, which they never do (their
        activity is `done`), read among the cards in progress without placing the ended ones, which only grow."""
        named = only is not None  # the caller's own list is never cut: the agent's filter fills `only` below, which does not make it a list
        only = self._only(board, only, agent)
        cycles = self._cycle_for(board)  # the ledger's, read once: what the board's page polls reads no file
        ended = [s.id for s in cycles.cards.states if cycles.cards.outcome(s.id)]
        totals: dict[str, int] = {}
        with self._lock:
            found = self._store.listed(board=board, query=query, ids=only, outside=ended)  # the cards in progress, all of them
            if not live:
                for state in ended:  # the first of each end state's order (all of them when the caller names the cards), and its count
                    cut = 0 if named else self.ENDED_SHOWN
                    found += self._store.listed(board=board, state=state, query=query, ids=only, limit=cut, by=cycles.cards.sort(state).by)
                    totals[state] = self._store.counted(board=board, state=state, query=query, ids=only)
            total = self._store.counted(board=board, query=query, ids=only)
            open_cards = self._store.open_count(board, ended)
        drawn = self._splits_to_draw(board, cycles, found, ended if not live else [], query, only)
        everyone = None if query or only is not None else [c for c in found if c.state not in ended]  # the board's line, when none is cut
        read = self._read_activity(board, cycles, [*found, *drawn.beyond], whole=True, population=everyone)  # once, a split drawn or not
        placed, facts, turns, lines = self._placed(board, cycles, found, read, receipts), read.facts, read.turns, read.lines
        assert turns is not None and lines is not None  # asked whole
        splits, together, mothers = self._drawn_splits(cycles, drawn, read, facts)
        at: dict[str, list[PlacedCard]] = {}
        for c in found:
            if cycles.cards.on_path(facts[c.id]) and c.id not in together and c.id not in mothers:
                at.setdefault(c.state, []).append(placed[c.id])
        for state, cards in at.items():  # each state's own order (card 84); none declared: the highest number first
            cards.sort(key=partial(_ranked, cycles.cards.sort(state)))
        grouped_at = Counter(state for state, _ in together.values())
        parents = sorted({p for _, p in together.values()} | set(mothers))
        shown_ids = {c.id for c in found}
        states = {s.id: s for s in cycles.cards.states}
        columns = [
            CardColumn(
                id=col.id,
                label=col.label,
                drain=col.drain,
                states=[
                    CardsAtState(
                        state=s,
                        label=states[s].label,
                        start=states[s].start,
                        fold=states[s].fold,
                        cards=at.get(s, []),
                        grouped=grouped_at[s],
                        end=states[s].end,
                        total=totals[s] if s in totals else len(at.get(s, [])) + grouped_at[s],
                    )
                    for s in col.states
                ],
                count=sum(totals[s] if s in totals else len(at.get(s, [])) + grouped_at[s] for s in col.states)
                + sum(1 for m, s in mothers.items() if m in shown_ids and s in col.states),
                groups=_groups(col.states, parents, together, mothers, placed),
            )
            for col in cycles.columns
        ]
        strays = [placed[c.id] for c in found if not cycles.cards.on_path(facts[c.id])]
        shown = TurnsView(capacity=turns.capacity, active=list(turns.active), queue=list(turns.queue), paused=turns.paused)
        in_line = {
            s: StateLineView(capacity=x.capacity, placed=list(x.placed), queue=list(x.queue), paused=x.paused) for s, x in lines.items()
        }
        return CardsOnBoard(
            board=board, columns=columns, strays=strays, splits=splits, total=total, open=open_cards, turns=shown, state_lines=in_line
        )

    def _splits_to_draw(
        self,
        board: str,
        cycles: Cycles,
        found: Sequence[CardEntry],
        ended: Sequence[str] = (),
        query: str = "",
        only: Sequence[int] | None = None,
    ) -> _Drawn:
        """The splits the board draws among `found` (`d.split_drawn`), counted on all their sub-cards, whatever was searched or capped: the
        sub-cards by parent card, the parent cards, which of them are `shown`, and the cards of those splits that `found` does not hold
        (`beyond`: the mothers and their sub-cards), from the ledger alone. Nothing is asked of the cards outside `found` unless a split is
        drawn: a board with no split is read as it always was."""
        with self._lock:
            members = self._store.sub_cards_of(board)
            mothers = {p: m for p in {c.parent for c in members} if (m := self._store.card(p)) is not None}
        by_parent: dict[int, builtins.list[CardEntry]] = {}
        for c in members:
            by_parent.setdefault(c.parent, []).append(c)
        read = {c.id for c in found}
        passing = set(read)  # the sub-cards that pass the search and the agent: those read, and the ones at an end the page cut
        cut = [c.id for c in members if c.state in ended and c.id not in read]
        if cut and query == "" and only is None:
            passing.update(cut)
        elif cut:
            with self._lock:
                passing.update(
                    c.id for c in self._store.listed(board=board, query=query, ids=cut if only is None else set(cut) & set(only))
                )
        shown = [
            p
            for p, ms in sorted(by_parent.items())
            if p in mothers
            and d.split_drawn(mothers[p].archived_at is None and not cycles.cards.outcome(mothers[p].state), [m.id for m in ms], passing)
        ]
        beyond = [c for p in shown for c in (mothers[p], *by_parent[p]) if c.id not in read]
        return _Drawn(shown, mothers, by_parent, beyond)

    def _drawn_splits(
        self, cycles: Cycles, drawn: _Drawn, read: _ActivityRead, facts: Mapping[int, Facts]
    ) -> tuple[builtins.list[CardSplit], dict[int, tuple[str, int]], dict[int, str]]:
        """The splits `drawn` draws, as `read` has its cards: the sub-cards grouped (`d.grouped`), every one of them, by number: where each
        stands (its state) and her parent card's number; and the parent cards of those splits that stand on their path, by number, with
        their state: they open their group, in their column."""
        column_of = {s: col.id for col in cycles.columns for s in col.states}
        together: dict[int, tuple[str, int]] = {}
        standing: dict[int, str] = {}
        splits = []
        for p in drawn.shown:
            mother, members = drawn.mothers[p], drawn.by_parent[p]
            on_path = [m for m in members if d.grouped(cycles.cards.on_path(facts[m.id]), bool(cycles.cards.outcome(m.state)))]
            together.update({m.id: (m.state, p) for m in on_path})
            here = {column_of[m.state] for m in on_path}
            if cycles.cards.on_path(facts[p]) and mother.state in column_of:
                here.add(column_of[mother.state])
                standing[p] = mother.state
            split = self._split_view(mother, members, read.activity, cycles)
            splits.append(split.model_copy(update={"columns": [col.id for col in cycles.columns if col.id in here]}))
        return splits, together, standing

    def _read_activity(
        self,
        board: str,
        cycles: Cycles | None,
        cards: Sequence[CardEntry],
        *,
        whole: bool = False,
        population: Sequence[CardEntry] | None = None,
    ) -> _ActivityRead:
        """What each of `cards` is doing, the one reading of activity (card 234): the ledger, the line and Agent are read here and nowhere
        else, for the cards of one `board` (`cycles`: its cycles, None for a card on no board, which has no line, no watch and no missed
        figure). The line is counted on the board's population, the cards neither archived nor at an end and those of `cards` not
        archived, so that a card says the same rank whatever `cards` holds; an archived card holds no place and waits for none. The
        rest of the line (the population but `cards`) has its work read only when it counts: for the board's header (`whole`), or when a
        card waits a place that a capacity or a pause may refuse. A card that works reads no line. `population`: the cards neither archived
        nor at an end, when the caller holds all of them already (a board read whole): they are not read twice."""
        cards = [*{c.id: c for c in cards}.values()]
        rules = cycles if cycles is not None else Cycles.none()
        owners = [d.owner(c.id) for c in cards]
        ends = [s.id for s in rules.cards.states if s.end]
        with self._lock:
            weighed = self._journals.of_each(owners, (*j.WEIGHED, j.PROTOTYPE_ANSWER, *rules.cards.weighed))
            held = self._artifacts.of_each(owners)
            said = self._journals.last(owners, ("progress",))
            kids = self._store.sub_states(c.id for c in cards)
            told = self._store.told("watch", (c.id for c in cards))
            staged = self._store.told("stage", (c.id for c in cards))
            missed = self._missed(cards, cycles)
            kept = self._store.watched(board) if cycles is not None else {}
            off = self._store.off(board) if cycles is not None else {}
            line = {c.id: c for c in cards if c.archived_at is None}
            if cycles is not None:
                everyone = population if population is not None else self._store.listed(board=board, outside=ends)
                line |= {c.id: c for c in everyone if c.id not in line}
            aside = self._store.paused([*line, *(c.id for c in cards)])
        facts = {c.id: self._facts(c, weighed[d.owner(c.id)], held[d.owner(c.id)], kids.get(c.id, ()), rules) for c in cards}
        awaited = {c.id: rules.cards.awaited(facts[c.id]) if cycles is not None and c.archived_at is None else [] for c in cards}
        asked = {c.id: rules.cards.waiting(facts[c.id]) if cycles is not None and c.archived_at is None else [] for c in cards}
        reach = self._agents.reach(owners, MAX_DELEGATION_DEPTH)  # the sessions given by hand, its assignments', its delegations'
        delegated = {o: x.below() for o, x in reach.items()}  # in no session's tree
        owned = {o: sorted([*reach[o].direct, *reach[o].sessions], key=lambda s: s.started_at, reverse=True) for o in owners}
        known = {s.id: c.id for c in cards for s in [*owned[d.owner(c.id)], *delegated[d.owner(c.id)]]}
        jobs = self._jobs(known)  # the queue, read with the lock released
        agent_names = self._agents.agent_names({s.role for o in owners for s in [*owned[o], *delegated[o]] if s.role})  # once
        costs = self._costs(cards, {c.id: self._own_cost(owned[d.owner(c.id)], delegated[d.owner(c.id)]) for c in cards})
        turns, lines, turn, paused = self._line(board, cycles, cards, [*line.values()], reach, aside, whole)
        spoke = self._spoke(cards, facts, rules) if rules.cards.watched else {}
        now = self._clock()
        doing = {
            c.id: self._activity(
                c,
                weighed[d.owner(c.id)],
                held[d.owner(c.id)],
                facts[c.id],
                owned[d.owner(c.id)],
                reach[d.owner(c.id)].current(),
                cycles,
                rules.cards.type_of(facts[c.id]) if cycles is not None else None,
                awaited[c.id],
                asked[c.id],
                said.get(d.owner(c.id)),
                now,
                turn.get(c.id, 0),
                paused.get(c.id, False),
                spoke.get(c.id, ""),
                aside.get(c.id),
                delegated[d.owner(c.id)],
                kept.get(c.id, ""),
                told.get(c.id),
                jobs.get(c.id, ()),
                self._handed(c, staged.get(c.id), off),
                costs[c.id],
                missed.get(c.id, ()),
                _agent_of(reach[d.owner(c.id)].assignment()),
                agent_names,
            )
            for c in cards
        }
        return _ActivityRead(doing, facts, weighed, awaited, asked, spoke, lines if whole else None, turns if whole else None)

    def _line(
        self,
        board: str,
        cycles: Cycles | None,
        cards: Sequence[CardEntry],
        population: Sequence[CardEntry],
        reach: Mapping[str, Any],
        aside: Mapping[int, tuple[str, str]],
        whole: bool,
    ) -> tuple[d.Turns | None, dict[str, d.StateLine] | None, dict[int, int], dict[int, bool]]:
        """The board's turns and the lines of its states, counted on its `population`, and where each of `cards` stands in them: its rank
        (the board's queue, else its state's line) and whether its state's pause holds it. `reach` has the work of `cards`; the rest of
        the population is read, once, only when `whole` or when a card waits a place and the board limits or halts them."""
        if cycles is None:
            return None, {}, {}, {}
        live = {c.id for c in cards if c.archived_at is None}

        def counted(group: Sequence[CardEntry], reached: Mapping[str, Any], capacity: int = 0, halted: bool = False) -> d.Turns:
            return self._pass.turns(capacity, halted, cycles, group, reached, aside, {o: x.below() for o, x in reached.items()})

        turns = counted([c for c in population if c.id in live], reach)  # who waits does not depend on the capacity
        if whole or turns.waiting:  # a card that works reads neither the capacity nor the rest of the line
            capacity, halted = self._boards.capacity(board), self._boards.paused(board)
            group = [c for c in population if c.id in live]
            rest = [c for c in population if c.id not in live]
            if rest and (whole or capacity or halted):
                reach = {**reach, **self._agents.reach([d.owner(c.id) for c in rest], MAX_DELEGATION_DEPTH)}
                group = list(population)
            turns = counted(group, reach, capacity, halted)
        turn = {c.id: turns.rank(c.id) for c in cards if c.id in live}
        paused: dict[int, bool] = {}
        if not whole and all(turn.values()):  # each waits for the board's place: no line of a state to read
            return turns, None, turn, paused
        capacities, pauses = self._boards.state_capacity(board), self._boards.state_pause(board)
        resumed = self._pass.resumptions([c for c in population if c.state in capacities or c.state in pauses])
        lines = self._pass.lines(capacities, pauses, population, aside, resumed)
        for c in cards:
            if c.id in live and not turn[c.id] and c.id not in aside and c.state in lines:
                turn[c.id] = lines[c.state].rank(c.id)
                paused[c.id] = lines[c.state].paused and bool(turn[c.id])
        return turns, lines, turn, paused

    def _placed(
        self, board: str, cycles: Cycles, found: Sequence[CardEntry], read: _ActivityRead, receipts: bool = False
    ) -> dict[int, PlacedCard]:
        """`found`, cards of the board, each placed with what it is doing now (its activity, `read`'s: the one reading of it), what it
        awaits and where it may go, read from the ledger alone. `receipts`: also where the answers told to whoever asked stand
        (`_receipts`), which reads the agents and the sessions."""
        with self._lock:
            titles = self._journals.last([d.owner(c.id) for c in found], j.TITLED)
        now = self._clock()
        asking = {w.id for c in found for w in _for_the_director(read.asked[c.id])}
        names = self._names(  # the requesters' and the authors of the questions: one read
            [*(c.requester for c in found), *(e.actor for c in found for e in read.weighed[d.owner(c.id)] if e.id in asking)]
        )
        answered = self._receipts(board, cycles, found, read.weighed, now) if receipts else {}
        boards, learned, where = self._board_names([board]), self._learned(found), self._asked(found)
        return {
            c.id: PlacedCard(
                card=self._card(c, names, boards, learned, where),
                title_provisional=j.provisional(titles.get(d.owner(c.id))),
                activity=read.activity[c.id],
                awaited=read.awaited[c.id],
                waiting=j.waiting(_for_the_director(read.asked[c.id]), read.weighed[d.owner(c.id)], names),
                answered=answered.get(c.id, []),
                outcome=cycles.cards.outcome(c.state),
            )
            for c in found
        }

    def _receipts(
        self, board: str, cycles: Cycles, found: Sequence[CardEntry], weighed: Mapping[str, Sequence[Entry]], now: str
    ) -> dict[int, builtins.list[AnswerReceipt]]:
        """Where the answers told to whoever asked stand (`model.receipt`), for the cards in progress among `found` that hold one (a line
        of their journal keeping its decision, `for`): the recipient is the holder of the author's post now (`_holder`), the receipt
        read from its sessions' runs and its lines on the card. The ones whose time is over (`until`) are left out. Locks released."""
        lines = {
            c.id: [e for e in weighed[f"card:{c.id}"] if e.data.get("for") and e.id is not None]
            for c in found
            if not cycles.cards.outcome(c.state)
        }
        lines = {c: given for c, given in lines.items() if given}
        if not lines:
            return {}
        cache: dict[str, builtins.list[AssignmentView]] = {}
        held = {k: self._holder(k, board, cache) for k in {e.data["for"] for given in lines.values() for e in given}}
        sessions = sorted({s for s in held.values() if s})
        states, ran = self._sessions.states(sessions), self._sessions.runs_of(sessions)
        names = self._names([Caller("session", s) for s in sessions])
        out: dict[int, builtins.list[AnswerReceipt]] = {}
        for card, given in lines.items():
            for e in given:
                sid = held[e.data["for"]]
                if not sid or sid not in states:
                    continue
                who = Caller("session", sid)
                read = min((at for s, _, at, _ in ran.get(sid, []) if s == sid and at >= e.at), default="")
                after, _ = self._journals.lines(owners=[d.owner(card)], actor=who, after=e.id or 0, limit=1)
                r = d.receipt(e.at, read, after[0].at if after else "", states[sid].live)
                if r.until and r.until <= now:
                    continue
                out.setdefault(card, []).append(
                    AnswerReceipt(
                        line=e.id or 0,
                        to=j.answered(e),
                        recipient=sid,
                        recipient_name=shown(who, names),
                        step=r.step,
                        at=e.at,
                        read_at=read,
                        resumed_at=after[0].at if after else "",
                        said=clipped_title(after[0].text, 200) if after else "",
                        lost_at=r.lost_at,
                        until=r.until,
                    )
                )
        return out

    def _holder(self, key: str, board: str, cache: dict[str, builtins.list[AssignmentView]]) -> str:
        """The session an answer told by the assignment `key` reaches now: the current one of the live assignment of the same post (same
        owner, `post_of(thread)`: the rule of `relief_rank`; an agent that holds none, the same name), the newest when none is live;
        empty when there is none. `cache`: the assignments of each owner read, by owner."""
        owner = f"board:{board}"
        if owner not in cache:
            cache[owner] = self._agents.owned_by([owner])[owner].assignments
        me = next((a for a in cache[owner] if a.key == key), None)
        if me is None:
            try:
                me = self._agents.get(key, named=False).assignment
            except DomainError:
                return ""
            if me.owner not in cache:
                cache[me.owner] = self._agents.owned_by([me.owner])[me.owner].assignments
        post = post_of(me.thread)
        same = [a for a in cache[me.owner] if (post_of(a.thread) == post if post else a.name == me.name)]
        best = min(same or [me], key=lambda a: (a.archived, -a.id))
        return best.current.id if best.current else ""

    def _jobs(self, known: Mapping[str, int]) -> dict[int, builtins.list[Job]]:
        """The live jobs of the queue by the card they belong to, read once, with the lock released (the queue has its own reads and
        processes). `known`: the sessions this read has, by id, with their card; any other session id is placed by its home (the card
        a sub-session works for), once per read. The Director, an engine entry, another brick's party (`kind:ref`) and a session the ledger
        does not know belong to no card."""
        homes: dict[str, int] = dict(known)
        by_card: dict[int, builtins.list[Job]] = {}
        for job in self._jobs_of():
            if job.owner not in homes:
                homes[job.owner] = self._card_of(job.owner)
            if homes[job.owner]:
                by_card.setdefault(homes[job.owner], []).append(job)
        return by_card

    def _card_of(self, owner: str) -> int:
        if ":" in owner or owner in ("director", "external"):
            return 0
        try:
            return self._home(owner, named=False)[0].card
        except DomainError:
            return 0

    def _unfinished(
        self, board: str, cycles: Cycles
    ) -> tuple[builtins.list[CardEntry], dict[int, CardActivity], dict[int, str], dict[int, Facts]]:
        """The live cards of the board (not at an end), each with its activity, and when each last said where it is: read for them alone,
        whatever the page of the board shows."""
        ends = [s.id for s in cycles.cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
        read = self._read_activity(board, cycles, live)  # the line is `live`: nothing more to read
        return live, {c.id: read.activity[c.id] for c in live}, read.spoke, read.facts

    def _stalled(self, board: str, cycles: Cycles) -> builtins.list[tuple[CardEntry, str, str, bool, str, str]]:
        """The cards of the board a task steward may be told of (ADR 0046), each with the stamp its signal is keyed by, the instant it is
        due (told or not) and whether it is silent rather than stalled (D2 bis): the live ones, read for their activity alone, whatever
        the page of the board shows. A stalled card is keyed by the stamp it stands still since (`stalls_at`); a silent one, by its
        journal's last line, whoever wrote it (`silences_at`). Each also says whom the card waits for and what (`waits_for`, `waits_on`:
        empty when nothing is identified)."""
        return self._signalled(cycles, *self._unfinished(board, cycles))

    def _signalled(
        self,
        cycles: Cycles,
        live: builtins.list[CardEntry],
        activities: dict[int, CardActivity],
        spoke: dict[int, str],
        facts: dict[int, Facts],
    ) -> builtins.list[tuple[CardEntry, str, str, bool, str, str]]:
        with self._lock:
            last = {d.number(e): e.at for e in self._journals.last([d.owner(c.id) for c in live], None).values()}
        out: builtins.list[tuple[CardEntry, str, str, bool, str, str]] = []
        for c in live:
            a = activities[c.id]
            if at := cycles.cards.stalls_at(facts[c.id], a.word, a.since, spoke.get(c.id, "")):
                out.append((c, a.since, at, False, a.waits_for, a.waits_on))
            elif at := cycles.cards.silences_at(a.word, last.get(c.id, "")):
                out.append((c, last[c.id], at, True, a.waits_for, a.waits_on))
        return out

    def _spoke(self, cards: Sequence[CardEntry], facts: Mapping[int, Facts], cycles: Cycles) -> dict[int, str]:
        """When each card last said where it is, or wrote a line of a kind its own type declares (ADR 0046): what explains its stop."""
        by_kinds: dict[tuple[str, ...], list[int]] = {}
        for c in cards:
            by_kinds.setdefault(("progress", *cycles.cards.kinds(facts[c.id])), []).append(c.id)
        with self._lock:
            return {d.number(e): e.at for kinds, ids in by_kinds.items() for e in self._journals.last(map(d.owner, ids), kinds).values()}

    def sweep(self) -> Released:
        """The engine's pass (`Pass.run`): what waits is started, what is due is opened and told, board by board; then the servers of the
        instance are swept by the Chantier (ADR 0097), the lock released: one past its end of life is stopped, a lost one cleaned, an
        orphan of a gateway that fell taken again. Idempotent."""
        released = self._pass.run(ARCHIVED_PER_PASS)
        self._worksite.sweep(time.time())
        return released

    def routines(self, board: str) -> Routines:
        """The routines a board declares, each where it is (`RoutineState`), in the board's order: the quota is read, so this is a read
        of its own, not the console's poll of the cards."""
        board = checked_id(board)
        rules, cycles = self._boards.rules(board), self._cycle_for(board)
        return Routines(board=board, routines=[self._pass.routine(board, r, cycles) for r in rules.routines])

    def stewards(self, board: str) -> Stewards:
        """What watches a board (card 56): each steward it declares, the guard's task stewards (`watch`) then each state's stage steward
        (`stage:<state>`, the archivist's among them), its post read without drawing, its assignments, the cards told and to tell, and
        the next due; the guard's figure besides, each card once: the stops due and not told yet (`unsaid`), and what it has to do with
        (`stopped`). Reading births no assignment and draws no agent. Only a board with a `[watch]` reads its cards' activity."""
        board = checked_id(board)
        rules, cycles = self._boards.rules(board), self._cycle_for(board)
        declared = rules.cards.stewards()
        with self._lock:
            live = self._store.listed(board=board)
            every = self._store.listed(board=board, archived=None) if any(m.state for m in declared) else live
        owned = self._agents.owned_by([f"board:{board}", *(f"card:{c.id}" for c in live)])  # the steward's and the handlers': one read
        working = d.at_work([a for o in owned.values() for a in o.assignments])
        if not declared:
            return Stewards(board=board, at_work=working)
        theirs: dict[str, builtins.list[AssignmentView]] = {}
        for a in owned[f"board:{board}"].assignments:  # the newest first
            if (post := post_of(a.thread)) is not None:
                theirs.setdefault(post, []).append(a)
        guarded = cycles.cards.watched
        unfinished, activities, spoke, facts_of = self._unfinished(board, cycles) if guarded else ([], {}, {}, {})
        candidates = self._signalled(cycles, unfinished, activities, spoke, facts_of) if guarded else []
        tries = next((m.tries for m in declared if not m.state), 0)
        asking = {c.id for c in unfinished if activities[c.id].word == "asks"}
        with self._lock:
            kept = self._store.watched(board) if guarded else {}
            watch_told = self._store.told("watch", {c.id for c in unfinished} | {c.id for c, *_ in candidates})
            stage_keys = self._store.told("stage", (c.id for c in every))
            off = self._store.off(board)
            lines = self._journals.last([d.owner(c.id) for c in unfinished if c.id in kept], ("watch",)) if kept else {}
            signals = self._journals.last([d.owner(c.id) for c in live], ("watch",)) if guarded else {}
            moves = self._journals.of_each([d.owner(c) for c in stage_keys], ("state",))
            ended = self._journals.of_each([f"board:{board}"], ("rotation",))[f"board:{board}"]  # read once: the rotations' ends
        rotations = {e.data["keeper"]: e.at for e in ended if "keeper" in e.data}  # the last wins: lines come in order
        keeping: dict[str, builtins.list[WatchedCard]] = {}
        for c in sorted((c for c in unfinished if c.id in kept), key=lambda c: c.id):
            said, line = watch_told.get(c.id, ()), lines.get(d.owner(c.id))
            keeping.setdefault(kept[c.id], []).append(
                WatchedCard(
                    id=c.id,
                    title=c.title,
                    state=c.state,
                    since=said[-1] if said else "",
                    told_at=line.at if line else "",
                    n=int(said[1]) if len(said) == 3 and said[0] == c.state_at else (1 if said else 0),
                    tries=tries,
                    asks=activities[c.id].word == "asks",
                )
            )
        current = {c.id: since for c, since, *_ in candidates}
        now = self._clock()  # what is due is judged as the pass judges it (`Pass.watch`): its instant passed
        keeps = {w.id for ws in keeping.values() for w in ws if not w.asks}  # kept, its stop not yet the Director's
        known = self._agents.agent_names({m.post.agent for m in declared})
        states = self._sessions.states(  # the session each steward plays on now, read once, the lock released
            {a.current.id for m in declared for a in theirs.get(f"stage:{m.state}" if m.state else "watch", []) if a.current}
        )
        out = []
        for m in declared:
            key = f"stage:{m.state}" if m.state else "watch"
            if m.state:
                told = [
                    (c, c.state_at, shifted(c.state_at, m.after * 60), d.stage_told(stage_keys.get(c.id), c))
                    for c in live
                    if c.state == m.state
                ]
                found = [StewardCard(card=c.id, title=c.title, since=since, at=at, told=t) for c, since, at, t in told]
            else:
                found = [
                    StewardCard(
                        card=c.id,
                        title=c.title,
                        since=since,
                        at=at,
                        told=d.stop_told(watch_told.get(c.id), since),
                        kept_by=kept.get(c.id, ""),
                    )
                    for c, since, at, *_ in candidates
                ]
            found.sort(key=lambda x: (not x.told, x.since if x.told else x.at, x.card))
            if m.state:
                handled: builtins.list[Handled] = []  # a stage steward's cards are under its reliefs
                held = self._reliefs(m, theirs.get(key, []), every, stage_keys, moves, [s.id for s in cycles.cards.states])
            else:
                held = ([], 0)
                handled = []
                for c in live:
                    if (line := signals.get(d.owner(c.id))) is None:
                        continue
                    keeper, n, stop = j.signalled(line)
                    outcome = task_outcome(stop, current.get(c.id), c.id in asking)
                    handled.append(Handled(card=c.id, title=c.title, at=line.at, outcome=outcome, keeper=keeper, n=n, since=stop))
            handled.sort(key=lambda h: (h.at, h.card), reverse=True)
            agents = theirs.get(key, [])
            due = next((x for x in found if not x.told), None)
            suspended = key in off
            unsaid = [] if m.state else sorted({x.card for x in found if not x.told and x.at <= now and x.card not in asking})
            out.append(
                StewardState(
                    id=key,
                    kind="stage" if m.state else "task",
                    state=m.state,
                    post=m.post.named(known),
                    brief=m.brief,
                    after=m.after,
                    archiving=m.archiving,
                    stalled=m.stalled,
                    pool=m.pool,
                    agents=agents,
                    status="off" if suspended else d.steward_status(agents),
                    off_since=off.get(key, ""),
                    awaits=d.awaits_director(states.get(cur.id) if (cur := next((a.current for a in agents if a.current), None)) else None),
                    in_charge=sum(x.told for x in found),
                    cost_usd=round(sum(a.cost_usd for a in agents), 4),
                    held=sum(not x.told for x in found) if suspended else 0,
                    keepers=self._keepers(agents, keeping if not m.state else {}, rotations if not m.state else {}),
                    cards=found,
                    unsaid=unsaid,
                    stopped=0 if m.state else len(keeps | set(unsaid)),
                    next_card=due.card if due else 0,
                    next_at=due.at if due else "",
                    handled=handled[:HANDLED],
                    reliefs=held[0] if m.state else [],
                    reliefs_out=held[1] if m.state else 0,
                )
            )
        return Stewards(board=board, stewards=out, at_work=working)

    def _reliefs(
        self,
        m: Any,
        agents: Sequence[AssignmentView],
        cards: Sequence[CardEntry],
        keys: Mapping[int, tuple[str, ...]],
        moves: Mapping[str, builtins.list[Entry]],
        states: Sequence[str],
    ) -> tuple[builtins.list[Relief], int]:
        """The reliefs of the stage steward `m` with their cards (`model.reliefs`), from the last `HANDLED` lines `staged` of the state
        and, for the cards told before the lines, the entries of `card_told`: the ledger alone, the lock released."""
        by_id = {c.id: c for c in cards}
        lines, _ = self._journals.lines(owners=[d.owner(c.id) for c in cards], kinds=("staged",), state=m.state, limit=HANDLED)
        notices = []
        for e in lines:
            who, _, entered, relief = j.staged(e)
            notices.append(d.Notice(int(e.owner.partition(":")[2]), e.at, who, entered, relief))
        told = {(n.card, n.entered) for n in notices}
        old = sorted(
            (
                d.Notice(c, shifted(k[1], m.after * 60), "", k[1])
                for c, k in keys.items()
                if c in by_id and len(k) == 2 and k[0] == m.state and (c, k[1]) not in told
            ),
            key=lambda n: (n.at, n.card),
        )[-HANDLED:]
        seen = {c: [(e.at, e.text) for e in moves[d.owner(c)]] for c in by_id if d.owner(c) in moves}
        shown, out = d.reliefs(agents, notices, seen, states, m.state, old)
        return [
            Relief(
                assignment=h.assignment,
                n=h.n,
                born_at=h.born_at,
                ended_at=h.ended_at,
                live=h.live,
                cards=[
                    Handled(
                        card=s.card,
                        title=by_id[s.card].title,
                        at=s.at,
                        outcome=s.outcome,
                        to=s.to,
                        way=s.way,
                        came_from=s.came_from,
                        passed_to=s.passed_to,
                    )
                    for s in h.spells
                    if s.card in by_id
                ],
            )
            for h in shown
        ], out

    def _keepers(
        self, agents: Sequence[AssignmentView], cards: Mapping[str, builtins.list[WatchedCard]], rotations: Mapping[str, str]
    ) -> builtins.list[Keeper]:
        """A line per steward of a post that has a live assignment or a card kept: the assignments of its current rotation sharing a name
        (a relief keeps its name and its rotation), by name, each with its current session, what they cost together, what it said last
        and the card it was told of last. A rotation ends with a line `rotation` (`rotations`: the last, by name): what is born before
        it is the past's. The newest assignment speaks (`agents`, newest first)."""
        by_name: dict[str, builtins.list[AssignmentView]] = {}
        for a in agents:
            if a.born_at >= rotations.get(a.name, ""):
                by_name.setdefault(a.name, []).append(a)
        out = []
        for name in sorted(by_name.keys() | cards.keys()):
            mine = by_name.get(name, [])
            if not cards.get(name) and all(a.archived for a in mine):
                continue
            current = next((a.current for a in mine if a.current is not None), None)
            told = cards.get(name, [])
            out.append(
                Keeper(
                    name=name,
                    session=current.id if current else "",
                    status=current.status if current else "",
                    cost_usd=round(sum(a.cost_usd for a in mine), 4),
                    last_said=self._agents.last_said(mine[0].key) if mine else "",
                    last_card=max(told, key=lambda x: (x.told_at, x.id)).id if told else 0,
                    cards=told,
                )
            )
        return out

    def switch_steward(self, board: str, post: str, on: bool, caller: Caller = DIRECTOR) -> Stewards:
        """A steward's post (`watch`: all the guard's task stewards, `stage:<state>`: a state's stage steward, the archivist's among them)
        switched on or off on this machine, and what watches the board as it is now (card 56): off, the pass tells it nothing, a session
        at work goes on, and what is due is told once it is back on. The board's file is not touched. Not the Director's alone (as
        `switch`), and not written to any journal."""
        board = checked_id(board)
        if post not in {m.id for m in self.stewards(board).stewards}:
            raise not_found("STEWARD", f"le board n'a pas de steward {post!r}")
        with self._lock:
            self._store.set_off(board, post, None if on else self._clock())
        return self.stewards(board)

    def relieve_steward(self, board: str, post: str, why: str, name: str = "", caller: Caller = DIRECTOR) -> Told:
        """A steward relieved by the Director (card 80, ADR 0042, D5): `post` (`watch`, `stage:<state>`), the task steward `name` (the first
        by default; a stage steward has one), passes the hand to a new one as the board's file gives it now, told the data of the cards it
        kept (`d.relief_text`) and why in the board's journal. The Director's alone, a reason required (`why`, TEXT_MAX at most). Refused
        while its post is switched off (`OFF`: switch it on first) or while it, or a session below it, works (`WORKING`); not found when
        the post is unknown or no steward of it is born."""
        self._director(caller, "relever un steward")
        board, reason = checked_id(board), why.strip()
        if not reason:
            raise invalid("WHY", "une relève se motive : dis pourquoi")
        if len(reason) > TEXT_MAX:
            raise invalid("TEXT", f"une raison de relève : {TEXT_MAX} caractères au plus")
        found = next((m for m in self.stewards(board).stewards if m.id == post), None)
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
        return self._boards.relieve(
            board, keeper.name, reason, d.relief_text(board, keeper.name, cards, self._board_names([board])[board]), caller
        )

    def run_routine(self, board: str, id: str, caller: Caller = DIRECTOR) -> CardView:
        """The routine's card opened now, written as the caller's (the Director's by default): nothing holds it back, neither its
        interval, its card in flight, the quota, the places, the switch nor the pause (a card born in the pause waits for it to end).
        The interval counts from it."""
        board = checked_id(board)
        return self._open(board, self._declared(self._boards.rules(board), id), caller)

    def switch(self, board: str, id: str, on: bool, caller: Caller = DIRECTOR) -> RoutineState:
        """The routine switched on or off on this machine: off, the pass opens none of its cards (the Director may still run it). The
        board's file is not touched: a change of interval is a decision of design, this is for stopping one for a while."""
        board = checked_id(board)
        r = self._declared(self._boards.rules(board), id)
        with self._lock:
            self._store.set_off(board, f"routine:{r.id}", None if on else self._clock())
        return self._pass.routine(board, r, self._cycle_for(board))

    def counts(self) -> CardCounts:
        """How many cards not archived each board has, by state, and how many of them await the Director: cheap, from the ledger alone
        (the console's sidebar polls it)."""
        with self._lock:
            rows = self._store.counts()
        boards: dict[str, dict[str, int]] = {}
        for board, state, n in rows:
            boards.setdefault(board, {})[state] = n
        return CardCounts(boards=boards, awaiting={b: t.total for b, t in self.awaiting().boards.items()})

    def lines(self) -> BoardLines:
        """Each working board on one line (`BoardLine`), by board id (the console orders them as it orders its boards): a post's board and the instance's own
        have none (their requests and learnings are threads of the Home). Its figures are each board's own reading of its cards in
        progress, so `awaiting` is what `awaiting` counts, plus the cards that reached a success state within `st.WEEK`. A board that no
        longer reads says why and counts nothing. Cheap, from the ledger alone: the console polls it."""
        now = self._clock()
        found = []
        for b in self._boards.working():
            if b.problem:
                found.append(BoardLine(board=b.id, board_name=b.name, problem=b.problem))
                continue
            try:
                on = self._reading(b.id, live=True)
                cycles = self._cycle_for(b.id)
            except DomainError as e:  # went unreadable between the listing and the reading
                found.append(BoardLine(board=b.id, board_name=b.name, problem=e.why))
                continue
            doing = st.count(
                [(p.activity.word, d.waits_for_the_director(p.activity.word, p.activity.failure)) for p in _every_placed(on)], b.paused
            )
            won = [s.id for s in cycles.cards.states if cycles.cards.outcome(s.id) == "success"]
            with self._lock:
                delivered = self._store.delivered_since(b.id, won, shifted(now, -st.WEEK))
            found.append(
                BoardLine(
                    board=b.id,
                    board_name=b.name,
                    awaiting=doing.awaiting,
                    running=doing.running,
                    queued=doing.queued,
                    failed=doing.failed,
                    delivered_7d=delivered,
                    paused=b.paused,
                )
            )
        return BoardLines(boards=found)

    def awaiting(self, board: str = "") -> AwaitingCards:
        """The cards not archived that wait for the Director (`d.waits_for_the_director`), on every board that has some, or on `board`
        alone: those that `asks` an answer first, then those that `awaits` a verdict, the longest wait first in each, then the cards
        whose handler's run was stopped for a tool it lacks (`failed` with its reason: no other failure), on a board that is not paused;
        and each board's tally of them (`AwaitingBoard`). Each board's own reading of its cards (`on_board`, a split's sub-cards and the
        strays among them), so what is listed, and counted by `counts`, is what the boards show. Cheap, from the ledger alone: the
        console polls it. A board gone or no longer read keeps its cards aside, as the pass does (`sweep`)."""
        if board:
            boards = [checked_id(board)]
        else:
            with self._lock:
                boards = self._store.boards()
        waits: builtins.list[AwaitingCard] = []
        answers: builtins.list[AnsweredCard] = []
        for b in boards:
            try:
                if self._boards.paused(b):
                    continue
                on = self._reading(b, live=True, receipts=True)
            except DomainError:
                continue
            waits += [
                AwaitingCard(
                    card=p.card,
                    word=p.activity.word,
                    since=p.activity.since,
                    late=p.activity.late,
                    why=p.activity.failure,
                    waiting=p.waiting,
                )
                for p in _every_placed(on)
                if d.waits_for_the_director(p.activity.word, p.activity.failure)
            ]
            answers += [AnsweredCard(card=p.card, receipt=r) for p in _every_placed(on) for r in p.answered]
        cards = sorted(waits, key=lambda a: _by_wait(a.word, a.since, a.card.id))
        by_board: dict[str, builtins.list[AwaitingCard]] = {}
        for a in cards:
            by_board.setdefault(a.card.board, []).append(a)
        answered = sorted(answers, key=lambda a: a.receipt.at, reverse=True)
        return AwaitingCards(cards=cards, boards={b: _tally(b, mine) for b, mine in by_board.items()}, answered=answered)

    def quota_queued(self) -> int:
        """How many cards not archived wait in line for the quota (ADR 0094): their handler's last run was cut by it and the card is not
        put aside (a card aside reads `paused`, not `queued`). A board paused or gone counts none. Cheap, from the ledger alone."""
        with self._lock:
            boards = self._store.boards()
        n = 0
        for b in boards:
            try:
                if self._boards.paused(b):
                    continue
                on = self._reading(b, live=True)
            except DomainError:
                continue
            n += sum(1 for p in _every_placed(on) if p.activity.quota_cut_at and p.activity.word == "queued")
        return n

    def stats(self, board: str) -> BoardStats:
        """What the board has cost and delivered (`BoardStats`): its cards, archived ones too (but those archived before they ended), and
        the runs of the sessions they own and of their sub-sessions, read as the clock says now. From the ledger alone: no file, no
        process; the console reads it when its fold opens and on a slow tick, never with the cards."""
        cycles = self._cycle_for(board)
        with self._lock:
            found = self._store.listed(board=board, archived=None)
            owners = [f"card:{c.id}" for c in found]
        reached = self._agents.session_ids(owners, MAX_DELEGATION_DEPTH)  # the ids alone: stats reads the runs, not the sessions' states
        kept: builtins.list[tuple[CardEntry, str]] = []
        runs: builtins.list[tuple[str, float]] = []
        own: dict[int, float] = {}
        roots = {c.id: reached[f"card:{c.id}"] for c in found}
        below = self._sessions.runs_of({r for ids in roots.values() for r in ids})
        for c in found:
            mine: dict[tuple[str, int], tuple[str, float]] = {}
            for root in roots[c.id]:
                mine.update({(sid, n): (at, cost) for sid, n, at, cost in below[root]})
            outcome = cycles.cards.outcome(c.state)
            if c.archived_at and not outcome:
                continue  # put aside before its end: neither delivered nor failed, nor under way
            runs.extend(mine.values())  # each run once: a parent card's cost below adds its sub-cards' to its own, never to these
            own[c.id] = sum(cost for _, cost in mine.values())
            kept.append((c, outcome))
        costs = self._costs([c for c, _ in kept], own)
        seen = [st.Seen(outcome, c.created_at, c.state_at, costs[c.id], c.type) for c, outcome in kept]
        at = self._clock()
        return BoardStats.of(board, st.tally(seen, runs, at), self._by_type(cycles, seen, at))

    @staticmethod
    def _by_type(cycles: Cycles, seen: Sequence[st.Seen], at: str) -> builtins.list[TypeStats]:
        """The types of a board that have a cost or a lead target (ADR 0078), each with its medians beside them; none without targets."""
        targets = cycles.cards.targets
        cost, lead, found = dict(targets.cost), dict(targets.lead), st.by_type(seen, at)
        rows = []
        for t in cycles.cards.types:
            if t.id in cost or t.id in lead:
                f = found.get(t.id, st.Figures(0, None, None))
                rows.append(
                    TypeStats(
                        type=t.id,
                        label=t.label,
                        cards=f.cards,
                        cost_median_usd=f.cost_median,
                        cost_target_usd=cost.get(t.id),
                        lead_median_s=f.lead_median,
                        lead_target_s=lead.get(t.id),
                    )
                )
        return rows

    def waiting(self, board: str) -> WaitingCards:
        """What waits on the board, every card in progress, not archived: what waits for the Director first (`asks`, then `awaits`,
        the longest wait first, as `awaiting` lists them; none on a paused board, `paused` says so), then what the machine holds, a card
        whose activity is `queued` or `unstarted`, each with its reason: the board's queue (`capacity`, or `paused` when the board is),
        a full or paused state's line, a gate of Session on its handler, or a start the next pass gives it. Read by `on_board`
        without a search, so the board page's search never narrows it; from the ledger alone, the console polls it."""
        on = self._reading(board, live=True)
        paused = self._boards.paused(board)
        full = set(on.turns.queue)
        theirs = [] if paused else _yours(on)
        waits: builtins.list[WaitingCard] = []
        for p in _every_placed(on):
            a = p.activity
            if a.word not in ("queued", "unstarted"):
                continue
            reason: WaitReason
            if a.paused or (p.card.id in full and on.turns.paused):
                reason = "paused"
            elif p.card.id in full:
                reason = "capacity"
            elif a.turn:
                reason = "state"
            else:
                reason = "start" if a.word == "unstarted" else "gate"
            waits.append(WaitingCard(card=p.card.id, title=p.card.title, reason=reason, rank=a.turn, since=a.since))
        held = sorted(waits, key=lambda w: (w.card not in full, w.rank if w.card in full else 0, w.since, w.card))
        director = [
            WaitingCard(card=p.card.id, title=p.card.title, reason=p.activity.word, since=p.activity.since, late=p.activity.late)  # type: ignore[arg-type]
            for p in theirs
        ]
        return WaitingCards(board=board, cards=[*director, *held], paused=paused)

    def reader(self) -> Reader:
        """What the module Journal reads this brick's lines with (ADR 0070): the owners `card:<n>` a scope reaches, and their lines as a
        person reads them. `build.py` hands it to the module."""
        return _Reader(self)

    def home(self, session: str) -> SessionHome:
        """The card, or else the board, a session belongs to: up through its owners, sub-sessions to the root, then the agent that
        played it and the agents that delegated to it, to what owns that agent or the session itself (`card:<n>`, `board:<id>`). Empty when
        it is no one's but the Director's, or of a brick Card does not read (`<kind>:<ref>`, kept and never looked into)."""
        return self._home(session)[0]

    def _home(self, session: str, named: bool = True) -> tuple[SessionHome, bool]:
        """`home`, and whether the session is a conversation of a board's (`_root`); `named` False: the board's name is not read (and a
        board that is not registered is not told), for a caller that wants the card alone."""
        owner, talk = self._root(session)
        kind, _, ref = owner.partition(":")
        with self._lock:
            c = self._store.card(int(ref)) if kind == "card" and ref.isdigit() else None
        board, name = c.board if c else ref if kind == "board" else "", ""
        if board and named:
            try:
                name = self._boards.rules(board).name
            except DomainError:  # a board not registered (yet): its steward's session belongs to nothing shown
                board = ""
        return SessionHome(card=c.id if c else 0, card_title=c.title if c else "", board=board, board_name=name), talk

    def _root(self, session: str) -> tuple[str, bool]:
        """The owner a session belongs to, climbing up through its owners (sub-sessions to the root, then the agent that played it and the
        agents that delegated to it), and whether the climb went through a read-only conversation (`AssignmentView.read_only`: a board's talk with a recruit, ADR 0079)."""
        owner, seen, talk = self._sessions.get(session).session.owner, {session}, False
        while owner not in seen:  # a session owner is its bare id; an assignment's owner is read from it; any other owner ends the climb
            seen.add(owner)
            if owner.startswith("assignment:"):
                a = self._agents.get(owner, named=False).assignment
                talk = talk or a.read_only
                owner = a.owner
            elif ":" in owner or owner in ("director", "external"):
                break
            else:
                owner = self._sessions.get(owner).session.owner
        return owner, talk

    def converse(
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
        """The Director's message to the agent `agent`, in one of their conversations (ADR 0050), the card in its context: the message
        opens with where the card is read (data and a pointer, no order: ADR 0017, A12). The Director's act alone (the agent's own refusal
        says so); NOT_FOUND when the card is none."""
        with self._lock:
            c = self._need(key)
        about = f"À propos de la carte {c.id} « {c.title} » : debussy card show --id {c.id}"
        return self._agents.converse(agent, text, caller, conversation=conversation, new=new, files=files, preface=about)

    def timeline(self, key: str) -> Timeline:
        """The card's journal told as time: its lines; the runs of the sessions it owns (its assignments' and those given it by hand),
        of the delegations below its handler and of their sub-sessions (`Sessions.tree`); and, replayed line after line, the
        decisions only the Director takes that its board then says it awaits. Its end is now, or when it was archived. From the ledger
        alone: no file, no process."""
        with self._lock:
            c = self._need(key)
        return self._told(c, self._reach(c.id).sessions)

    def cost(self, key: str) -> CardCost:
        """What the card cost and how it splits (`CardCost`): by who worked (its handler, the delegations below it one line per
        agent delegated to, the sessions given it by hand; the stewards of its board and states are not imputed to it), by model (what a
        run says each model served, else the model asked for, estimated; and by family), and by phase of its timeline (read there, not
        computed again). A parent card has a part more, its sub-cards. Parts, models and families add up to the total; the phases are its
        own work, its sub-cards' not among them. From the ledger alone: no file, no process."""
        with self._lock:
            c = self._need(key)
            kids = self._store.sub_cards(c.id)
        reach = self._reach(c.id)
        below = [self._reach(k) for k in kids]  # a parent card costs its sub-cards' work too, one level (ADR 0069)
        parts = d.interveners(reach.spends, [sum(s.cost for s in r.spends) for r in below])
        by = self._sessions.by_model([*reach.owners, *(o for r in below for o in r.owners)])
        return CardCost(
            card=c.id,
            total_usd=round(sum(p.cost for p in parts), 6),
            parts=[CostPart(part=p.part, agent=p.agent, count=p.count, cost_usd=p.cost) for p in parts],
            models=[CostModel.model_validate(m) for m in by.models],
            families=[CostFamily.model_validate(f) for f in by.families],
            phases=[CostPhase(state=p.state, label=p.label, cost_usd=p.cost_usd) for p in self._told(c, reach.sessions).phases],
        )

    def relations(self, key: str) -> CardRelations:
        """Who worked on the card, with whom, and what they said (`CardRelations`): the Director, its handler, the delegations in
        the order of their first exchange, the stewards of its board that wrote to them or were written to (named by their persona, their
        runs, states and cost those of their work on this card), and any other that wrote to them; each exchange word for word
        (the messages its sessions received, the lines of its journal its sessions signed, which go to the Director). From the ledger
        alone: no file, no process, nothing read of a session's trace."""
        with self._lock:
            c = self._need(key)
            journal, held = self._journal(c.id)
        members, stewards, ignored, words = self._parties(c, self._reach(c.id))
        found = versions(held.values(), j.seals(journal, words))  # what the card's page and its recap count by
        number = {a.place: n for vs in found.values() for n, v in enumerate(vs, 1) for a in v.artifacts}
        lines = [
            rel.Line(e.id or 0, e.at, e.actor.ref, e.kind, e.text, words.kinds.get(e.kind, ""))
            if e.kind != "artifact"
            else rel.Line(
                e.id or 0,
                e.at,
                e.actor.ref,
                e.kind,
                e.text,
                words.artifacts.get(e.data["type"], e.data["type"]),
                e.data["type"],
                number.get(e.id or 0, 1),
            )
            for e in journal
            if e.actor.kind == "session"
        ]
        return rel.relations(c.id, c.created_at, c.archived_at or self._clock(), c.archived_at is None, members, lines, ignored, stewards)

    def _parties(self, c: CardEntry, reach: _Reach) -> tuple[builtins.list[rel.Member], builtins.list[rel.Member], set[str], Words]:
        """What `relations` and `instruments` read of the parties: the card's missions with their runs, messages and persona, the stewards
        of its board that exchanged with them (`_stewards`), the sessions given by hand (`ignored`: no party's) and the board's words."""
        cycles = self._cycles(c)
        words = self._words([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
        missions = self._missions(reach)
        ignored = {s.id for s in reach.direct} | set(self._below(reach))  # given by hand: they belong to no party
        ours = ignored | {x for m in missions for x in m.sessions}  # the sessions of the card: what they sent to each other is received
        told: dict[str, builtins.list[rel.Sent]] = {}
        heard: dict[str, builtins.list[rel.Said]] = {}
        for m in missions:
            told[m.key] = [rel.Sent(x.id, x.at, x.to, x.to_name, x.text, x.preamble) for x in self._sessions.sent(list(m.sessions))]
        members = []
        for m in missions:
            runs, received = [], []
            for sid in m.sessions:
                got = self._sessions.get(sid)
                runs += [rel.Run(r.id, sid, r.n, r.status, r.started_at, r.ended_at, r.cost_usd) for r in got.runs]
                received += [
                    rel.Said(x.id, x.at, x.sender, x.sender_name, sid, x.text, x.preamble, x.run) for x in got.messages if x.id is not None
                ]
            heard[m.key] = received
            try:
                p = self._agents.persona(m.key)
            except DomainError:
                p = None
            persona, face = (p.name, p.has_face) if p else ("", False)
            members.append(replace(m, persona=persona, has_face=face, runs=runs, received=received))
        stewards = self._stewards(c, words, {x.to for ms in told.values() for x in ms}, heard)
        steward_sessions = {sid for m in stewards for sid in m.sessions}
        members = [
            replace(
                m, sent=[x for x in told[m.key] if x.to not in ours and x.to not in steward_sessions]
            )  # to a steward: it is among what it received
            for m in members
        ]
        return members, stewards, ignored, words

    def _stewards(
        self,
        c: CardEntry,
        words: Words,
        told: set[str],
        heard: Mapping[str, builtins.list[rel.Said]],
    ) -> builtins.list[rel.Member]:
        """The stewards of the card's board (a stage's, a task's, the archivist: an assignment of the board whose thread has a post) that
        exchanged with a session of the card: it wrote to one (`heard`: what the missions received) or was written to (`told`: the sessions
        they sent to). Only the sessions that did are read, `sent` once per session. What they received and sent is cut to the card's window
        (its birth to its end) for what is shown; the whole goes in `whole_*`, which decides whether a run is shared. The Board Steward and the recruits (no post) are no steward here.
        A card without a board has none."""
        if not c.board:
            return []
        owned = self._agents.owned_by([f"board:{c.board}"])[f"board:{c.board}"]
        posts = {a.key: (a, post) for a in owned.assignments if (post := post_of(a.thread)) is not None}
        spoke = {x.sender for rs in heard.values() for x in rs} | told
        sessions = [s for s in owned.sessions if s.owner in posts and s.id in spoke]
        if not sessions:
            return []
        start, end = c.created_at, c.archived_at or self._clock()
        found = []
        for key in dict.fromkeys(s.owner for s in sessions):
            a, post = posts[key]
            mine = [s for s in sessions if s.owner == key]
            runs, received, sent = [], [], []  # the whole of them; the window cuts what is shown below
            for s in mine:
                got = self._sessions.get(s.id)
                runs += [rel.Run(r.id, s.id, r.n, r.status, r.started_at, r.ended_at, r.cost_usd) for r in got.runs]
                received += [
                    rel.Said(x.id, x.at, x.sender, x.sender_name, s.id, x.text, x.preamble, x.run) for x in got.messages if x.id is not None
                ]
                sent += [rel.Sent(x.id, x.at, x.to, x.to_name, x.text, x.preamble, s.id) for x in self._sessions.sent([s.id])]
            try:
                p = self._agents.persona(key)
            except DomainError:
                p = None
            state = post.removeprefix("stage:") if post != "watch" else ""
            found.append(
                rel.Member(
                    key,
                    a.role_name or a.role,
                    a.owner,
                    a.owner_name,
                    0,
                    agent=a.role,
                    persona=p.name if p else "",
                    has_face=p.has_face if p else False,
                    archived=a.archived,
                    sessions=[s.id for s in mine],
                    runs=runs,
                    received=[x for x in received if start <= x.at <= end],
                    sent=[y for y in sent if start <= y.at <= end],
                    whole_received=received,
                    whole_sent=sent,
                    born_at=a.born_at,
                    post=post,
                    post_name=words.states.get(state, state) if state else "",
                )
            )
        return found

    def _missions(self, reach: _Reach) -> builtins.list[rel.Member]:
        """The missions of a card: its assignments, at any depth (ADR 0089), nothing else. `cost_usd` is the whole of its sessions'
        trees, a sub-session given by hand below one included (`_below`). Sorted by (depth, birth, key); no run, no message, no persona
        yet (`relations` completes them). Read apart from `_reach`, which the hot paths read."""
        found = [
            rel.Member(
                a.key, a.label, a.owner, a.owner_name, depth, agent=a.role, archived=a.archived,
                sessions=[s.id for s in mine], cost_usd=round(sum(s.tree_cost_usd for s in mine), 6),
                title=max(mine, key=lambda s: (s.started_at, s.id)).title if mine else "", born_at=a.born_at,
            )
            for depth, a, mine in reach.assigned
        ]  # fmt: skip
        names = {m.key: m.name for m in found}
        found = [replace(m, owner_name=names.get(m.owner, m.owner_name)) for m in found]
        return sorted(found, key=lambda m: (m.depth, m.born_at, m.key))

    def _below(self, reach: _Reach) -> builtins.list[str]:
        """The ids of the sub-sessions of the sessions that work for the card, read from the registry alone: sessions created by hand under one
        (a ledger of before card 131). They are no party; their cost is their session's (`tree_cost_usd`)."""
        held = {s.id for s in reach.sessions}
        found: dict[str, None] = {}
        for s in reach.sessions:
            found.update((n.id, None) for n in self._sessions.tree(s.id).sessions if n.id not in held)
        return builtins.list(found)

    def instruments(self, key: str, party: str = "") -> CardInstruments:
        """What a party used on the card (`CardInstruments`): the tools (`Bash` by command), the skills and the connectors of its
        sessions, added up. `party` is the key of an assignment of the card (`assignment:<id>`) or its name, that of any mission of the
        party it belongs to (ADR 0089), which answers under the key and the name of its oldest; empty, its handler's party. When it names
        no mission, it is looked for among the stewards of the board that exchanged with the card (`_parties`): by key, by the key of one of
        its reliefs or by name; a steward answers under the key and the name of its oldest relief, with what it did on the card alone
        (D10 of card 209): the trace of its card runs that are not shared (`rel.steward_runs`), read on those runs only, and `board_runs`
        counts the shared ones, not read; its servers are said of the board (`servers_of_board`). Another is NOT_FOUND `PARTY`. Dearer
        than `relations` (it reads the trace of each session, with the lock released): the console asks it on demand, never in a loop.
        A trace that does not read leaves `readable` false and the rest is given."""
        with self._lock:
            c = self._need(key)
        reach = self._reach(c.id)
        members = self._missions(reach)
        who = rel.party_of(members)
        named = {a.key: a.name for _, a, _ in reach.assigned}  # an assignment answers by its name (`relations` shows its label)
        mine = next((m for m in members if (party and party in (m.key, m.name, named.get(m.key))) or (not party and m.depth == 0)), None)
        if mine is None and party:
            return self._steward_instruments(c, reach, party)
        if mine is None:
            raise not_found("PARTY", f"carte {c.id} : pas de handler")
        theirs = [m for m in members if who[m.key] == who[mine.key]]
        used = [self._used(sid) for m in theirs for sid in m.sessions]
        return rel.instruments(c.id, theirs[0].key, named.get(theirs[0].key, theirs[0].name), used)

    def _steward_instruments(self, c: CardEntry, reach: _Reach, party: str) -> CardInstruments:
        """The instruments of the steward `party` names (see `instruments`): the reliefs of its post and its agent make one party, under
        the key and the name of the oldest. NOT_FOUND `PARTY` when none of the stewards of the card has that key or name."""
        missions, stewards, ignored, _ = self._parties(c, reach)
        found = next((m for m in stewards if party in (m.key, m.name)), None)
        if found is None:
            raise not_found("PARTY", f"carte {c.id} : pas de partie {party!r}")
        theirs = sorted((m for m in stewards if (m.post, m.agent) == (found.post, found.agent)), key=lambda m: (m.born_at, m.key))
        card = ignored | {sid for m in missions for sid in m.sessions}
        used, shared = [], 0
        for m in theirs:
            mine = rel.steward_runs(m, card)
            shared += sum(1 for on in mine.values() if on)
            for sid in m.sessions:
                used.append(self._used(sid, [r for r, on in mine.items() if not on]))
        return rel.instruments(c.id, theirs[0].key, theirs[0].name, used, board_runs=shared, servers_of_board=True)

    def _used(self, sid: str, runs: Collection[str] | None = None) -> rel.Used:
        """What the session `sid` did, from its trace (read on `runs` alone when given): its calls, skills and servers."""
        starts = {r.n: r.started_at for r in self._sessions.get(sid).runs}
        try:
            t = self._sessions.trace(sid, runs)
        except DomainError, OSError:
            return rel.Used(sid, readable=False)
        return rel.Used(
            sid,
            calls=[
                rel.Call(
                    step.tool.at or starts.get(r.n, ""),
                    sid,
                    r.n,
                    step.tool.name,
                    step.tool.arg,
                    step.tool.ok,
                    step.tool.server,
                    step.tool.server_tool,
                    bool(step.tool.at),
                )
                for r in t.runs
                for step in r.steps
                if step.tool
            ],
            skills=[(k.name, k.count, [starts[n] for n in k.runs if n in starts]) for k in t.skills],
            servers=[(x.name, x.status) for x in t.connectors],
            servers_read=t.servers_read,
            at=max(starts.values(), default=""),
        )

    def works(self, agent: str) -> builtins.list[PostWork]:
        """The work of each handler post `agent` holds (ADR 0042, D9), in its boards' order then its types': the post is one per
        card type of a board, so its cards, archived ones too, are its work; each says how it ended (its
        state's outcome: "" until it is at an end state) and how many times the Director stepped in (`model.interventions`). From the
        ledger alone."""
        found = []
        for board in dict.fromkeys(p.scope.removeprefix("board:") for p in self._boards.posts() if p.agent == agent):
            rules, name = self._cycle_for(board), self._boards.rules(board).name  # it reads: `posts` gives none of a board that does not
            with self._lock:
                cards = self._store.listed(board=board, archived=None)
                refs = [d.owner(c.id) for c in cards]
                # what `interventions` counts: the Director's lines, and the card's first state to tell its birth from a move
                said, moved = self._journals.of_each(refs, actor=DIRECTOR), self._journals.of_each(refs, ("state",))
                journals = {o: sorted({e.id or 0: e for e in [*said[o], *moved[o]]}.values(), key=lambda e: e.id or 0) for o in refs}
            for t in rules.cards.types:
                if t.handler is None or t.handler.agent != agent:
                    continue
                mine = [c for c in cards if rules.cards.type_of(Facts(type=c.type)).id == t.id]
                found.append(
                    PostWork(
                        scope=f"board:{board}",
                        scope_name=name,
                        post=rules.cards.post(t.id),
                        function=t.handler.function,
                        owners=[
                            OwnerWork(
                                owner=f"card:{c.id}",
                                outcome=rules.cards.outcome(c.state),
                                interventions=d.interventions(journals[d.owner(c.id)]),
                            )
                            for c in mine
                        ],
                    )
                )
        return found

    # --------------------------------------------------------------------------------------------------------------- internals

    @staticmethod
    def _own_cost(sessions: Sequence[Lent], below: Sequence[Lent]) -> float:
        """What a card's own work cost: the trees of the sessions it holds (given by hand, its assignments') and of the delegations
        below them, which are in no session's tree."""
        return sum(s.tree_cost_usd for s in [*sessions, *below])

    def _costs(self, cards: Sequence[CardEntry], known: Mapping[int, float] | None = None) -> dict[int, float]:
        """What each card costs, the one figure of its activity, its stats and its cost: its own work (`_own_cost`) and, for a parent
        card, its sub-cards' own work (one level, ADR 0069), archived ones too. `known`: the own costs a caller already read; the
        others are read here. Never the board's total, which is the sum of the runs, each once."""
        with self._lock:
            kids = self._store.children(c.id for c in cards)
        have = dict(known or {})
        need = sorted({i for i in [*(c.id for c in cards), *(k for ks in kids.values() for k in ks)] if i not in have})
        if need:
            owners = [d.owner(i) for i in need]
            reach = self._agents.reach(owners, MAX_DELEGATION_DEPTH)
            for i, o in zip(need, owners, strict=True):
                have[i] = self._own_cost([*reach[o].direct, *reach[o].sessions], reach[o].below())
        return {c.id: round(have[c.id] + sum(have[k] for k in kids.get(c.id, ())), 6) for c in cards}

    def _reach(self, card: int) -> _Reach:
        """Everything that works for a card, from the ledger alone: the sessions given to it by hand, its assignments (depth 0) and the
        delegations below them (depth 1, 2…, each owned by an assignment of the level above), each with its sessions and their cost."""
        owner = f"card:{card}"
        with self._lock:
            direct = self._sessions.find(owner=owner, archived=None)
        reached = self._agents.reach([owner], MAX_DELEGATION_DEPTH)[owner].assignments  # the structure: depth, order
        parents = [owner, *dict.fromkeys(r.key for r in reached)]  # whose assignments and sessions are read, in full, at once
        owned = self._agents.owned_by(parents)
        spends = [d.Spend(None, "", s.tree_cost_usd) for s in direct]
        sessions, owners, assigned = [*direct], [owner], []
        sessions += owned[owner].sessions
        for r in reached:
            above = owned[r.parent or owner]
            view = next(a for a in above.assignments if a.key == r.key)
            mine = [s for s in above.sessions if s.owner == r.key]
            spends.append(d.Spend(r.depth, r.role, sum(s.tree_cost_usd for s in mine)))
            if r.depth:
                sessions += mine
            owners.append(r.key)
            assigned.append((r.depth, view, mine))
        return _Reach(spends, sessions, owners, direct, assigned, owned[owner])

    def _intervened(self, card: int, journal: Sequence[Entry], handler: str = "") -> builtins.list[CardAgent]:
        """The agents that intervened on a card (`model.workers`): those that work for it (its handler's assignments, the delegations
        below them) and those whose session wrote a line of its journal (a steward, an archivist), each with its sessions there, the newest
        first, its handler (`handler`, an agent id) at the head whenever it came after another. The sessions of no agent make a last entry,
        "Sans agent" (its id is empty)."""
        reach = self._reach(card)
        seen = {s.id: s for s in reach.sessions}
        for sid in self._below(reach):  # a sub-session has no agent: "Sans agent"
            seen[sid] = self._sessions.get(sid).session
        for ref in dict.fromkeys(e.actor.ref for e in journal if e.actor.kind == "session" and e.actor.ref not in seen):
            try:
                seen[ref] = self._sessions.get(ref).session
            except DomainError:
                continue  # a session the ledger no longer knows
        served, persona = [], {}
        mine: dict[str, builtins.list[SessionView]] = {}
        loose: builtins.list[SessionView] = []
        for s in seen.values():
            if s.owner not in persona:
                try:
                    persona[s.owner] = self._agents.persona(s.owner)
                except DomainError:
                    persona[s.owner] = None
            if (p := persona[s.owner]) is not None:
                served.append(d.Served(p.id, s.id, s.status, s.started_at))
                mine.setdefault(p.id, []).append(s)
            else:
                loose.append(s)
        by = {p.id: p for p in persona.values() if p is not None}

        def newest(sessions: Sequence[SessionView]) -> builtins.list[SessionView]:
            return sorted(sessions, key=lambda s: (s.started_at, s.id), reverse=True)

        agents = [
            CardAgent(
                id=w.agent,
                name=by[w.agent].name,
                has_face=by[w.agent].has_face,
                title=by[w.agent].title,
                description=by[w.agent].description,
                session=w.session,
                status=w.status,
                interventions=w.interventions,
                sessions=newest(mine[w.agent]),
            )
            for w in d.workers(served)
        ]
        agents.sort(key=lambda a: a.id != handler)  # stable: the handler first, the rest as they came
        if loose:
            last = newest(loose)
            agents.append(
                CardAgent(
                    id="",
                    name="Sans agent",
                    has_face=False,
                    session=last[0].id,
                    status=last[0].status,
                    interventions=len(loose),
                    sessions=last,
                )
            )
        return agents

    def _work(self, owned: Sequence[SessionView]) -> tuple[builtins.list[TreeNode], Sequence[Job]]:
        """What the sessions `owned` did: their trees' sessions (with their runs) and the jobs those asked of the queue, live and ended.
        The one way the timeline and the drain read the work, the lock released."""
        nodes = [x for s in owned for x in self._sessions.tree(s.id).sessions]
        return nodes, self._history([x.id for x in nodes])

    @staticmethod
    def _runs(nodes: Sequence[TreeNode], labels: Mapping[str, str]) -> builtins.list[tl.Run]:
        """The runs of `nodes` as the timeline reads them, each session by `labels` (its own name when none is given)."""
        runs: dict[tuple[str, int], tl.Run] = {}
        for x in nodes:
            for r in x.runs:
                runs[(x.id, r.n)] = tl.Run(x.id, labels.get(x.id, x.name), r.n, r.status, r.started_at, r.ended_at, r.cost_usd)
        return builtins.list(runs.values())

    def _told(self, c: CardEntry, owned: Sequence[SessionView]) -> Timeline:
        """The card's timeline, told from the sessions that work for it."""
        with self._lock:
            journal, held = self._journal(c.id)
        nodes, jobs = self._work(owned)
        labels = self._sessions.names([x.id for x in nodes])  # what a person reads of each, the lock released
        runs = self._runs(nodes, labels)
        cycles = self._cycles(c)
        t = tl.timeline(
            journal,
            runs,
            self._awaits(c, journal, held, cycles),
            jobs=jobs,
            end=c.archived_at or self._clock(),
            live=c.archived_at is None,
        )
        words = self._words([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
        return Timeline.of(c.id, t, words.states, words.kinds, self._names(e.actor for e in journal))

    def _add(
        self,
        c: CardEntry,
        type: str,
        caller: Caller,
        ask: Ask | None = None,
        provisional: bool = False,
        files: Sequence[Attachment] = (),
    ) -> CardView:
        """`c` written as a new card, in one transaction (`_born`); then its handler is started, if its type gives one."""
        with self._lock, self._store.transaction():
            c, cycles = self._born(c, type, caller, ask, provisional=provisional, files=files)
        if cycles is not None:
            self._hand(c, self._boards.rules(c.board), cycles, caller)
        return self._card(c, self._names([caller]))

    def _born(
        self,
        c: CardEntry,
        type: str,
        caller: Caller,
        ask: Ask | None = None,
        text: str = "",
        provisional: bool = False,
        files: Sequence[Attachment] = (),
    ) -> tuple[CardEntry, Cycles | None]:
        """`c` written as a new card, inside the caller's transaction: on a board, of a type it declares (the one named, else its first),
        born at the state its type is born in (another is refused); armed from an issue, refused if that issue armed a card not archived.
        The journal says who created it (`text`, else its title or its routine) and its first state, then what is asked for its next
        step (`ask`: refused, no card is born). `provisional`: its title is derived from its brief. `files`: kept in its media, as Session keeps those of a message, and named on the card (ADR 0080). Its board's cycles, for the handler the caller starts once the transaction is kept."""
        cycles = None
        if c.issue and (other := self._store.armed([c.issue]).get(c.issue)):
            raise refused("ARMED", f"l'issue {c.issue} a déjà sa carte : {other}")
        if c.learns and (other := self._learning_open(c.learns)):
            raise refused("LEARNING", f"une carte d'apprentissage de cet agent est ouverte : la carte {other}")
        if c.board:
            cycles = self._cycle_for(c.board)
            t = cycles.cards.type(type.strip())
            if c.state and c.state != t.birth:
                raise invalid("STATE", f"une carte « {t.label} » du board {c.board} naît à {t.birth}, pas à {c.state}")
            c = replace(c, state=t.birth, type=t.id)
        at = self._clock()
        c = self._store.add_card(replace(c, created_at=at, updated_at=at, state_at=at if c.state else ""))
        if files:
            kept = [self._media.write(c.id, f.name, f.data) for f in files]
            self._store.keep_files(c.id, kept)
            c = replace(c, brief_files="\n".join(kept))
        said = text or (f"née de la routine {c.routine}" if c.routine else c.title)
        data = {"provisional": "true"} if provisional else {}  # its title was derived from its brief
        if c.asked_from:
            data["asked_from"] = c.asked_from
        self._journals.write(Entry(d.owner(c.id), at, caller, "created", said, data=data))
        if c.state:
            self._journals.write(Entry(d.owner(c.id), at, caller, "state", c.state, state=c.state))
        if ask is not None:
            self._ask(c, ask, caller)
        return c, cycles

    @staticmethod
    def _declared(rules: Rules, id: str) -> RoutineView:
        """The routine the board declares under `id`, or refused."""
        if (r := next((x for x in rules.routines if x.id == id), None)) is None:
            known = ", ".join(x.id for x in rules.routines) or "aucune"
            raise not_found("ROUTINE", f"le board n'a pas de routine {id!r} : {known}")
        return r

    def _open(self, board: str, r: RoutineView, caller: Caller) -> CardView:
        """A routine's card, born as any card of its board, of the routine's type, title and brief."""
        return self._add(CardEntry(r.title, "", brief=r.brief, board=board, requester=caller, routine=r.id), r.type, caller)

    def _hand(self, c: CardEntry, rules: Rules, cycles: Cycles, caller: Caller) -> None:
        """The handler of a new card born, an agent the card owns, if its board's rules give one, and its first session started on
        its brief; with the lock released, once the card is written. A refusal (the pause) leaves it without a session: the first
        message told to it starts it (`tell`). A type that gives no handler asks for no line."""
        if cycles.cards.type_of(Facts(type=c.type)).handler is None:  # read, not drawn: `start` draws its agent
            return
        turns, _ = self._pass.line(c.board, cycles)
        if c.id in turns.starts:
            self._pass.start(c, rules, caller)

    def _own(self, key: str, caller: Caller) -> None:
        """A session whose home is a card writes on that card alone (`model.own_card`): read before the lock, the home reads the sessions."""
        if caller.kind != "session":
            return
        try:
            self._sessions.get(caller.ref)
        except DomainError as e:
            if e.kind != Kind.NOT_FOUND:
                raise
            return  # the caller's own session is unknown to the ledger: it belongs to no card, so it is held to none
        home, talk = self._home(caller.ref)  # a chain broken above it fails (not found), never opens the guard
        if talk:
            raise refused(
                "READ_ONLY", "cette session est une conversation du board avec le Directeur : elle lit les cartes, n'en écrit aucune"
            )
        d.own_card(home.card, d.key(key))

    def _names(self, parties: Iterable[Caller]) -> dict[str, str]:
        """The names of the sessions among `parties`, which a view shows by their names (`kernel.caller.shown`)."""
        return self._sessions.names(p.ref for p in parties if p.kind == "session")

    def _board_names(self, ids: Iterable[str]) -> dict[str, str]:
        """The name of each of these boards, by id (the ledger's active definition: no file); a board that does not read is its id."""
        found: dict[str, str] = {}
        for id in {i for i in ids if i}:
            try:
                found[id] = self._boards.rules(id).name
            except DomainError:
                found[id] = id
        return found

    def _card(
        self,
        c: CardEntry,
        names: Mapping[str, str],
        boards: Mapping[str, str] | None = None,
        agents: Mapping[str, str] | None = None,
        asked: Mapping[str, str] | None = None,
    ) -> CardView:
        return CardView.of(
            c,
            names,
            boards if boards is not None else self._board_names([c.board]),
            agents or self._learned([c]),
            asked if asked is not None else self._asked([c]),
        )

    def _asked(self, found: Iterable[CardEntry]) -> dict[str, str]:
        """The name of each place the requests among `found` were asked from, by key, once for all of them: a board's, an agent's, a
        card's title; a place that is gone is left out (the view then shows its key)."""
        places = {c.asked_from: d.asked_from(c.asked_from) for c in found if c.asked_from}
        shown = {key: key for key, (kind, _) in places.items() if kind == "instance"}
        agents = {ref for kind, ref in places.values() if kind == "agent"}
        names = self._agents.agent_names(agents) if agents else {}
        cards = [int(ref) for kind, ref in places.values() if kind == "card"]
        titles: dict[int, str] = {}
        if cards:  # no query when no card of the page was asked from a card
            with self._lock:
                titles = {c.id: c.title for c in self._store.cards(cards).values()}
        for key, (kind, ref) in places.items():
            if kind == "board":
                with contextlib.suppress(DomainError):  # a board gone, or one that does not read, has no name to show
                    shown[key] = self._boards.rules(ref).name
            elif kind == "agent" and (names[ref] != ref or self._agents.known(ref)):
                shown[key] = names[ref]
            elif kind == "card" and int(ref) in titles:
                shown[key] = titles[int(ref)]
        return shown

    def _learned(self, found: Iterable[CardEntry]) -> dict[str, str]:
        """The names of the agents the cards make learn, once for all of them (the lock is not held); no ask when none does."""
        ids = {c.learns for c in found if c.learns}
        return self._agents.agent_names(ids) if ids else {}

    def _view(self, c: CardEntry) -> CardView:
        return self._card(c, self._names([c.requester]))

    def _is_open(self, c: CardEntry) -> bool:
        """Whether a card is open: not archived, and not at an end state of its board (one that does not read counts as open)."""
        if c.archived_at is not None:
            return False
        try:
            return not self._cycle_for(c.board).cards.outcome(c.state)
        except DomainError:
            return True

    def _learning_open(self, agent: str) -> int:
        """The number of a card not archived that makes `agent` learn and has not ended (see `_is_open`), 0 when none; inside the caller's
        transaction."""
        return next((c.id for c in self._store.learning(agent) if self._is_open(c)), 0)

    @staticmethod
    def _handed(c: CardEntry, key: Sequence[str] | None, off: Mapping[str, str]) -> str:
        """The stage steward that has the card in hand, or empty: the entry it is in was told to the steward of its state, and that
        post is not switched off."""
        return steward_name(c.board, c.state) if c.state and d.stage_told(key, c) and f"stage:{c.state}" not in off else ""

    @staticmethod
    def _activity(
        c: CardEntry,
        journal: Sequence[Entry],
        held: Mapping[int, Artifact],
        facts: Facts,
        owned: Sequence[Lent],
        handler: Lent | None,
        cycles: Cycles | None,
        type: CardTypeView | None,
        awaited: Sequence[DecisionView],
        asked: Sequence[WaitingView],
        said: Entry | None,
        now: str,
        turn: int = 0,
        paused: bool = False,
        spoke: str = "",
        pause: tuple[str, str] | None = None,
        below: Sequence[Lent] = (),
        kept: str = "",
        told: tuple[str, ...] | None = None,
        jobs: Sequence[Job] = (),
        stage: str = "",
        cost: float = 0.0,
        missed: Sequence[str] = (),
        agent: str = "",
        agent_names: Mapping[str, str] = {},
    ) -> CardActivity:
        """What the card is doing now (ADR 0023): what is its own (its type's handler, its assignments' sessions and their trees, its
        journal's stamps, its progress) given to its board's cycles, which weigh it (`cycles.cards.doing`: its end states, what it awaits
        from the Director, how the board weighs its cards' activity). `journal` holds at least its deposits, its decisions and the
        lines that wait, `held` what its deposits hold; `facts` are read from them. `spoke`: when it last said where it is, or wrote a line of a kind its type declares
        (ADR 0046). `pause`: since when and why the Director put it aside (ADR 0059), if he did. `cycles`: its board's (None: on no board). `jobs`: its live jobs in the queue, each a wait (running, or in line). `below`: the sessions of the delegations under its assignments, owned by
        assignments and in no session's tree: they count as work. `cost`: what the card costs, its one figure (`_costs`). `kept`, `told`: the task
        steward `card_watch` keeps it with, and the key of what it was last told for the watch (`stop_told`): `kept_by` says who keeps the
        stop under way, once told. `stage`: the stage steward that has it in hand (`_handed`), empty when none does. `missed`: the figures the pass judged over their
        target (`_missed`). `agent_names`: what a person reads of each agent at work (`Assignments.agent_names`, read once for the page)."""
        played = [*owned, *below]
        active = sum(s.status in ("starting", "running") for s in played) + sum(s.tree_active for s in played)
        sub_waiting = sum(s.tree_pending for s in played) + sum(s.pending > 0 for s in below)  # sub-sessions with a message waiting
        held_links = {n for n, a in held.items() if a.deposit.url}
        counts = Counter(e.data["type"] for e in journal if e.kind == "artifact" and e.id not in held_links)
        counts.update(
            t for t, _ in {(a.deposit.type, address(a.deposit.url)) for a in held.values() if a.deposit.url}
        )  # a link: an address
        entered = c.state_at or c.created_at
        waiting = handler is not None and handler.status not in ("starting", "running") and handler.pending > 0
        status = "held" if waiting else handler.status if handler is not None else ""  # a message waits for a place
        waits = [
            CycleWait("delegation", f"rapport de {s.role} (session {s.name})", s.started_at, going=True)
            if s.status in ("starting", "running") or s.tree_active
            else CycleWait("queue", s.held_why or f"message à {s.name}, attend une place", s.held_at or s.pending_since or s.started_at)
            for s in below
            if s.status in ("starting", "running") or s.tree_active or s.pending or s.status == "held"
        ]
        waits += [
            CycleWait("job", f"{x.id} « {clipped(x.command)} », en cours", x.since, going=True)
            if x.running
            else CycleWait("job", f"{x.id} « {clipped(x.command)} », en file n° {x.place}", x.since)
            for x in jobs
        ]
        if handler is not None and handler.pending and handler.status not in ("starting", "running"):
            waits.append(
                CycleWait(
                    "queue", handler.held_why or f"message à {handler.name}, attend une place", handler.held_at or handler.pending_since
                )
            )
        works = Works(
            handled=type is not None and type.handler is not None,
            handler_status=status,
            started_at=handler.started_at if handler is not None else "",
            ended_at=(handler.ended_at or "") if handler is not None else "",
            active=active,
            sub_waiting=sub_waiting,
            turn=turn,
            paused=pause[0] if pause else "",
            waits=tuple(waits),
            handed=bool(stage),
        )
        at = {e.id: e.at for e in journal if e.id is not None}
        opened = j.unanswered(journal, held, facts.deposits.values()) if cycles is not None and c.archived_at is None else []
        doing = (cycles if cycles is not None else Cycles.none()).cards.doing(
            facts,
            awaited,
            asked,
            works,
            at=at,
            entered=entered,
            now=now,
            spoke=spoke,
            opened=opened,
            session=handler.name if handler is not None else f"card-{c.id}",
        )
        return CardActivity(
            word=doing.word,
            since=doing.since,
            late=doing.late,
            stalled=doing.stalled,
            kept_by=stage if doing.word == "handed" else kept if doing.stalled and d.stop_told(told, doing.since) else "",
            waits_for=doing.waits_for,
            waits_on=doing.waits_on,
            waits_at=doing.waits_at,
            handler=handler.id if handler is not None else "",
            handler_name=handler.label if handler is not None else "",
            handler_agent=agent if handler is not None else "",
            active=active,
            at_work=[AgentAtWork(agent=a, agent_name=agent_names.get(a, a), session=i) for a, i in d.agents_at_work(played, agent)],
            cost_usd=round(cost, 6),
            deposited=[DepositCount(id=a.id, label=a.label, count=counts[a.id]) for a in (type.artifacts if type else [])],
            progress=said.text if said is not None else "",
            progress_at=said.at if said is not None else "",
            turn=turn,
            paused=paused,
            paused_since=pause[0] if pause else "",
            paused_reason=pause[1] if pause else "",
            failure=handler.failure if handler is not None and doing.word == "failed" else "",
            quota_cut_at=handler.cut_at if handler is not None else "",
            missed=list(missed),  # type: ignore[arg-type]
            jobs=[
                CardJob(
                    id=x.id,
                    command=clipped(x.command),
                    running=x.running,
                    place=x.place,
                    requested_at=x.requested,
                    started_at=x.started,
                    long_at=shifted(x.requested, tl.LONG_WAIT_S),
                )
                for x in in_order(jobs)
            ],
        )

    def _cycles(self, c: CardEntry) -> Cycles | None:
        """The card's board's cycles, read once; None on no board, or while its definition no longer reads (its words are shown as they are)."""
        if not c.board:
            return None
        try:
            return self._cycle_for(c.board)
        except DomainError:
            return None

    def _awaits(
        self, c: CardEntry, journal: Sequence[Entry], held: Mapping[int, Artifact], cycles: Cycles | None
    ) -> builtins.list[tuple[str, ...]]:
        """After each line of the journal, the decisions (the Director's, all of them) that its board then says the card awaits (none on no
        board): what the timeline's Director's waits are made of."""
        if cycles is None:
            return [()] * len(journal)
        awaited = cycles.cards.awaited
        return j.awaits(journal, held, c.type, lambda f: tuple(x.label for x in awaited(f)))

    def _facts(
        self,
        c: CardEntry,
        journal: Iterable[Entry],
        held: Mapping[int, Artifact],
        kids: Sequence[tuple[int, str]] = (),
        cycles: Cycles | None = None,
    ) -> Facts:
        """What the card's board reads: where it is, its deposits and its decisions, by their place in the journal (what its deposits
        hold: `held`), and its sub-cards not archived (`kids`: each with its state, read by the caller) each with its outcome."""
        outcome = (cycles or self._cycle_for(c.board)).cards.outcome if kids and c.board else None
        children = tuple((n, outcome(state)) for n, state in kids) if outcome else ()
        return j.facts(c.state, journal, held, c.type, children)

    def _words(self, cards: Iterable[CardEntry], known: Mapping[str, Cycles] | None = None) -> dict[tuple[str, str], Words]:
        """What each board of these cards and each of their types declare now, by (board, type): the board's states, the type's types of
        artifact, what its decisions are taken on and the kinds of line it declares; from each board's cycles, read once (`known`: those
        already read, by board; a board gone or unreadable: none)."""
        read: dict[str, Cycles | None] = dict(known or {})
        found: dict[tuple[str, str], Words] = {}
        for c in cards:
            if not c.board or (c.board, c.type) in found:
                continue
            if c.board not in read:
                try:
                    read[c.board] = self._cycle_for(c.board)
                except DomainError:
                    read[c.board] = None
            if (cycles := read[c.board]) is None:
                continue
            t = cycles.cards.type_of(Facts(type=c.type))
            found[(c.board, c.type)] = Words(
                states={s.id: s.label for s in cycles.cards.states},
                columns=tuple(cycles.columns),
                types=tuple(t.artifacts),
                decisions={x.id: tuple(x.on) for x in t.decisions},
                kinds={k.id: k.label for k in t.journal},
                answers={k.id: k.answers for k in t.journal if k.answers},
                ends={s.id: end for s in cycles.cards.states if (end := cycles.cards.outcome(s.id))},
                director_asks=frozenset(k.answers for k in t.journal if k.answers and k.by in ("", DIRECTOR_ONLY)),
                recipes=self._boards.rules(c.board).recipes,
            )
        return found

    @staticmethod
    def _director(caller: Caller, act: str) -> None:
        """Putting a card aside, and taking it back, is the Director's: a session is refused, its own card's included. Declared, never
        proven (ADR 0018): it guards against a mistake."""
        if caller.kind != "director":
            raise refused("DIRECTOR_ONLY", f"{act} : le Directeur seul le décide")

    def _splitter(self, m: CardEntry, caller: Caller) -> None:
        """Cutting a card is the Director's and its own handler's: a session of no card (a steward), another caller, is refused."""
        if caller.kind == "director" or (caller.kind == "session" and self.home(caller.ref).card == m.id):
            return
        raise refused("NOT_YOURS", f"carte {m.id} : seuls le Directeur et le handler de la carte la découpent")

    def _live(self, key: str) -> CardEntry:
        c = self._need(key)
        if c.archived_at is not None:
            raise refused("ARCHIVED", f"carte {c.id} archivée : plus rien ne s'y dépose ni ne s'y décide")
        return c

    def _issues(self, board: str, group: str, fresh: bool) -> tuple[IssueSource, tuple[Issue, ...]]:
        """One of the board's issue groups and the repository it reads (`Boards.issue_group`), and its issues read on GitHub now through
        the module Git, by the group's filters (`github`), with the lock released: refused when GitHub does not answer."""
        source = self._boards.issue_group(board, group)
        return source, self._github(source.repository, source.group, fresh)

    def _need(self, key: str) -> CardEntry:
        c = self._store.card(d.key(key))
        if c is None:
            raise not_found("UNKNOWN", f"pas de carte {key!r}")
        return c


def _last_measured(journal: Sequence[Entry]) -> Entry | None:
    """The last line of a journal that keeps a measure."""
    return next((e for e in reversed(journal) if e.kind == "measured"), None)


def _last_recap(journal: Sequence[Entry]) -> Entry | None:
    """The last line of a journal that keeps a recap: a line `recap` with its file (one without is no recap)."""
    return next((e for e in reversed(journal) if e.kind == "recap" and e.data.get("file")), None)


def _agent_of(a: _Playing | None) -> str:
    """The agent that plays the card's handler: the role of its assignment, when that has a current session (empty: none)."""
    return a.role if a is not None and a.current is not None else ""


class _Playing(Protocol):
    """An assignment as `_agent_of` reads it: its role, and its current session."""

    @property
    def role(self) -> str: ...
    @property
    def current(self) -> object | None: ...


def _text(file: Path) -> str:
    """A recap's file, read as text."""
    try:
        return file.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise not_found("FILE", f"pas de fichier {file}") from None
    except (OSError, UnicodeDecodeError) as e:
        raise invalid("FILE", f"{file} : {e}") from None


def _ranked(sort: Sort, p: PlacedCard) -> tuple[int, bool, float, int]:
    """Where a card ranks at its state under `sort`: its number, its entry into the state and what it is doing."""
    return sort.key(p.card.id, p.card.state_at, p.activity.word)


def _groups(
    states: Sequence[str],
    parents: Sequence[int],
    together: Mapping[int, tuple[str, int]],
    mothers: Mapping[int, str],
    placed: Mapping[int, PlacedCard],
) -> builtins.list[SplitGroup]:
    """The groups of a column whose states are `states` (ADR 0069), one per split with a card read here: the parent card first when she
    stands in the column, then the sub-cards grouped here by number. `here` counts the sub-cards grouped here, read or not (`placed`
    holds the cards read)."""
    groups = []
    for p in parents:
        here = {m for m, (state, parent) in together.items() if parent == p and state in states}
        read = [placed[i] for i in (*([p] if mothers.get(p) in states else []), *sorted(here)) if i in placed]
        if read:
            groups.append(SplitGroup(parent=p, here=len(here), cards=read))
    return groups


def _tally(board: str, cards: Sequence[AwaitingCard]) -> AwaitingBoard:
    """A board's tally of what waits for the Director, from its cards in the order `awaiting` lists them: the first verdict is the longest."""
    words = Counter(a.word for a in cards)
    verdict = next((a.card.id for a in cards if a.word == "awaits"), 0)
    return AwaitingBoard(board=board, total=len(cards), asks=words["asks"], awaits=words["awaits"], failed=words["failed"], verdict=verdict)


def _every_placed(on: CardsOnBoard) -> builtins.list[PlacedCard]:
    """Every card a board's reading shows, once each: those at the states of its columns, those in its splits' groups (a parent card and
    her sub-cards, never among their state's cards: ADR 0069), then its strays."""
    return [
        *(p for col in on.columns for s in col.states for p in s.cards),
        *(p for col in on.columns for g in col.groups for p in g.cards),
        *on.strays,
    ]


def _for_the_director(asked: Sequence[WaitingView]) -> list[WaitingView]:
    """The waiting lines the Director may answer: the ones that make a card await him, and that its tile on the board names."""
    return [w for w in asked if w.answerable]


class _Reader:
    """Card's reader for the module Journal: it reads the lines of the owners `card:<n>`, never a board's cycle to find them."""

    kind = "card"

    def __init__(self, cards: Cards):
        self._cards = cards

    def owners(self, scope: str) -> Iterable[str] | Every:
        """The cards a scope reaches: itself at `card:<n>` (refused when there is none), those of a board at `board:<id>`, archived ones
        too, and all of them at `*`; none at any other scope."""
        kind, _, ref = scope.partition(":")
        c = self._cards
        if scope == "*":
            return ALL
        with c._lock:
            if kind == "card":
                return [d.owner(c._need(ref).id)]
            if kind == "board":
                return [d.owner(x.id) for x in c._store.listed(board=ref, archived=None)]
        return []

    def read(self, entries: Sequence[Entry]) -> builtins.list[Line]:
        c = self._cards
        with c._lock:
            cards = c._store.cards(map(d.number, entries))
            # only an `artifact` line reads its row: the deposits of the cards that have none among these lines are not read
            held = {
                p: a for held in c._artifacts.of_each({e.owner for e in entries if e.kind == "artifact"}).values() for p, a in held.items()
            }
        return j.lines(entries, cards, c._names(e.actor for e in entries), c._words(cards.values()), held)

    def waits(self, owners: Iterable[str] | Every, since: str, until: str) -> builtins.list[Wait]:
        """The Director's waits on these cards (`ALL`: every card) that overlap [`since`, `until`) or are open now, the one definition of
        them: the decisions the timeline counts, framing included (`timeline.waits`, replayed as `Cards.timeline` does), and the lines
        of a kind the Director may answer, from the line to its answer (open until it has one). A card is read only when it has a line in
        the window or is not archived (it may wait now). An archived card's waits end when it was archived."""
        c, at = self._cards, self._cards._clock()
        with c._lock:
            around = c._journals.lines(
                owners=None if isinstance(owners, Every) else owners,
                owner_kinds=["card"] if isinstance(owners, Every) else (),
                since=since,
                until=until,
                limit=1 << 30,
            )[0]
            live = {d.owner(x.id) for x in c._store.listed(archived=False)}
            wanted = {e.owner for e in around} | (live if isinstance(owners, Every) else live & set(owners))
            cards = c._store.cards(int(o.removeprefix("card:")) for o in sorted(wanted))
            owners = [d.owner(n) for n in cards]
            journals, deposits = c._journals.of_each(owners), c._artifacts.of_each(owners)  # every card's at once, not one by one
        known: dict[str, Cycles] = {}
        for b in sorted({x.board for x in cards.values() if x.board}):  # each board's cycles once, not each card's
            with suppress(DomainError):  # its definition no longer reads: its words are shown as they are
                known[b] = c._cycle_for(b)
        said = c._words(cards.values(), known)
        found: builtins.list[Wait] = []
        for n, card in sorted(cards.items()):
            journal, held = journals[d.owner(n)], deposits[d.owner(n)]
            cycles = known.get(card.board)
            words = said.get((card.board, card.type), Words())
            end, going = card.archived_at or at, card.archived_at is None
            found += [
                Wait(owner=d.owner(n), owner_name=card.title, start=w.start, end=w.end, open=w.open, what=list(w.decisions))
                for w in tl.waits(journal, c._awaits(card, journal, held, cycles), end, going)
            ]
            found += _asked(card, journal, words, end, going)
        return sorted((w for w in found if w.start < until and (w.open or w.end > since)), key=lambda w: (w.start, w.owner))


def _asked(card: CardEntry, journal: Sequence[Entry], words: Words, end: str, live: bool) -> builtins.list[Wait]:
    """The lines of a kind the Director may answer, each waiting from its line to the line that answers it, else to `end` (open while the
    card goes on)."""
    replied = {j.answered(e): e for e in journal if e.kind in words.answers and j.answered(e)}
    out: builtins.list[Wait] = []
    for e in journal:
        if e.kind in words.director_asks:
            answer = replied.get(e.id or 0)
            if answer is not None and words.answers[answer.kind] != e.kind:
                answer = None
            out.append(
                Wait(
                    owner=d.owner(card.id),
                    owner_name=card.title,
                    start=e.at,
                    end=answer.at if answer else end,
                    open=answer is None and live,
                    what=[e.text],
                )
            )
    return out


def issues_by(gh: Gh) -> Callable[[str, IssueGroupView, bool], tuple[Issue, ...]]:
    """The issues of a board's issue group in a repository, as `gh` reads them by the group's filters (`fresh`: anew, not from memory)."""
    return lambda repository, g, fresh: gh.issues(repository, g.state, g.assignee, g.milestone, fresh)
