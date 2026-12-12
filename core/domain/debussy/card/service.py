"""service: `Cards`, the deep module of the Card brick. Everything else (the ledger, the journal, the assignments a card owns) sits behind
its verbs:

  create(birth, caller)         a card born, a type per way of being born (`births.py`), each with its own rule and all with one tail:
                                the card written in one transaction, the journal's first line saying who created it, its board's
                                handler started for it, if the board gives one:
                                  NewCard     created by hand: its title, brief, board and first state
                                  Learn       an agent made to learn: a card of the instance's own board, `learning_brief` its brief,
                                              the agent kept on it; one open per agent (ADR 0042, D8)
                                  Arm         armed from an issue of one of its board's groups: its title and text the issue's,
                                              which it keeps; an issue arms one card not archived at most
                                  NewRequest  a request for an evolution, a card of the instance's own board (ADR 0101)
                                  RoutineRun  a routine's card opened now, whatever holds it back: the caller's
  armable(board, group)         the issues of one of a board's groups, read on GitHub now, each with the card armed from it
  deposited(key, type)          the last version of a type of artifact as it was deposited: the text of each file, a link's address (card 55)
  get(key)                      a card, archived or not: its journal, its assignments' sessions and its handler's, its artifacts and
                                decisions, and on a board the states it may be moved to and the decisions it awaits
  list(board=, state=, query=, archived=)  the cards not archived (by default), newest first, a page of them and how many match
  set(key, change, caller)      one field of the card's record changed (`Change`), and the journal says who and why; the same value
                                again changes nothing. Its state: a word its board admits, refused on an archived card. Its type: one
                                its board declares whose path holds the card's state (framing chooses it, ADR 0030), its handler told.
                                Its title: one line, its handler told. Archived: out of the default lists and off its board, kept with
                                its journal, nothing stopped but its servers, its assignments its own; back, at its state (a stray if
                                its board no longer declares it). Aside, the Director's alone (ADR 0059): nothing started or told for
                                it, a run under way finishes, what is told meanwhile kept; back, its handler told it in one message
  split(key, req, caller)       the card cut into 2 to 20 sub-cards, born together on its board, in one transaction (ADR 0069): each has the
                                card as its parent for good; the Director's and its handler's alone, once, while it is at its birth state
  measure(key, tree, caller, report, timings)    the card's tree (a `Tree`, read where the tests ran) measured: a line `measured` of its journal, with the named numbers of
                                the repository's report kept as they are; told to no one (ADR 0072)
  deposit(key, type, file, caller, url=, title=)   a file, or a link (an https address, a pull request) deposited on the card, of a type its
                                board declares: a file is kept in the media, a link's address stays in its journal line
  links(key)                    what GitHub says now of the links deposited on the card, read on demand, never by `get`
  artifact(key, n)              where the file of the artifact at line `n` of its journal is kept
  write(key, lines, caller)     a line written to its journal, a type per kind (`lines.py`), every kind through one pipeline: who
                                may write it, the caller's own card, one transaction, one message. `Write`: a line of a kind its type
                                declares, told to its handler, or to whom asked when it answers a line (`to`). `Decide`: a decision
                                its board declares, the Director's alone, told to its handler. `Ask`: what the Director asks for a
                                step ahead, told to its handler. `Progress`: where the card is, the core's kind `progress`, the last
                                one shown with its activity. `Branch`: the head and the base its diff is read on in a repository.
                                `Comment` (`Comments`, several): a comment on an artifact deposited on the card. `ReviewComment`
                                (`Review`): comments on lines of the card's branch diff. `Answer` (`Answers`, with a closing
                                word): answers to questions of a questionnaire deposited on it. A send of several is a line each,
                                all or none, told to its handler in one message; it moves nothing
  tell(key, text, caller)       a message to its handler, started on it if it has none (and its type gives one)
  relaunch(key, caller)         its handler asked, in the brick's words, where the card is; started if it has none
  on_board(board)               a board's cards not archived in its columns, each with the states it may be moved to (and why not)
                                and what it is doing now (its activity, ADR 0023); and who works and who waits for a place (`turns`)
  counts()                      every board's cards not archived, counted by state: the ledger alone, the console's sidebar polls it
  sweep()                       the engine's pass: the cards that wait their turn started, the oldest first, while their board has a
                                place (its capacity, `Boards.capacity`; none: no limit; none at all while it is paused, `Boards.paused`); the routines are opened by Board's own pass
  stewards(board)                what watches a board: each task steward and stage steward (the archivist among them), its post read without
                                drawing, its assignments, the cards told and to tell, the next due (card 56); reads no card's activity without a [watch]
  routined(board)               what a board's routines read of its cards: the places taken, each routine's newest card and whether it
                                still works; Board runs the routines and asks it (ADR 0065, D5)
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
  servers                       the servers of the cards, an interface of its own (`Servers`, servers.py: `read`, `switch`, `live`,
                                `halt`; ADR 0097); `Cards` itself only ends a card's servers, at a decision, an archiving, a purge

A session whose home is a card (`home`) writes on that card alone: any other write verb is refused (`NOT_YOURS`, ADR 0047); reading,
creating a card and the engine's own writes are free.

The core gives a state no meaning (`model`): a card's board does, by its cycle (`cycle_for(board)`, the module Cycle's judgement of its
active definition, read once a verb, which the composition root hands Card: ADR 0065, D10). A card on a board is born in the board's
first state and enters another only when its board admits it (`cycles.cards.admit`: a state it declares, from where the card is, what
it takes to enter holding on what the card gathered from its journal, its deposits and its decisions); the moves a card is shown are its
board's judgement of each state (`cycles.cards.moves`), the same rule; its activity is weighed by its board's cycle
(`cycles.cards.doing`: its end states, how the board weighs it). What the board's posts give (a handler, a stage steward, a task
steward) and its routines are its own (`Boards.rules`). A board's capacity is how many of its
cards work at once: a card whose handler works (a run, a barrier, a sub-session, a message to read) holds a place; one whose handler rests holds none; a card born when the board is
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
from typing import Any, Literal, Protocol, cast

from debussy.agent import Assignments, AssignmentTell, AssignmentView, Conversation, OwnerWork, PostWork, Tuned, Tuning
from debussy.agent import Relief as AgentRelief
from debussy.artifact import Artifact, ArtifactFile, Artifacts, ArtifactSource, ArtifactView, link_kind, revised, version_of, versions
from debussy.card import births as bi
from debussy.card import boxes, prune, recap
from debussy.card import branches as bs
from debussy.card import change as ch
from debussy.card import clone as cl
from debussy.card import contract as ct
from debussy.card import delegations as dg
from debussy.card import delivered as dv
from debussy.card import journal as j
from debussy.card import lines as ln
from debussy.card import measure as ms
from debussy.card import model as d
from debussy.card import proposals as pr
from debussy.card import relations as rel
from debussy.card import stats as st
from debussy.card import timeline as tl
from debussy.card.births import Learn, RoutineRun
from debussy.card.board import Board as Boards
from debussy.card.board import Posting, Routine, Rules, checked_id
from debussy.card.board import Source as IssueSource
from debussy.card.change import Change
from debussy.card.journal import Words, declared_type
from debussy.card.merges import Merges
from debussy.card.model import MAX_SUB_CARDS, CardEntry, Choice, Job, Known, Lent, Reply
from debussy.card.pass_ import ASIDE, MAX_DELEGATION_DEPTH, Pass
from debussy.card.servers import Servers
from debussy.card.store import CardStore
from debussy.card.views import (
    AgentWork,
    Answered,
    AnsweredCard,
    AnswerReceipt,
    Answers,
    Arm,
    ArmableIssue,
    ArmableIssues,
    ArmablePull,
    ArmablePulls,
    Ask,
    AwaitingBoard,
    AwaitingCard,
    AwaitingCards,
    BoardDelivered,
    BoardLine,
    BoardLines,
    BoardReleases,
    BoardSignals,
    BoardStats,
    BoardStays,
    Born,
    Branch,
    Branched,
    CardActivity,
    CardAgent,
    CardChange,
    CardColumn,
    CardCost,
    CardCounts,
    CardDelegation,
    CardDelegations,
    CardDetail,
    CardDiff,
    CardInstruments,
    CardLinks,
    CardListing,
    CardProgress,
    CardRelations,
    CardsAtState,
    CardsOnBoard,
    CardSplit,
    CardView,
    CloneTree,
    ColumnDrain,
    Comment,
    Commented,
    Comments,
    CostFamily,
    CostModel,
    CostPart,
    CostPhase,
    Decide,
    Decided,
    DelegationStep,
    DeliveredCard,
    DeliveredParent,
    DeliveredTheme,
    Deposited,
    DepositedFile,
    FoundCard,
    FoundCards,
    GapView,
    Handoff,
    IssueGroupView,
    IssueView,
    JournalLine,
    LinkState,
    NewCard,
    NewRequest,
    OpenedCard,
    PlacedCard,
    Produced,
    Progress,
    Pruned,
    Pulled,
    QualityTrend,
    RecapView,
    RecipeRun,
    Released,
    Requested,
    Review,
    Reviewed,
    RoutineCards,
    SessionHome,
    SignalCard,
    SignalGap,
    Split,
    SplitGroup,
    StateLineView,
    StateStays,
    Stop,
    SubCardView,
    Timeline,
    TurnsView,
    TypeFigure,
    TypePoint,
    TypeStats,
    WaitingCard,
    WaitingCards,
    WaitReason,
    WorkCard,
    WorkSession,
    Write,
    Writes,
    Written,
)
from debussy.cycle import (
    DIRECTOR_ONLY,
    DIRECTOR_WORDS,
    ArtifactTypeView,
    CardTypeView,
    Child,
    Cycles,
    DecisionView,
    Facts,
    Gap,
    GateView,
    Reading,
    Sort,
    Targets,
    WaitingView,
)
from debussy.git import Gh, Issue, Pull, Ref, is_pull, pulled
from debussy.journal import ALL, Entry, Every, Journal, Line, Reader, Wait
from debussy.kernel.caller import DIRECTOR, Caller, engine, is_director, shown
from debussy.kernel.clock import now, seconds, shifted
from debussy.kernel.errors import DomainError, Kind, invalid, not_found, refused
from debussy.kernel.media import Media, read_text
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_text, checked_title, clipped_title
from debussy.runners import Runners
from debussy.session import Attachment, Sessions, SessionView, Told, Tree, TreeNode, check_files, with_files
from debussy.worksite import Changes, Worksites

RECAP_MAX = 50_000  # a recap, a file: a few pages at most
REVISION_LINES_MAX = 5_000  # a text longer than this, either version, is served without its revision: a line diff is quadratic at worst
RECIPES = "recipes"  # where a recipe's `{out}` folders are made, in the card's worksite home (ADR 0099)


class _Passed(Exception):
    """A line that changed the gate of a decision since it was read (`Cards.decide` turns it into STALE once the lock is released)."""

    def __init__(self, line: Entry, seen: int) -> None:
        super().__init__()
        self.line, self.seen = line, seen


@dataclass(frozen=True)
class _Made:
    """A change made to a card's record (`Cards.set`), as its rule hands it back once the field is written: when, the line its journal
    takes (its kind, its text, its data), and what follows with the lock released, given the card as it is then."""

    at: str
    kind: str
    text: str = ""
    data: dict[str, str] | None = None
    then: Callable[[CardEntry], object] | None = None


@dataclass(frozen=True)
class _Pen:
    """What `Cards.write` hands a kind's rule in its transaction: `put`, the one write to the card's journal (the entry comes back
    placed, so a rule that writes two reads the first), and `keep`, the files a line carries kept by the card (their names, ADR 0080)."""

    put: Callable[[Entry], Entry]
    keep: Callable[[Sequence[Attachment]], builtins.list[str]]


@dataclass(frozen=True)
class _Seen:
    """What a review read on one pull request (card 319): the branch and commit of the diff, its comments each at its place, and the
    artifact of the pull request each file was read on (`on`)."""

    branch: str
    commit: str
    found: Sequence[ln.Spotted]
    on: Mapping[str, int]


@dataclass(frozen=True)
class _Penned:
    """What a kind's rule hands back once its lines are in the journal: `view`, the answer `Cards.write` gives, built with the lock
    released from what the telling came to (`told`, `why`); `said`, what is told (empty: no one) and `route`, to whom (none: the card's
    handler); `then`, what follows first with the lock released."""

    view: Callable[[str, str], object]
    said: str = ""
    route: d.Route | None = None
    then: Callable[[], object] | None = None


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
    return session is not None and session.busy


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
    AWAITING_AGE_S = (
        15.0  # how long `awaiting` may say again what it said while the ledger has not moved (the console polls at 30 s at most)
    )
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
        post_of: Callable[[str], str | None],
        media: Path,
        clock: Callable[[], str] = now,
        wake: Awake = lambda board, state: None,
        jobs: Callable[[], Sequence[Job]] = lambda: (),
        history: Callable[[Sequence[str]], Sequence[Job]] = lambda owners: (),
        github: Callable[[str, IssueGroupView, bool], tuple[Issue, ...]] | None = None,
        pulls: Callable[[str, bool], Pull | None] | None = None,
        pull_list: Callable[[str, tuple[str, ...], str, bool], tuple[Pull, ...]] | None = None,
        folders: Path | None = None,
        env: Callable[[], Mapping[str, str]] = lambda: dict(os.environ),
        copies: Path | None = None,
        where: Callable[[str], str] = lambda key: "",
        runners: Runners | None = None,
        copy_url: Callable[[str], str] | None = None,
        merges: Callable[[str, bool], Mapping[int, str]] | None = None,
        benches: Path | None = None,
    ):
        """`cycle_for`: the cycles of a board, what its cards are judged by (`Boards.cycles`, handed by the composition root: ADR 0065,
        D10); `post_of`: the post a steward holds by the thread it was born with (`Boards`' rule, handed by the composition root: Card composes no name and cuts none), read for the route of an answer and for who worked on a card; `media`: where the cards' files are kept (`<runtime>/media/cards`, a folder per card: its artifacts' by the module Artefact,
        its recaps'); `wake`: whom a card entering a state of a board is told to, if anyone (a post, the
        composition root's: Card names no post); `jobs`: the live jobs of the queue (the composition root's: Card names no Queue), read once a read with the lock released; `history`: every job some sessions asked, live or ended, read for a timeline with the lock released; `github`: the issues of a board's group in a repository, read on GitHub by its filters
        (default: `git.Gh().issues`, the `gh` of this machine; its second argument is `fresh`); `pulls`: the state of a pull request at an address (default: `Gh().pull`, same); `pull_list`: the open pull requests of a repository that carry labels, for an assignee (default: `Gh().pulls`, same); `folders`: where each card has its worksite, its handler's folder and its work folders
        (`<runtime>/cards`, ADR 0075, 0083; None: its handler works in the board's clone, as before); `env`: the environment a card's server
        is launched with (`Work.apart`, ADR 0097); `copies`: where the seat keeps its copies of the repositories it reads (`<runtime>/copies`,
        card 226), `where`: the atelier a card's key works at, empty for the seat (a test's; else `runners`' say: its handler's, else its Director's: ADR 0106), `runners`: the register where a card's Director has its atelier (`Runners.of`) and the orders of its folder are written, `copy_url`: where a copy comes from
        (default: GitHub's); `merges`: the merge commit of each merged pull request of a repository, by number (default: `Gh().merges`, the `gh` of this machine; its second argument is `fresh`); `benches`: where each card has its bench (`<runtime>/benches`, card 333; None: none)."""
        self._wake, self._cycle_for, self._jobs_of, self._history = wake, cycle_for, jobs, history
        self._post_of = post_of
        self._runners = runners
        gh = Gh()
        self._github = github or issues_by(gh)
        self._said_where = where
        self._pulls = pulls or gh.pull
        self._pull_list = pull_list or pulls_listed(gh)
        self._worksite = Worksites(
            folders,
            pulls or gh.pull,
            env,
            copies=copies,
            where=self._runner_at,
            runners=runners,
            copy_url=copy_url,
            merges=merges or (lambda repository, fresh: gh.merges(repository, fresh)),
            benches=benches,
        )  # where each card works (ADR 0083)
        self._store, self._sessions, self._agents, self._boards, self._clock = CardStore(ledger), sessions, assignments, boards, clock
        self._ledger = ledger
        self._awaited: dict[tuple[str, Caller], tuple[str, str, AwaitingCards]] = {}  # what `awaiting` last said, by board and caller
        self._media = Media(media)  # a recap's file (ADR 0055); an artifact's are its module's
        self._artifacts = Artifacts(ledger, media=media)
        self._journals = Journal(ledger)  # its journal: the module's, as the owner `card:<n>` (ADR 0062)
        self._lock = ledger.lock
        self._raised()  # the counter above every card folder here, whatever the ledger remembers (card 322)
        self._pass = Pass(
            self._store,
            self._lock,
            assignments,
            boards,
            self._journals,
            cycle_for=cycle_for,
            wake=wake,
            gaps=self._live_gaps,
            mothers=self._mothers,
            clock=clock,
            media=media,
            worksite=self._worksite,
        )
        self._kinds: dict[type, tuple[Callable[[str, Any], object] | None, Callable[[CardEntry, Any, Caller, _Pen, Any], _Penned]]] = {
            Write: (lambda key, line: self._asker(key, line.to), self._written),  # read first: whom the line it answers asked
            Decide: (self._sources_of, self._decided),  # read first, as a send of comments: the sources of the files commented at a line
            Ask: (None, self._demanded),
            Progress: (None, self._progressed),
            Branch: (None, self._branched),
            Comments: (self._sources_of, self._commented),
            Review: (self._diff_of, self._reviewed),  # read first: the diff of the card's branch, and each comment's place in it
            Answers: (None, self._replied),
            ln.Measure: (None, self._measured),
        }  # each kind of line `write` takes: what it reads first with the lock released, and its rule in the transaction
        self._births: dict[type, Callable[[Any, Caller], bi.Newborn]] = {
            NewCard: self._plain,
            Arm: self._armed,
            Pulled: self._pulled,
            Learn: self._learning,
            NewRequest: self._requested,
            RoutineRun: self._of_routine,
        }  # each birth `create` takes: what it reads first with the lock released, and the entry its rule makes of it
        self.servers = Servers(  # the servers of the cards, an interface of its own (ADR 0097): the gateway's alone
            self._lock,
            self._worksite,
            cycle_for=cycle_for,
            card=lambda key, live: self._live(key) if live else self._need(key),
            held=self._held,
            work=self._work_folder,
            at=self._at,
            runner=lambda key: self._runner_name(self._runner_at(key)),
        )
        self.merges = Merges(  # the merge of a card's pull requests, an interface of its own (card 471): the gateway's alone
            self._lock,
            self._store.transaction,
            self._worksite,
            cycle_for=cycle_for,
            card=self._live,
            held=self._held,
            names=lambda c: {r.id: r.repository for r in self._boards.repositories(c.board)} if c.board else {},
            entries=lambda card: self._journals.of(d.owner(card)),
            write=self._journals.write,
            pull=lambda url: self._pulls(url, True),
            at_work=self._at_work,
            tell=self._pass.tell_handler,
            clock=self._clock,
        )

    # ------------------------------------------------------------------------------------------------------------------ writes

    def _raised(self) -> None:
        """Wired, the counter of cards is put above the biggest card folder or bench this machine holds: a ledger restored from an older
        backup remembers fewer cards than there are folders, and would give a number again. Read from the disk with the lock released,
        written under it only when the counter is under (ADR 0064, D6 bis)."""
        held = [int(k) for k in self._worksite.keys() if k.isdecimal()]  # noqa: SIM118 (Worksites.keys is not a dict's)
        if not held:
            return
        with self._lock:
            if self._store.counter() < max(held):
                with self._store.transaction():
                    self._store.floor(max(held))

    def create[R](self, birth: Born[R], caller: Caller = DIRECTOR) -> R:
        """A card born, each way of being born a type of its own (`births.py`: `NewCard`, `Arm`, `Learn`, `NewRequest`,
        `RoutineRun`) and every one the same way: who may ask it (`births.permitted`: a learning is the Director's), what its kind
        reads first, the lock released, and the entry its rule makes of it (`_births`: it refuses, or hands a `Newborn`); in ONE
        transaction the card written on its board, of its type, at its birth state, its files kept and its journal opened (`_born`);
        then, the lock released, its handler started, if its type gives one (`_hand`), and the birth's own answer: the card, and for
        a request the session of its handler with it."""
        bi.permitted(birth, caller)
        card = self._add(self._births[type(birth)](birth, caller), caller)
        return cast(R, Requested(card=card, session=self._handler_session(card.id)) if isinstance(birth, NewRequest) else card)

    def _plain(self, req: NewCard, caller: Caller) -> bi.Newborn:
        """Read first for a card created by hand: when it asks a tuning, that its type exposes it (NOT_TUNABLE), before anything is written."""
        tuned = self._agents.tuning(self._tunable(req.board, req.type).role, req.tuning) if req.tuning else None
        return bi.plain(req, caller, tuned)

    def _tuned(self, c: CardEntry, t: CardTypeView | None) -> Tuned | None:
        """The tuning the handler of `c` runs with, from Agent (ADR 0115): what the card asked laid over its agent's file, each value with its
        origin, the harness's `models` and its name; nothing when its type offers none. It says what the card was given, whatever the
        account of its harness is now."""
        if t is None or t.handler is None or not t.handler.tunable:
            return None
        asked = Tuning.model_validate_json(c.tuning) if c.tuning else None
        try:
            return self._agents.tuning(t.handler.agent, asked, check=False)
        except DomainError:  # a harness the instance no longer runs: the page reads without it
            return None

    def _tunable(self, board: str, type: str) -> Posting:
        """The post of the handler of `board`'s card type `type` (empty: the board's first) when it offers a tuning; else INVALID `NOT_TUNABLE`."""
        post = self._boards.rules(board).cards.handler(type.strip()) if board.strip() else None
        if post is None or not post.tunable:
            raise invalid("NOT_TUNABLE", f"le type {type or 'par défaut'} du board {board or '(aucun)'} n'offre pas de réglage")
        return post

    def tuning(self, board: str, type: str = "", harness: str = "") -> Tuned:
        """The tuning a card of this type of `board` is offered (card 353): the defaults of the agent that takes it and where each comes
        from, and the harnesses it may be tuned to, as the form of a new card shows them; INVALID `NOT_TUNABLE` when the type offers none.
        Given a `harness`, what that one clears and does not hold of the agent's file (the warning shown when it is chosen). Read when the form
        opens and when a harness is chosen, never polled."""
        return self._agents.tuning(self._tunable(board, type).role, Tuning(harness=harness) if harness else None)

    def _armed(self, req: Arm, caller: Caller) -> bi.Newborn:
        """Read first for a card armed from an issue: its board's group and that group's issues, on GitHub now (`_issues`)."""
        board = checked_id(req.board)
        return bi.armed(req, board, *self._issues(board, req.group, fresh=True), caller)

    def _pulled(self, req: Pulled, caller: Caller) -> bi.Newborn:
        """Read first for a card armed from a pull request: the address read into one of the board's repositories, then the pull request on
        GitHub now (`fresh`), the lock released. NOT_FOUND `PULL` when GitHub does not know it; ARMED is judged in the transaction (`_born`)."""
        board = checked_id(req.board)
        repo_id, repository, number = bi.located(req.pull, [(r.id, r.repository) for r in self._boards.repositories(board)])
        url = d.pull_url(d.pull_ref(repository, number))
        if (found := self._pulls(url, True)) is None:
            raise not_found("PULL", f"GitHub ne connaît pas la PR {d.pull_ref(repository, number)}")
        return bi.pulled(req, board, (repo_id, repository), number, found, caller)

    def _learning(self, req: Learn, caller: Caller) -> bi.Newborn:
        """Read first for a learning: the instance's own board (NO_SELF_BOARD), the brief Agent composes from the assignments chosen
        (its refusals pass as they are: UNKNOWN, NOTHING) and the agent's name. A card of that agent's learning still open is refused
        in the transaction (LEARNING, `_born`)."""
        board = self._self_board("un apprentissage")
        brief = self._agents.learning_brief(req.agent, req.learning)
        return bi.learning(req, board, brief, self._agents.agent_names([req.agent])[req.agent], caller)

    def _requested(self, req: NewRequest, caller: Caller) -> bi.Newborn:
        """Read first for a request for an evolution: the instance's own board (NO_SELF_BOARD), and that the place it is asked from
        exists (ORIGIN)."""
        kind, ref = bi.origin(req)
        board = self._self_board("une demande d'évolution")
        self._origin_exists(kind, ref, req.asked_from)
        return bi.requested(req, board, caller)

    def _of_routine(self, req: RoutineRun, caller: Caller) -> bi.Newborn:
        """Read first for a routine's card opened now: the routine its board declares under that id (ROUTINE)."""
        board = checked_id(req.board)
        return bi.of_routine(board, self._declared(self._boards.rules(board), req.routine), caller)

    def _self_board(self, what: str) -> str:
        """The instance's own board, or refused (NO_SELF_BOARD) when it has none: what a learning and a request share."""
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

    def set(self, key: str, change: Change, caller: Caller = DIRECTOR) -> CardView:
        """One field of the card's record changed (`change.py`: its state, its type, its title, archived, put aside), every change
        the same way: who may ask it (`change.permitted`), the caller's own card (`_own`), its value (`change.checked`); in ONE
        transaction the card read, the change's own rule (`_to_state`, `_to_type`, `_titled`, `_themed`, `_archived`, `_aside`: it refuses, or
        finds nothing to change, or writes the field) and ONE line of the journal that says who and why; then, the lock released, what
        follows that change, and the card as it is. A change that changes nothing writes no line and is followed by nothing."""
        ch.permitted(change, caller)
        self._own(key, caller)
        change = ch.checked(change)
        rule = {
            "state": self._to_state,
            "type": self._to_type,
            "title": self._titled,
            "theme": self._themed,
            "archived": self._archived,
            "aside": self._aside,
        }
        with self._lock, self._store.transaction():
            made = rule[change.field](self._need(key), change, caller)
            c = self._need(key)
            if made is not None:
                self._journals.write(Entry(d.owner(c.id), made.at, caller, made.kind, made.text, data=made.data or {}, state=c.state))
        if made is not None and made.then is not None:
            made.then(c)
        return self._view(c)

    def _to_state(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's state becomes a word its board admits, from where the card is (any well-formed word on no board); refused on an
        archived card. Then the board's pass: who is announced, the stage's steward, who is woken, a parent card's reunion."""
        if c.archived_at is not None:
            raise refused("ARCHIVED", f"carte {c.id} archivée : son état ne change plus")
        if c.state == change.to:
            return None
        if c.board:
            self._cycle_for(c.board).cards.admit(self._facts(c, *self._journal(c.id)), change.to)
        at = self._clock()
        self._store.set_state(c.id, change.to, at)

        def moved(now: CardEntry) -> None:
            self._pass.announce(now.board, caller)
            self._pass.wakes(now.board, caller)
            if now.parent:
                # any open gate that reads the sub-cards (`children`, ADR 0069 D7 bis) is told, not only the last to end
                self._pass.reunions(now.board, caller)
            self._boards.entered_state(now.board, caller)  # then Board's: the stage steward of the state, or the archivist (card 410, T2)

        return _Made(at, "state", change.to, then=moved if c.board else None)

    def _to_type(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's type becomes one its board declares whose path holds the card's state, any for a card off its type (its board's
        rules, `retype`). What it carries already stays (never rewritten); its new type says what may be added. Told to its handler,
        unless it changed it itself."""
        self._unarchived(c)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'a pas de type")
        if (c.type or self._cycle_for(c.board).cards.type().id) == change.to:
            return None
        t = self._cycle_for(c.board).cards.retype(self._facts(c, *self._journal(c.id)), change.to)
        at = self._clock()
        self._store.set_type(c.id, t.id, at)
        told = f"Ta carte {c.id} « {c.title} » est désormais une carte « {t.label} » (`{t.id}`)."
        return _Made(at, "type", t.id, then=lambda now: self._tells(now, told, caller))

    def _titled(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's title becomes one line (as at its creation); the journal keeps the old one in its `renamed` line, and its
        `created` line is never rewritten. The title is a label: nothing is derived from it. A title the Director gave is his alone
        to change. Told to its handler, unless it renamed it."""
        self._unarchived(c)
        if not is_director(caller) and j.directors_title(self._journals.last([d.owner(c.id)], j.TITLED).get(d.owner(c.id))):
            raise refused("DIRECTOR_TITLE", "le Directeur a donné ce titre : lui seul le change")
        if c.title == change.to:
            return None
        at = self._clock()
        self._store.set_title(c.id, change.to, at)
        told = f"Ta carte {c.id} a été renommée : « {c.title} » devient « {change.to} »."
        return _Made(at, "renamed", change.to, {"from": c.title}, then=lambda now: self._tells(now, told, caller))

    def _themed(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's theme becomes one short line (ADR 0111); the journal's `theme` line keeps the old one. A theme the Director gave
        is his alone to change. Unlike every other change it is made on an archived card too: the card was delivered, and its theme
        is how it is found. A theme that folds like one the board's cards carry takes that spelling. Its handler is not told: the
        card is done, and a message would wake a session for nothing."""
        owner = d.owner(c.id)
        if not is_director(caller) and j.directors_theme(self._journals.last([owner], ("theme",)).get(owner)):
            raise refused("DIRECTOR_THEME", "le Directeur a donné ce thème : lui seul le change")
        to = next((t for t in self._store.themes(c.board) if ch.fold(t) == ch.fold(change.to)), change.to) if change.to else ""
        if c.theme == to:
            return None
        at = self._clock()
        self._store.set_theme(c.id, to, at)
        return _Made(at, "theme", to, {"from": c.theme})

    def _archived(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """Archived: out of the default lists and off its board; the card and its journal are kept. Idempotent: the first archiving
        stays, with its reason. Its assignments and their sessions stay its own and run on; its servers (ADR 0097) are stopped once
        the archiving is made, the lock released. Back: in the lists and on its board, at the state it was archived at (a stray if
        its board no longer declares it), its state free to change again; a card not archived is left as it is."""
        if change.on == (c.archived_at is not None):
            return None
        at = self._clock()
        self._store.archive(c.id, at if change.on else None, at)
        if not change.on:
            return _Made(at, "unarchived", change.reason)
        return _Made(at, "archived", change.reason, then=lambda now: self._worksite.stop(str(now.id), why="archive"))

    def _aside(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """Put aside by the Director (ADR 0059): no run starts for the card and Card tells its handler nothing until it is back (what
        it is told is kept); a run under way finishes, nothing is killed, and Session, which knows no card, holds nothing back. It
        holds no place of its board, and is neither asked of the Director nor late. Back at work: its handler is told, in one
        message, what was said to it meanwhile, and a card that waited for a place takes its turn by its number, never the place it
        had. Idempotent: a card already put aside keeps its first pause. Refused on an archived card."""
        self._unarchived(c)
        if change.on == (c.id in self._store.paused([c.id])):
            return None
        if change.on:
            at = self._clock()
            self._store.set_pause(c.id, at, change.reason)
            return _Made(at, "paused", change.reason)
        held = self._store.clear_pause(c.id)
        return _Made(self._clock(), "resumed", then=lambda now: self._tells(now, d.resumed(now, held), caller))

    def _tells(self, c: CardEntry, text: str, caller: Caller) -> None:
        """What follows a change, told to the card's handler; nothing to say, nothing told."""
        if text:
            self._pass.tell_handler(c, text, caller)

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
        in the same transaction, a `type` line before the `split` one, and is refused (`PATH`) when that type's path misses its state. The card is also refused (`NO_REUNION`) when its mother type has no gate that reads the sub-cards ahead of it at its state (card 418).
        Then each sub-card's handler is started in order, and this card's is told, unless it did it itself."""
        self._own(key, caller)
        home = self._home_director(caller)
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
                new = CardEntry(
                    title,
                    "",
                    brief=p.brief.strip(),
                    board=m.board,
                    requester=caller,
                    parent=m.id,
                    director=d.born_director(caller, home, m.director),
                )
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

    def known(self, owners: Sequence[str]) -> dict[str, Known]:
        """What the ledger holds of each card among these owners (`card:<n>`), read at once: its title, its board, its state, and whether
        the Director put it aside (ADR 0059); any other owner, or a card there is none of, is left out; an archived card is read too. The one
        light read of a card for the bricks below, which the composition root hands them: the name Agent shows of an assignment's
        owner (card 89), the launch it leaves alone after a quota cut (ADR 0094, D5), the place Session ranks a wait by (ADR 0038),
        the board a delegation is bounded to (ADR 0079). One query, no journal."""
        numbers = {o: int(ref) for o in owners if o.startswith("card:") and (ref := o.partition(":")[2]).isdigit()}
        if not numbers:
            return {}
        with self._lock:
            found = self._store.known(numbers.values())
        return {o: Known(*found[n]) for o, n in numbers.items() if n in found}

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

    def purge(self, board: str) -> list[str]:
        """Every card of a board that is deleted removed, archived ones too, with its journal, its deposits' rows and files, and what
        Card kept of it; its sessions (and its assignments' and delegations') stopped if they run and archived first, never destroyed:
        one that cannot be stopped refuses and nothing is removed. The board's own act, handed down by the
        composition root; a card of another board is not touched, and what the pass would have told is not told. Answers
        the work folders kept because their work is not pushed (`Worksites.clear`); how many cards go is `held`'s to say, before."""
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
        return kept

    def _work_folder(self, c: CardEntry, a: ArtifactTypeView) -> tuple[str, Path | None]:
        """The home of card `c`'s worksite (empty: it has none) and, in it, the work folder of the repository of artifact type `a`, the
        tree's root (None: no worksite, or a repository the board declares no more). The one place a type's work folder is looked up.
        Called with the lock released."""
        ids = [r.id for r in self._boards.repositories(c.board)]
        place = self._worksite.open(str(c.id), ids)
        if place is None:
            return "", None
        if a.repository and a.repository not in ids:
            return place.home, None
        return place.home, Path(place.works[ids.index(a.repository) if a.repository else 0])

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
        home, work = self._work_folder(c, a)
        if not home:
            raise not_found("WORKSITE", f"carte {c.id} : pas de dossier de travail, rien n'y tourne")
        if work is None:
            raise not_found(code, f"« {a.label} » tourne dans le dépôt {a.repository!r}, que le board ne déclare plus")
        folder = work / a.cwd if a.cwd else work
        if not folder.is_dir():
            raise not_found(code, f"le dossier {folder} n'existe pas : le worktree de la carte est-il là ?")
        return home, work, folder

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
        if len(reason) > d.LINE_MAX:
            raise invalid("TEXT", f"une raison de relève : {d.LINE_MAX} caractères au plus")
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
        if self._at_work(c):  # a session of the handler that waits for a place has no run to cut: the relief hands it over
            raise refused("WORKING", f"carte {c.id} : son handler ou une de ses délégations travaille, arrête d'abord le run")
        cwd, repositories, runner = self._pass.workplace(c)
        tell = self._pass.address(c, o, cwd, d.relieving(c, self._silent_since(c)), repositories, runner=runner)
        told = self._agents.tell(AgentRelief(key=old.key, tell=tell, why=reason), caller)
        new = self._pass.handler(c.id)
        with self._lock, self._store.transaction():
            data = {"former": old.key, "new": new.key if new else ""}
            self._journals.write(Entry(d.owner(c.id), self._clock(), caller, "relieved", reason, data=data, state=c.state))
        return told

    def _at_work(self, c: CardEntry) -> bool:
        """Whether the card's handler or one of its delegations is at work (a session that waits for a place is not): what the relief and the merge of a
        pull request both refuse. The one place that says it."""
        handler = self._pass.handler(c.id)
        below = self._agents.reach([f"card:{c.id}"], MAX_DELEGATION_DEPTH)[f"card:{c.id}"].below()
        return bool(handler and handler.working) or any(s.busy for s in below)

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
        return RecapView.of(c.id, read_text(path), line, self._names([line.actor]))

    def deposit(
        self,
        key: str,
        type: str,
        files: Sequence[Path] = (),
        caller: Caller = DIRECTOR,
        *,
        url: str = "",
        title: str = "",
        interactive: bool = False,
        commit: str = "",
        path: str = "",
    ) -> list[ArtifactView]:
        """`files`, or the link `url`, deposited on the card as artifacts of `type`, which its board declares, or which is free (`free:<word>`, ADR 0021 amended, card 340): one version of that type.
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
        a = j.free_type(type, link=bool(url.strip())) or self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type)
        if a.recipe and a.form not in (
            "server",
            "link",
        ):  # a link that cites a recipe is deposited by hand: the recipe merges what it names (card 471)
            raise refused(
                "RECIPE",
                f"« {a.label} » est produit par sa recette : Debussy la lance et dépose ce qu'elle écrit, il ne se dépose pas à la main",
            )
        interactive = self._interactive(a, interactive)
        walk = a.form == "file" and a.walkthrough
        if walk and len(commit.strip()) < 7:
            raise invalid(
                "COMMIT",
                f"« {a.label} » raconte un commit : donnez --commit, au moins 7 caractères (celui de la tête poussée de la branche)",
            )
        if a.form == "link" and (files or not url.strip()):
            raise invalid("ARTIFACT", f"« {a.label} » est un lien : donnez --url, pas --file")
        if a.form not in ("link", "server") and (url.strip() or title.strip()):
            raise invalid("ARTIFACT", f"« {a.label} » se dépose comme un fichier : donnez --file, ni --url ni --title")
        with self._artifacts.prepare(
            f"card:{c.id}", declared_type(a), files, url=url, title=title, interactive=interactive, commit="" if walk else commit, path=path
        ) as ready:
            if a.plan:
                self._cross(c, ready)
            if walk:
                sha, ready = self._toured(c, ready, commit.strip())
                return self._put(key, a, ready, caller, {"commit": sha})
            return self._put(key, a, ready, caller)

    def _toured(self, c: CardEntry, ready: Sequence[tuple[str, Any]], commit: str) -> tuple[str, builtins.list[tuple[str, Any]]]:
        """A walkthrough prepared for deposit, read against the diff of the card's branch as git says it now, the lock released: `commit` is
        the branch's last one (refused `COMMIT`: it moved, or nothing is pushed) and each anchor falls in the diff (`lines.told`, refused
        `DIFF_FILE` or `DIFF_LINE`). Returns the commit read and the deposits with their anchors printed."""
        with self._lock:
            journal, held = self._journal(c.id)
        wants, changes = self._branch(c, journal, held)
        if changes.branch and not (changes.commit and (commit.startswith(changes.commit) or changes.commit.startswith(commit))):
            raise refused(
                "COMMIT",
                f"carte {c.id} : la branche {changes.branch} est au commit {changes.commit[:12] or '(rien de poussé)'}, pas à {commit}",
            )
        gap = self._nothing(wants, changes)
        told = [(name, replace(x, steps=ln.told(c.id, x.steps, changes.branch, changes.files, gap))) for name, x in ready]
        return changes.commit, told

    def _cross(self, c: CardEntry, ready: Sequence[tuple[str, Any]]) -> None:
        """A plan prepared for deposit, crossed with the criteria the card's last framing promises (card 311); a framing that promises none
        (none yet, or deposited before the contract) leaves nothing to cross. Refused `CONTRACT`, nothing written."""
        with self._lock:
            held = self._held(c.id)
        found = ct.promised(held, self._cycle_for(c.board).cards.type_of(Facts(type=c.type)).artifacts)
        if found is not None:
            ct.crossed(found[1], [t for _, deposit in ready for t in deposit.tickets])

    def _put(
        self, key: str, a: ArtifactTypeView, ready: Sequence[tuple[str, Any]], caller: Caller, made: Mapping[str, str] = {}
    ) -> builtins.list[ArtifactView]:
        """What a deposit prepared (`ready`) writes, in one transaction: a line of the journal and a row of the table each, or none. The one
        write of a deposit, by hand (`deposit`) or by a recipe (`produce`, whose `made` the lines carry)."""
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

    def source(self, key: str, n: str) -> ArtifactSource:
        """The text of the file of the artifact at line `n` of the card's journal, line by line (what a comment's `line` counts), read
        with the lock released. Only a file of the form `file` has one, and only a text. With it, `revision`: that text compared with the
        same file of the version just before (`previous`), None when there is none, or it is pruned or no text."""
        lines, card, back = self._source(key, int(n) if n.isdigit() else -1)
        before = self._lines_before(card, back)
        if before and max(len(before[1]), len(lines)) > REVISION_LINES_MAX:
            before = None
        return ArtifactSource(lines=lines, revision=None if before is None else revised(before[1], lines, before[0]))

    def _source(self, key: str, n: int) -> tuple[list[str], int, tuple[int, Artifact] | None]:
        """The lines of artifact `n`, its card, and the artifact of the version just before it with that version's number (`previous`).
        The journal's seals are read under the lock, as `deposited` does, the file with it released."""
        with self._lock:
            c = self._need(key)
            journal, held = self._journal(c.id)
            a = held.get(n)
            words = self._words([c]).get((c.board, c.type), Words())
            back = None if a is None else pr.previous(a, held.values(), j.seals(journal, words))
        if a is None:
            raise not_found("ARTIFACT", f"carte {c.id} : pas d'artefact {n}")
        dep = a.deposit
        if dep.url or dep.shot or self._form(c, dep.type) != "file":
            raise invalid("COMMENT_FORM", f"carte {c.id} : l'artefact {n} n'est pas un fichier de texte, il n'a pas de ligne à commenter")
        f = self.artifact(key, str(n))  # a pruned file, a file gone: not found
        try:
            lines = j.source_lines(Path(f.path).read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            raise invalid("COMMENT_FORM", f"carte {c.id} : l'artefact {n} n'est pas du texte") from None
        return lines, c.id, back

    def _lines_before(self, card: int, back: tuple[int, Artifact] | None) -> tuple[int, list[str]] | None:
        """The lines of the artifact `back` (a version and its file), None when it is no more there or not a text."""
        if back is None or back[1].pruned or not back[1].deposit.file:
            return None
        path = self._artifacts.path(f"card:{card}", back[1])
        try:
            return back[0], j.source_lines(path.read_text(encoding="utf-8"))
        except OSError, UnicodeDecodeError:
            return None

    def _branch(
        self,
        c: CardEntry,
        journal: Sequence[Entry],
        held: Mapping[int, Artifact],
        only: str | None = None,
        pull: int = 0,
        alone: bool = False,
    ) -> tuple[list[bs.Want], Changes]:
        """What the card's diff is read on and what it read, now, in its worksite: for the board's clones, the default repository's, where
        its cards work (the instance's repository while it has no clone), then each connected repository's that is cloned (`only`: just that one), the `Want` of
        each (`branches.wanted`, from what the card declared in `journal`) and what was read there. `pull` is the artifact of the pull request the
        Director chose (0: none): one that is no pull request of a repository read here is refused, `PULL`, before git or GitHub is asked; `alone`
        reads only the repository of that pull request (a review's comments are checked against it alone), and is refused, `PULL`, when that pull request is not the one read. Its files are named by the repository's id (`api/src/x.py`)."""
        if not c.board:
            if pull:
                raise not_found("PULL", f"carte {c.id} : cette PR n'est pas l'une de celles que la carte a déposées dans un dépôt lu")
            return [], Changes()
        repositories = self._boards.repositories(c.board)
        default = next((r for r in repositories if r.default), None)
        default_id = default.id if default else ""
        clones = [
            (default_id, True, self._boards.workdir(c.board), default.repository if default else ""),
            *((r.id, False, r.path, r.repository) for r in repositories if not r.default and r.present),
        ]
        declared = j.declared(journal)
        deposits = [(n, a.deposit.url) for n, a in sorted(held.items()) if is_pull(a.deposit.url)]
        names = {r.id: r.repository for r in repositories}
        tied = bs.pulls_of(deposits, names)
        if pull:
            pull = bs.pull_named(deposits, names, pull)
            where = {repo for repo, *_ in clones for n, _ in tied.get(repo, ()) if n == pull}
            if not pull or not where:
                raise not_found("PULL", f"carte {c.id} : cette PR n'est pas l'une de celles que la carte a déposées dans un dépôt lu")
            if alone:
                only = next(iter(where))
        clones = [x for x in clones if only is None or x[0] == only]
        pulls = {
            repo: [
                (n, url, self._worksite.pull(url) if len(tied[repo]) > 1 or not all(declared.get(repo, ("", ""))) else None)
                for n, url in tied[repo]
            ]
            for repo, *_ in clones
            if repo in tied
        }
        lent: dict[str, tuple[str, str]] = {}  # what the parent card declared, read in her journal: GitHub is not asked (ADR 0109)
        if c.parent:
            with self._lock:  # `_branch` runs with the lock released
                lent = j.declared(self._journals.of(d.owner(c.parent)))
        wants = bs.wanted(c.id, clones, declared, pulls, lent, pull)
        if alone and not any(
            w.artifact == pull for w in wants
        ):  # a pull GitHub cannot read is read as the default: a review is refused, not moved there
            raise not_found("PULL", f"carte {c.id} : cette PR n'a pas pu être lue, les commentaires ne sont pas posés sur une autre")
        found = self._worksite.changes(str(c.id), [(w.prefix, w.name, Path(w.clone), w.head, w.base) for w in wants])
        return wants, found

    @staticmethod
    def _nothing(wants: list[bs.Want], changes: Changes) -> str:
        """What stops a diff, as a refusal says it: the first thing missing in the clones read, and where it was looked for; empty when nothing is."""
        for w, read, copied, fresh in zip(wants, changes.reads, changes.copied, changes.fresh, strict=True):
            if (s := bs.said(w, read, copied, fresh)).missing:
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

    def write[R](self, key: str, lines: Writes[R], caller: Caller = DIRECTOR) -> R:
        """A line written to the card's journal, each kind a type of its own (`lines.py`: `Write`, `Decide`, `Ask`, `Progress`,
        `Branch`, `Measure`, and `Comment`, `ReviewComment`, `Answer`, one or a send of several) and every kind the same way: who may write it
        (`lines.permitted`: the Director's kinds refused first), the caller's own card (`_own`), the line as it is kept
        (`lines.checked`), what its kind reads first, the lock released (`_kinds`); in ONE transaction the card read, not archived,
        the kind's own rule (`_written`, `_decided`, `_demanded`, `_progressed`, `_branched`, `_measured`, `_commented`, `_reviewed`, `_replied`:
        it refuses, or writes through the pen, which keeps its files too) all or none; then, the lock released, what
        follows, ONE message to whom the line is for (its handler, or whom it answers; a kind that says nothing tells no one), and the
        kind's own answer, with what the telling came to."""
        ln.permitted(lines, caller)
        self._own(key, caller)
        line = ln.checked(ln.sent(lines), caller)
        first, rule = self._kinds[type(line)]
        read = first(key, line) if first is not None else None
        try:
            with self._lock, self._store.transaction(), self._keeping() as keep:
                c = self._live(key)
                penned = rule(c, line, caller, _Pen(self._journals.write, partial(keep, c.id)), read)
        except _Passed as late:  # raised with the lock released: the names of the sessions are read apart
            raise self._stale(late.line, late.seen) from None
        if penned.then is not None:
            penned.then()
        told, why = self._pass.tell_asker(c, penned.route or d.Route(), penned.said, caller) if penned.said else ("", "")
        return cast(R, penned.view(told, why))

    def _written(self, c: CardEntry, line: Write, caller: Caller, pen: _Pen, route: d.Route) -> _Penned:
        """A line of a kind the card's type declares and lets this caller write (its board's rules, `allow_write`); the core's own
        kinds have their types. Told to its handler, unless it wrote it itself, or it answers a line: then told to whom asked
        (`route`, read first: `_asker`), the line keeping its decision (`for`)."""
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, son journal ne prend que ce que le core écrit")
        cycles = self._cycle_for(c.board)
        before = self._facts(c, *self._journal(c.id))
        k = cycles.cards.allow_write(before, line.kind, caller.kind, line.to)
        names = pen.keep(line.files)
        kept = {"for": route.key} if route.key else {}
        e = pen.put(j.written(c.id, self._clock(), caller, k.id, line.text, line.to, c.state, kept, names))
        after = self._after_answers(c) if self._facts(c, *self._journal(c.id)).interactive_at != before.interactive_at else ""
        body = d.line_told(k.label, line.to, line.text) + (f"\n{after}" if after else "")
        return _Penned(
            lambda told, why: Written(entry=self._line(c, e, caller, {c.board: cycles}), told=told, why=why),
            self._with_paths(c, body, names),
            route,
        )

    def _sources_of(self, key: str, line: Comments | Decide) -> dict[int, Sequence[str]]:
        """What a send of comments reads first, the lock released: the lines of each file commented at a line (`source`)."""
        return {r.artifact: self._source(key, r.artifact)[0] for r in line.comments if r.line}

    def _decided(self, c: CardEntry, line: Decide, caller: Caller, pen: _Pen, sources: Mapping[int, Sequence[str]]) -> _Penned:
        """A decision the Director takes on the card, if its board's rules allow it, and the demand asked with it, written after it.
        A session asks for one, never takes it (ADR 0065, D6). The journal is the truth; the message wakes its handler, and a
        refused message leaves the decision taken. Any decision ends the card's servers: starting one again costs nothing. It is
        taken on a reading (`line.seen`): a line that changed its gate since (`journal.GATE`) refuses it, STALE, before the board is
        asked (ADR 0102); the refusal is made of `_Passed`, which `write` turns into it once the lock is released."""
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de décision (son board les déclare)")
        journal, held = self._journal(c.id)
        if line.seen > max((e.id or 0 for e in journal), default=0):
            raise invalid(
                "SEEN", f"carte {c.id} : la ligne {line.seen} n'existe pas encore dans son journal : lis la carte avant de décider"
            )
        if j.gate(journal) > line.seen:
            raise _Passed(next(e for e in reversed(journal) if e.id is not None and j.changes_gate(e)), line.seen)
        rules = self._cycle_for(c.board).cards
        made, spoken = self._remarked(c, line.comments, caller, pen, sources)  # judged and kept, written after the decision is allowed
        note = ln.returned_note(line.note, [m.said for m in made]) if made else line.note.strip()
        ok = rules.allow(self._facts(c, journal, held), line.decision, line.option, note)
        ahead = rules.gates(self._facts(c, journal, held))
        names = pen.keep(line.files)
        choice = Choice(ok.decision, ok.option, note, ok.green)
        for m in made:
            pen.put(m.entry)
        e = pen.put(j.decision(c.id, self._clock(), caller, f"{ok.label} : {ok.option_label}", choice, c.state, line.seen, names))
        asked = self._ask(c, line.ask, caller, pen.put) if line.ask is not None else None
        taken = j.taken(e, self._names([caller]))
        opened = rules.gates(self._facts(c, *self._journal(c.id)))
        return _Penned(
            lambda told, why: Decided(taken=taken, told=told, why=why),
            self._with_paths(
                c,
                self._decision_message(taken.text, ok.green, line.note.strip(), made, spoken, asked.text if asked else "", ahead, opened),
                names,
            ),
            then=lambda: self._decided_then(c, caller),
        )

    @staticmethod
    def _decision_message(
        taken: str,
        green: bool,
        note: str,
        made: Sequence[ln.Remark],
        spoken: Sequence[str],
        asked: str,
        ahead: Sequence[GateView],
        opened: Sequence[GateView],
    ) -> str:
        """What the handler is told of a decision: the decision, with the summary for its note when comments came with it, then them."""
        text = ln.decision_told(taken, green, note, asked, ahead, opened)
        return text + (f"\n\n{ln.comments_told(spoken, made, decided=True)}" if made else "")

    def _decided_then(self, c: CardEntry, caller: Caller) -> None:
        """What follows a decision, the lock released: the card's servers end, and when it is a sub-card, its board's reunions are asked,
        for a Go moves no sub-card and may still open a gate that reads them (ADR 0069, D7 bis)."""
        self._worksite.stop(str(c.id), why="verdict")
        if c.parent:
            self._pass.reunions(c.board, caller)

    def _stale(self, line: Entry, seen: int) -> DomainError:
        """The refusal of a decision taken on a reading that `line` outdates: who wrote it, what, and the places (the CLI prints it)."""
        who = shown(line.actor, self._names([line.actor]))
        what = f"a décidé « {line.text} »" if line.kind == "decision" else f"a écrit « {line.text} » ({line.kind})"
        return refused("STALE", f"{who} {what} (ligne {line.id}) depuis votre lecture (ligne {seen}) : relisez la carte")

    def _demanded(self, c: CardEntry, line: Ask, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """What the Director asks for a step ahead of the card (the next one by default): artifacts of its type, each required or
        optional, a line of the core's kind `demand` (refused by its board when the step or a type is not one it serves). The board
        then keeps the card out of the step until the required ones are deposited after the demand. Told to its handler."""
        e = self._ask(c, line, caller, pen.put)
        return _Penned(lambda told, why: Written(entry=self._line(c, e, caller), told=told, why=why), ln.demand_told(e.text))

    def _ask(self, c: CardEntry, req: Ask, caller: Caller, put: Callable[[Entry], Entry]) -> Entry:
        """A demand written to the card's journal (`put`), in the caller's transaction: the Director's only, on a card of a board,
        judged by the board's rules on the card's facts (the step, the types)."""
        ln.permitted(req, caller)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de demande (son board en déclare les types d'artefact)")
        cycle = self._cycle_for(c.board).cards
        facts = self._facts(c, *self._journal(c.id))
        step = cycle.demand(facts, req.to.strip(), req.required, req.optional)
        labels = {a.id: a.label for a in cycle.type_of(facts).artifacts}
        text = ln.demand_text(step.label, step.required, step.optional, labels, step.briefs)
        return put(j.demand(c.id, self._clock(), caller, text, step.state, step.required, step.optional, c.state))

    def _progressed(self, c: CardEntry, line: Progress, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """Where the card is, in a few words on one line: a line of the core's kind `progress` (ADR 0023), the last one shown with
        its activity. Told to no one."""
        e = pen.put(Entry(d.owner(c.id), self._clock(), caller, "progress", line.text, state=c.state))
        return _Penned(lambda told, why: self._line(c, e, caller))

    def _measured(self, c: CardEntry, line: ln.Measure, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """The card's tree measured: one line `measured` of its journal (ADR 0072), compared with the final measures of its board's
        cards that ended in success, read in the transaction that writes it. Told to no one."""
        ended = self._final_measures(c.board, c.id)
        same = self._final_measures(c.board, c.id, line.suite)  # a range never mixes the fast suite and the full one
        figures: dict[str, list[float]] = {}
        for _card, line_of in same:
            for name, value in ms.figures(j.measurement(line_of)).items():
                figures.setdefault(name, []).append(value)
        m = ms.measure(
            line.tree,
            line.report,
            line.timings,
            [j.measurement(e) for _, e in ended],
            suite=line.suite,
            card=c.id,
            reference=ended[0][0].id if ended else None,
            usual=self._cycle_for(c.board).cards.targets.learn(figures) if c.board else None,
        )
        e = pen.put(j.measured(c.id, self._clock(), caller, m, c.state))
        return _Penned(lambda told, why: self._line(c, e, caller))

    def _branched(self, c: CardEntry, line: Branch, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """The card declares the head and the base its diff is read on in one repository (ADR 0103): a line `branch` of its journal,
        the last of a repository winning whole (no base: the default one). Names are exact branch names, checked as names only; a
        head that is not pushed yet is no refusal. Told to no one; the answer says how the repository is read now, git asked with
        the lock released."""
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sans board, elle n'a pas de dépôt")
        repositories = self._boards.repositories(c.board)
        ids = [r.id for r in repositories]
        repo = line.repository or next((r.id for r in repositories if r.default), "")
        if repo not in ids:
            raise invalid("REPOSITORY", f"carte {c.id} : pas de dépôt {repo!r} sur son board ; ses dépôts : {', '.join(ids) or 'aucun'}")
        e = pen.put(j.branch_declared(c.id, self._clock(), caller, repo, line.head, line.base, c.state))
        journal, held = self._journal(c.id)

        def read(told: str, why: str) -> Branched:
            wants, changes = self._branch(c, journal, held, only=repo)
            return Branched(line=self._line(c, e, caller), source=bs.said(wants[0], changes.reads[0], changes.copied[0], changes.fresh[0]))

        return _Penned(read)

    def _commented(self, c: CardEntry, line: Comments, caller: Caller, pen: _Pen, sources: Mapping[int, Sequence[str]]) -> _Penned:
        """Comments on artifacts deposited on the card, a line each, all or none, told to its handler in one message that sums them
        up, unless it commented itself. What each is made on, and what it may be there, is `lines.remark`'s: a capture (a text, the
        Director's mark, or both; the last mark of a key and config holds for the capture's commit), a zone of one, any other
        artifact but a questionnaire as a whole, a line or a range of a file's text (`sources`: its lines, read first with the lock
        released, as `source` numbers them; the first line's text is kept), a box of a dag. A comment moves nothing."""
        made, spoken = self._remarked(c, line.comments, caller, pen, sources)
        for m in made:
            pen.put(m.entry)
        body = ln.comments_told(spoken, made)
        text = "\n".join(m.said for m in made)
        return _Penned(lambda told, why: Commented(text=text, count=len(made), told=told, why=why), body)

    def _remarked(
        self, c: CardEntry, comments: Sequence[Comment], caller: Caller, pen: _Pen, sources: Mapping[int, Sequence[str]]
    ) -> tuple[list[ln.Remark], list[str]]:
        """What a send of comments makes (`ln.remark`: judged on the card as it is, its files kept) and what each says, then where its
        files are; nothing is written: the caller puts the lines, with what else is written with them."""
        journal, held = self._journal(c.id)
        words = self._words([c]).get((c.board, c.type), Words())
        made: list[ln.Remark] = []
        spoken: list[str] = []
        for r in comments:
            a = held.get(r.artifact)
            names = pen.keep(r.files)
            stamp = ln.Stamp(c.id, self._clock(), caller, c.state)
            made.append(
                ln.remark(
                    stamp,
                    r,
                    a,
                    sources.get(r.artifact, ()),
                    partial(self._form, c),
                    names,
                    j.recalled(a, r.line, journal, held, words) if r.mark else None,
                    lambda x: version_of(x, held.values(), j.seals(journal, words)),
                )
            )
            said = made[-1].said
            if a is not None and made[-1].path_as:  # the file's path told beside the place, under its word
                said += f"\n  {made[-1].path_as} : {self._artifacts.path(f'card:{c.id}', a)}"
            spoken.append(self._with_paths(c, said, names))
        return made, spoken

    def _diff_of(self, key: str, line: Review) -> builtins.list[_Seen]:
        """What a review reads first, the lock released: for each pull request its comments were written on (card 319; 0: the default read),
        in the order of the send, the diff of the card's branch as git says it now (its branch, its last commit; a chosen pull request reads
        its own repository alone), and each of those comments at its place in it (`lines.spotted`), or refused: a refusal names a comment
        by its rank in the send. Which pull request each file was read on is kept to write beside its comment."""
        with self._lock:
            c = self._live(key)
            journal, held = self._journal(c.id)
        groups: dict[int, builtins.list[int]] = {}
        for rank, x in enumerate(line.comments):
            groups.setdefault(x.pull, []).append(rank)
        seen = []
        for pull, ranks in groups.items():
            wants, changes = self._branch(c, journal, held, pull=pull, alone=pull != 0)
            gap = self._nothing(wants, changes)
            found = ln.spotted(
                c.id, [line.comments[r] for r in ranks], changes.branch, changes.files, changes.commit, gap, [r + 1 for r in ranks]
            )
            seen.append(_Seen(changes.branch, changes.commit, found, self._read_on(wants, changes)))
        return seen

    @staticmethod
    def _read_on(wants: builtins.list[bs.Want], changes: Changes) -> dict[str, int]:
        """The artifact of the pull request each file of a read was read on (0: none was), by the file's path as the diff names it."""
        return {Cards._path(w, f.path): w.artifact for w, r in zip(wants, changes.reads, strict=True) for f in r.files}

    @staticmethod
    def _path(w: bs.Want, path: str) -> str:
        """The path of a file of a read as the diff names it: by the repository's id when it is not the default one."""
        return f"{w.prefix}/{path}" if w.prefix else path

    def _named(self, c: CardEntry, held: Mapping[int, Artifact]) -> Callable[[int], int]:
        """The artifact that names the pull request an artifact deposited holds (`branches.pull_named`: the last deposit of its address); 0 for none."""
        deposits = [(n, a.deposit.url) for n, a in sorted(held.items()) if is_pull(a.deposit.url)]
        names = {r.id: r.repository for r in self._boards.repositories(c.board)} if c.board else {}
        return lambda n: bs.pull_named(deposits, names, n)

    def _reviewed(self, c: CardEntry, line: Review, caller: Caller, pen: _Pen, read: Sequence[_Seen]) -> _Penned:
        """Comments on lines of the card's diff (ADR 0053), a line of the journal each (the core's kind `comment`), all or none,
        told to its handler in one message grouped by file (one part for each pull request the send was read on, card 319), unless it
        reviewed itself. Each file and line is in the diff of the card's branch as read first (`_diff_of`), the line keeping the pull
        request its file was read on; a review moves nothing: no gate, no change of the card's activity."""
        parts = []
        count = 0
        for seen in read:
            spoken = []  # each comment with its files' paths, at its place in the diff
            for f in seen.found:
                names = pen.keep(f.files)
                pen.put(j.diff_commented(c.id, self._clock(), caller, f.text, f.spot, c.state, names, seen.on.get(f.spot.path, 0)))
                spoken.append((f.place, f.spot, self._with_paths(c, f.text, names)))
            spoken.sort(key=lambda x: x[0])  # by place, the diff's order
            parts.append(j.review_message(seen.branch, seen.commit, [(spot, text) for _, spot, text in spoken]))
            count += len(seen.found)
        return _Penned(lambda told, why: Reviewed(count=count, told=told, why=why), "\n\n".join(parts))

    def _replied(self, c: CardEntry, line: Answers, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """Answers to questions of questionnaires deposited on the card (an option of each, a note, or both: a note alone is a free
        answer, valid for any question), a line each, all or none, told to its handler in one message, unless it answered itself.
        A closing word (not blank) is written after them, a line of its own, and ends that message; the send's files are kept by
        the card and carried by the closing line, which a send with files writes even with no word (ADR 0080). The last answer to
        a question counts; an answer moves nothing."""
        batch = line.answers
        journal, held = self._journal(c.id)
        sent = None
        if any((x := held.get(a.artifact)) and x.deposit.nodes for a in batch):  # a box of a dag: the whole box, one, the Director's
            sent = boxes.sendable(
                held, j.box_given(journal, held), [(a.artifact, a.question, a.option) for a in batch], is_director(caller)
            )
            batch = [a.model_copy(update={"artifact": sent.place}) for a in batch]  # written on the version now current
        chosen = {a.artifact: j.options_chosen(journal, a.artifact) for a in batch}
        for a in batch:  # the send's own answers say which questions are asked
            chosen[a.artifact][a.question] = a.option
        said: builtins.list[tuple[str, str]] = []  # each answer's text, and its note when an option came with it
        entries = []
        for a in batch:
            said.append(ln.answered(c.id, a, chosen[a.artifact], held))
            reply = Reply(a.artifact, a.question, a.option, a.note.strip())
            entries.append(j.answer(c.id, self._clock(), caller, said[-1][0], reply, c.state))
        word = line.closing.strip()
        names = pen.keep(line.files)
        if word or names:
            entries.append(j.closing(c.id, self._clock(), caller, word, c.state, names))
        for e in entries:
            pen.put(e)
        due = self._after_answers(c)
        box = ""
        if sent:
            box = boxes.message(sent, said, word, j.box_states(journal, held, sent.type), j.box_states(*self._journal(c.id), sent.type))
        text = "\n".join(t for t, _ in said)
        return _Penned(
            lambda told, why: Answered(text=text, count=len(said), told=told, why=why),
            self._with_paths(c, ln.answers_told(said, word, due, box), names),
        )

    def _line(self, c: CardEntry, e: Entry, caller: Caller, known: Mapping[str, Cycles] | None = None) -> JournalLine:
        """A line just written to the card's journal, as a person reads it (`journal.read`), in its board's words (`known`: read already)."""
        return j.read([e], {c.id: c}, self._names([caller]), self._words([c], known))[0]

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
        self._own(key, caller, told=not line)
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
        cwd, told, runner = self._pass.workplace(c)
        return self._agents.tell(
            self._with_files(self._pass.address(c, o, cwd, text, told, self._pass.mother(c), self._pass.provisional(c), runner), files),
            caller,
        )

    @staticmethod
    def _with_files(tell: AssignmentTell, files: builtins.list[Attachment] | None) -> AssignmentTell:
        """`tell` with the files sent along its message, after those its birth carries (a handler at a runner is sent its brief's)."""
        return tell.model_copy(update={"files": [*tell.files, *(files or [])]})

    def relaunch(self, key: str, caller: Caller = DIRECTOR) -> Told:
        """The card's handler asked, in the brick's words, where the card is, then to go on (ADR 0023); when it has no session
        yet (none was born, or the pause refused its first), its first is started, told what it is told first."""
        self._own(key, caller)
        with self._lock:
            c = self._need(key)
        o = self._pass.handler(c.id)
        return self._tell(key, d.relaunched(c, self._silent_since(c)) if o is not None and o.current is not None else "", caller)

    def _silent_since(self, c: CardEntry) -> str:
        """The stamp of the last line of the card's journal, whatever its kind: since when it has said nothing."""
        last = self._journals.last([d.owner(c.id)])
        return last[d.owner(c.id)].at if last else c.state_at

    def _final_measures(self, board: str, but: int = 0, suite: str | None = None) -> builtins.list[tuple[CardEntry, Entry]]:
        """The cards of the board (not `but`) that ended in success and have a measure, the last to end first, no more than the window of
        the hot spots, each with the line of its last measure: its final one. With a `suite`, only those taken by it (a line with none
        is in no suite), chosen before the window so that a rare suite is not starved by the other."""
        if not board:
            return []
        outcome = self._cycle_for(board).cards.outcome
        ended = [x for x in self._store.listed(board=board, archived=None) if x.id != but and outcome(x.state) == "success"]
        ended.sort(key=lambda x: (x.state_at, x.id), reverse=True)
        found = self._journals.last([d.owner(x.id) for x in ended], ["measured"])
        return [(x, found[o]) for x in ended if (o := d.owner(x.id)) in found and (suite is None or found[o].data.get("suite") == suite)][
            : ms.WINDOW
        ]

    def trend(self, board: str) -> QualityTrend:
        """What the board's repository did over its cards (`QualityTrend`, ADR 0072): the final measures of its cards that ended in
        success, in the order of their end, and the median duration of `debussy test` over the measures of the last 7 days. Read from
        the ledger alone, no run and no file; NOT_FOUND on a board that does not exist."""
        targets = self._cycle_for(board).cards.targets
        with self._lock:
            ended = self._final_measures(board)
            suite = str(ended[0][1].data.get("suite") or "") if ended else ""  # the suite the next measure is likely taken by
            same = self._final_measures(board, suite=suite) if suite else []  # a line with no suite is in no history
            every = self._journals.of_each([d.owner(x.id) for x in self._store.listed(board=board, archived=None)], ["measured"])
        now_ = self._clock()
        times = [
            m.report[f"{ms.TIME}total"]
            for lines in every.values()
            for e in lines
            if seconds(e.at, now_) <= st.WEEK and f"{ms.TIME}total" in (m := j.measurement(e)).report
        ]
        history: dict[str, list[float]] = {}
        for _, line in same:
            for name, value in ms.figures(j.measurement(line)).items():
                history.setdefault(name, []).append(value)
        learned = targets.learn(history)
        mine = [
            j.tracked(u, suite if suite in ("fast", "full") else "", learned.get(u.name), ended, same)  # type: ignore[arg-type]
            for u in targets.usual
        ]
        return j.quality(board, ended, times).model_copy(update={"usual": mine})

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> CardDetail:
        with self._agents.naming():  # its activity, its journal and its agents name them on one `stat` of their files
            return self._detail(key)

    def _detail(self, key: str) -> CardDetail:
        with self._lock:
            c = self._need(key)
            journal, held = self._journal(c.id)
            facts = self._facts(c, journal, held)
        reach = self._reach(c.id)
        below = [s for depth, _, mine in reach.assigned if depth for s in mine]  # in no session's tree
        handler = reach.own.current()  # the agent it owns, of the role its type named at its birth
        cycles = self._cycle_for(c.board) if c.board else None  # read once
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
        labels = {x.id: x.label for x in cycles.cards.states} if cycles else {}
        figures = self._figures(c, cycles, doing.cost_usd, now)  # read once: the page's targets and its signal are these
        last = _last_measured(journal)
        measure = j.card_measure(last, cycles.cards.targets if cycles else None) if last else None
        shown = sorted([*reach.direct, *reach.own.sessions, *below], key=lambda s: s.started_at, reverse=True)  # `below` counts once
        groups = j.groups(journal, held, w, names, awaited, working)
        return CardDetail(
            contract=ct.grid(
                c.id,
                held,
                w.types,
                groups,
                j.measurement(last) if last else None,
                cycles is not None and cycles.cards.validating(facts),
            ),
            card=self._card(c, names),
            title_provisional=j.provisional(j.titled(journal)),
            board_name=board.name if (board := self._boards.rules(c.board) if cycles else None) else "",
            board_icon=board.icon if board else "",
            tuned=self._tuned(c, t),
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
            gates=cycle_rules.gates(facts) if cycle_rules else [],
            awaited=j.awaiting(awaited, journal, held, w, names, now),
            ahead=j.awaiting(ahead, journal, held, w, names, now),
            waiting=j.waiting(asked, journal, names),
            course=j.course(journal, w, cycle_rules.course(facts) if cycle_rules else [], c.state, now, [x.id for x in awaited]),
            since=j.since(journal),
            groups=groups,
            waited=j.waited(journal, w),
            agents=self._intervened(c.id, journal, doing.handler_agent),
            recapped_at=last.at if (last := _last_recap(journal)) else "",
            measure=measure,
            signal=j.signal(measure, figures),
            split=self._split_view(split[0], split[1], read.activity, cycles) if split and cycles else None,
            targets=[GapView.of(g, labels.get(g.state, g.state) if g.state else "") for g in figures],
            seen=max((e.id for e in journal if e.id is not None), default=0),
            gate=j.gate(journal),
        )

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
        rows = [
            replace(
                r,
                p90_over=next(
                    (
                        g.over
                        for g in cycles.cards.targets.gaps("", r.state, cost=None, lead_s=None, stay_s=r.net_p90)
                        if g.measure == "stay"
                    ),
                    None,
                ),
            )
            for r in rows
        ]  # the p90 against the state's target, on its `Gap`: the rule is the target's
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

    @staticmethod
    def _missed(
        cards: Sequence[CardEntry], cycles: Cycles | None, judged: Mapping[str, Mapping[int, tuple[str, ...]]]
    ) -> dict[int, builtins.list[str]]:
        """What the pass judged over their targets, by card (`d.missed`), from what Board kept (`Holding.judged`); none on a board without targets."""
        if cycles is None or not cycles.cards.targets:
            return {}
        return {c.id: d.missed(c, {k: t[c.id] for k, t in judged.items() if c.id in t}) for c in cards}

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
    def _split_view(mother: CardEntry, members: Sequence[CardEntry], activity: Mapping[int, CardActivity], cycles: Cycles) -> CardSplit:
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

    def diff(self, key: str, pull: int = 0) -> CardDiff:
        """What the card's branch changed, and nothing else: no branch, no diff. Read apart from `get`: it asks `git`, with the lock released.
        `pull` is the artifact of the pull request the Director chose for its repository (card 319; 0: the default read, the last pull request deposited
        unless the card declares); one the card did not deposit is refused, `PULL`, before git or GitHub is asked."""
        with self._lock:
            c = self._need(key)
            journal, held = self._journal(c.id)
        wants, changes = self._branch(c, journal, held, pull=pull)
        at = self._runner_name(self._runner_at(str(c.id)))  # the runner the diff is read for: said by each source read on a copy
        branch, files = changes.branch, changes.files
        where = {
            self._path(w, f.path): (w.repository, w.artifact if w.chosen else 0)
            for w, r in zip(wants, changes.reads, strict=True)
            for f in r.files
        }
        with self._lock:
            reviewed = j.reviews(journal, files, self._names(e.actor for e in journal), self._read_on(wants, changes), self._named(c, held))
            outdated = j.outdated_anchors(held, files)
        return CardDiff(
            card=c.id,
            branch=branch,
            files=[
                CardChange.model_validate(
                    {
                        **vars(f),
                        "comments": reviewed[f.path],
                        "repository": where[f.path][0],
                        "pull": where[f.path][1],
                        "nature": ms.nature_of(f.path),
                    }
                )
                for f in files
            ],
            sources=[
                bs.said(w, read, copied, fresh).model_copy(update={"runner_name": at if copied else ""})
                for w, read, copied, fresh in zip(wants, changes.reads, changes.copied, changes.fresh, strict=True)
            ],
            outdated=outdated,
        )

    def clone(self, board: str, repository: str = "") -> CloneTree:
        """The shape of the clone of one of the board's repositories (the default one unless `repository` says), read from its refs with the
        lock released and never fetched: its trunk and its branches, each at work or at rest. A board with no repository is `absent`, a clone
        that is not there `missing`, a git that does not answer `mute`; a repository the board does not have is refused."""
        rules = self._boards.rules(board)
        repositories = self._boards.repositories(board)
        ids = [r.id for r in repositories]
        chosen = next((r for r in repositories if (r.id == repository if repository else r.default)), None)
        if repository and chosen is None:
            raise not_found("REPOSITORY", f"board {board} : pas de dépôt {repository!r} ; ses dépôts : {', '.join(ids) or 'aucun'}")
        at = self._clock()
        if chosen is None:
            return cl.unread(board, rules.name, "absent", "", ids, "", at)
        if not chosen.present:
            return cl.unread(board, rules.name, "missing", chosen.id, ids, chosen.path, at)
        cards, heads = self._tied(board, chosen.id, chosen.default, chosen.path)
        shape = self._worksite.clone(Path(chosen.path), lambda t: cl.drawn(t, cards), heads)
        if not shape.answered:
            return cl.unread(board, rules.name, "mute", chosen.id, ids, chosen.path, at)
        return cl.read(board, rules.name, chosen.id, ids, chosen.path, shape, cards, at)

    def _tied(self, board: str, repository: str, default: bool, path: str) -> tuple[builtins.list[cl.Tied], builtins.list[Ref]]:
        """Every card of the board, finished and archived ones too, with the head it asks of this clone (`branches.wanted`, GitHub never
        asked) in the same order, and for an open card its live sessions, reached through its assignments (never the console's page of
        sessions) and its pull request deposited. The ledger alone, the lock released."""
        live, reached = self._walk(board)
        with self._lock:
            every = self._store.listed(board=board, archived=None)
        owners = [d.owner(c.id) for c in every]
        declared = self._journals.of_each(owners, ("branch",))
        deposits = self._artifacts.of_each(d.owner(c.id) for c in live)
        titles = {r.id: r.repository for r in self._boards.repositories(board)}
        whose = {
            o: c.id for c in live for o in (d.owner(c.id), *(a.key for a in reached[d.owner(c.id)].assignments))
        }  # who owns sessions, by card
        mine: dict[int, builtins.list[SessionView]] = {}
        for v in self._sessions.find(owners=list(whose), archived=False) if whose else ():  # no owner would ask for every session
            if v.status in cl.ALIVE and v.owner in whose:
                mine.setdefault(whose[v.owner], []).append(v)
        opened = {c.id for c in live}
        cards, heads = [], []
        for c, owner in zip(every, owners, strict=True):
            [w] = bs.wanted(c.id, [(repository, default, path, titles.get(repository, ""))], j.declared(declared[owner]))
            held = [(n, a.deposit.url) for n, a in sorted(deposits.get(owner, {}).items()) if is_pull(a.deposit.url)]
            pull = (bs.pulls_of(held, titles).get(repository) or [(0, "")])[-1][1]
            cards.append(cl.Tied(c.id, c.title, c.id in opened, tuple(mine.get(c.id, ())), pull))
            heads.append(w.head)
        return cards, heads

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

    def handoffs(self, ids: Iterable[int]) -> builtins.list[Handoff]:
        """The handoff of each of these cards whose type declares one: its type, its label, and `version`, the number of the last version a
        green decision closed (0: none yet; a version still waiting for its verdict does not count). A card that is gone, or whose type
        declares none, is left out. Read from the ledger alone, in one pass under the lock."""
        out: builtins.list[Handoff] = []
        with self._lock:
            for n in ids:
                c = self._store.card(n)
                if c is None:
                    continue
                words = self._words([c]).get((c.board, c.type), Words())
                kind = next((t for t in words.types if t.handoff), None)
                if kind is None:
                    continue
                journal, held = self._journal(c.id)
                by = {e.id: e for e in journal}
                found = versions([a for a in held.values() if a.deposit.type == kind.id], j.seals(journal, words)).get(kind.id, [])
                green = [i for i, v in enumerate(found, 1) if v.closed and j.chosen(by[v.closed]).green]
                out.append(Handoff(card=c.id, type=kind.id, label=kind.label, version=green[-1] if green else 0))
        return out

    def deposited(self, key: str, type: str, version: int = 0) -> Deposited:
        """The version `version` of the type `type` as it was deposited (0: the last): the text of each of its files (a capture: where it is kept). A link has
        no last version: each of its addresses is one, and all of them are given, a line each (`versions`). The rows are read under the lock, the files with it released. Nothing deposited, or a file gone (pruned, removed
        by hand), is not found."""
        with self._lock:
            c = self._need(key)
            journal, held = self._journal(c.id)
            words = self._words([c]).get((c.board, c.type), Words())
        if version < 0:
            raise invalid("VERSION", f"la version se compte à partir de 1 (0 : la dernière), pas {version}")
        found = versions([a for a in held.values() if a.deposit.type == type], j.seals(journal, words)).get(type, [])
        if not found:
            raise not_found("ARTIFACT", f"carte {c.id} : rien n'est déposé sous le type {type!r}")
        if version and version > len(found):
            raise not_found("ARTIFACT", f"carte {c.id} : pas de version {version} sous le type {type!r} ({len(found)} en tout)")
        form = self._form(c, type)
        files = []
        for a in [v.artifacts[-1] for v in found] if form == "link" and not version else found[(version or len(found)) - 1].artifacts:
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
        return Deposited(card=c.id, type=type, label=words.artifacts.get(type, type), form=form, version=version or len(found), files=files)

    def _form(self, c: CardEntry, artifact: str) -> str:
        """The form of an artifact's type on the card's board; for a type it does not declare (a free deposit, or a type removed), the form
        its deposits say (`journal.undeclared_form`)."""
        try:
            return self._cycle_for(c.board).cards.artifact(Facts(type=c.type), artifact).form if c.board else "file"
        except DomainError:
            with self._lock:
                held = self._held(c.id)
            return j.undeclared_form(a for a in held.values() if a.deposit.type == artifact)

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
        whole: Sequence[CardEntry] | None = None  # every card that matches, when the page is cut from it
        with self._lock:
            if open:  # the end states are the boards', so the page is cut here, after the cards that are open are known
                every = self._store.listed(board=board, state=state, query=query, archived=False, ids=ids, asked_from=asked_from, by=by)
                every = [c for c in every if self._is_open(c)]
                total, found, whole = len(every), every[offset : offset + limit if limit else None], every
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
        measured: dict[str, Entry] = {}
        if board:
            shown.board_name, shown.state_label = boards[board], label
        if activity:
            if whole is None:  # the count is of the whole list, not of its page: every card that matches
                with self._lock:
                    whole = (
                        found
                        if not (limit or offset)
                        else self._store.listed(
                            board=board, state=state, query=query, archived=archived, ids=ids, asked_from=asked_from, by=by
                        )
                    )
            outs, measured = self._outs(whole)
            shown.outs = {c.id: outs[c.id] for c in found if outs.get(c.id)}  # only those out: the page names them whatever their activity
            shown.out = sum(1 for n in outs.values() if n)
            shown.has_out = shown.out > 0
            shown.activity = self._activities(found, measured)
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

    def _activities(self, found: Sequence[CardEntry], measured: Mapping[str, Entry] | None = None) -> dict[int, CardActivity]:
        """What each of `found` is doing, by number: the board's reading of its cards, one per board (`measured`: their last measures, if read)."""
        by_board: dict[str, list[int]] = {}
        for c in found:
            if c.board and not c.archived_at:
                by_board.setdefault(c.board, []).append(c.id)
        doing: dict[int, CardActivity] = {}
        for board, ids in by_board.items():
            try:
                on = self._reading(board, only=ids, receipts=True, measured=measured)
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

    def pullables(self, board: str, group: str = "", fresh: bool = False) -> ArmablePulls:
        """The open pull requests of one of the board's pull groups ("" its first), read on GitHub now with the lock released (a read of its
        own, never polled), each with what arming it would meet (`_annotated`); one GitHub says closed or merged anyway is not listed."""
        source = self._boards.issue_group(board, group, "pulls")
        found = [
            p for p in self._pull_list(source.repository, tuple(source.group.labels), source.group.assignee, fresh) if p.state == "open"
        ]
        with self._lock:
            pulls = [self._annotated(source.repository, p) for p in found]
            last = self._store.last_pull_type(source.board)
        return ArmablePulls(board=source.board, group=source.group, repository=source.repository, pulls=pulls, last_type=last)

    def pullable(self, board: str, pull: str) -> ArmablePull:
        """The pull request a typed address names (as `Pulled.pull` is read), read on GitHub now (`fresh`) with the lock released, with what
        arming it would meet: the refusal is said, not raised, and nothing is armed. NOT_FOUND `PULL` when GitHub does not know it."""
        board = checked_id(board)
        _, repository, number = bi.located(pull, [(r.id, r.repository) for r in self._boards.repositories(board)])
        ref = d.pull_ref(repository, number)
        if (found := self._pulls(d.pull_url(ref), True)) is None:
            raise not_found("PULL", f"GitHub ne connaît pas la PR {ref}")
        with self._lock:
            return self._annotated(repository, found, self._store.last_pull_type(board))

    def _annotated(self, repository: str, p: Pull, last_type: str = "") -> ArmablePull:
        """`p` with what arming it would meet: `bi.pull_refusal` first, then the card not archived that arms it (ARMED), then the open card
        that holds it (HELD, `_pull_held`); inside the lock."""
        ref = d.pull_ref(repository, p.number)
        refusal, why = bi.pull_refusal(p, ref) or ("", "")
        card = self._store.armed([ref], by="pull").get(ref)
        if card and not refusal:
            refusal, why = "ARMED", f"la PR {ref} a déjà sa carte : {card}"
        elif not refusal and (card := self._pull_held(ref)):
            refusal, why = "HELD", f"la PR {ref} est tenue par la carte {card}, qui l'a déposée en artefact « pr »"
        return ArmablePull(
            ref=ref, number=p.number, title=p.title, url=p.url, body=p.body, state=p.state, head=p.head, base=p.base, author=p.author,
            draft=p.draft, card=card or None, refusal=refusal, why=why, last_type=last_type,
        )  # fmt: skip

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
        self,
        board: str,
        query: str = "",
        only: Sequence[int] | None = None,
        agent: str = "",
        live: bool = False,
        receipts: bool = False,
        measured: Mapping[str, Entry] | None = None,
    ) -> CardsOnBoard:
        """`on_board`; `live`, its cards at an end left out, unplaced: what waits and what awaits the Director, which they never do (their
        activity is `done`), read among the cards in progress without placing the ended ones, which only grow. One read of the agents'
        names (`Assignments.naming`), whatever the number of cards: a caller that reads many boards opens it around them all."""
        with self._agents.naming():
            return self._read_board(board, query, only, agent, live, receipts, measured)

    def _read_board(
        self,
        board: str,
        query: str,
        only: Sequence[int] | None,
        agent: str,
        live: bool,
        receipts: bool,
        measured: Mapping[str, Entry] | None,
    ) -> CardsOnBoard:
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
        placed, facts, turns, lines = self._placed(board, cycles, found, read, receipts, measured), read.facts, read.turns, read.lines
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
        hold = self._boards.holding(board) if cycles is not None else None  # Board's, read outside the lock: the ledger alone
        told = {c.id: hold.stopped[c.id] for c in cards if hold and c.id in hold.stopped}
        handed = {c.id: hold.handed[c.id] for c in cards if hold and c.id in hold.handed}
        missed = self._missed(cards, cycles, hold.judged if hold else {})
        kept = hold.kept if hold else {}
        with self._lock:
            weighed = self._journals.of_each(owners, (*j.WEIGHED, j.PROTOTYPE_ANSWER, *rules.cards.weighed))
            held = self._artifacts.of_each(owners)
            said = self._journals.last(owners, ("progress",))
            family = self._families(cards, rules, weighed)
            line = {c.id: c for c in cards if c.archived_at is None}
            if cycles is not None:
                everyone = population if population is not None else self._store.listed(board=board, outside=ends)
                line |= {c.id: c for c in everyone if c.id not in line}
            aside = self._store.paused([*line, *(c.id for c in cards)])
        facts = {c.id: self._facts(c, weighed[d.owner(c.id)], held[d.owner(c.id)], family.get(c.id, ()), rules) for c in cards}
        awaited = {c.id: rules.cards.awaited(facts[c.id]) if cycles is not None and c.archived_at is None else [] for c in cards}
        asked = {c.id: rules.cards.waiting(facts[c.id]) if cycles is not None and c.archived_at is None else [] for c in cards}
        reach = self._agents.reach(owners, MAX_DELEGATION_DEPTH)  # the sessions given by hand, its assignments', its delegations'
        delegated = {o: x.below() for o, x in reach.items()}  # in no session's tree
        owned = {o: sorted([*reach[o].direct, *reach[o].sessions], key=lambda s: s.started_at, reverse=True) for o in owners}
        known = {s.id: c.id for c in cards for s in [*owned[d.owner(c.id)], *delegated[d.owner(c.id)]]}
        jobs = self._jobs(known)  # the queue, read with the lock released
        agent_names = self._agents.agent_names({s.role for o in owners for s in [*owned[o], *delegated[o]] if s.role})  # once
        costs = self._costs(cards, {c.id: self._own_cost(owned[d.owner(c.id)], delegated[d.owner(c.id)]) for c in cards})
        turns, lines, turn, paused = self._queues(board, cycles, cards, [*line.values()], reach, aside, whole)
        spoke = self._spoke(cards, facts, rules) if rules.cards.watched else {}
        now = self._clock()
        doing = {
            c.id: j.activity(
                c,
                j.ActivityFacts(
                    journal=weighed[d.owner(c.id)],
                    held=held[d.owner(c.id)],
                    facts=facts[c.id],
                    awaited=awaited[c.id],
                    asked=asked[c.id],
                    said=said.get(d.owner(c.id)),
                    owned=owned[d.owner(c.id)],
                    handler=reach[d.owner(c.id)].current(),
                    below=delegated[d.owner(c.id)],
                    agent=_agent_of(reach[d.owner(c.id)].assignment()),
                    agent_names=agent_names,
                    jobs=jobs.get(c.id, ()),
                    cost=costs[c.id],
                    missed=missed.get(c.id, ()),
                    turn=turn.get(c.id, 0),
                    queued_paused=paused.get(c.id, False),
                    aside=aside.get(c.id),
                    spoke=spoke.get(c.id, ""),
                    kept=kept.get(c.id, ""),
                    told=told.get(c.id),
                    stage=self._handed(c, handed.get(c.id)),
                ),
                cycles,
                now,
            )
            for c in cards
        }
        return _ActivityRead(doing, facts, weighed, awaited, asked, spoke, lines if whole else None, turns if whole else None)

    def _queues(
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
        self,
        board: str,
        cycles: Cycles,
        found: Sequence[CardEntry],
        read: _ActivityRead,
        receipts: bool = False,
        measured: Mapping[str, Entry] | None = None,
    ) -> dict[int, PlacedCard]:
        """`found`, cards of the board, each placed with what it is doing now (its activity, `read`'s: the one reading of it), what it
        awaits and where it may go, read from the ledger alone. `receipts`: also where the answers told to whoever asked stand
        (`_receipts`), which reads the agents and the sessions. `measured`: the last `measured` line of these cards' journals when the caller has read
        them already (`_outs`), so that a list reads them once."""
        with self._lock:
            owners = [d.owner(c.id) for c in found]
            targets = cycles.cards.targets
            titles = self._journals.last(owners, j.TITLED)
            # one read for every card; a board that tracks no figure reads none
            if measured is None:
                measured = self._journals.last(owners, ("measured",)) if targets is not None and targets.usual else {}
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
                out=self._out(c, cycles, measured.get(d.owner(c.id)), read.activity[c.id].cost_usd, now),
            )
            for c in found
        }

    def _out(self, c: CardEntry, cycles: Cycles, measured: Entry | None, cost: float, now: str) -> int:
        """How many figures of `c` are out of their range: the page's count (`CardDetail.signal`), the tile's and the list's, one rule."""
        targets = cycles.cards.targets
        return j.signal(j.card_measure(measured, targets) if measured else None, self._figures(c, cycles, cost, now)).out

    def _outs(self, cards: Sequence[CardEntry]) -> tuple[dict[int, int], dict[str, Entry]]:
        """The figures out of range of each of `cards` that sits on a board that reads (an archived card, one off a board, a board that
        tracks nothing: none), as its tile counts them (`_out`), and the last `measured` lines read to count them: all the lines in one
        read whatever the number of cards and of boards, and their costs in another. The ledger alone."""
        live = [c for c in cards if c.board and not c.archived_at]
        boards: dict[str, Cycles] = {}
        for b in {c.board for c in live}:
            try:
                if (cycles := self._cycle_for(b)).cards.targets is not None:  # a board with only `[targets.usual]` tracks figures too
                    boards[b] = cycles
            except DomainError:
                continue
        reading = [c for c in live if c.board in boards]
        if not reading:
            return {}, {}
        with self._lock:
            measured = self._journals.last(
                [d.owner(c.id) for c in reading if (t := boards[c.board].cards.targets) is not None and t.usual], ("measured",)
            )
        costs, now = self._costs(reading), self._clock()
        return {c.id: self._out(c, boards[c.board], measured.get(d.owner(c.id)), costs[c.id], now) for c in reading}, measured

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
        post = self._post_of(me.thread)
        same = [a for a in cache[me.owner] if (self._post_of(a.thread) == post if post else a.name == me.name)]
        best = min(same or [me], key=lambda a: (a.archived, -a.id))
        return best.current.id if best.current else ""

    def _jobs(self, known: Mapping[str, int]) -> dict[int, builtins.list[Job]]:
        """The live jobs of the queue by the card they belong to, read once, with the lock released (the queue has its own reads and
        processes). `known`: the sessions this read has, by id, with their card; the other session ids are placed by their home (the
        card a sub-session works for), all of them in one climb (`Assignments.roots`) and one read of their cards, whatever their number.
        The Director, an engine entry, another brick's party (`kind:ref`) and a session the ledger does not know belong to no card."""
        jobs = self._jobs_of()
        asked = {j.owner for j in jobs} - known.keys()
        roots = self._agents.roots(o for o in asked if not (":" in o or is_director(o) or o == "external"))
        places = {
            o: int(ref) for o, (root, _) in roots.items() for kind, _, ref in [root.partition(":")] if kind == "card" and ref.isdigit()
        }
        with self._lock:
            cards = self._store.cards(sorted({*places.values()})) if places else {}
        homes = {**{o: c for o, c in places.items() if c in cards}, **known}
        by_card: dict[int, builtins.list[Job]] = {}
        for job in jobs:
            if job.owner in homes:
                by_card.setdefault(homes[job.owner], []).append(job)
        return by_card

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

    def _mothers(self, board: str, cycles: Cycles) -> builtins.list[tuple[CardEntry, builtins.list[tuple[str, str, str]]]]:
        """The live parent cards of the board (not at an end, with a sub-card not archived), each with the gates open now that read its
        sub-cards (`CycleRules.reunion`): the families read in one place (`_families`), the mothers' journals in one read."""
        ends = [s.id for s in cycles.cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
            family = self._families(live, cycles)
            mothers = [c for c in live if c.id in family]
            owners = [d.owner(c.id) for c in mothers]
            weighed = self._journals.of_each(owners, (*j.WEIGHED, j.PROTOTYPE_ANSWER, *cycles.cards.weighed)) if owners else {}
            held = self._artifacts.of_each(owners) if owners else {}
        found = [(c, self._facts(c, weighed[d.owner(c.id)], held[d.owner(c.id)], family[c.id], cycles)) for c in mothers]
        return [(c, gates) for c, f in found if (gates := cycles.cards.reunion(f))]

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
        released = self._pass.run()
        self._worksite.sweep(time.time())
        return released

    def routined(self, board: str) -> RoutineCards:
        """What a board's routines read of its cards (ADR 0041), the ledger alone: the places its cards hold or wait for (`taken`: those
        at work and those in line), how many cards live on it (`live`), and the newest card each routine opened, archived ones too, with whether it still works (`live`:
        neither archived nor at an end state). Board, which runs the routines, asks it (ADR 0065, D5)."""
        board = checked_id(board)
        turns, live = self._pass.line(board, self._cycle_for(board))
        with self._lock:
            last = self._store.last_routines(board)
        return RoutineCards(
            board=board,
            taken=len(turns.active) + len(turns.waiting),
            live=len(live),
            last={r: OpenedCard(card=c.id, at=c.created_at, live=c.id in live) for r, c in last.items() if c.id is not None},
        )

    def signals(
        self, board: str, entered: Iterable[int] = (), *, stops: bool = False, gaps: bool = False, archived: bool = False
    ) -> BoardSignals:
        """What Board reads of a board's cards to run its stewards (ADR 0065, D2), the ledger alone: the cards not archived (with `archived`, the
        archived ones too, each saying so), the ones put aside, and for the cards `entered` names the states each went through, the last their
        own; with `stops`, the live cards (not at an end state) a task steward may be told of, each with its signal (ADR 0046), and which of them
        ask the Director, and with `gaps`, their figures read against the board's targets (ADR 0078; none on a board without). Read by name,
        once; it grows by fields."""
        board = checked_id(board)
        asked = [*dict.fromkeys(entered)]
        with self._lock:
            live = self._store.listed(board=board)
            every = self._store.listed(board=board, archived=None) if archived else live
            aside = self._store.paused(c.id for c in live)
            moves = self._journals.of_each([d.owner(c) for c in asked], ("state",)) if asked else {}
        cycles = self._cycle_for(board) if stops or gaps else None
        watching = stops and cycles is not None and cycles.cards.watched
        unfinished, activities, spoke, facts = self._unfinished(board, cycles) if watching and cycles is not None else ([], {}, {}, {})
        return BoardSignals(
            cards=[
                SignalCard(id=c.id, title=c.title, state=c.state, state_at=c.state_at, type=c.type, archived=c.archived_at is not None)
                for c in every
            ],
            aside=sorted(aside),
            entered={c: [e.text for e in moves[d.owner(c)]] for c in asked},
            stops=[
                Stop(card=c.id, since=since, at=at, silent=silent, waits_for=for_, waits_on=on)
                for c, since, at, silent, for_, on in self._signalled(cycles, unfinished, activities, spoke, facts)
            ]
            if watching and cycles is not None
            else [],
            asking=[c.id for c in unfinished if activities[c.id].word == "asks"],
            gaps=self._gaps_of(board, cycles, live, aside) if gaps and cycles is not None else [],
        )

    def _gaps_of(self, board: str, cycles: Cycles, live: Sequence[CardEntry], aside: Iterable[int]) -> builtins.list[SignalGap]:
        """The figures of the cards alive (not at an end state, not put aside) of the board, read against its targets, none without: what the
        pass tells the Board Steward (ADR 0078)."""
        if not cycles.cards.targets:
            return []
        ends, away = {s.id for s in cycles.cards.states if s.end}, set(aside)
        found = self._live_gaps([c for c in live if c.state not in ends and c.id not in away], cycles)
        return [
            SignalGap(card=c.id, measure=g.measure, state=g.state, value=g.value, target=g.target, over=g.over)
            for c, figures in found
            for g in figures
        ]

    def counts(self, caller: Caller = DIRECTOR) -> CardCounts:
        """How many cards not archived each board has, by state, and how many of them await the Director, the caller's (`awaiting`): cheap,
        from the ledger alone (the console's sidebar polls it)."""
        with self._lock:
            rows = self._store.counts()
        boards: dict[str, dict[str, int]] = {}
        for board, state, n in rows:
            boards.setdefault(board, {})[state] = n
        return CardCounts(boards=boards, awaiting={b: t.total for b, t in self.awaiting(caller=caller).boards.items()})

    def progress(self, ids: Sequence[int] = (), issues: Sequence[str] = ()) -> dict[int, CardProgress]:
        """How far each card has come (`CardProgress`), by number, for the cards named by their number (`ids`) or by the issue they were armed
        from (`issues`, `owner/name#12`), archived ones too; a number or an issue no card answers to is left out, without a fault. One
        batch for any number of cards, a board's rules and activity read once per board: the ledger alone, never GitHub, never a journal
        beyond what activity reads. A parent card counts its sub-cards not archived at the end states of its own board."""
        with self._lock:
            by_issue = self._store.issued(issues)
            found = self._store.listed(ids={*ids, *by_issue.values()}, archived=None)
            kids = self._store.sub_states(c.id for c in found)
        by_board: dict[str, builtins.list[CardEntry]] = {}
        for c in found:
            by_board.setdefault(c.board, []).append(c)
        made: dict[int, CardProgress] = {}
        for board, cards in by_board.items():
            try:
                cycles = self._cycle_for(board) if board else None
            except DomainError:  # a board that no longer reads: no outcome, no column, no activity
                cycles = None
            live = [c for c in cards if c.archived_at is None]
            doing = self._read_activity(board, cycles, live).activity if live and cycles is not None else {}
            for c in cards:
                at = cycles.cards.outcome if cycles is not None else lambda _: ""
                ended = [at(state) for _, state, _ in kids.get(c.id, ())]
                made[c.id] = CardProgress(
                    id=c.id,
                    state=c.state,
                    column=next((col.id for col in cycles.columns if c.state in col.states), "") if cycles is not None else "",
                    word=doing[c.id].word if c.id in doing else "",
                    outcome=at(c.state),
                    archived=c.archived_at is not None,
                    issue=c.issue,
                    sub_done=ended.count("success"),
                    sub_failed=ended.count("failure"),
                    sub_total=len(ended),
                )
        return dict(sorted(made.items()))

    def lines(self, caller: Caller = DIRECTOR) -> BoardLines:
        """Each working board on one line (`BoardLine`), by board id (the console orders them as it orders its boards): a post's board and the instance's own
        have none (their requests and learnings are threads of the Home). Its figures are each board's own reading of its cards in
        progress, so `awaiting` is what `awaiting` counts for the caller, plus the cards that reached a success state within `st.WEEK`. A board that no
        longer reads says why and counts nothing. Cheap, from the ledger alone: the console polls it."""
        with self._agents.naming():  # every board's reading names the agents on one `stat` of their files
            return BoardLines(boards=self._lines(caller, self._clock()))

    def _lines(self, caller: Caller, now: str) -> builtins.list[BoardLine]:
        """`lines`, board by board."""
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
            mine = [p for p in _every_placed(on) if d.counts_for(p.card.director, caller)]
            won = [s.id for s in cycles.cards.states if cycles.cards.outcome(s.id) == "success"]
            with self._lock:
                delivered = self._store.delivered_since(b.id, won, shifted(now, -st.WEEK))
            found.append(
                BoardLine(
                    board=b.id,
                    board_name=b.name,
                    awaiting=st.count(
                        [(p.activity.word, d.waits_for_the_director(p.activity.word, p.activity.failure)) for p in mine], b.paused
                    ).awaiting,
                    running=doing.running,
                    queued=doing.queued,
                    failed=doing.failed,
                    delivered_7d=delivered,
                    paused=b.paused,
                )
            )
        return found

    def awaiting(self, board: str = "", caller: Caller = DIRECTOR) -> AwaitingCards:
        """The cards not archived that wait for the Director (`d.waits_for_the_director`), on every board that has some, or on `board`
        alone: those that `asks` an answer first, then those that `awaits` a verdict, the longest wait first in each, then the cards
        whose handler's run was stopped for a tool it lacks (`failed` with its reason: no other failure), on a board that is not paused;
        and each board's tally of them (`AwaitingBoard`). Each board's own reading of its cards (`on_board`, a split's sub-cards and the
        strays among them), so what is listed, and counted by `counts`, is what the boards show. Cheap, from the ledger alone: the
        console polls it. A board gone or no longer read keeps its cards aside, as the pass does (`sweep`). For a named Director, only
        his cards and the shared ones (`d.counts_for`, ADR 0102); any other caller sees them all. What it said is said again while the
        ledger has not moved, for at most `AWAITING_AGE_S` (a board's file, an agent's, and the clock are read outside the ledger), so
        that the console's polls cost one reading, not one each."""
        key = (board, caller)
        mark, at = self._where_the_file_stands(), self._clock()
        kept = self._awaited.get(key)
        if kept is not None and kept[0] == mark and 0 <= seconds(kept[1], at) < self.AWAITING_AGE_S:
            return kept[2]
        said = self._awaiting(board, caller)
        self._awaited[key] = (mark, at, said)
        return said

    def _where_the_file_stands(self) -> str:
        """The ledger's mark, taken without its lock (a poll reads apart while a write holds it): the stamp of the file and of its journal,
        which move at every commit; `Ledger.mark` for a ledger that has no file."""
        path = self._ledger.path
        if path == ":memory:":
            return self._ledger.mark()
        stands = []
        for name in (path, f"{path}-wal"):
            try:
                st = os.stat(name)
            except OSError:
                continue
            stands.append(f"{st.st_mtime_ns}.{st.st_size}")
        return "/".join(stands)

    def _awaiting(self, board: str, caller: Caller) -> AwaitingCards:
        if board:
            boards = [checked_id(board)]
        else:
            with self._lock:
                boards = self._store.boards()
        waits: builtins.list[AwaitingCard] = []
        answers: builtins.list[AnsweredCard] = []
        with self._agents.naming():  # every board's reading names the agents on one `stat` of their files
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
                    if d.waits_for_the_director(p.activity.word, p.activity.failure) and d.counts_for(p.card.director, caller)
                ]
                answers += [
                    AnsweredCard(card=p.card, receipt=r)
                    for p in _every_placed(on)
                    if d.counts_for(p.card.director, caller)
                    for r in p.answered
                ]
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
        with self._agents.naming():  # every board's reading names the agents on one `stat` of their files
            for b in boards:
                try:
                    if self._boards.paused(b):
                        continue
                    on = self._reading(b, live=True)
                except DomainError:
                    continue
                n += sum(1 for p in _every_placed(on) if p.activity.quota_cut_at and p.activity.word == "queued")
        return n

    def delivered(self, board: str, query: str = "") -> BoardDelivered:
        """What the board has delivered (`BoardDelivered`, ADR 0111): its cards at a successful end, archived ones too (but those archived
        before they ended), in clusters by theme, and the mothers of those cards that are not delivered. `query` is the board's search,
        applied to the cards shown; a mother is judged on the whole board. From the ledger alone: no file, no process."""
        cycles = self._cycle_for(board)
        outcome = cycles.cards.outcome
        with self._lock:
            every = self._store.listed(board=board, archived=None)
            matching = {c.id for c in self._store.listed(board=board, query=query, archived=None)} if query else None
            name = self._board_names([board])[board]
        won = dv.delivered(every, outcome)
        shown = [c for c in won if matching is None or c.id in matching]

        types = {t.id: t.label for t in cycles.cards.types}
        known = {c.id: c for c in every}
        return BoardDelivered(
            board=board,
            board_name=name,
            total=len(shown),
            themes=[DeliveredTheme(theme=t, cards=n) for t, n in dv.clusters(shown, d.fold)],
            cards=[
                DeliveredCard(
                    id=c.id,
                    title=c.title,
                    theme=c.theme,
                    type=c.type,
                    type_label=types.get(c.type, c.type),
                    state=c.state,
                    state_label=self._state_label(cycles, c),
                    delivered_at=c.state_at,
                    archived=c.archived_at is not None,
                    parent=c.parent,
                    asked_from=c.asked_from,
                )
                for c in shown
            ],
            parents=[
                DeliveredParent(id=m.id, title=m.title, state_label=self._state_label(cycles, m), outcome=outcome(m.state))
                for m in dv.mothers(shown, {c.id for c in won}, known)
            ],
        )

    def releases(self, board: str) -> BoardReleases:
        """The release of each delivered card of the board (`BoardReleases`, ADR 0111): the first tag of the board's default repository that
        holds the merge commit of its pull request (the pull requests deposited on it, the latest release when it has several). Outside the
        ledger and on demand, never with the cards: GitHub's merged pull requests in one call and the clone's tags, the lock released. GitHub
        or the clone not answering, a board with no repository there, is `answered=False` and no card placed: the delivered view stays whole."""
        cycles = self._cycle_for(board)
        repositories = self._boards.repositories(board)
        chosen = next((r for r in repositories if r.default), None)
        with self._lock:
            every = self._store.listed(board=board, archived=None)
        won = dv.delivered(every, cycles.cards.outcome)
        owners = {c.id: d.owner(c.id) for c in won}
        deposits = self._artifacts.of_each(owners.values())
        at = self._clock()
        none = BoardReleases(board=board, tags=[], cards={c.id: "" for c in won}, answered=False, read_at=at)
        if chosen is None or not chosen.present or not chosen.repository:
            return none
        found = self._worksite.releases(Path(chosen.path), chosen.repository)
        if found is None:
            return none
        order = {t: i for i, t in enumerate(found.tags)}

        def release(card: int) -> str:
            urls = [a.deposit.url for _, a in sorted(deposits.get(owners[card], {}).items()) if is_pull(a.deposit.url)]
            tags = [
                found.pulls[n] for n in bs.numbers_in(urls, chosen.repository) if n in found.pulls
            ]  # a merged pull request's tag, empty: none yet
            if not tags:
                return ""
            return (
                "unreleased" if "" in tags else max(tags, key=order.__getitem__)
            )  # the latest: a merge no tag holds yet is later than any tag

        return BoardReleases(board=board, tags=list(found.tags), cards={c.id: release(c.id) for c in won}, answered=True, read_at=at)

    @staticmethod
    def _state_label(cycles: Cycles, c: CardEntry) -> str:
        """The label of the state a card is in, on its board's cycles."""
        return next((s.label for s in cycles.cards.states if s.id == c.state), c.state)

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
        seen = [st.Seen(outcome, c.created_at, c.state_at, costs[c.id], c.type, c.id) for c, outcome in kept]
        at = self._clock()
        return BoardStats.of(board, st.tally(seen, runs, at), self._by_type(cycles, seen))

    @staticmethod
    def _by_type(cycles: Cycles, seen: Sequence[st.Seen]) -> builtins.list[TypeStats]:
        """Every type of a board, in its order (ADR 0078), each with its history, its medians and the range it is read against."""
        targets = cycles.cards.targets
        cost, lead = dict(targets.cost), dict(targets.lead)
        rows = []
        for t in cycles.cards.types:
            h = st.history(seen, t.id)
            rows.append(
                TypeStats(
                    type=t.id,
                    label=t.label,
                    cards=h.cards,
                    cost=_figure(targets, t.id, h.cost, "cost", cost.get(t.id)),
                    lead=_figure(targets, t.id, h.lead, "lead", lead.get(t.id)),
                )
            )
        return rows

    def waiting(self, board: str) -> WaitingCards:
        """What waits on the board, every card in progress, not archived: what waits for the Director first (`asks`, then `awaits`,
        the longest wait first, as `awaiting` lists them; none on a paused board, `paused` says so), then what the machine holds, a card
        whose activity is `queued` or `unstarted`, each with its reason: the board's queue (`capacity`, or `paused` when the board is),
        a full or paused state's line, a barrier of Session on its handler, or a start the next pass gives it. Read by `on_board`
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
                reason = "start" if a.word == "unstarted" else "barrier"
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
        root = self._agents.roots([session]).get(session)
        if root is None:  # a name or a prefix, read as Session reads it (NOT_FOUND when it is none), then climbed by its id
            id = self._sessions.get(session).session.id
            root = self._agents.roots([id]).get(id)
        if root is None:
            raise not_found("NOT_FOUND", f"la session {session!r} n'appartient à rien : un de ses propriétaires n'existe plus")
        return root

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
        return self._agents.tell(
            Conversation(agent=agent, text=text, conversation=conversation, new=new, files=list(files), preface=about), caller
        )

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
        kin = self._kin(c, {x.to for m in members for x in m.sent})
        return rel.relations(
            c.id, c.created_at, c.archived_at or self._clock(), c.archived_at is None, members, lines, ignored, stewards, kin
        )

    def delegations(self, key: str) -> CardDelegations:
        """The delegations of the card that are shown now (`CardDelegations`, the rule is `dg.presence`): those at work and those
        that gave back and whose owner has not read it, in the order they were given, each one right after
        the one that gave it, and whom each waits for. One read of the states of their sessions and of their owners', then one stream read
        of each delegation shown (the last step of those at work): it is not the ledger alone."""
        with self._lock:
            c = self._need(key)
        reach = self._reach(c.id)
        held = {a.key: mine for _, a, mine in reach.assigned}
        states = self._sessions.states([s.id for _, _, mine in reach.assigned for s in mine])
        names, lines = {}, []
        personas = {}
        for _, a, _ in reach.assigned:
            try:
                found = self._agents.persona(a.key)
            except DomainError:
                found = None
            personas[a.key] = found
            names[a.key] = found.name if found else a.label
        for depth, a, mine in sorted(reach.assigned, key=lambda x: (x[1].born_at, x[1].id)):
            if not depth or not mine:
                continue
            last = states[max(mine, key=lambda s: (s.started_at, s.id)).id]
            owner = [states[s.id].run_started_at for s in held.get(a.owner, ())]
            state = dg.presence(last.status, last.live, last.run_started_at, last.run_ended_at, owner)
            if not state:
                continue
            got = self._sessions.get(last.id, steps=1 if state == "running" else 0)
            run = max(got.runs, key=lambda r: r.n)
            told = next((m for m in got.messages if m.run == run.id), None)
            ask = (told.text or told.preamble) if told else ""  # its brief when it was told no more
            persona = personas[a.key]
            lines.append(
                CardDelegation(
                    key=a.key, name=a.label, agent=a.role, persona=persona.name if persona else "", title=got.session.title,
                    has_face=persona.has_face if persona else False, depth=depth, by=a.owner, by_name=names.get(a.owner, a.owner_name),
                    session=last.id, run=run.n, state=state, since=run.started_at, ended_at=run.ended_at, cost_usd=run.cost_usd or 0.0,
                    ask=ask, said=last.said, failure=last.failure,
                    step=DelegationStep(kind=got.steps[-1].kind, line=got.steps[-1].line, at=got.steps[-1].at) if got.steps else None,
                )
            )  # fmt: skip
        lines = dg.in_tree_order(lines, lambda x: x.key, lambda x: x.by)
        for x in lines:
            x.waits = dg.waits_for(x.state, [(names[y.key], y.state) for y in lines if y.by == x.key])
        return CardDelegations(card=c.id, delegations=lines)

    def _kin(self, c: CardEntry, sessions: Iterable[str]) -> builtins.set[str]:
        """Those of `sessions` that belong to the parent card of `c` or to one of its sub-cards: what a message to them is no signal of (ADR 0109)."""
        kin = set()
        for s in sessions:
            try:
                other, _ = self._home(s, named=False)
            except DomainError:
                continue
            with self._lock:
                o = self._store.card(other.card) if other.card else None
            if o and other.card != c.id and (o.id == c.parent or o.parent == c.id):
                kin.add(s)
        return kin

    def _parties(
        self, c: CardEntry, reach: _Reach
    ) -> tuple[builtins.list[rel.Member], builtins.list[rel.Member], builtins.set[str], Words]:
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
        told: builtins.set[str],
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
        posts = {a.key: (a, post) for a in owned.assignments if (post := self._post_of(a.thread)) is not None}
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
            lead_end=self._lead_end(c, cycles),
        )
        words = self._words([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
        return Timeline.of(c.id, t, words.states, words.kinds, self._names(e.actor for e in journal))

    @staticmethod
    def _lead_end(c: CardEntry, cycles: Cycles | None) -> str | None:
        """Where the delay of `c` stops, as `_figures` reads it: at its success, none when it failed, else the end of the timeline
        (the empty instant)."""
        outcome = cycles.cards.outcome(c.state) if cycles else ""
        return None if outcome == "failure" else (c.state_at if outcome else "")

    def _add(self, new: bi.Newborn, caller: Caller) -> CardView:
        """`new` written as a new card, in one transaction (`_born`); then its handler is started, if its type gives one: the tail
        every birth shares, `create`'s and the pass's (a routine's card it opens by itself). Its Director is born with it
        (`d.born_director`)."""
        entry = replace(
            new.entry, director=d.born_director(caller, self._home_director(caller), None, new.entry.routine, new.entry.director)
        )  # read before the lock: the home reads the sessions
        with self._lock, self._store.transaction():
            c, cycles = self._born(
                entry, new.type, caller, new.ask, provisional=new.provisional, files=new.files, warning=new.warning, branch=new.branch
            )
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
        warning: str = "",
        branch: tuple[str, str, str] | None = None,
    ) -> tuple[CardEntry, Cycles | None]:
        """`c` written as a new card, inside the caller's transaction: on a board, of a type it declares (the one named, else its first),
        born at the state its type is born in (another is refused); armed from an issue or a pull request, refused if it armed a card not archived. `branch`: the repository, head and base it declares at birth.
        The journal says who created it (`text`, else its title or its routine) and its first state, then what is asked for its next
        step (`ask`: refused, no card is born). `provisional`: its title is derived from its brief. `files`: kept in its media, as Session keeps those of a message, and named on the card (ADR 0080). Its board's cycles, for the handler the caller starts once the transaction is kept."""
        cycles = None
        if c.issue and (other := self._store.armed([c.issue]).get(c.issue)):
            raise refused("ARMED", f"l'issue {c.issue} a déjà sa carte : {other}")
        if c.pull and (other := self._store.armed([c.pull], by="pull").get(c.pull)):
            raise refused("ARMED", f"la PR {c.pull} a déjà sa carte : {other}")
        if c.pull and (other := self._pull_held(c.pull)):
            raise refused(
                "HELD",
                f"la PR {c.pull} est tenue par la carte {other}, qui l'a déposée en artefact « pr » : deux handlers sur une branche se marchent dessus",
            )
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
        if branch is not None:  # a card that takes up a pull request declares its head and base: its diff shows the pull request at birth
            self._journals.write(j.branch_declared(c.id, at, caller, *branch, c.state))
        if warning:  # what the harness of its tuning does not hold: the core says it, not the Director
            self._journals.write(Entry(d.owner(c.id), at, engine("tuning"), "comment", warning, state=c.state))
        if ask is not None:
            self._ask(c, ask, caller, self._journals.write)
        return c, cycles

    @staticmethod
    def _declared(rules: Rules, id: str) -> Routine:
        """The routine the board declares under `id`, or refused."""
        if (r := next((x for x in rules.routines if x.id == id), None)) is None:
            known = ", ".join(x.id for x in rules.routines) or "aucune"
            raise not_found("ROUTINE", f"le board n'a pas de routine {id!r} : {known}")
        return r

    def _hand(self, c: CardEntry, rules: Rules, cycles: Cycles, caller: Caller) -> None:
        """The handler of a new card born, an agent the card owns, if its board's rules give one, and its first session started on
        its brief; with the lock released, once the card is written. A refusal (the pause) leaves it without a session: the first
        message told to it starts it (`tell`). A type that gives no handler asks for no line."""
        if cycles.cards.type_of(Facts(type=c.type)).handler is None:  # read, not drawn: `start` draws its agent
            return
        turns, _ = self._pass.line(c.board, cycles)
        if c.id in turns.starts:
            self._pass.start(c, rules, caller)

    def _own(self, key: str, caller: Caller, told: bool = False) -> None:
        """A session whose home is a card writes on that card alone (`model.own_card`): read before the lock, the home reads the sessions.
        A message (`told`) also passes between a parent card and its sub-cards, whose parents are read for it."""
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
        card = d.key(key)
        kin = None
        if told and home.card and home.card != card:
            with self._lock:
                a, b = self._store.card(home.card), self._store.card(card)
            kin = (a.parent if a else 0, b.parent if b else 0)
        d.own_card(home.card, card, kin)

    def _home_director(self, caller: Caller) -> str:
        """The Director of the card a session works for (empty: a shared card, a caller that is no session, or a session of no card, as a
        steward's or a conversation): read before the lock, the home reads the sessions."""
        if caller.kind != "session":
            return ""
        try:
            home, _ = self._home(caller.ref, named=False)
        except DomainError as e:
            if e.kind != Kind.NOT_FOUND:
                raise
            return ""  # a session the ledger does not know belongs to no card
        with self._lock:
            c = self._store.card(home.card) if home.card else None
        return c.director if c else ""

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

    def _open_card(self, id: int) -> bool:
        c = self._store.card(id)
        return c is not None and self._is_open(c)

    def _pull_held(self, ref: str) -> int:
        """The number of an open card (see `_is_open`) that holds the pull request `ref` by a deposit of type `pr` whose address is its
        own, 0 when none; inside the caller's transaction."""
        repository, _, number = ref.partition("#")
        for owner, url in self._artifacts.linked("pr", f"/pull/{number}"):
            kind, _, id = owner.partition(":")
            if kind == "card" and pulled(url) == (repository.casefold(), int(number)) and self._open_card(int(id)):
                return int(id)
        return 0

    def _learning_open(self, agent: str) -> int:
        """The number of a card not archived that makes `agent` learn and has not ended (see `_is_open`), 0 when none; inside the caller's
        transaction."""
        return next((c.id for c in self._store.learning(agent) if self._is_open(c)), 0)

    @staticmethod
    def _handed(c: CardEntry, key: Sequence[str] | None) -> str:
        """The stage steward that has the card in hand, or empty: `key` is what Board says (`Holding.handed`): the steward's name, the state and the
        entry it was told, none when its post is switched off; it holds the card while it is still in that entry."""
        return key[0] if key and c.state and tuple(key[1:]) == (c.state, c.state_at) else ""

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

    def _families(
        self,
        cards: Iterable[CardEntry],
        cycles: Cycles | None = None,
        known: Mapping[str, Sequence[Entry]] | None = None,
    ) -> dict[int, tuple[Child, ...]]:
        """The sub-cards not archived of each of `cards` as its board reads them (`Cycle.children`), in one place: a read of the
        sub-cards' states, then one read of the journals (artifacts and decisions) of those still at work, an end state needing only
        its state. `cycles`: the one cycle of the board, when the caller holds it; `known`: journals already read, by owner. A card with
        none is left out."""
        mine = [c for c in cards if c.board]
        sub = self._store.sub_states(c.id for c in mine) if mine else {}
        read = {c.id: cycles or self._cycle_for(c.board) for c in mine if c.id in sub}
        work = {d.owner(n): n for c in mine if c.id in sub for n, state, _ in sub[c.id] if not read[c.id].cards.outcome(state)}
        lines = {o: v for o, v in (known or {}).items() if o in work}
        if unread := [o for o in work if o not in lines]:
            lines |= self._journals.of_each(unread, ("artifact", "decision"))
        found: dict[int, tuple[Child, ...]] = {}
        for c in mine:
            if c.id in sub:
                found[c.id] = read[c.id].cards.children(
                    [(n, j.facts(state, lines.get(d.owner(n), ()), {}, type)) for n, state, type in sub[c.id]]
                )
        return found

    def _facts(
        self,
        c: CardEntry,
        journal: Iterable[Entry],
        held: Mapping[int, Artifact],
        family: Sequence[Child] | None = None,
        cycles: Cycles | None = None,
    ) -> Facts:
        """What the card's board reads: where it is, its deposits and its decisions, by their place in the journal (what its deposits
        hold: `held`), and its sub-cards not archived as the board reads them (`family`: read by the caller who holds them already; else
        read here, `_families`, the one place that reads them)."""
        if family is None:
            family = self._families([c], cycles).get(c.id, ())
        return j.facts(c.state, journal, held, c.type, tuple(family))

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
        d.director_only(caller, act)

    def _splitter(self, m: CardEntry, caller: Caller) -> None:
        """Cutting a card is the Director's and its own handler's: a session of no card (a steward), another caller, is refused."""
        if is_director(caller) or (caller.kind == "session" and self.home(caller.ref).card == m.id):
            return
        raise refused("NOT_YOURS", f"carte {m.id} : seuls le Directeur et le handler de la carte la découpent")

    def _runner_of(self, key: str) -> str:
        """The runner a card's key works at (empty: the Hub): the one its handler's session works at, else its Director's live one (`Runners.of`;
        a shared card has none). The only thing Card reads of the register (ADR 0106, D8)."""
        if self._runners is None or not key.isdigit():
            return ""
        if (handler := self._pass.handler(int(key))) is not None and handler.current is not None:
            return str(handler.current.runner)
        with self._lock:
            c = self._store.card(int(key))
        return self._runners.of(c.director) if c is not None else ""

    def _runner_at(self, key: str) -> str:
        """The runner a card's key works at, said once for the worksite and the diff: the one `where` says, else `_runner_of`'s."""
        return self._said_where(key) or self._runner_of(key)

    def _runner_name(self, runner: str) -> str:
        """The name of a runner as a person reads it (its id when the register does not know it); empty for the Hub's."""
        if not runner or self._runners is None:
            return runner
        return next((r.name for r in self._runners.list() if r.id == runner), runner)

    def _live(self, key: str) -> CardEntry:
        return self._unarchived(self._need(key))

    @staticmethod
    def _unarchived(c: CardEntry) -> CardEntry:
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


def _rounded(x: float | None) -> float | None:
    return None if x is None else round(x, 6)


def _figure(targets: Targets, type: str, points: Sequence[st.Point], measure: str, target: float | None) -> TypeFigure:
    """A type's cost or lead: the median of its history's `points` and the range it is read against, each point's side read on that range.
    A fixed `target` wins (`high`, each side read on the gap Cycle draws: a target met exactly is met). Else a figure the board tracks
    (`Targets.usual`) has the range Cycle learns from these same points (`Targets.learn`, newest first): no bounds under `USUAL_MIN`
    values, `n` says how many there are; a point has a side only past a bound on the side the board watches. Else no range and no side."""
    median = _rounded(st.median(points))
    if target is None:
        u = next((x for x in targets.usual if x.name == measure), None)
        if u is None:
            return TypeFigure(median=median, count=len(points), points=_latest([TypePoint(card=p.card, value=p.value) for p in points]))
        r = targets.learn({measure: [p.value for p in reversed(points)]})[measure]
        sides = []
        for p in points:
            seen = Reading(p.value, r.low, r.high, r.n, u.side, "usual")
            sides.append(
                TypePoint(card=p.card, value=p.value, side=("above" if seen.delta > 0 else "below") if seen.out else "", out=seen.out)
            )
        short = r.low is None and r.high is None
        return TypeFigure(median=median, low=r.low, high=r.high, n=r.n, kind="usual", short=short, count=len(sides), points=_latest(sides))
    sides = []
    for p in points:
        read = {"cost": p.value} if measure == "cost" else {"lead_s": p.value}
        (gap,) = targets.gaps(type, "", **{"cost": None, "lead_s": None, "stay_s": None, **read})
        sides.append(TypePoint(card=p.card, value=p.value, side="above" if gap.over else "below", out=gap.over))
    return TypeFigure(median=median, high=target, n=0, kind="target", count=len(sides), points=_latest(sides))


def _latest(points: list[TypePoint]) -> list[TypePoint]:
    """`points` (oldest first) with the last one marked as the type's latest: the brick says which card a screen sets forward."""
    if points:
        points[-1].latest = True
    return points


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


def pulls_listed(gh: Gh) -> Callable[[str, tuple[str, ...], str, bool], tuple[Pull, ...]]:
    """The pull requests of a repository that carry labels, read by `gh` (`Gh.pulls`)."""
    return lambda repository, labels, assignee, fresh: gh.pulls(repository, labels, assignee, fresh)


def issues_by(gh: Gh) -> Callable[[str, IssueGroupView, bool], tuple[Issue, ...]]:
    """The issues of a board's issue group in a repository, as `gh` reads them by the group's filters (`fresh`: anew, not from memory)."""
    return lambda repository, g, fresh: gh.issues(repository, g.state, g.assignee, g.milestone, fresh)
