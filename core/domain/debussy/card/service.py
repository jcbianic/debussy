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
  get(key)                      a card, archived or not: its journal, its assignments' sessions and its handler's, its artifacts and
                                decisions, and on a board the states it may be moved to and the decisions it awaits
  list(board=, state=, query=, archived=)  the cards not archived (by default), newest first, a page of them and how many match
  relot(board, was, to)         the cards of a renamed lot carry its new name, in Board's transaction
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
  links(key)                    what GitHub says now of the links deposited on the card, read on demand, never by `get`
  deposits                      its deposits, written and read back (`deposits.py`): a file or a link deposited, by hand or by a recipe, the earlier
                                versions pruned; an artifact's file, its text, a version as it was deposited, the handoffs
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
  reads                         the reads of a board, an interface of its own (`BoardReads`, reads.py: `on_board` and the other reads of a board)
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
import os
import threading
import time
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any, Literal, cast

from debussy.agent import Assignments, AssignmentTell, Conversation, OwnerWork, PostWork, Tuned, Tuning
from debussy.agent import Relief as AgentRelief
from debussy.artifact import (
    FORMS,
    Artifact,
    Artifacts,
    link_kind,
    version_of,
    versions,
)
from debussy.card import births as bi
from debussy.card import boxes, recap
from debussy.card import branches as bs
from debussy.card import change as ch
from debussy.card import clone as cl
from debussy.card import contract as ct
from debussy.card import delegations as dg
from debussy.card import journal as j
from debussy.card import lines as ln
from debussy.card import marks as mk
from debussy.card import measure as ms
from debussy.card import model as d
from debussy.card import reading as rd
from debussy.card import relations as rel
from debussy.card import timeline as tl
from debussy.card.births import Learn, RoutineRun
from debussy.card.board import Board as Boards
from debussy.card.board import Posting, Routine, Rules, checked_id
from debussy.card.board import Source as IssueSource
from debussy.card.change import Change
from debussy.card.deposits import Deposits
from debussy.card.journal import Words
from debussy.card.merges import Merges
from debussy.card.model import MAX_SUB_CARDS, CardEntry, Choice, GitHub, Job, Known, Lent, Reply
from debussy.card.pass_ import ASIDE, MAX_DELEGATION_DEPTH, Pass
from debussy.card.reading import UNLINKED, _busy, _every_placed, _Reach
from debussy.card.reads import BoardReads
from debussy.card.servers import Servers
from debussy.card.store import CardStore
from debussy.card.views import (
    AgentWork,
    Answered,
    Answers,
    Arm,
    ArmableIssue,
    ArmableIssues,
    ArmablePull,
    ArmablePulls,
    ArtifactGroup,
    Ask,
    Born,
    Branch,
    Branched,
    CardAgent,
    CardChange,
    CardCost,
    CardDelegation,
    CardDelegations,
    CardDetail,
    CardDiff,
    CardInstruments,
    CardLinks,
    CardListing,
    CardLot,
    CardProgress,
    CardRelations,
    CardView,
    CloneKept,
    CloneTidied,
    CloneTree,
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
    FoundCard,
    FoundCards,
    GapView,
    IssueView,
    JournalLine,
    LinkState,
    NewCard,
    NewRequest,
    Picked,
    Progress,
    Pulled,
    RecapView,
    Released,
    Requested,
    Review,
    Reviewed,
    SessionHome,
    Split,
    Timeline,
    Walk,
    WorkCard,
    WorkSession,
    Write,
    Writes,
    Written,
)
from debussy.cycle import (
    DIRECTOR_ONLY,
    ArtifactTypeView,
    CardTypeView,
    Cycles,
    Facts,
    GateView,
)
from debussy.git import FilePatch, Issue, Pull, Ref, WorktreeState, is_pull, pulled
from debussy.journal import ALL, Entry, Every, Journal, Line, Reader, Wait
from debussy.kernel.caller import DIRECTOR, Caller, engine, is_director, shown
from debussy.kernel.clock import instant, now, shifted
from debussy.kernel.errors import DomainError, Kind, invalid, not_found, refused
from debussy.kernel.media import Media, read_text
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_text, checked_title, clipped_title
from debussy.runners import Runners
from debussy.session import Attachment, Sessions, SessionView, Told, Tree, check_files, with_files
from debussy.worksite import Changes, Worksites

RECAP_MAX = 50_000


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


_ToDecide = tuple[dict[int, Sequence[str]], Lent | None, builtins.list[Lent], builtins.list[_Seen]]


@dataclass(frozen=True)
class _Penned:
    """What a kind's rule hands back once its lines are in the journal: `view`, the answer `Cards.write` gives, built with the lock
    released from what the telling came to (`told`, `why`); `said`, what is told (empty: no one) and `route`, to whom (none: the card's
    handler); `then`, what follows first with the lock released."""

    view: Callable[[str, str], object]
    said: str = ""
    route: d.Route | None = None
    then: Callable[[], object] | None = None


Awake = Callable[[str, str], Callable[[str, Caller], bool] | None]


class Cards:
    AWAITING_AGE_S = 15.0  # how long `awaiting` may say again what it said, and `waiting`, `lines` and `awaiting` share a board's
    # reading in progress, while the ledger has not moved (the console polls at 30 s at most)
    ENDED_SHOWN = 10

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
        confined: Callable[[str], bool],
        clock: Callable[[], str] = now,
        wake: Awake = lambda board, state: None,
        jobs: Callable[[], Sequence[Job]] = lambda: (),
        history: Callable[[Sequence[str]], Sequence[Job]] = lambda owners: (),
        gh: GitHub,
        folders: Path | None = None,
        env: Callable[[], Mapping[str, str]] = lambda: dict(os.environ),
        copies: Path | None = None,
        where: Callable[[str], str] = lambda key: "",
        runners: Runners | None = None,
        copy_url: Callable[[str], str] | None = None,
        benches: Path | None = None,
    ):
        """`cycle_for`: the cycles of a board, what its cards are judged by (`Boards.cycles`, handed by the composition root: ADR 0065,
        D10); `post_of`: the post a steward holds by the thread it was born with (`Boards`' rule, handed by the composition root: Card composes no name and cuts none), read for the route of an answer and for who worked on a card; `media`: where the cards' files are kept (`<runtime>/media/cards`, a folder per card: its artifacts' by the module Artefact,
        its recaps'); `wake`: whom a card entering a state of a board is told to, if anyone (a post, the
        composition root's: Card names no post); `jobs`: the live jobs of the queue (the composition root's: Card names no Queue), read once a read with the lock released; `history`: every job some sessions asked, live or ended, read for a timeline with the lock released; `gh`: GitHub, the one adapter of the instance (the composition root's: `git.Gh` on `DEBUSSY_GH`): the issues of a board's group, the state of a pull request, the open pull requests that carry labels, the merged ones; `folders`: where each card has its worksite, its handler's folder and its work folders
        (`<runtime>/cards`, ADR 0075, 0083; None: its handler works in the board's clone, as before); `env`: the environment a card's server
        is launched with (`Work.apart`, ADR 0097); `copies`: where the seat keeps its copies of the repositories it reads (`<runtime>/copies`,
        card 226), `where`: the atelier a card's key works at, empty for the seat (a test's; else `runners`' say: its handler's, else its Director's: ADR 0106), `runners`: the register where a card's Director has its atelier (`Runners.of`) and the orders of its folder are written, `copy_url`: where a copy comes from
        (default: GitHub's); `benches`: where each card has its bench (`<runtime>/benches`, card 333; None: none)."""
        self._wake, self._cycle_for, self._history = wake, cycle_for, history
        self._post_of = post_of
        self._confined = confined  # Board's rule: a thread whose conversation writes a card's lot and message alone (card 598)
        self._runners = runners
        self._gh = gh
        self._said_where = where
        self._worksite = Worksites(
            folders,
            gh.pull,
            env,
            copies=copies,
            where=self._runner_at,
            runners=runners,
            copy_url=copy_url,
            merges=lambda repository, fresh: gh.merges(repository, fresh),
            benches=benches,
        )
        self._store, self._sessions, self._agents, self._boards, self._clock = CardStore(ledger), sessions, assignments, boards, clock
        self._ledger = ledger
        self._media = Media(media)
        self._artifacts = Artifacts(ledger, media=media)
        self._journals = Journal(ledger)
        self._lock = ledger.lock
        self._tidying: set[str] = set()  # the clones a tidy is working in, one at a time each
        self._tidy_lock = threading.Lock()
        self._raised()  # the counter above every card folder here, whatever the ledger remembers
        self._pass = Pass(
            self._store,
            self._lock,
            assignments,
            boards,
            self._journals,
            cycle_for=cycle_for,
            wake=wake,
            mothers=self._mothers,
            owing=self._owing,
            clock=clock,
            media=media,
            worksite=self._worksite,
            mark=ledger.mark,
        )
        self._reading = rd.Reading(
            self._store,
            self._lock,
            self._journals,
            self._artifacts,
            sessions,
            assignments,
            boards,
            self._pass,
            cycle_for=cycle_for,
            post_of=post_of,
            clock=clock,
            jobs=jobs,
            ended_shown=self.ENDED_SHOWN,
            history=history,
        )
        self._kinds: dict[type, tuple[Callable[[str, Any], object] | None, Callable[[CardEntry, Any, Caller, _Pen, Any], _Penned]]] = {
            Write: (lambda key, line: self._asker(key, line.to), self._written),
            Decide: (
                self._read_to_decide,
                self._decided,
            ),
            Ask: (None, self._demanded),
            Progress: (None, self._progressed),
            Walk: (None, self._walked),
            Branch: (None, self._branched),
            Comments: (self._sources_of, self._commented),
            Review: (self._diff_of, self._reviewed),
            Answers: (None, self._replied),
            ln.Measure: (None, self._measured),
        }
        self._births: dict[type, Callable[[Any, Caller], bi.Newborn]] = {
            NewCard: self._plain,
            Arm: self._armed,
            Pulled: self._pulled,
            Learn: self._learning,
            NewRequest: self._requested,
            RoutineRun: self._of_routine,
        }
        self.deposits = Deposits(  # a card's deposits, written and read back, an interface of its own: the edges' and Plan's
            self._reading,
            self._lock,
            self._artifacts,
            self._worksite,
            self._store.transaction,
            need=self._need,
            card=self._store.card,
            words=self._words_of,
            own=self._own,
            live=self._live,
            cycle_for=cycle_for,
            where=self._where,
            changes=self._changes_of,
            write=self._journals.write,
            clock=self._clock,
        )
        self.reads = BoardReads(
            self._reading,
            self._store,
            self._lock,
            self._journals,
            self._artifacts,
            sessions,
            assignments,
            boards,
            self._pass,
            self._worksite,
            ledger,
            cycle_for=cycle_for,
            clock=clock,
            awaiting_age_s=self.AWAITING_AGE_S,
        )  # the reads of a board, an interface of its own: the edges'
        self.servers = Servers(  # the servers of the cards, an interface of its own (ADR 0097): the gateway's alone
            self._lock,
            self._worksite,
            cycle_for=cycle_for,
            card=lambda key, live: self._live(key) if live else self._need(key),
            held=self._reading.held,
            work=self._work_folder,
            at=self._at,
            runner=lambda key: self._runner_name(self._runner_at(key)),
        )
        self.merges = Merges(  # the merge of a card's pull requests, an interface of its own: the gateway's alone
            self._lock,
            self._store.transaction,
            self._worksite,
            cycle_for=cycle_for,
            card=self._live,
            held=self._reading.held,
            names=lambda c: {r.id: r.repository for r in self._boards.repositories(c.board)} if c.board else {},
            entries=lambda card: self._journals.of(d.owner(card)),
            write=self._journals.write,
            pull=lambda url: self._worksite.pull(url, True),
            at_work=self._at_work,
            tell=self._pass.tell_handler,
            clock=self._clock,
            read=self._review_read,
            named=self._named,
        )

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
        if isinstance(birth, NewCard) and birth.parent:  # a sub-card is born by who may write on its parent card (card 642)
            self._own(str(birth.parent), caller)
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
        except DomainError:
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
        """Read first for a card armed from an issue: its board's group and that group's issues, on GitHub now (`_issues`); asked by
        a routine's card, what its routine lets it arm first (`births.picking`). One arming a card, one card an issue, are judged in
        the transaction (`_born`)."""
        if by := self._chooser(caller):
            req = bi.picking(req, by)
        board = checked_id(req.board)
        return bi.armed(req, board, *self._issues(board, req.group, fresh=True), caller, by)

    def _pulled(self, req: Pulled, caller: Caller) -> bi.Newborn:
        """Read first for a card armed from a pull request: the address read into one of the board's repositories, then the pull request on
        GitHub now (`fresh`), the lock released. NOT_FOUND `PULL` when GitHub does not know it; ARMED is judged in the transaction (`_born`)."""
        if by := self._chooser(caller):
            raise refused("ROUTINE_ARMS", f"la carte d'une routine ({by.routine}) n'arme pas depuis une PR")
        board = checked_id(req.board)
        repo_id, repository, number = bi.located(req.pull, [(r.id, r.repository) for r in self._boards.repositories(board)])
        url = d.pull_url(d.pull_ref(repository, number))
        if (found := self._gh.pull(url, True)) is None:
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
        r = self._declared(self._boards.rules(board), req.routine)
        if r.arms and caller.kind == "session":
            raise refused("DIRECTOR", f"la routine {r.id} arme des issues : seul le Directeur la lance")
        return bi.of_routine(board, r, caller)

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
        transaction the card read, the change's own rule (`_to_state`, `_to_type`, `_titled`, `_themed`, `_lotted`, `_archived`, `_aside`, `_following`, `_blocked`, `_parented`: it refuses, or
        finds nothing to change, or writes the field) and ONE line of the journal that says who and why; then, the lock released, what
        follows that change, and the card as it is. A change that changes nothing writes no line and is followed by nothing."""
        ch.permitted(change, caller)
        aimed = change.to if change.field == "parent" else None
        self._own(key, caller, own=change.field == "lot", aimed=aimed)
        change = ch.checked(change)
        rule = {
            "state": self._to_state,
            "type": self._to_type,
            "title": self._titled,
            "theme": self._themed,
            "lot": self._lotted,
            "archived": self._archived,
            "aside": self._aside,
            "following": self._following,
            "blocked": self._blocked,
            "parent": self._parented,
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
            self._cycle_for(c.board).cards.admit(self._reading.facts(c, *self._reading.journal(c.id)), change.to)
        at = self._clock()
        self._store.set_state(c.id, change.to, at)

        def moved(now: CardEntry) -> None:
            if now.board:
                self._pass.announce(now.board, caller)
                self._pass.wakes(now.board, caller)
                with self._lock:
                    blocks = self._store.links(now.id)[1]
                if now.parent or blocks:
                    # any open gate that reads the linked cards (`children`, ADR 0069 D7 bis; `blockers`, card 641) is told, not only the last
                    self._pass.reunions(now.board, caller)
                self._boards.entered_state(now.board, caller)  # then Board's: the stage steward of the state, or the archivist
            self._pass.follows(now.id, caller)  # then whoever follows the card, on a board or not

        return _Made(at, "state", change.to, then=moved)

    def _to_type(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's type becomes one its board declares whose path holds the card's state, any for a card off its type (its board's
        rules, `retype`). What it carries already stays (never rewritten); its new type says what may be added. Told to its handler,
        unless it changed it itself."""
        self._unarchived(c)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'a pas de type")
        if (c.type or self._cycle_for(c.board).cards.type().id) == change.to:
            return None
        t = self._cycle_for(c.board).cards.retype(self._reading.facts(c, *self._reading.journal(c.id)), change.to)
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
        if not is_director(caller) and j.directors(self._journals.last([owner], ("theme",)).get(owner)):
            raise refused("DIRECTOR_THEME", "le Directeur a donné ce thème : lui seul le change")
        to = next((t for t in self._store.themes(c.board) if ch.fold(t) == ch.fold(change.to)), change.to) if change.to else ""
        if c.theme == to:
            return None
        at = self._clock()
        self._store.set_theme(c.id, to, at)
        return _Made(at, "theme", to, {"from": c.theme})

    def _lotted(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's lot becomes one of its board's open lots (card 568), found by its name folded and kept as the board spells it; empty
        detaches it. INVALID `LOT` for a lot its board does not have, naming the open ones; REFUSED `LOT_NOT_OPEN` for a landed or abandoned one. A lot the
        Director gave is his alone to change. Its handler is told, unless it changed it itself: its card is aimed elsewhere."""
        self._unarchived(c)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'a pas de lot")
        owner = d.owner(c.id)
        if not is_director(caller) and j.directors(self._journals.last([owner], ("lot",)).get(owner)):
            raise refused("DIRECTOR_LOT", "le Directeur a donné ce lot : lui seul le change")
        to, goal = "", ""
        if change.to:
            found = self._boards.lots(c.board)
            lot = next((x for x in found if ch.fold(x.name) == ch.fold(change.to)), None)
            if lot is None:
                open_ = ", ".join(x.name for x in found if x.state == "open") or "aucun"
                raise invalid("LOT", f"le board {c.board} n'a pas de lot {change.to!r} ; ses lots ouverts : {open_}")
            if lot.state != "open" and lot.name != c.lot:
                why = "a atterri" if lot.state == "landed" else "est abandonné"
                raise refused("LOT_NOT_OPEN", f"le lot {lot.name!r} {why} : une carte n'y entre plus")
            to, goal = lot.name, lot.goal
        if c.lot == to:
            return None
        at = self._clock()
        self._store.set_lot(c.id, to, at)
        told = f"Ta carte {c.id} « {c.title} » change de lot : {c.lot or 'aucun'} devient {to or 'aucun'}."
        if goal:
            told += f" Objectif du lot : {goal}"
        return _Made(at, "lot", to, {"from": c.lot}, then=lambda now: self._tells(now, told, caller))

    def _archived(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """Archived: out of the default lists and off its board; the card and its journal are kept. Idempotent: the first archiving
        stays, with its reason. Its assignments and their sessions stay its own and run on; its servers (ADR 0097) are stopped once
        the archiving is made, the lock released; its followers are told of the archiving and of the return (card 531). Back: in the lists and on its board, at the state it was archived at (a stray if
        its board no longer declares it), its state free to change again; a card not archived is left as it is."""
        if change.on == (c.archived_at is not None):
            return None
        at = self._clock()
        self._store.archive(c.id, at if change.on else None, at)

        def mother(now: CardEntry) -> None:
            with self._lock:
                blocks = self._store.links(now.id)[1]
            # a sub-card in or out of the count, or a blocker gone or back
            if (now.parent or blocks) and now.board:
                self._pass.reunions(now.board, caller)

        if not change.on:

            def back(now: CardEntry) -> None:
                self._pass.follows(now.id, caller)
                mother(now)

            return _Made(at, "unarchived", change.reason, then=back)

        def then(now: CardEntry) -> None:
            self._worksite.stop(str(now.id), why="archive")
            self._pass.follows(now.id, caller)  # its followers are told last, once the servers are stopped
            mother(now)

        return _Made(at, "archived", change.reason, then=then)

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

    def _following(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card follows another, or no more (card 531): its handler is told each passage of the one it follows, a message and never a
        barrier. Its own handler may ask it for its own card, the Director for any (`set`'s guard); a card does not follow itself
        (INVALID), the followed card exists (NOT_FOUND) and the follower is not archived. Idempotent: a subscription made, or absent, writes
        no line. The position of the followed card is kept at the subscription: only the passages after it are told."""
        self._unarchived(c)
        other = int(change.to)
        if other == c.id:
            raise invalid("SELF_FOLLOW", f"carte {c.id} : une carte ne se suit pas elle-même")
        target = self._store.card(other)
        if target is None:
            raise not_found("UNKNOWN", f"pas de carte {other!r}")
        if change.on:
            if not self._store.follow(c.id, other, d.position(target)):
                return None
        elif not self._store.unfollow(c.id, other):
            return None
        text = f"suit la carte {other}" if change.on else f"ne suit plus la carte {other}"
        return _Made(self._clock(), "follow", text, {"card": str(other), "on": "yes" if change.on else "no"})

    def _blocked(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """A card waits for another that blocks it, or no more (card 641). Both on one board (`NO_BOARD`, `OTHER_BOARD`), never itself
        nor a card that waits on it (`BLOCK_LOOP`, a parent card waits on its sub-cards); a link the Director posed is his alone to
        take off, and an agent's
        becomes his when he poses it again. Idempotent: a link posed, or absent, writes no line. Told to the card's handler, unless it did it."""
        self._unarchived(c)
        other = int(change.to)
        self._blocker(c, other)
        at = self._clock()
        said, data = f"n'attend plus la carte {other}", {"card": str(other), "on": "no"}
        told = f"Ta carte {c.id} « {c.title} » n'attend plus la carte {other}"
        if change.on:
            done = self._link(c, other, caller, at)
            if not done:
                return None
            data["on"] = "yes"
            said = f"attend la carte {other}"
            told = f"Ta carte {c.id} « {c.title} » attend désormais la carte {other}"
            if done == "taken":
                said += " : le lien est désormais au Directeur"
                told = f"Le lien de ta carte {c.id} « {c.title} » vers la carte {other} est désormais au Directeur"
        else:
            if not is_director(caller) and self._store.directors_block(c.id, other):
                raise refused("DIRECTOR_LINK", f"carte {c.id} : le Directeur a posé le lien vers la carte {other}, lui seul le retire")
            if not self._store.unblock(c.id, other):
                return None
        told += f" : `debussy card show --id {c.id}`."
        return _Made(at, "block", said, data, then=lambda now: self._tells(now, told, caller))

    def _parented(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card becomes a sub-card of another, changes parent card or is detached (card 642), at any state: the journal's `parent`
        line says from which to which. A link the Director posed is his alone to change, and an agent's becomes his when he poses it
        again. Idempotent: a link posed, or absent, writes no line. A link that changes is told to the handlers of the card, of the parent
        card it had and of the one it has (`linked_told`), never to the caller; then the board's reunions are asked, the gates of the new
        parent card that read its sub-cards no more told (`Pass.untold`)."""
        self._unarchived(c)
        to = int(change.to or 0)
        told: builtins.list[tuple[CardEntry, str]] = []  # a link the Director takes as his tells nobody
        if to:
            self._parent_of(c, to)
        if c.parent == to:
            if not to or not is_director(caller) or self._directors_parent(c):
                return None
            said = f"sous-carte de la carte {to} : le lien est désormais au Directeur"
        else:
            if to:
                self._linkable(c, to)
            if c.parent and not is_director(caller) and self._directors_parent(c):
                raise refused("DIRECTOR_LINK", f"carte {c.id} : le Directeur a posé le lien vers la carte {c.parent}, lui seul le change")
            said = f"sous-carte de la carte {to}" if to else f"n'est plus sous-carte de la carte {c.parent}"
            if to and c.parent:
                said += f", et non plus de la carte {c.parent}"
            told = d.linked_told(c, self._store.card(c.parent), self._store.card(to))
        at = self._clock()
        self._store.set_parent(c.id, to, at)
        if to and to != c.parent:
            self._pass.untold(self._need(str(to)))

        def linked(now: CardEntry) -> None:
            for card, text in told:
                self._tells(card, text, caller)
            if now.board:
                self._pass.reunions(now.board, caller)

        return _Made(at, "parent", said, {"card": str(to or ""), "from": str(c.parent or "")}, then=linked)

    def _parent_of(self, c: CardEntry, to: int) -> None:
        """The card `to` can be named as the parent of `c`: another card, known, of its board, not archived."""
        if to == c.id:
            raise invalid("SELF_PARENT", f"carte {c.id} : une carte n'est pas sa propre mère")
        if (target := self._store.card(to)) is None:
            raise not_found("UNKNOWN", f"pas de carte {to}")
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'a pas de carte mère")
        if target.board != c.board:
            raise invalid("OTHER_BOARD", f"carte {c.id} : la carte {to} n'est pas sur son board ({c.board})")
        self._unarchived(target)

    def _linkable(self, c: CardEntry, to: int) -> None:
        """A new link from `c` to its parent card `to` keeps one level of sub-cards and closes no loop."""
        above = self._need(str(to)).parent
        if above:
            raise refused("ONE_LEVEL", f"carte {c.id} : la carte {to} est déjà une sous-carte de la carte {above} ; un seul niveau")
        if self._store.sub_cards(c.id):
            raise refused("ONE_LEVEL", f"carte {c.id} : elle a ses propres sous-cartes ; un seul niveau")
        if self._store.waits_on(c.id, to):
            raise refused("PARENT_LOOP", f"carte {c.id} : elle attend déjà la carte {to}, le lien fermerait une boucle")

    def _directors_parent(self, c: CardEntry) -> bool:
        """Whether the card's link to its parent card is the Director's: its last `parent` line is. A link born of a split has none."""
        owner = d.owner(c.id)
        return j.directors(self._journals.last([owner], ("parent",)).get(owner))

    def _blocker(self, c: CardEntry, other: int) -> CardEntry:
        """The card `other`, another than `c` and known: what a link, posed or taken off, names."""
        if other == c.id:
            raise invalid("SELF_BLOCK", f"carte {c.id} : une carte ne s'attend pas elle-même")
        if (target := self._store.card(other)) is None:
            raise not_found("UNKNOWN", f"pas de carte {other!r}")
        return target

    def _link(self, c: CardEntry, other: int, caller: Caller, at: str) -> str:
        """The link from `c` to the card `other` that blocks it, posed inside the caller's transaction (`CardStore.block`), once its
        rules hold: both on one board, never itself, no loop."""
        target = self._blocker(c, other)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'en attend aucune")
        if target.board != c.board:
            raise invalid("OTHER_BOARD", f"carte {c.id} : la carte {other} n'est pas sur son board ({c.board})")
        if self._store.waits_on(other, c.id):
            raise refused("BLOCK_LOOP", f"carte {c.id} : la carte {other} l'attend déjà, le lien fermerait une boucle")
        return self._store.block(c.id, other, is_director(caller), at)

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
            mother = self._cycle_for(m.board).cards.parent_type(self._reading.facts(m, *self._reading.journal(m.id)))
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
        return [self._reading.card(c, self._reading.names([caller, *rd.parties([c])])) for c, _ in born]

    def served(self, board: str) -> dict[str, tuple[builtins.list[int], bool]]:
        """What each agent serves on the board (card 42): the cards neither archived nor at an end state that it handles (its
        assignments of the card, archived ones too) or that it serves by a delegation, at any depth; each card once, and whether a
        session of those assignments runs. One walk of the registry, shared with `agent_work`."""
        return self._reading.served(board)

    def agent_work(self, board: str, agent: str) -> AgentWork:
        """What `agent` does on the board (card 171): the cards it serves (exactly `served`'s, in the order of the first line that cites
        them), the sessions it holds there not archived (`model.work_lines`), and how many it holds off this board. A read of the ledger:
        an agent with no work gets empty lists."""
        board = checked_id(board)
        live, reached = self._reading.walk(board, with_board=True)
        found = [(o, r.assignments) for o, r in reached.items()]
        lines = d.work_lines(found, agent, _busy)
        cycles = self._cycle_for(board)
        served = self._reading.served_of(live, reached).get(agent, ([], False))[0]
        with self._lock:
            by_id = self._store.cards({*served, *(x.card for x in lines if x.kind == "card")})  # those it says, not the board's
        words = self._words(by_id.values(), {board: cycles})

        def label(c: CardEntry) -> str:
            return words.get((c.board, c.type), Words()).states.get(c.state, c.state)

        cards: builtins.list[WorkCard] = []
        for n in dict.fromkeys([*(x.card for x in lines if x.kind == "card"), *served]):
            if n in served and (c := by_id.get(n)) is not None:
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

    def relot(self, board: str, was: str, to: str) -> int:
        """Every card of the board's lot `was`, archived ones too, now carries `to`, the name the lot took: how many. Board's renaming, not
        an act on a card: no line of its journal, no `updated_at`, no handler told. Written in the transaction the caller holds open, never
        in one of its own: it refuses outside one."""
        with self._lock:
            if not self._store.in_transaction():
                raise RuntimeError("cards are relotted in their caller's transaction")
            return self._store.relot(board, was, to)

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
        for i in ids:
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
            raise refused("WORKING", f"carte {c.id} : son handler ou une de ses délégations travaille, arrêtez d'abord le run")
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
            journal, held = self._reading.journal(c.id)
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
        return RecapView.of(c.id, rendered, line, self._reading.names([caller]))

    def recap_of(self, key: str) -> RecapView | None:
        """The last recap written to the card, its file read now (apart from `get`, which polls: a file); None when it has none. Its file
        gone is not found, as an artifact's is."""
        with self._lock:
            c = self._need(key)
            line = recap.last(self._journals.of(d.owner(c.id)))
        if line is None:
            return None
        path = self._media.path(c.id, line.data["file"])
        if not path.is_file():
            raise not_found("RECAP", f"carte {c.id} : le fichier du récap n'est plus là ({path})")
        return RecapView.of(c.id, read_text(path), line, self._reading.names([line.actor]))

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
            with self._lock:
                lent = j.declared(self._journals.of(d.owner(c.parent)))
        wants = bs.wanted(c.id, clones, declared, pulls, lent, pull)
        if alone and not any(
            w.artifact == pull for w in wants
        ):  # a pull GitHub cannot read is read as the default: a review is refused, not moved there
            raise not_found("PULL", f"carte {c.id} : cette PR n'a pas pu être lue, les commentaires ne sont pas posés sur une autre")
        found = self._worksite.changes(str(c.id), [(w.prefix, w.name, Path(w.clone), w.head, w.base) for w in wants])
        return wants, found

    def _review_read(self, c: CardEntry, artifact: int) -> tuple[tuple[FilePatch, ...], str, str, tuple[str, ...]]:
        """What a review is published against (card 545): the diff of the repository of the pull request `artifact`, as the worksite reads it
        now with the lock released, its head's commit, the prefix its files take and the prefixes of the board's other repositories."""
        with self._lock:
            journal, held = self._reading.journal(c.id)
        wants, changes = self._branch(c, journal, held, pull=artifact, alone=True)
        i = next(i for i, w in enumerate(wants) if w.artifact == artifact)
        others = tuple(r.id for r in self._boards.repositories(c.board) if not r.default and r.id != wants[i].repository)
        return tuple(changes.reads[i].files), changes.reads[i].commit, wants[i].prefix, others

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
            held = self._reading.held(c.id)
            journal = self._journals.of(d.owner(c.id))
            repositories = {r.repository.casefold(): r.repository for r in self._boards.repositories(c.board)} if c.board else {}
        deposits = [(n, a.deposit) for n, a in held.items() if a.deposit.url]
        pulls = [(n, x.url) for n, x in sorted(deposits) if is_pull(x.url)]
        names = {r.id: r.repository for r in self._boards.repositories(c.board)} if c.board else {}
        read: dict[str, Pull | None] = {}
        at_work, now = self._at_work(c), instant(self._clock()).timestamp()
        links = []
        for n, x in deposits:
            kind = "pull" if is_pull(x.url) else link_kind(x.url)
            p = None
            if kind == "pull":
                if x.url not in read:
                    read[x.url] = self._worksite.pull(x.url, fresh)
                p = read[x.url]
            repository = repositories.get((pulled(x.url) or ("",))[0], "") if kind == "pull" else ""
            # the act writes under the last deposit of the address: an older line of it tells the same state
            merge = (
                bs.merge_view(
                    bs.pull_named(pulls, names, n),
                    x.url,
                    p.state if p else "",
                    p.title if p else "",
                    p.base if p else "",
                    journal,
                    self._recipe(c, x.type),
                    at_work,
                    now,
                    {},
                    repository,
                    c.id,
                )
                if repository
                else None
            )
            links.append(LinkState(id=n, kind=kind, state=p.state if p else "", title=p.title if p else "", merge=merge))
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
        before = self._reading.facts(c, *self._reading.journal(c.id))
        k = cycles.cards.allow_write(before, line.kind, caller.kind, line.to)
        names = pen.keep(line.files)
        kept = {"for": route.key} if route.key else {}
        e = pen.put(j.written(c.id, self._clock(), caller, k.id, line.text, line.to, c.state, kept, names))
        after = (
            self._after_answers(c) if self._reading.facts(c, *self._reading.journal(c.id)).interactive_at != before.interactive_at else ""
        )
        body = d.line_told(k.label, line.to, line.text) + (f"\n{after}" if after else "")
        return _Penned(
            lambda told, why: Written(entry=self._line(c, e, caller, {c.board: cycles}), told=told, why=why),
            self._with_paths(c, body, names),
            route,
        )

    def _sources_of(self, key: str, line: Comments | Decide) -> dict[int, Sequence[str]]:
        """What a send of comments reads first, the lock released: the lines of each file commented at a line (`source`)."""
        return {r.artifact: self.deposits._source(key, r.artifact)[0] for r in line.comments if r.line}

    def _read_to_decide(self, key: str, line: Decide) -> _ToDecide:
        """What a decision reads first, the lock released: the sources of the files commented at a line, the card's handler and the sessions
        below it (the discussion of a message of the Director is over when none works nor holds a message: `journal.talking`), and, when
        it carries a review (card 560), the card's diff with each comment at its place, git being read only then."""
        sources = self._sources_of(key, line)
        with self._lock:
            c = self._need(key)
        reach = self._reading.reach(c.id)
        diff = self._diff_of(key, Review(comments=line.review)) if line.review else []
        return sources, reach.own.current(), [s for depth, _, mine in reach.assigned if depth for s in mine], diff

    def _decided(self, c: CardEntry, line: Decide, caller: Caller, pen: _Pen, read: _ToDecide) -> _Penned:
        """A decision the Director takes on the card, if its board's rules allow it, and the demand asked with it, written after it.
        A session asks for one, never takes it (ADR 0065, D6). The journal is the truth; the message wakes its handler, and a
        refused message leaves the decision taken. Any decision ends the card's servers: starting one again costs nothing. It is
        taken on a reading (`line.seen`): a line that changed its gate since (`journal.GATE`) refuses it, STALE, before the board is
        asked (ADR 0102); the refusal is made of `_Passed`, which `write` turns into it once the lock is released."""
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de décision (son board les déclare)")
        journal, held = self._reading.journal(c.id)
        if line.seen > max((e.id or 0 for e in journal), default=0):
            raise invalid(
                "SEEN", f"carte {c.id} : la ligne {line.seen} n'existe pas encore dans son journal : lis la carte avant de décider"
            )
        if j.gate(journal) > line.seen:
            raise _Passed(next(e for e in reversed(journal) if e.id is not None and j.changes_gate(e)), line.seen)
        rules = self._cycle_for(c.board).cards
        sources, handler, below, diff = read
        made, spoken = self._remarked(c, line.comments, caller, pen, sources)
        said = [m.said for m in made] + [f.text for seen in diff for f in seen.found]
        note = ln.returned_note(line.note, said) if said else line.note.strip()
        facts = self._reading.facts(c, journal, held, talking=j.talking(journal, handler, below))
        ok = rules.allow(facts, line.decision, line.option, note)
        ahead = rules.gates(facts)
        names = pen.keep(line.files)
        choice = Choice(ok.decision, ok.option, note, ok.green)
        for m in made:
            pen.put(m.entry)
        _, parts = self._review_lines(c, diff, caller, pen)
        e = pen.put(j.decision(c.id, self._clock(), caller, f"{ok.label} : {ok.option_label}", choice, c.state, line.seen, names))
        asked = self._ask(c, line.ask, caller, pen.put) if line.ask is not None else None
        taken = j.taken(e, self._reading.names([caller]))
        opened = rules.gates(self._reading.facts(c, *self._reading.journal(c.id)))
        return _Penned(
            lambda told, why: Decided(taken=taken, told=told, why=why),
            self._with_paths(
                c,
                self._decision_message(
                    taken.text, ok.green, line.note.strip(), made, spoken, asked.text if asked else "", ahead, opened, parts
                ),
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
        review: Sequence[str] = (),
    ) -> str:
        """What the handler is told of a decision: the decision, with the summary for its note when comments came with it, then them,
        then the review's parts (the diff's comments)."""
        text = ln.decision_told(taken, green, note, asked, ahead, opened)
        text += f"\n\n{ln.comments_told(spoken, made, decided=True)}" if made else ""
        return text + "".join(f"\n\n{p}" for p in review)

    def _decided_then(self, c: CardEntry, caller: Caller) -> None:
        """What follows a decision, the lock released: the card's servers end, and when it is a sub-card, its board's reunions are asked,
        for a Go moves no sub-card and may still open a gate that reads them (ADR 0069, D7 bis)."""
        self._worksite.stop(str(c.id), why="verdict")
        if c.parent:
            self._pass.reunions(c.board, caller)

    def _stale(self, line: Entry, seen: int) -> DomainError:
        """The refusal of a decision taken on a reading that `line` outdates: who wrote it, what, and the places (the CLI prints it)."""
        who = shown(line.actor, self._reading.names([line.actor]))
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
        facts = self._reading.facts(c, *self._reading.journal(c.id))
        step = cycle.demand(facts, req.to.strip(), req.required, req.optional, req.anytime)
        labels = {a.id: a.label for a in cycle.type_of(facts).artifacts}
        text = ln.demand_text(step.label, step.required, step.optional, labels, step.briefs, req.note)
        return put(j.demand(c.id, self._clock(), caller, text, step.state, step.required, step.optional, c.state))

    def _progressed(self, c: CardEntry, line: Progress, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """Where the card is, in a few words on one line: a line of the core's kind `progress` (ADR 0023), the last one shown with
        its activity. Told to no one."""
        e = pen.put(Entry(d.owner(c.id), self._clock(), caller, "progress", line.text, state=c.state))
        return _Penned(lambda told, why: self._line(c, e, caller))

    def _walked(self, c: CardEntry, line: Walk, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """The Director validates or reopens a step of a walkthrough the card holds: a line `walk` under the step's print, told to no
        one. Refused, `WALK`, when the deposit is not a walkthrough of the card or the step is not in it."""
        held = self._reading.held(c.id)
        steps = held[line.artifact].deposit.steps if line.artifact in held else ()
        if not 1 <= line.step <= len(steps):
            raise invalid("WALK", f"la carte {c.id} ne porte pas l'étape {line.step} du dépôt {line.artifact}")
        step = steps[line.step - 1]
        text = f"étape {line.step} « {step.title} » {'validée' if line.on else 'rouverte'}"
        data = {"artifact": str(line.artifact), "step": str(line.step), "print": step.print, "on": "1" if line.on else "0"}
        e = pen.put(Entry(d.owner(c.id), self._clock(), caller, "walk", text, data=data, state=c.state))
        return _Penned(lambda told, why: Written(entry=self._line(c, e, caller)))

    def _measured(self, c: CardEntry, line: ln.Measure, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """The card's tree measured: one line `measured` of its journal (ADR 0072), compared with the final measures of its board's
        cards that ended in success, read in the transaction that writes it. Told to no one."""
        ended = self._reading.final_measures(c.board, c.id)
        same = self._reading.final_measures(c.board, c.id, line.suite)  # a range never mixes the fast suite and the full one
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
        journal, held = self._reading.journal(c.id)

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
        journal, held = self._reading.journal(c.id)
        words = self._words_of(c)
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
                    partial(self._reading.form, c),
                    names,
                    j.recalled(a, r.line, journal, held, words) if r.mark else None,
                    lambda x: version_of(x, held.values(), j.seals(journal, words)),
                )
            )
            said = made[-1].said
            if a is not None and made[-1].path_as:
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
            journal, held = self._reading.journal(c.id)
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
        count, parts = self._review_lines(c, read, caller, pen)
        return _Penned(lambda told, why: Reviewed(count=count, told=told, why=why), "\n\n".join(parts))

    def _review_lines(self, c: CardEntry, read: Sequence[_Seen], caller: Caller, pen: _Pen) -> tuple[int, builtins.list[str]]:
        """The comments of a review written to the journal, a line each, and what tells them: the count and a part for each pull request
        the review was read on. Shared by a review and a decision that carries one."""
        parts = []
        count = 0
        for seen in read:
            spoken = []
            for f in seen.found:
                names = pen.keep(f.files)
                pen.put(j.diff_commented(c.id, self._clock(), caller, f.text, f.spot, c.state, names, seen.on.get(f.spot.path, 0)))
                spoken.append((f.place, f.spot, self._with_paths(c, f.text, names)))
            spoken.sort(key=lambda x: x[0])
            parts.append(j.review_message(seen.branch, seen.commit, [(spot, text) for _, spot, text in spoken]))
            count += len(seen.found)
        return count, parts

    def _replied(self, c: CardEntry, line: Answers, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """Answers to questions of questionnaires deposited on the card (an option of each, a note, or both: a note alone is a free
        answer, valid for any question), a line each, all or none, told to its handler in one message, unless it answered itself.
        A closing word (not blank) is written after them, a line of its own, and ends that message; the send's files are kept by
        the card and carried by the closing line, which a send with files writes even with no word (ADR 0080). The last answer to
        a question counts; an answer moves nothing."""
        batch = line.answers
        journal, held = self._reading.journal(c.id)
        sent = None
        if any((x := held.get(a.artifact)) and x.deposit.nodes for a in batch):
            sent = boxes.sendable(
                held, j.box_given(journal, held), [(a.artifact, a.question, a.option) for a in batch], is_director(caller)
            )
            batch = [a.model_copy(update={"artifact": sent.place}) for a in batch]
        chosen = {a.artifact: j.options_chosen(journal, held, a.artifact) for a in batch}
        for a in batch:
            chosen[a.artifact][a.question] = a.option
        said: builtins.list[tuple[str, str]] = []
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
            box = boxes.message(
                sent, said, word, j.box_states(journal, held, sent.type), j.box_states(*self._reading.journal(c.id), sent.type)
            )
        text = "\n".join(t for t, _ in said)
        return _Penned(
            lambda told, why: Answered(text=text, count=len(said), told=told, why=why),
            self._with_paths(c, ln.answers_told(said, word, due, box), names),
        )

    def _line(self, c: CardEntry, e: Entry, caller: Caller, known: Mapping[str, Cycles] | None = None) -> JournalLine:
        """A line just written to the card's journal, as a person reads it (`journal.read`), in its board's words (`known`: read already)."""
        return j.read([e], {c.id: c}, self._reading.names([caller]), self._words([c], known))[0]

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
        reach = {s.id for s in self._reading.reach(c.id).sessions}
        return d.answer_route(author.ref, reach, (a.key, a.name, a.owner, a.thread), c.board)

    def _after_answers(self, c: CardEntry) -> str:
        """What the card's decisions will be taken on, read after an answer was written (the lock held): for each decision it is due
        whose pieces are all deposited, hence before the answers, the line that says they will be taken on those pieces deposited after
        them. A fact, not an order. Empty while an interactive deposit still waits (nothing is due) or when no decision is on such pieces."""
        if not c.board:
            return ""
        cycle = self._cycle_for(c.board).cards
        facts = self._reading.facts(c, *self._reading.journal(c.id))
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
        at = self._clock()  # taken before the sending: a run that fails at once ends after this line, never before it
        told = self._tell(key, text if files else checked_text(text), caller, files)
        if is_director(
            caller
        ):  # the Director's word opens a discussion; a session's message, a redite (`line`) and a refused sending do not
            with self._lock, self._store.transaction():
                c = self._need(key)
                self._journals.write(j.told(c.id, at, caller, text, len(files or []), c.state))
        return told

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
            if files or handler is None:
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

    def get(self, key: str, caller: Caller = DIRECTOR) -> CardDetail:
        """A card whole; `for_reader` says whether it counts for the caller (`model.counts_for`)."""
        with self._agents.naming():  # its activity, its journal and its agents name them on one `stat` of their files
            return self._detail(key, caller)

    def _detail(self, key: str, caller: Caller) -> CardDetail:
        with self._lock:
            c = self._need(key)
            journal, held = self._reading.journal(c.id)
        reach = self._reading.reach(c.id)  # read first: the discussion with its handler is part of the facts
        below = [s for depth, _, mine in reach.assigned if depth for s in mine]
        handler = reach.own.current()
        with self._lock:
            facts = self._reading.facts(c, journal, held, talking=j.talking(journal, handler, below))
        cycles = self._cycle_for(c.board) if c.board else None
        with self._lock:
            follows, followed_by = self._store.follows(c.id)
            ends = self._store.links(c.id)
        split = self._split_members(c)
        parent_by_director = bool(c.parent) and self._directors_parent(c)
        read = self._reading.activity(c.board, cycles, [c, *(split[1] if split else []), *(o for end in ends for o, _ in end)])
        blocked_by, blocks = self._reading.linked(c, cycles, facts, read, ends)
        doing = read.activity[c.id]
        t = cycles.cards.type_of(facts) if cycles else None
        cycle_rules = cycles.cards if cycles and c.archived_at is None else None
        names = self._reading.names([*rd.parties([c]), *(e.actor for e in journal)])
        words, now = self._words([c], {c.board: cycles} if cycles else {}), self._clock()
        w = words.get((c.board, c.type), Words())
        awaited = cycle_rules.awaited(facts) if cycle_rules else []
        held_ = cycle_rules.held(facts) if cycle_rules else []
        asked = cycle_rules.waiting(facts) if cycle_rules else []
        asking = {w.id for w in asked}
        working = handler is not None and handler.status in ("starting", "running")
        labels = {x.id: x.label for x in cycles.cards.states} if cycles else {}
        figures = j.figures(c, read.judged[c.id], cycles, doing.cost_usd, read.at)
        last = _last_measured(journal)
        measure = j.card_measure(last, cycles.cards.targets if cycles else None) if last else None
        shown = sorted([*reach.direct, *reach.own.sessions, *below], key=lambda s: s.started_at, reverse=True)
        groups = j.groups(journal, held, w, names, awaited, working)
        thread, said = self._thread(handler, groups)  # the handler's runs, read from the ledger with the card's lock released
        on_board = list(self._boards.lots(c.board)) if cycles else []
        carried = next((CardLot(name=x.name, goal=x.goal, state=x.state) for x in on_board if x.name == c.lot), None)
        return CardDetail(
            picked=self._picked(c, journal, cycles),
            parent_by_director=parent_by_director,
            follows=follows,
            followed_by=followed_by,
            blocked_by=blocked_by,
            blocks=blocks,
            contract=ct.grid(
                c.id,
                held,
                w.types,
                groups,
                j.measurement(last) if last else None,
                cycles is not None and cycles.cards.validating(facts),
            ),
            card=self._reading.card(c, names, self._reading.words({c.board: cycles})),
            for_reader=d.counts_for(c.director, caller),
            lot=carried,
            lots=[x.name for x in on_board if x.state == "open"] if c.archived_at is None else [],
            title_provisional=j.provisional(j.titled(journal)),
            board_name=board.name if (board := self._boards.rules(c.board) if cycles else None) else "",
            board_icon=board.icon if board else "",
            tuned=self._tuned(c, t),
            activity=doing,
            journal=j.read(journal, {c.id: c}, names, words),
            sessions=shown,
            handler=handler,
            type=t,
            codes=(board is not None and board.codes) or bool(j.declared(journal)) or any(is_pull(a.deposit.url) for a in held.values()),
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
            artifacts_first=list(self._boards.artifacts_seen(c.board)) if cycles else [],
            awaited=j.awaiting(awaited, journal, held, w, names, now),
            held=held_,
            waiting=j.waiting(asked, journal, names, self._reading.personas(e.actor for e in journal if e.id in asking)),
            course=j.course(
                journal, w, cycle_rules.course(facts) if cycle_rules else [], c.state, now, [x.id for x in awaited], [x.id for x in held_]
            ),
            since=j.since(journal),
            groups=groups,
            waited=j.waited(journal, w),
            agents=self._intervened(reach, journal, doing.handler_agent),
            recapped_at=last.at if (last := recap.last(journal)) else "",
            measure=measure,
            signal=j.signal(measure, figures),
            split=self._reading.split_view(split[0], split[1], read.activity, cycles) if split and cycles else None,
            targets=[GapView.of(g, labels.get(g.state, g.state) if g.state else "") for g in figures],
            seen=max((e.id for e in journal if e.id is not None), default=0),
            gate=j.gate(journal),
            walked=j.walked(journal),
            marks=mk.marks(groups, thread, now, c.id, said),
        )

    def _thread(
        self, handler: SessionView | None, groups: builtins.list[ArtifactGroup]
    ) -> tuple[builtins.list[rel.Run], builtins.list[mk.Bubble]]:
        """The runs of the card's handler, oldest first, and what its thread says (the messages its runs read, and their replies):
        `marks` places the deposits among the runs and finds the citations in the bubbles. Nothing without a handler, and nothing read
        while the card declares no type (no mark to make: the page of a card with no artifact pays nothing for them)."""
        if handler is None or not any(g.types for g in groups):
            return [], []
        try:
            read = self._sessions.get(handler.id)
        except DomainError:  # a session gone since the handler was read: the marks stand at the head of the thread, the page still reads
            return [], []
        runs = [rel.Run(r.id, handler.id, r.n, r.status, r.started_at, r.ended_at) for r in read.runs]
        number = {r.id: r.n for r in read.runs}
        bubbles = [mk.Bubble(number[m.run], m.id, m.at, m.text) for m in read.messages if m.id and m.run in number]
        bubbles += [mk.Bubble(r.n, 0, r.ended_at or "", r.result) for r in read.runs if r.result]
        return runs, bubbles

    def _split_members(self, c: CardEntry) -> tuple[CardEntry, builtins.list[CardEntry]] | None:
        """The split `c` belongs to, as its parent card or as a sub-card (ADR 0069): the parent card and her sub-cards not archived, in
        order, from the ledger alone; None for a card in none, or whose parent card is on no board (a sub-card is born on its parent's
        board)."""
        with self._lock:
            mother = self._store.card(c.parent) if c.parent else c
            ids = self._store.sub_cards(mother.id) if mother else []
            found = self._store.listed(board=mother.board, ids=ids)[::-1] if ids and mother and mother.board else []
        return (mother, found) if mother is not None and ids and mother.board else None

    def diff(self, key: str, pull: int = 0) -> CardDiff:
        """What the card's branch changed, and nothing else: no branch, no diff. Read apart from `get`: it asks `git`, with the lock released.
        `pull` is the artifact of the pull request the Director chose for its repository (card 319; 0: the default read, the last pull request deposited
        unless the card declares); one the card did not deposit is refused, `PULL`, before git or GitHub is asked."""
        with self._lock:
            c = self._need(key)
            journal, held = self._reading.journal(c.id)
        wants, changes = self._branch(c, journal, held, pull=pull)
        at = self._runner_name(self._runner_at(str(c.id)))
        branch, files = changes.branch, changes.files
        where = {
            self._path(w, f.path): (w.repository, w.artifact if w.chosen else 0)
            for w, r in zip(wants, changes.reads, strict=True)
            for f in r.files
        }
        at_work = self._at_work(c)
        with self._lock:
            names = self._reading.names(e.actor for e in journal)
            reviewed = j.reviews(journal, files, names, self._read_on(wants, changes), self._named(c, held))
            outdated = j.outdated_anchors(held, files)
        now = instant(self._clock()).timestamp()
        recipes = {w.artifact: self._recipe(c, held[w.artifact].deposit.type) for w in wants if w.artifact in held}
        publishers = {w.artifact: self._publisher(c, held[w.artifact].deposit.type) for w in wants if w.artifact in held}
        named = self._named(c, held)
        repositories = self._boards.repositories(c.board) if c.board else []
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
                bs.said(w, read, copied, fresh).model_copy(
                    update={
                        "runner_name": at if copied else "",
                        "merge": bs.merge_view(
                            w.artifact,
                            w.pull,
                            w.pull_state,
                            w.pull_title,
                            w.pull_base,
                            journal,
                            recipes.get(w.artifact),
                            at_work,
                            now,
                            names,
                            w.name,
                            c.id,
                        ),
                        "publish": bs.publish_view(
                            w.artifact,
                            w.pull,
                            w.pull_state,
                            w.pull_title,
                            journal,
                            publishers.get(w.artifact, []),
                            w.prefix,
                            [r.id for r in repositories if not r.default and r.id != w.repository],
                            named,
                            w.name,
                            c.id,
                        ),
                    }
                )
                for w, read, copied, fresh in zip(wants, changes.reads, changes.copied, changes.fresh, strict=True)
            ],
            outdated=outdated,
        )

    def _recipe(self, c: CardEntry, type: str) -> tuple[str, str, builtins.list[str]] | None:
        """The recipe the link type `type` cites, `(id, label, command)`; None when it is no link or cites none (card 471)."""
        a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type) if c.board else None
        return (a.recipe, a.label, a.run) if a and FORMS[a.form].recipe == "merges" and a.run else None

    def _publisher(self, c: CardEntry, type: str) -> builtins.list[str]:
        """The command of the recipe the link type `type` cites under `publish` (card 545); empty when it is no link or cites none."""
        a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type) if c.board else None
        return builtins.list(a.publish_run) if a and FORMS[a.form].recipe == "merges" else []

    def clone(self, board: str, repository: str = "") -> CloneTree:
        """The shape of the clone of one of the board's repositories (the default one unless `repository` says), read from its refs with the
        lock released and never fetched: its trunk and its branches, each at work or at rest. A board with no repository is `absent`, a clone
        that is not there `missing`, a git that does not answer `mute`; a repository the board does not have is refused."""
        rules = self._boards.rules(board)
        ids, chosen = self._chosen(board, repository)
        at = self._clock()
        if chosen is None:
            return cl.unread(board, rules.name, "absent", "", ids, "", at)
        if not chosen.present:
            return cl.unread(board, rules.name, "missing", chosen.id, ids, chosen.path, at)
        cards, heads = self._tied(board, chosen.id, chosen.default, chosen.path)
        shape = self._worksite.clone(Path(chosen.path), lambda t: cl.drawn(t, cards), heads)
        if not shape.answered:
            return cl.unread(board, rules.name, "mute", chosen.id, ids, chosen.path, at)
        named = cl.off(shape, cards)
        pulls, why = (
            self._off_pulls(chosen.repository, named) if named else ({}, "")
        )  # GitHub is asked for the group alone, the lock released
        return cl.read(board, rules.name, chosen.id, ids, chosen.path, shape, cards, at, pulls, why)

    @staticmethod
    def _cwds(alive: Sequence[SessionView]) -> tuple[str, ...]:
        """Where the live sessions were launched, resolved: what a tidy may not take away."""
        return tuple(sorted({str(Path(v.cwd).resolve()) for v in alive if v.cwd}))

    def _fresh(self, c: cl.Tied) -> cl.Tied:
        """The card of `c` as it is now: whether it is open (neither archived nor at an end state) and delivered."""
        with self._lock:
            now = self._need(str(c.card))
        cards = self._cycle_for(now.board).cards
        ended = bool(now.state) and any(s.end for s in cards.states if s.id == now.state)
        return replace(c, open=not now.archived_at and not ended, delivered=bool(now.state) and cards.outcome(now.state) == "success")

    def _chosen(self, board: str, repository: str) -> tuple[builtins.list[str], Any]:
        """The ids of the board's repositories and the one asked for (the default unless `repository` says; None for a board with none); a
        repository the board does not have is refused."""
        repositories = self._boards.repositories(board)
        ids = [r.id for r in repositories]
        chosen = next((r for r in repositories if (r.id == repository if repository else r.default)), None)
        if repository and chosen is None:
            raise not_found("REPOSITORY", f"board {board} : pas de dépôt {repository!r} ; ses dépôts : {', '.join(ids) or 'aucun'}")
        return ids, chosen

    def tidy(
        self, board: str, branches: Sequence[str], repository: str = "", caller: Caller = DIRECTOR, *, within: float | None = None
    ) -> CloneTidied:
        """Retire the worktrees of `branches` in the clone of one of the board's repositories (card 554), the names a confirmation showed:
        one at a time, never forced, no branch touched (ADR 0063 D3, amended). Before each removal the worktree is read again (git), so are the
        live sessions and the card (reopened, archived, no longer delivered: `changed`); which card owns which branch is read once, at the
        start. A name that is no longer *spent* is `changed`; a worktree is kept for its reason (`clone.stays`) or `refused` by git; no removal
        starts after `clone.TIDY_BUDGET` seconds (`within`), the rest is `left`. One tidy at a time in a clone: another is refused
        (`TIDYING`). The Director's alone: it writes into his clone. The lock released."""
        d.director_only(caller, "nettoyer les worktrees du clone")
        _, chosen = self._chosen(board, repository)
        if chosen is None or not chosen.present:
            raise not_found("CLONE", f"board {board} : pas de clone à nettoyer")
        root = Path(chosen.path)
        with self._tidy_lock:
            if chosen.path in self._tidying:
                raise refused("TIDYING", f"board {board} : un nettoyage est déjà en cours dans ce clone")
            self._tidying.add(chosen.path)
        try:
            return self._tidied(board, chosen, root, branches, cl.TIDY_BUDGET if within is None else within)
        finally:
            with self._tidy_lock:
                self._tidying.discard(chosen.path)

    def _tidied(self, board: str, chosen: Any, root: Path, branches: Sequence[str], budget: float) -> CloneTidied:
        started = time.monotonic()
        cards, heads = self._tied(board, chosen.id, chosen.default, chosen.path)
        shape = self._worksite.clone(root, lambda _: (), heads)  # no worktree read here: each is read just before its removal
        spent = {b.name: b for b in cl.read("", "", chosen.id, (), chosen.path, shape, cards, "").spent} if shape.answered else {}
        owner = cl.own(shape, cards)
        removed: builtins.list[str] = []
        kept: builtins.list[CloneKept] = []
        left = 0
        for name in dict.fromkeys(branches):
            b = spent.get(name)
            if b is None or name not in owner:
                kept.append(CloneKept(branch=name, why="changed"))
                continue
            if time.monotonic() - started >= budget:
                left += 1
                continue
            c = self._fresh(owner[name])  # a gesture lasts: the card is read again before its worktree goes
            if c.open:
                kept.append(CloneKept(branch=name, why="changed"))
                continue

            here = self._cwds(
                self._sessions.find(statuses=cl.ALIVE, archived=False)
            )  # a gesture lasts: the sessions are read again before each removal

            def keep(s: WorktreeState, c: cl.Tied = c, here: tuple[str, ...] = here) -> str:
                return cl.stays(c, replace(s, path=str(Path(s.path).resolve())), here)

            why, said = self._worksite.retire(root, Path(b.worktree), keep)
            if not why:
                removed.append(name)
            else:
                kept.append(CloneKept(branch=name, card=c.card, worktree=b.worktree, why=why, said=said))
        return CloneTidied(removed=removed, kept=kept, left=left)

    def _off_pulls(self, repository: str, names: builtins.list[str]) -> tuple[dict[str, ArmablePull], str]:
        """The open pull request of each branch of `names` (its head, not from a fork), with what arming it would meet, from one `gh pr list`
        of the repository; GitHub refusing is no failure of the read: no pull request, and its words. Past `LIMIT` open pull requests, a
        branch shows without its own."""
        try:
            listed = self._gh.pulls(repository, (), "", False)
        except DomainError as e:
            return {}, e.why
        heads: dict[str, Pull] = {}
        for p in listed:
            if p.state == "open" and not p.cross and p.head in names:
                heads.setdefault(p.head, p)
        with self._lock:
            return {name: self._annotated(repository, p) for name, p in heads.items()}, ""

    def _tied(self, board: str, repository: str, default: bool, path: str) -> tuple[builtins.list[cl.Tied], builtins.list[Ref]]:
        """Every card of the board, finished and archived ones too, with the head it asks of this clone (`branches.wanted`, GitHub never
        asked) in the same order; for each, whether it is open and delivered, its live sessions (every live session of the instance, climbed to
        the card that owns it by `agents.roots`, never the console's page), its pull request deposited, and its folder (`Worksites.home`, a path
        resolved on the file system; empty for a card that works elsewhere than at the Hub, `_runners_of`). The ledger is read in groups,
        never card by card. The lock released."""
        rules = self._cycle_for(board).cards
        ends = [s.id for s in rules.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends)
            every = self._store.listed(board=board, archived=None)
        owners = [d.owner(c.id) for c in every]
        declared = self._journals.of_each(owners, ("branch",))
        deposits = self._artifacts.of_each(d.owner(c.id) for c in live)
        titles = {r.id: r.repository for r in self._boards.repositories(board)}
        by_owner = {o: c.id for c, o in zip(every, owners, strict=True)}
        mine: dict[int, builtins.list[SessionView]] = {}
        alive = self._sessions.find(statuses=cl.ALIVE, archived=False)  # the live sessions of the instance, a few: never the console's page
        roots = self._agents.roots([v.id for v in alive]) if alive else {}
        for v in alive:
            if v.id in roots and roots[v.id][0] in by_owner:
                mine.setdefault(by_owner[roots[v.id][0]], []).append(v)
        opened = {c.id for c in live}
        directors = {c.id: c.director for c in every}
        runners = self._runners_of([c.id for c in every if not self._said_where(str(c.id))], directors.__getitem__)
        cards, heads = [], []
        for c, owner in zip(every, owners, strict=True):
            [w] = bs.wanted(c.id, [(repository, default, path, titles.get(repository, ""))], j.declared(declared[owner]))
            held = [(n, a.deposit.url) for n, a in sorted(deposits.get(owner, {}).items()) if is_pull(a.deposit.url)]
            pull = (bs.pulls_of(held, titles).get(repository) or [(0, "")])[-1][1]
            delivered = bool(c.state) and rules.outcome(c.state) == "success"
            home = self._worksite.home(str(c.id)) if runners.get(c.id) == "" else ""  # elsewhere, its folder is not on this host
            cards.append(cl.Tied(c.id, c.title, c.id in opened, tuple(mine.get(c.id, ())), pull, home, delivered))
            heads.append(w.head)
        return cards, heads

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
        routine: str = "",
        open: bool = False,
        paused: bool = False,
        ended_days: int = 0,
        limit: int = 0,
        offset: int = 0,
        activity: bool = False,
        lot: str = "",
    ) -> CardListing:
        """The cards, newest first, narrowed by what is given (`query`: a text searched in the title and the brief; `archived`: by
        default the cards not archived, True the archived ones, None all; `ids`: only these numbers, none named is none; `agent`: only the cards that agent serves on the `board`, what `served`
        counts, which asks for a board; `asked_from`: only the requests asked from that place, a key (ADR 0101), refused (ORIGIN) when its form is wrong;
        `lot`: only the cards that carry that lot of the `board` (BOARD without one);
        `routine`: only the cards that routine of the `board` opened, which asks for a board (BOARD), a routine the file no longer declares still lists its cards;
        `open`: only the cards neither archived nor at an end state of their board, what `_is_open` says; it reads every matching card before it paginates;
        `paused`: of the open ones, only those the Director put aside, whose activity says `paused`;
        `ended_days`: the open ones, and those that reached their end within that many days: what ended before is not read). A page:
        `limit` cards (0: all) after `offset` skipped; `total` says how many match, whatever the page. With `activity`, what each card
        of the page is doing (`CardListing.activity`), read as its board reads it (`on_board`); an archived card, one without a board
        or whose board no longer reads has none."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des cartes, pas {limit}, {offset}")
        if agent and not board:
            raise invalid("BOARD", "--agent demande un board : ce qu'un agent sert se compte board par board")
        if routine and not board:
            raise invalid("BOARD", "routine demande un board : une routine est celle d'un board")
        if lot and not board:
            raise invalid("BOARD", "lot demande un board : un lot est celui d'un board")
        if asked_from:
            d.asked_from(asked_from)
        ids = self._reading.only(board, ids, agent, lot)
        by: Literal["newest", "entered"] = "newest"
        label = ""
        if board and state:
            try:
                cycles = self._cycle_for(board)
                by = cycles.cards.sort(state).by
                label = next((s.label for s in cycles.cards.states if s.id == state), state)
            except DomainError:
                pass
        whole: Sequence[CardEntry] | None = None
        with self._lock:
            if (
                open or paused or ended_days
            ):  # the end states are the boards', so the page is cut here, after the cards that are open are known
                every = self._store.listed(
                    board=board,
                    state=state,
                    query=query,
                    archived=False,
                    ids=ids,
                    asked_from=asked_from,
                    routine=routine,
                    paused=paused,
                    by=by,
                )
                read: dict[str, Cycles | None] = {}  # each board's cycles once, not each card's
                since = shifted(self._clock(), -ended_days * 86400) if ended_days else ""
                every = [c for c in every if self._is_open(c, read) or (since and c.state_at >= since)]
                total, found, whole = len(every), every[offset : offset + limit if limit else None], every
            else:
                found = self._store.listed(
                    board=board,
                    state=state,
                    query=query,
                    archived=archived,
                    ids=ids,
                    asked_from=asked_from,
                    routine=routine,
                    limit=limit,
                    offset=offset,
                    by=by,
                )
                total = self._store.counted(
                    board=board, state=state, query=query, archived=archived, ids=ids, asked_from=asked_from, routine=routine
                )
            names, boards = self._reading.names(rd.parties(found)), self._reading.words(dict.fromkeys([*(c.board for c in found), board]))
        learned, asked = self._reading.learned(found), self._reading.asked(found)
        shown = CardListing(cards=[self._reading.card(c, names, boards, learned, asked) for c in found], total=total)
        if board:
            shown.board_name, shown.state_label = boards[board].name, label
        if activity:
            if whole is None:
                with self._lock:
                    whole = (
                        found
                        if len(found) == total
                        else self._store.listed(
                            board=board, state=state, query=query, archived=archived, ids=ids, asked_from=asked_from, routine=routine, by=by
                        )
                    )
            shown.activity, outs = self._reading.doing(found, whole)
            shown.outs = {c.id: outs[c.id] for c in found if outs.get(c.id)}
            shown.out = sum(1 for n in outs.values() if n)
            shown.has_out = shown.out > 0
        return shown

    def search(self, text: str, limit: int = 8) -> FoundCards:
        """The cards that match `text` (a number, `99` or `#99`, words of the title or the brief; case and accents ignored), every
        board, the archived ones last, `limit` of them (1 to 50; the best first: `CardStore.search`). No text: the latest cards not
        archived. The ledger alone, one query: no activity, no count, no journal."""
        if not 1 <= limit <= 50:
            raise invalid("PAGE", f"une recherche rend de 1 à 50 cartes, pas {limit}")
        with self._lock:
            found = self._store.search(text, limit)
            boards = self._reading.board_names(c.board for c in found)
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

    def armable(self, board: str, group: str = "", fresh: bool = False) -> ArmableIssues:
        """The issues of one of the board's groups ("" its first), read on GitHub now with the lock released (`_issues`: a read
        of its own, never polled), each with the card not archived armed from it, else the archived one, and how many never had one."""
        source, issues = self._issues(board, group, fresh)
        found = [IssueView.of(source.repository, i) for i in issues]
        with self._lock:
            armed = self._store.armed(i.ref for i in found)
            issued = self._store.issued(i.ref for i in found)
        return ArmableIssues(
            board=source.board,
            group=source.group,
            repository=source.repository,
            statuses=d.statuses(issues),
            issues=[ArmableIssue(issue=i, card=armed.get(i.ref), past=None if i.ref in armed else issued.get(i.ref)) for i in found],
            left=sum(i.ref not in issued for i in found),
        )

    def pullables(self, board: str, group: str = "", fresh: bool = False) -> ArmablePulls:
        """The open pull requests of one of the board's pull groups ("" its first), read on GitHub now with the lock released (a read of its
        own, never polled), each with what arming it would meet (`_annotated`); one GitHub says closed or merged anyway is not listed."""
        source = self._boards.issue_group(board, group, "pulls")
        found = [
            p for p in self._gh.pulls(source.repository, tuple(source.group.labels), source.group.assignee, fresh) if p.state == "open"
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
        if (found := self._gh.pull(d.pull_url(ref), True)) is None:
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

    def _mothers(self, board: str, cycles: Cycles) -> builtins.list[tuple[CardEntry, builtins.list[tuple[str, str, str]], tuple[int, ...]]]:
        """The live cards of the board (not at an end) with a sub-card not archived or a card that blocks them, each with the gates open now
        that read those (`CycleRules.reunion`); a gate that reads no sub-card only when the blockers opened it (`_opened`), and the blockers
        it has lost (`CycleRules.lost`). The links read
        in one place (`Reading.families`), the journals of these cards in one read."""
        ends = [s.id for s in cycles.cards.states if s.end]
        with self._lock:
            live = self._store.listed(board=board, outside=ends, ids=self._store.linked(board))
            family = self._reading.families(live, cycles)
            mothers = [c for c in live if c.id in family]
            owners = [d.owner(c.id) for c in mothers]
            weighed = self._journals.of_each(owners, (*j.WEIGHED, j.PROTOTYPE_ANSWER, *cycles.cards.weighed)) if owners else {}
            held = self._artifacts.of_each(owners) if owners else {}
        out = []
        for c in mothers:
            facts = self._reading.facts(c, weighed[d.owner(c.id)], held[d.owner(c.id)], family[c.id], cycles)
            gates = [
                (s + link, label, what)
                for s, label, what, named in cycles.cards.reunion(facts)
                if (link := self._opened(c, facts, named, cycles)) is not None
            ]
            lost = cycles.cards.lost(facts)
            if gates or lost:
                out.append((c, gates, lost))
        return out

    def _opened(self, c: CardEntry, facts: Facts, named: Sequence[str], cycles: Cycles) -> str | None:
        """Whether an open gate of `c` is to be told (None: not): always for one that reads its sub-cards (`named` empty), else only when
        the cards that block it arrived after its last own line (`arrived_since`). What it answers marks the gate told: the line of the last
        link posed on the card, at its birth or later (`""` without one), so a gate a later link closed again is told again."""
        if not named:
            return ""
        owner = d.owner(c.id)
        with self._lock:
            own = self._journals.of_each([owner], ("state", "decision", "reply", "artifact", "block"))[owner]
            theirs = self._journals.of_each([d.owner(b.number) for b in facts.blockers], ("state",))

        def lifts(x: str) -> Callable[[str], bool]:
            return lambda state: x in cycles.cards.blockers([(0, state, False)])[0].reached

        if not any(d.arrived_since(own, theirs.values(), lifts(x)) for x in named):
            return None
        link = max((e.id or 0 for e in own if e.kind == "block" and e.data.get("on") == "yes"), default=0)
        return f"+{link}" if link else ""

    def _owing(
        self, board: str, cycles: Cycles, cards: Sequence[CardEntry]
    ) -> builtins.list[tuple[CardEntry, builtins.list[tuple[str, str, int]]]]:
        """The cards among `cards` that owe a piece (`CycleRules.owed`), are not put aside nor told it already at its key (`owed_key`), and
        are at rest (`idle`, by the one reading of activity), each with what it owes: what a handler at rest is told once (card 461). What
        is owed reads the journal and the deposits alone, so it is read first for every card; the activity, for the cards left (at rest:
        none). A piece never deposited (line 0) is not told: nothing of the journal made it stale, and a card that never started would be
        woken beyond its board's capacity."""
        owners = {c.id: d.owner(c.id) for c in cards}
        with self._lock:
            weighed = self._journals.of_each([*owners.values()], (*j.WEIGHED, j.PROTOTYPE_ANSWER, *cycles.cards.weighed))
            held = self._artifacts.of_each([*owners.values()])
            family = self._reading.families(cards, cycles, weighed)
        owes: dict[int, builtins.list[tuple[str, str, int]]] = {}
        for c in cards:
            facts = self._reading.facts(c, weighed[owners[c.id]], held[owners[c.id]], family.get(c.id, UNLINKED), cycles)
            if owed := [o for o in cycles.cards.owed(facts) if o[2]]:
                owes[c.id] = owed
        if not owes:
            return []
        with self._lock:
            told, aside = self._store.told("owed", owes), self._store.paused(owes)
        fresh = [c for c in cards if c.id in owes and c.id not in aside and told.get(c.id) != d.owed_key(c, owes[c.id])]
        doing = self._reading.activity(board, cycles, fresh).activity if fresh else {}
        return [(c, owes[c.id]) for c in fresh if doing[c.id].word == "idle"]

    def sweep(self) -> Released:
        """The engine's pass (`Pass.run`): what waits is started, what is due is opened and told, board by board; then the servers of the
        instance are swept by the Chantier (ADR 0097), the lock released: one past its end of life is stopped, a lost one cleaned, an
        orphan of a gateway that fell taken again. Idempotent."""
        released = self._pass.run()
        self._worksite.sweep(time.time())
        return released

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
            except DomainError:
                cycles = None
            live = [c for c in cards if c.archived_at is None]
            doing = self._reading.activity(board, cycles, live).activity if live and cycles is not None else {}
            for c in cards:
                at = cycles.cards.outcome if cycles is not None else lambda _: ""
                ended = [at(state) for _, state, _ in kids.get(c.id, ())]
                made[c.id] = CardProgress(
                    id=c.id,
                    state=c.state,
                    state_label=rd.state_label(cycles, c) if cycles is not None else c.state,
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
                    on = self._reading.board(b, live=True)
                except DomainError:
                    continue
                n += sum(1 for p in _every_placed(on) if p.activity.quota_cut_at and p.activity.word == "queued")
        return n

    def reader(self) -> Reader:
        """What the module Journal reads this brick's lines with (ADR 0070): the owners `card:<n>` a scope reaches, and their lines as a
        person reads them. `build.py` hands it to the module."""
        return _Reader(self)

    def home(self, session: str) -> SessionHome:
        """The card, or else the board, a session belongs to: up through its owners, sub-sessions to the root, then the agent that
        played it and the agents that delegated to it, to what owns that agent or the session itself (`card:<n>`, `board:<id>`). Empty when
        it is no one's but the Director's, or of a brick Card does not read (`<kind>:<ref>`, kept and never looked into)."""
        return self._home(session)[0]

    def _home(self, session: str, named: bool = True) -> tuple[SessionHome, bool, str]:
        """`home`, whether the session is a conversation of a board's, and the thread it was born with (`_root`); `named` False: the board's name is not read (and a
        board that is not registered is not told), for a caller that wants the card alone."""
        owner, talk, thread = self._root(session)
        kind, _, ref = owner.partition(":")
        with self._lock:
            c = self._store.card(int(ref)) if kind == "card" and ref.isdigit() else None
        board, name = c.board if c else ref if kind == "board" else "", ""
        if board and named:
            try:
                name = self._boards.rules(board).name
            except DomainError:
                board = ""
        return SessionHome(card=c.id if c else 0, card_title=c.title if c else "", board=board, board_name=name), talk, thread

    def _root(self, session: str) -> tuple[str, bool, str]:
        """The owner a session belongs to, climbing up through its owners (sub-sessions to the root, then the agent that played it and the
        agents that delegated to it), whether the climb went through a read-only conversation (`AssignmentView.read_only`: a board's talk with a recruit, ADR 0079), and the thread of the last assignment on it."""
        root = self._agents.roots([session]).get(session)
        if root is None:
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
        return self._told(c, self._reading.reach(c.id).sessions)

    def cost(self, key: str) -> CardCost:
        """What the card cost and how it splits (`CardCost`): by who worked (its handler, the delegations below it one line per
        agent delegated to, the sessions given it by hand; the stewards of its board and states are not imputed to it), by model (what a
        run says each model served, else the model asked for, estimated; and by family), and by phase of its timeline (read there, not
        computed again). A parent card has a part more, its sub-cards. Parts, models and families add up to the total; the phases are its
        own work, its sub-cards' not among them. From the ledger alone: no file, no process."""
        with self._lock:
            c = self._need(key)
            kids = self._store.sub_cards(c.id)
        reach = self._reading.reach(c.id)
        below = [self._reading.reach(k) for k in kids]  # a parent card costs its sub-cards' work too, one level (ADR 0069)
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
            journal, held = self._reading.journal(c.id)
        members, stewards, ignored, words = self._parties(c, self._reading.reach(c.id))
        found = versions(held.values(), j.seals(journal, words))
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
                j.type_label(words.artifacts, e.data["type"]),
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
        reach = self._reading.reach(c.id)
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
            told = next((m for m in got.messages if m.run == run.id and not m.sender.startswith("engine")), None)
            told = told or next(
                (m for m in got.messages if not m.sender.startswith("engine")), None
            )  # a resumed run was told the engine's note: the brief stays
            ask = (told.text or told.preamble) if told else ""
            cuts: list[Literal["quota", "sleep", ""]] = [r.cut for r in sorted(got.runs, key=lambda r: r.n)]
            resumed: Literal["quota", "sleep", ""] = next((c for c in cuts[-2:][::-1] if c), "") if state == "running" else ""
            persona = personas[a.key]
            lines.append(
                CardDelegation(
                    key=a.key, name=a.label, agent=a.role, persona=persona.name if persona else "", title=got.session.title,
                    has_face=persona.has_face if persona else False, depth=depth, by=a.owner, by_name=names.get(a.owner, a.owner_name),
                    session=last.id, run=run.n, state=state, since=run.started_at, ended_at=run.ended_at, cost_usd=run.cost_usd or 0.0,
                    ask=ask, said=last.said, failure=last.failure, resumed=resumed,
                    step=DelegationStep(kind=got.steps[-1].kind, line=got.steps[-1].line, at=got.steps[-1].at) if got.steps else None,
                )
            )  # fmt: skip
        lines = dg.in_tree_order(lines, lambda x: x.key, lambda x: x.by)
        for x in lines:
            x.waits = dg.waits_for(x.state, [(names[y.key], y.state) for y in lines if y.by == x.key])
        return CardDelegations(card=c.id, delegations=lines)

    def _kin(self, c: CardEntry, sessions: Iterable[str]) -> builtins.set[str]:
        """Those of `sessions` that belong to the parent card of `c`, one of its sub-cards or a card linked to it: what a message to them is no
        signal of (ADR 0109, card 641)."""
        kin = set()
        with self._lock:
            linked = self._linked(c.id)
        for s in sessions:
            try:
                other, _, _ = self._home(s, named=False)
            except DomainError:
                continue
            with self._lock:
                o = self._store.card(other.card) if other.card else None
            if o and other.card != c.id and (o.id == c.parent or o.parent == c.id or o.id in linked):
                kin.add(s)
        return kin

    def _linked(self, card: int) -> builtins.set[int]:
        """The cards that block `card` and those it blocks, not their own links."""
        return {o.id for end in self._store.links(card) for o, _ in end}

    def _parties(
        self, c: CardEntry, reach: _Reach
    ) -> tuple[builtins.list[rel.Member], builtins.list[rel.Member], builtins.set[str], Words]:
        """What `relations` and `instruments` read of the parties: the card's missions with their runs, messages and persona, the stewards
        of its board that exchanged with them (`_stewards`), the sessions given by hand (`ignored`: no party's) and the board's words."""
        cycles = self._cycles(c)
        words = self._words([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
        missions = self._missions(reach)
        ignored = {s.id for s in reach.direct} | self._below(reach).keys()
        ours = ignored | {x for m in missions for x in m.sessions}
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
        members = [replace(m, sent=[x for x in told[m.key] if x.to not in ours and x.to not in steward_sessions]) for m in members]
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
            runs, received, sent = [], [], []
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

    def _below(self, reach: _Reach) -> dict[str, SessionView]:
        """The sub-sessions of the sessions that work for the card, by id, a level of them all in a read: sessions created by hand under one
        (a ledger of before card 131). They are no party; their cost is their session's (`tree_cost_usd`)."""
        held = {s.id for s in reach.sessions}
        found: dict[str, SessionView] = {}
        level: Collection[str] = held
        while level:
            under = self._sessions.find(owners=[f"session:{id}" for id in sorted(level)], archived=None)
            fresh = {s.id: s for s in under if s.id not in held and s.id not in found}
            found |= fresh
            level = fresh.keys()
        return found

    def _writers(self, ids: Collection[str]) -> dict[str, SessionView]:
        """Each of these sessions that wrote on a card without working for it, by the id its lines carry, one that is gone left out: an
        agent's is found among those of its assignment, all in one read, as `Sessions.get` reads every run and message of a session, and
        a steward's are hundreds."""
        states = self._sessions.states(ids) if ids else {}
        owners = sorted({s.owner for s in states.values() if s.owner.startswith("assignment:")})
        found = {s.id: s for s in self._sessions.find(owners=owners, archived=None) if s.id in ids} if owners else {}
        for id in ids:
            if id not in found:
                with suppress(DomainError):
                    found[id] = self._sessions.get(id).session
        return found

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
        reach = self._reading.reach(c.id)
        members = self._missions(reach)
        who = rel.party_of(members)
        named = {a.key: a.name for _, a, _ in reach.assigned}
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
                        post=t.label,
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

    def _intervened(self, reach: _Reach, journal: Sequence[Entry], handler: str = "") -> builtins.list[CardAgent]:
        """The agents that intervened on a card (`model.workers`): those that work for it (`reach`: its handler's assignments, the delegations
        below them) and those whose session wrote a line of its journal (a steward, an archivist), each with its sessions there, the newest
        first, its handler (`handler`, an agent id) at the head whenever it came after another. The sessions of no agent make a last entry,
        "Sans agent" (its id is empty)."""
        seen = {s.id: s for s in reach.sessions} | self._below(reach)  # a sub-session has no agent: "Sans agent"
        seen |= self._writers(dict.fromkeys(e.actor.ref for e in journal if e.actor.kind == "session" and e.actor.ref not in seen))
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
        agents.sort(key=lambda a: a.id != handler)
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

    def _told(self, c: CardEntry, owned: Sequence[SessionView]) -> Timeline:
        """The card's timeline, told from the sessions that work for it."""
        with self._lock:
            journal, held = self._reading.journal(c.id)
        nodes, jobs = self._reading.work(owned)
        labels = self._sessions.names([x.id for x in nodes])
        runs = self._reading.runs(nodes, labels)
        cycles = self._cycles(c)
        t = tl.timeline(
            journal,
            runs,
            self._reading.awaits(c, journal, held, cycles),
            jobs=jobs,
            end=c.archived_at or self._clock(),
            live=c.archived_at is None,
            outcome=cycles.cards.outcome if cycles else lambda _: "",
        )
        words = self._words([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
        return Timeline.of(c.id, t, words.states, words.kinds, self._reading.names(e.actor for e in journal))

    def _add(self, new: bi.Newborn, caller: Caller) -> CardView:
        """`new` written as a new card, in one transaction (`_born`); then its handler is started, if its type gives one: the tail
        every birth shares, `create`'s and the pass's (a routine's card it opens by itself). Its Director is born with it
        (`d.born_director`)."""
        home = self._home_director(caller)  # read before the lock: the home reads the sessions
        with self._lock, self._store.transaction():
            mother = self._store.card(new.parent) if new.parent else None  # unknown: `_born` refuses it
            director = d.born_director(caller, home, mother.director if mother else None, new.entry.routine, new.entry.director)
            entry = replace(new.entry, director=director)
            c, cycles = self._born(
                entry,
                new.type,
                caller,
                new.ask,
                provisional=new.provisional,
                files=new.files,
                warning=new.warning,
                branch=new.branch,
                enter=new.state,
                blocked_by=new.blocked_by,
                parent=new.parent,
                why=new.why,
            )
        if cycles is not None:
            self._hand(c, self._boards.rules(c.board), cycles, caller)
        if new.parent and mother:  # its handler is told; the sub-card's own first message gives it its parent card
            _, (card, text) = d.linked_told(c, None, mother)
            self._tells(card, text, caller)
        return self._reading.card(c, self._reading.names([caller, *rd.parties([c])]))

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
        enter: str = "",
        blocked_by: Sequence[int] = (),
        parent: int = 0,
        why: str = "",
    ) -> tuple[CardEntry, Cycles | None]:
        """`c` written as a new card, inside the caller's transaction: on a board, of a type it declares (the one named, else its first),
        born at the state its type is born in (another is refused); `parent`: the card it is born a sub-card of, the link held to the rules of `_parented`; armed from an issue or a pull request, refused if it armed a card not archived; armed by a routine's card (`picked_by`), refused if that card armed one already or the issue ever had a card (card 670). `branch`: the repository, head and base it declares at birth; `blocked_by`: the cards that block it, each link held to `_link`.
        The journal says who created it (`text`, else its title or its routine) and its first state, then what is asked for its next
        step (`ask`: refused, no card is born). `provisional`: its title is derived from its brief. `files`: kept in its media, as Session keeps those of a message, and named on the card (ADR 0080). Its board's cycles, for the handler the caller starts once the transaction is kept."""
        cycles = None
        if c.picked_by and (first := self._store.picked(c.picked_by)):
            raise refused("ARMED_ONCE", f"la carte {c.picked_by} a déjà armé une issue : la carte {first}")
        if c.picked_by and (had := self._store.issued([c.issue]).get(c.issue)):
            raise refused("ALREADY_CARDED", f"l'issue {c.issue} a déjà eu sa carte : {had}")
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
            if enter and enter != t.birth and enter not in (b.state for b in t.births):
                allowed = ", ".join(b.state for b in t.births)
                raise invalid(
                    "STATE", f"une carte « {t.label} » du board {c.board} se reprend à l'un de ces états : {allowed} (pas {enter!r})"
                )
            c = replace(c, state=enter or t.birth, type=t.id)
        at = self._clock()
        c = self._store.add_card(replace(c, created_at=at, updated_at=at, state_at=at if c.state else ""))
        linked = [b for b in blocked_by if self._link(c, b, caller, at)]
        if files:
            kept = [self._media.write(c.id, f.name, f.data) for f in files]
            self._store.keep_files(c.id, kept)
            c = replace(c, brief_files="\n".join(kept))
        said = text or (f"née de la routine {c.routine}" if c.routine else c.title)
        data = {"provisional": "true"} if provisional else {}
        if c.asked_from:
            data["asked_from"] = c.asked_from
        if why:
            data["why"] = why
        self._journals.write(Entry(d.owner(c.id), at, caller, "created", said, data=data))
        if c.state:
            chosen = {"chosen": next(b.label for b in t.births if b.state == c.state)} if enter and enter != t.birth else {}
            self._journals.write(Entry(d.owner(c.id), at, caller, "state", c.state, state=c.state, data=chosen))
        if parent:  # its links of block are posed: a loop through them is found
            self._parent_of(c, parent)
            self._linkable(c, parent)
            self._store.set_parent(c.id, parent, at)
            c = replace(c, parent=parent)
            self._pass.untold(self._need(str(parent)))
            data = {"card": str(parent), "from": ""}
            self._journals.write(Entry(d.owner(c.id), at, caller, "parent", f"sous-carte de la carte {parent}", state=c.state, data=data))
        for other in linked:
            data = {"card": str(other), "on": "yes"}
            self._journals.write(Entry(d.owner(c.id), at, caller, "block", f"attend la carte {other}", state=c.state, data=data))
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

    def _own(self, key: str, caller: Caller, told: bool = False, *, own: bool = False, aimed: str | None = None) -> None:
        """A session whose home is a card writes on that card alone (`model.own_card`): read before the lock, the home reads the sessions.
        A conversation of a confined thread (`_confined`) writes a card's lot (`own`) or a message (`told`) and nothing else. The link to a parent card (`aimed`: the card aimed at, empty to
        detach) is also posed by the handler of the parent card it has and of the one aimed at (card 642). A message (`told`) also passes between a parent card and its sub-cards, or two linked cards, read for it."""
        if caller.kind != "session":
            return
        try:
            self._sessions.get(caller.ref)
        except DomainError as e:
            if e.kind != Kind.NOT_FOUND:
                raise
            return  # the caller's own session is unknown to the ledger: it belongs to no card, so it is held to none
        home, talk, thread = self._home(caller.ref)  # a chain broken above it fails (not found), never opens the guard
        if talk:
            raise refused(
                "READ_ONLY", "cette session est une conversation du board avec le Directeur : elle lit les cartes, n'en écrit aucune"
            )
        if self._confined(thread) and not (own or told):
            raise refused("NOT_YOURS", "cette session est une conversation du board : elle n'écrit sur une carte que son lot et un message")
        card = d.key(key)
        if aimed is not None and home.card and home.card != card:
            with self._lock:
                c = self._store.card(card)
            if aimed.strip() == str(home.card) or (c and c.parent == home.card):
                return
        kin, linked = None, False
        if told and home.card and home.card != card:
            with self._lock:
                a, b = self._store.card(home.card), self._store.card(card)
                linked = card in self._linked(home.card)
            kin = (a.parent if a else 0, b.parent if b else 0)
        d.own_card(home.card, card, kin, linked)

    def _home_director(self, caller: Caller) -> str:
        """The Director of the card a session works for (empty: a shared card, a caller that is no session, or a session of no card)."""
        c = self._home_card(caller)
        return c.director if c else ""

    def _home_card(self, caller: Caller) -> CardEntry | None:
        """The card a session works for; None: a caller that is no session, or a session of no card, as a steward's or a
        conversation. Read before the lock, the home reads the sessions."""
        if caller.kind != "session":
            return None
        try:
            home, _, _ = self._home(caller.ref, named=False)
        except DomainError as e:
            if e.kind != Kind.NOT_FOUND:
                raise
            return None
        with self._lock:
            return self._store.card(home.card) if home.card else None

    def _chooser(self, caller: Caller) -> bi.Chooser | None:
        """The card a routine opened that `caller`'s session works for, which arms only as its routine says (card 670); None for every
        other caller, the sessions of a card a routine's card armed among them. A sub-card stands for its parent card: splitting is no
        way past the rule."""
        c = self._home_card(caller)
        with self._lock:
            while c is not None and not c.routine and c.parent:
                c = self._store.card(c.parent)
        if c is None or not c.routine or c.picked_by:
            return None
        declared = next((r for r in self._boards.rules(c.board).routines if r.id == c.routine), None)
        return bi.Chooser(c.id, c.board, c.routine, declared)

    def _picked(self, c: CardEntry, journal: Sequence[Entry], cycles: Cycles | None) -> Picked | None:
        """How `c` was chosen, when a routine's card armed it: the reason is its birth line's."""
        if not c.picked_by:
            return None
        declared = self._boards.rules(c.board).routines if cycles else ()
        label = next((r.label for r in declared if r.id == c.routine), c.routine)
        why = next((str(e.data.get("why", "")) for e in journal if e.kind == "created"), "")
        return Picked(card=c.picked_by, routine=c.routine, routine_label=label, why=why)

    def _view(self, c: CardEntry) -> CardView:
        return self._reading.card(c, self._reading.names(rd.parties([c])))

    def _is_open(self, c: CardEntry, read: dict[str, Cycles | None] | None = None) -> bool:
        """Whether a card is open: not archived, and not at an end state of its board (one that does not read counts as open). `read`:
        the boards' cycles already read, by board, which it fills: a list asks it of many cards."""
        if c.archived_at is not None:
            return False
        read = {} if read is None else read
        if c.board not in read:
            try:
                read[c.board] = self._cycle_for(c.board)
            except DomainError:
                read[c.board] = None
        return (cycles := read[c.board]) is None or not cycles.cards.outcome(c.state)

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

    def _cycles(self, c: CardEntry) -> Cycles | None:
        """The card's board's cycles, read once; None on no board, or while its definition no longer reads (its words are shown as they are)."""
        if not c.board:
            return None
        try:
            return self._cycle_for(c.board)
        except DomainError:
            return None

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
                recipes=(rules := self._boards.rules(c.board)).recipes,
                board=rules.name,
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
        """The runner a card's key works at (`_runners_of`, for one card)."""
        if not key.isdigit():
            return ""

        def director(id: int) -> str:
            with self._lock:
                c = self._store.card(id)
            return c.director if c is not None else ""

        return self._runners_of([int(key)], director)[int(key)]

    def _runners_of(self, ids: Sequence[int], director: Callable[[int], str]) -> dict[int, str]:
        """The runner each card of `ids` works at (empty: the Hub): the one its handler's session works at, else its Director's live one
        (`Runners.of`; a shared card has none), `director` asked only for a card whose handler says none. One read of the handlers for all,
        one of the register per Director; none of either while the register, which forgets no runner, has the Hub's alone. The only thing
        Card reads of the register (ADR 0106, D8)."""
        if self._runners is None or not any(r.id for r in self._runners.list()):
            return dict.fromkeys(ids, "")
        owned = self._agents.owned_by([d.owner(i) for i in ids])
        of_director: dict[str, str] = {}
        at = {}
        for i in ids:
            handler = owned[d.owner(i)].assignment()
            if handler is not None and handler.current is not None:
                at[i] = str(handler.current.runner)
                continue
            name = director(i)
            if name not in of_director:
                of_director[name] = self._runners.of(name)
            at[i] = of_director[name]
        return at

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
        g = source.group
        return source, self._gh.issues(source.repository, g.state, g.assignee, g.milestone, fresh, tuple(g.labels))

    def _changes_of(self, c: CardEntry, journal: Sequence[Entry], held: Mapping[int, Artifact]) -> tuple[Changes, str]:
        """The diff of the card's branch as git says it now, and what stops it (`_nothing`; empty: nothing). Called with the lock released."""
        wants, changes = self._branch(c, journal, held)
        return changes, self._nothing(wants, changes)

    def _words_of(self, c: CardEntry) -> Words:
        """What a card's board and its type declare now (`_words`, for one card); none on no board, or one that no longer reads."""
        return self._words([c]).get((c.board, c.type), Words())

    def _need(self, key: str) -> CardEntry:
        c = self._store.card(d.key(key))
        if c is None:
            raise not_found("UNKNOWN", f"pas de carte {key!r}")
        return c


def _last_measured(journal: Sequence[Entry]) -> Entry | None:
    """The last line of a journal that keeps a measure."""
    return next((e for e in reversed(journal) if e.kind == "measured"), None)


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
        return j.lines(entries, cards, c._reading.names(e.actor for e in entries), c._words(cards.values()), held)

    def waits(self, owners: Iterable[str] | Every, since: str, until: str, moved: Iterable[str]) -> builtins.list[Wait]:
        """The Director's waits on these cards (`ALL`: every card) that overlap [`since`, `until`) or are open now, the one definition of
        them: the decisions the timeline counts, framing included (`timeline.waits`, replayed as `Cards.timeline` does), and the lines
        of a kind the Director may answer, from the line to its answer (open until it has one). A card is read only when it has a line in
        the window (`moved`, the digest's) or is not archived (it may wait now). An archived card's waits end when it was archived."""
        c, at = self._cards, self._cards._clock()
        with c._lock:
            asked = None if isinstance(owners, Every) else [int(o.removeprefix("card:")) for o in owners]
            wanted = set(moved) | {d.owner(x.id) for x in c._store.listed(archived=False, ids=asked)}
            cards = c._store.cards(int(o.removeprefix("card:")) for o in sorted(wanted))
            owners = [d.owner(n) for n in cards]
            journals, deposits = c._journals.of_each(owners), c._artifacts.of_each(owners)
        known: dict[str, Cycles] = {}
        for b in sorted({x.board for x in cards.values() if x.board}):
            with suppress(DomainError):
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
                for w in tl.waits(journal, c._reading.awaits(card, journal, held, cycles), end, going)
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
