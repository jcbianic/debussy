"""service: `Cards`, the deep module of the Card brick and the door to a card. It judges who may act on a card, hands the act to the module that
holds its rule, speaks to its handler, and answers for cards by number or by query. Everything else (the ledger, the journal, the
assignments a card owns, the brick's private modules, each named in the package's docstring) sits behind its verbs:

  create(birth, caller)         a card born, a type per way of being born (`births.py`), each with its own rule and all with one tail:
                                the card written in one transaction, the journal's first line saying who created it, its board's
                                handler started for it, if the board gives one:
                                  NewCard     created by hand: its title, brief, board and first state
                                  Learn       an agent made to learn: a card of the instance's own board, `learning_brief` its brief,
                                              the agent kept on it; one open per agent (ADR 0042, D8)
                                  Arm         armed from an issue of one of its board's groups: its title and text the issue's,
                                              which it keeps; an issue arms one card not archived at most
                                  Pulled      armed from a pull request of one of its board's repositories, whose head it pushes on
                                  NewRequest  a request for an evolution, a card of the instance's own board (ADR 0101)
                                  RoutineRun  a routine's card opened now, whatever holds it back: the caller's
  tuning(board, type, harness)  the tuning a new card of this type is offered (ADR 0115): its agent's defaults and where each comes from
  get(key)                      a card, archived or not: its journal, its assignments' sessions and its handler's, its artifacts and
                                decisions, and on a board the states it may be moved to and the decisions it awaits
  list(board=, state=, query=, archived=)  the cards not archived (by default), newest first, a page of them and how many match
  search(text, limit)           the cards of every board a palette or a mention proposes, by number, title or brief; the ledger alone
  progress(ids, issues)         how far each of these cards has come, in one batch, what Plan follows its entries with
  set(key, change, caller)      one field of the card's record changed (`Change`), and the journal says who and why; the same value
                                again changes nothing. Its state: a word its board admits, refused on an archived card. Its type: one
                                its board declares whose path holds the card's state (framing chooses it, ADR 0030), its handler told.
                                Its title: one line, its handler told. Archived: out of the default lists and off its board, kept with
                                its journal, nothing stopped but its servers, its assignments its own; back, at its state (a stray if
                                its board no longer declares it). Aside, the Director's alone (ADR 0059): nothing started or told for
                                it, a run under way finishes, what is told meanwhile kept; back, its handler told it in one message.
                                `change.py` lists the others: its theme, its lot, the card it follows, one that blocks it, its parent card
  write(key, lines, caller)     a line written to its journal, a type per kind (`lines.py`), every kind through one pipeline: who
                                may write it, the caller's own card, one transaction, one message. `Write`: a line of a kind its type
                                declares, told to its handler, or to whom asked when it answers a line (`to`). `Decide`: a decision
                                its board declares, the Director's alone, told to its handler. `Ask`: what the Director asks for a
                                step ahead, told to its handler. `Progress`: where the card is, the core's kind `progress`, the last
                                one shown with its activity. `Branch`: the head and the base its diff is read on in a repository.
                                `Comment` (`Comments`, several): a comment on an artifact deposited on the card. `ReviewComment`
                                (`Review`): comments on lines of the card's branch diff. `Answer` (`Answers`, with a closing
                                word): answers to questions of a questionnaire deposited on it. A send of several is a line each,
                                all or none, told to its handler in one message; it moves nothing. `Walk`: a step of a walkthrough
                                validated by the Director. `Measure`: the card's tree (a `Tree`, read where the tests ran) measured, the
                                named numbers of the repository's report kept as they are (ADR 0072). Both told to no one
  tell(key, text, caller)       a message to its handler, started on it if it has none (and its type gives one)
  relaunch(key, caller)         its handler asked, in the brick's words, where the card is; started if it has none
  relieve(key, why, caller)     its handler relieved by the Director (ADR 0042, D5): a new one born, told whose place it takes, the former archived
  converse(key, agent, text, caller)    the Director's message to an agent in one of their conversations, the card in its context (ADR 0050)
  attachment(key, name)         where a file its brief or its journal carries is, for the gateway to serve
  sweep()                       the engine's pass: the cards that wait their turn started, the oldest first, while their board has a
                                place (its capacity, `Boards.pace.capacity`; none: no limit; none at all while it is paused, `Boards.pace.paused`); the routines are opened by Board's own pass
  recap(key, text, caller)      what a finished or archived card keeps of itself: the words, then the figures Debussy computes from its
                                timeline and journal, a file of the media (the runtime, no repository), a line `recap` in the journal
  recap_of(key)                 the last recap, its file read apart from `get` (which polls); None when there is none
  home(session)                 the card, or else the board, a session belongs to
  works(agent)                  the work of each handler post an agent holds (ADR 0042, D9): a card type of a board,
                                and each card of that type with its outcome and the Director's interventions
  known(owners), held(board), entered(board, state, since), quota_queued()   what Board, the bricks below and the instance's upkeep count or
                                read of many cards at once, as the composition root hands it to them
  relot(board, was, to)         the cards of a renamed lot carry its new name, in Board's transaction
  purge(board)                  the cards of a board that is deleted go with it, with all Card kept of them
  reader()                      what the module Journal reads the cards' lines with (ADR 0070)

and the interfaces it holds, each with its own verbs and its own callers, none of which `Cards` repeats:

  reads       `BoardReads`   the reads of a board: `on_board`, its cards in their columns, and the others
  arming      `Arming`       what GitHub offers a board to arm a card from: `issues`, `pulls`, `pull`
  deposits    `Deposits`     its deposits, written and read back: a file or a link deposited, by hand or by a recipe, the earlier versions
                             pruned; an artifact's file, its text, a version as it was deposited, the handoffs
  diffs       `Diffs`        what its branch and its pull requests hold: `diff`, `links`, read in git and on GitHub on demand, never by `get`
  trace       `CardTrace`    what a card shows of the work done on it: `timeline`, `cost`, `relations`, `instruments`, `delegations`, `tree`
  merges      `Merges`       its pull requests merged, and the Director's comments published on them: `merge`, `publish`
  servers     `Servers`      the servers of the cards: `read`, `switch`, `live`, `halt` (ADR 0097); a decision, an archiving and a purge end a card's
  clones      `Clones`       the clones of a board's repositories: `tree`, `tidy`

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
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Literal, cast

from debussy.agent import Assignments, AssignmentTell, Conversation, OwnerWork, PostWork, Tuned, Tuning
from debussy.agent import Relief as AgentRelief
from debussy.artifact import Artifacts
from debussy.card import births as bi
from debussy.card import change as ch
from debussy.card import journal as j
from debussy.card import lines as ln
from debussy.card import model as d
from debussy.card import reading as rd
from debussy.card import recap
from debussy.card.activity import Activity
from debussy.card.arming import Arming
from debussy.card.board import Board as Boards
from debussy.card.change import Change
from debussy.card.clones import Clones
from debussy.card.creation import Creation
from debussy.card.deposits import Deposits
from debussy.card.diffs import Diffs
from debussy.card.homes import Homes
from debussy.card.journal import Words
from debussy.card.journal_reader import JournalReader
from debussy.card.merges import Merges
from debussy.card.model import CardEntry, GitHub, Job, Known
from debussy.card.page import Page
from debussy.card.pass_ import ASIDE, Pass
from debussy.card.placing import Placing, _every_placed
from debussy.card.reads import BoardReads
from debussy.card.record import Record
from debussy.card.servers import Servers
from debussy.card.store import CardStore
from debussy.card.trace import CardTrace
from debussy.card.views import (
    Born,
    CardDetail,
    CardListing,
    CardProgress,
    CardView,
    FoundCard,
    FoundCards,
    NewCard,
    NewRequest,
    RecapView,
    Released,
    Requested,
    SessionHome,
    Writes,
)
from debussy.card.workplace import Workplace
from debussy.card.writing import Writing
from debussy.cycle import Cycles, Facts
from debussy.journal import Entry, Journal, Reader
from debussy.kernel.caller import DIRECTOR, Caller, is_director
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.media import Media, read_text
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_text, clipped_title
from debussy.runners import Runners
from debussy.session import Attachment, Sessions, Told
from debussy.worksite import Worksites

RECAP_MAX = 50_000

Awake = Callable[[str, str], Callable[[str, Caller], bool] | None]


class Cards:
    AWAITING_AGE_S = 15.0  # how long `waiting`, `lines`, `awaiting`, `doing` and `served` share a board's reading in progress, while
    # nothing it reads has moved (the console polls at 30 s at most)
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
        mark: Callable[[], str] | None = None,
    ):
        """`cycle_for`: the cycles of a board, what its cards are judged by (`Boards.cycles`, handed by the composition root: ADR 0065,
        D10); `post_of`: the post a steward holds by the thread it was born with (`Boards`' rule, handed by the composition root: Card composes no name and cuts none), read for the route of an answer and for who worked on a card; `media`: where the cards' files are kept (`<runtime>/media/cards`, a folder per card: its artifacts' by the module Artefact,
        its recaps'); `wake`: whom a card entering a state of a board is told to, if anyone (a post, the
        composition root's: Card names no post); `jobs`: the live jobs of the queue (the composition root's: Card names no Queue), read once a read with the lock released; `history`: every job some sessions asked, live or ended, read for a timeline with the lock released; `gh`: GitHub, the one adapter of the instance (the composition root's: `git.Gh` on `DEBUSSY_GH`): the issues of a board's group, the state of a pull request, the open pull requests that carry labels, the merged ones; `folders`: where each card has its worksite, its handler's folder and its work folders
        (`<runtime>/cards`, ADR 0075, 0083; None: its handler works in the board's clone, as before); `env`: the environment a card's server
        is launched with (`Work.apart`, ADR 0097); `copies`: where the seat keeps its copies of the repositories it reads (`<runtime>/copies`,
        card 226), `where`: the atelier a card's key works at, empty for the seat (a test's; else `runners`' say: its handler's, else its Director's: ADR 0106), `runners`: the register where a card's Director has its atelier (`Runners.of`) and the orders of its folder are written, `copy_url`: where a copy comes from
        (default: GitHub's); `benches`: where each card has its bench (`<runtime>/benches`, card 333; None: none); `mark`: where the ledger
        and the files that name the agents stand (`Debussy.mark`), at which the readings in progress are kept (None: the ledger alone)."""
        self._wake, self._cycle_for, self._history = wake, cycle_for, history
        self._store, self._agents, self._boards, self._clock = CardStore(ledger), assignments, boards, clock
        self._ledger = ledger
        self._media = Media(media)
        self._artifacts = Artifacts(ledger, media=media)
        self._journals = Journal(ledger)
        self._lock = ledger.lock
        self._workplace = Workplace(self._store, self._lock, assignments, runners, where)
        self._worksite = Worksites(
            folders,
            gh.pull,
            env,
            copies=copies,
            where=self._workplace.at,
            runners=runners,
            copy_url=copy_url,
            merges=lambda repository, fresh: gh.merges(repository, fresh),
            benches=benches,
        )
        self._raised()  # the counter above every card folder here, whatever the ledger remembers
        self._reading = rd.Reading(
            self._store,
            self._lock,
            self._journals,
            self._artifacts,
            sessions,
            assignments,
            boards,
            cycle_for=cycle_for,
            history=history,
        )
        self._activity = Activity(
            self._reading,
            self._store,
            self._lock,
            self._journals,
            self._artifacts,
            assignments,
            boards,
            cycle_for=cycle_for,
            clock=clock,
            jobs=jobs,
        )
        self._placing = Placing(
            self._reading,
            self._activity,
            self._store,
            self._lock,
            sessions,
            assignments,
            cycle_for=cycle_for,
            post_of=post_of,
            clock=clock,
            ended_shown=self.ENDED_SHOWN,
        )
        self._pass = Pass(
            self._store,
            self._lock,
            assignments,
            boards,
            self._journals,
            self._activity,
            cycle_for=cycle_for,
            wake=wake,
            clock=clock,
            media=media,
            worksite=self._worksite,
            mark=ledger.mark,
        )
        self.diffs = Diffs(  # what a card's branch and its pull requests hold, an interface of its own: the edges'
            self._lock,
            self._journals,
            self._reading,
            boards,
            self._worksite,
            self._workplace,
            self._pass,
            cycle_for=cycle_for,
            clock=clock,
        )
        self._homes = Homes(self._store, self._lock, sessions, assignments, boards, confined=confined)
        self.arming = Arming(  # what GitHub offers a board to arm a card from, an interface of its own: the edges' and Plan's
            self._store, self._lock, self._artifacts, boards, self._reading, gh
        )
        self.deposits = Deposits(  # a card's deposits, written and read back, an interface of its own: the edges' and Plan's
            self._reading,
            self._lock,
            self._artifacts,
            self._worksite,
            self._store,
            self._journals,
            boards,
            self._homes,
            self.diffs,
            cycle_for=cycle_for,
            clock=clock,
        )
        self.reads = BoardReads(
            self._reading,
            self._activity,
            self._placing,
            self._store,
            self._lock,
            self._journals,
            self._artifacts,
            sessions,
            assignments,
            boards,
            self._pass,
            self._worksite,
            mark=mark or ledger.mark,
            cycle_for=cycle_for,
            clock=clock,
            awaiting_age_s=self.AWAITING_AGE_S,
        )  # the reads of a board, an interface of its own: the edges'
        self.servers = Servers(  # the servers of the cards, an interface of its own (ADR 0097): the gateway's alone
            self._lock, self._worksite, self._reading, boards, self._workplace, cycle_for=cycle_for
        )
        self.merges = Merges(  # the merge of a card's pull requests, an interface of its own: the gateway's alone
            self._store,
            self._lock,
            self._journals,
            self._reading,
            boards,
            self._worksite,
            self._pass,
            self.diffs,
            cycle_for=cycle_for,
            clock=clock,
        )
        self.clones = Clones(  # the clones of a board's repositories, an interface of its own: the edges'
            self._store,
            self._lock,
            self._journals,
            self._artifacts,
            self._reading,
            sessions,
            assignments,
            boards,
            self._worksite,
            self._workplace,
            self.arming,
            gh,
            cycle_for=cycle_for,
            clock=clock,
        )
        self.trace = CardTrace(  # what a card shows of the work done on it, an interface of its own: the edges'
            self._store,
            self._lock,
            self._reading,
            sessions,
            assignments,
            self._homes,
            post_of=post_of,
            clock=clock,
        )
        self._page = Page(
            self._store,
            self._lock,
            self._reading,
            self._activity,
            sessions,
            assignments,
            boards,
            cycle_for=cycle_for,
            clock=clock,
        )
        self._record = Record(
            self._store,
            self._lock,
            self._journals,
            self._reading,
            boards,
            self._pass,
            self._worksite,
            cycle_for=cycle_for,
            clock=clock,
        )
        self._writing = Writing(
            self._store,
            self._lock,
            self._journals,
            self._media,
            self._artifacts,
            self._reading,
            sessions,
            assignments,
            boards,
            self._pass,
            self._worksite,
            self.deposits,
            self.diffs,
            cycle_for=cycle_for,
            clock=clock,
        )
        self._creation = Creation(
            self._store,
            self._lock,
            self._journals,
            self._media,
            self._reading,
            self._activity,
            boards,
            assignments,
            self._pass,
            gh,
            self._homes,
            self.arming,
            self._record,
            self._writing,
            cycle_for=cycle_for,
            clock=clock,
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
        `RoutineRun`) and every one the same way: who may ask it (`births.permitted`: a learning is the Director's), the caller's own card
        when it is born a sub-card (`Homes.own`), the card written and its handler started (`Creation.card`), and the birth's own answer: the
        card, and for a request the session of its handler with it."""
        bi.permitted(birth, caller)
        if isinstance(birth, NewCard) and birth.parent:  # a sub-card is born by who may write on its parent card (card 642)
            self._homes.own(str(birth.parent), caller)
        card = self._creation.card(birth, caller)
        return cast(R, Requested(card=card, session=self._handler_session(card.id)) if isinstance(birth, NewRequest) else card)

    def tuning(self, board: str, type: str = "", harness: str = "") -> Tuned:
        """The tuning a card of this type of `board` is offered (card 353): the defaults of the agent that takes it and where each comes
        from, and the harnesses it may be tuned to, as the form of a new card shows them; INVALID `NOT_TUNABLE` when the type offers none.
        Given a `harness`, what that one clears and does not hold of the agent's file (the warning shown when it is chosen). Read when the form
        opens and when a harness is chosen, never polled."""
        return self._agents.tuning(self._creation.tunable(board, type).role, Tuning(harness=harness) if harness else None)

    def _handler_session(self, card: int) -> str:
        """The id of the session of the card's handler, empty while it has none."""
        handler = self._pass.handler(card)
        return handler.current.id if handler and handler.current else ""

    def set(self, key: str, change: Change, caller: Caller = DIRECTOR) -> CardView:
        """One field of the card's record changed (`change.py`: its state, its type, its title, archived, put aside), every change
        the same way: who may ask it (`change.permitted`), the caller's own card (`Homes.own`), its value (`change.checked`), the change made
        (`Record.change`: its own rule, ONE line of the journal that says who and why, then what follows it), and the card as it is. A change
        that changes nothing writes no line and is followed by nothing."""
        ch.permitted(change, caller)
        aimed = change.to if change.field == "parent" else None
        self._homes.own(key, caller, own=change.field == "lot", aimed=aimed)
        change = ch.checked(change)
        return self._view(self._record.change(key, change, caller))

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

    def relieve(self, key: str, why: str, caller: Caller = DIRECTOR) -> Told:
        """The card's handler relieved by the Director (ADR 0042, D5): a new one is born of its type's handler as its board
        gives it now (its agent's file as it is, not as the former one's was), under the same name; it is told whose place it takes, then
        what waited for the former one, which is archived with `why`, and the journal says it in a line `relieved` (the Director's lever
        to have a card at work adopt a new version of an agent: an intervention, not a line of life). Refused, and nothing born, when the
        caller is not the Director, the card is archived, at an end or put aside, has no handler its board still gives, or when the
        handler or one of its delegations is at work (the relief would archive a session whose run goes on, and wake the former
        one when a delegation ends): the Director stops it first."""
        d.director_only(caller, "relever le handler d'une carte")
        reason = why.strip()
        if len(reason) > d.LINE_MAX:
            raise invalid("TEXT", f"une raison de relève : {d.LINE_MAX} caractères au plus")
        with self._lock:
            c = self._reading.live(key)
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
        if self._pass.at_work(c):  # a session of the handler that waits for a place has no run to cut: the relief hands it over
            raise refused("WORKING", f"carte {c.id} : son handler ou une de ses délégations travaille, arrêtez d'abord le run")
        cwd, repositories, runner = self._pass.workplace(c)
        tell = self._pass.address(c, o, cwd, d.relieving(c, self._silent_since(c)), repositories, runner=runner)
        told = self._agents.tell(AgentRelief(key=old.key, tell=tell, why=reason), caller)
        new = self._pass.handler(c.id)
        with self._lock, self._store.transaction():
            data = {"former": old.key, "new": new.key if new else ""}
            self._journals.write(Entry(d.owner(c.id), self._clock(), caller, "relieved", reason, data=data, state=c.state))
        return told

    def recap(self, key: str, text: str, caller: Caller = DIRECTOR) -> RecapView:
        """The recap of a finished (or archived) card, written: `text`, then the figures Debussy computes (`card.recap`), kept in the
        media, which lives in the runtime and in no repository; a line `recap` of the journal says who and when, with its first line. Each
        one is kept, the last one stands. Read the figures and write the file with the lock released."""
        self._homes.own(key, caller)
        words = checked_text(text)
        if len(words) > RECAP_MAX:
            raise invalid("RECAP", f"un récap d'au plus {RECAP_MAX} caractères, pas {len(words)}")
        with self._lock:
            c = self._reading.need(key)
            journal, held = self._reading.journal(c.id)
            cycles = self._reading.cycles(c)
        if c.archived_at is None and not (cycles and cycles.cards.outcome(c.state)):
            raise refused("NOT_FINISHED", f"carte {c.id} en cours : un récap se garde d'une carte finie, ou archivée")
        said = self._reading.vocabulary([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
        rendered = recap.render(words, recap.figures(self.trace.timeline(key), journal, held, said))
        kept = self._media.write(c.id, "recap.md", rendered.encode())
        first = clipped_title(words.lstrip().splitlines()[0].lstrip("#")) or "récap"
        try:
            with self._lock, self._store.transaction():
                c = self._reading.need(key)
                line = self._journals.write(Entry(d.owner(c.id), self._clock(), caller, "recap", first, data={"file": kept}, state=c.state))
        except BaseException:
            self._media.drop(c.id, kept)
            raise
        return RecapView.of(c.id, rendered, line, self._reading.names([caller]))

    def recap_of(self, key: str) -> RecapView | None:
        """The last recap written to the card, its file read now (apart from `get`, which polls: a file); None when it has none. Its file
        gone is not found, as an artifact's is."""
        with self._lock:
            c = self._reading.need(key)
            line = recap.last(self._journals.of(d.owner(c.id)))
        if line is None:
            return None
        path = self._media.path(c.id, line.data["file"])
        if not path.is_file():
            raise not_found("RECAP", f"carte {c.id} : le fichier du récap n'est plus là ({path})")
        return RecapView.of(c.id, read_text(path), line, self._reading.names([line.actor]))

    def write[R](self, key: str, lines: Writes[R], caller: Caller = DIRECTOR) -> R:
        """A line written to the card's journal, each kind a type of its own (`lines.py`: `Write`, `Decide`, `Ask`, `Progress`,
        `Branch`, `Measure`, and `Comment`, `ReviewComment`, `Answer`, one or a send of several) and every kind the same way: who may write it
        (`lines.permitted`: the Director's kinds refused first), the caller's own card (`Homes.own`), the line as it is kept
        (`lines.checked`), then the line written by its kind's rule and told, ONE message, to whom it is for (`Writing.write`); it answers
        what its kind answers, with what the telling came to."""
        ln.permitted(lines, caller)
        self._homes.own(key, caller)
        line = ln.checked(ln.sent(lines), caller)
        return cast(R, self._writing.write(key, line, caller))

    def attachment(self, key: str, name: str) -> Path:
        """Where a file the card carries is, for the gateway to serve (its brief's, or one of its journal's lines'); not found for any
        other name, a path among them."""
        with self._lock:
            c = self._reading.need(key)
            carried = {
                *c.brief_files.splitlines(),
                *(n for e in self._journals.of(d.owner(c.id)) for n in e.data.get("attached", "").splitlines()),
            }
        if name not in carried:
            raise not_found("FILE", f"la carte {c.id} ne porte pas de fichier {name!r}")
        return self._media.path(c.id, name)

    def tell(self, key: str, text: str, caller: Caller = DIRECTOR, files: list[Attachment] | None = None, line: int = 0) -> Told:
        """A message to the card's handler, an agent the card owns, woken even archived; when it has none, it is born, if its board
        gives one, its first session told its brief before the message. Files may go with it, and then the text may be empty. With `line`,
        the answer of that place is told again to whom asked (`Writing.retell`), no file with it, and nothing is written to the journal."""
        self._homes.own(key, caller, told=not line)
        if line:
            return self._writing.retell(key, line, text.strip(), caller, files)
        at = self._clock()  # taken before the sending: a run that fails at once ends after this line, never before it
        told = self._tell(key, text if files else checked_text(text), caller, files)
        if is_director(
            caller
        ):  # the Director's word opens a discussion; a session's message, a redite (`line`) and a refused sending do not
            with self._lock, self._store.transaction():
                c = self._reading.need(key)
                self._journals.write(j.told(c.id, at, caller, text, len(files or []), c.state))
        return told

    def _tell(self, key: str, text: str, caller: Caller, files: list[Attachment] | None = None) -> Told:
        """`tell` without the text rule: `relaunch` starts a handler with nothing to add to what it is told first. A card put
        aside starts nothing: what is told is kept for its resumption (`held`), and its files cannot be."""
        with self._lock:
            c = self._reading.need(key)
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
        self._homes.own(key, caller)
        with self._lock:
            c = self._reading.need(key)
        o = self._pass.handler(c.id)
        return self._tell(key, d.relaunched(c, self._silent_since(c)) if o is not None and o.current is not None else "", caller)

    def _silent_since(self, c: CardEntry) -> str:
        """The stamp of the last line of the card's journal, whatever its kind: since when it has said nothing."""
        last = self._journals.last([d.owner(c.id)])
        return last[d.owner(c.id)].at if last else c.state_at

    def get(self, key: str, caller: Caller = DIRECTOR) -> CardDetail:
        """A card whole; `for_reader` says whether it counts for the caller (`model.counts_for`)."""
        with self._agents.naming():  # its activity, its journal and its agents name them on one `stat` of their files
            return self._page.of(key, caller)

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
        `open`: only the cards neither archived nor at an end state of their board, what `Reading.is_open` says; it reads every matching card before it paginates;
        `paused`: of the open ones, only those the Director put aside, whose activity says `paused`). A page: `limit` cards (0: all) after `offset` skipped; `total` says how many match, whatever the page. With `activity`, what each card
        of the page is doing (`CardListing.activity`), read as its board reads it (`BoardReads.on_board`); an archived card, one without a board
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
        ids = self._placing.only(board, ids, agent, lot)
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
            if open or paused:  # the end states are the boards', so the page is cut here, after the cards that are open are known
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
                every = [c for c in every if self._reading.is_open(c, read)]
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
            shown.activity, outs = self._activity.doing(found, whole)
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
            words = self._reading.vocabulary(found)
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
            doing = self._activity.activity(board, cycles, live).activity if live and cycles is not None else {}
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
                    if self._boards.pace.paused(b):
                        continue
                    on = self._placing.board(b, live=True)
                except DomainError:
                    continue
                n += sum(1 for p in _every_placed(on) if p.activity.quota_cut_at and p.activity.word == "queued")
        return n

    def reader(self) -> Reader:
        """What the module Journal reads this brick's lines with (ADR 0070): the owners `card:<n>` a scope reaches, and their lines as a
        person reads them. `build.py` hands it to the module."""
        return JournalReader(
            self._store, self._lock, self._artifacts, self._reading, self._activity, cycle_for=self._cycle_for, clock=self._clock
        )

    def home(self, session: str) -> SessionHome:
        """The card, or else the board, a session belongs to: up through its owners, sub-sessions to the root, then the agent that
        played it and the agents that delegated to it, to what owns that agent or the session itself (`card:<n>`, `board:<id>`). Empty when
        it is no one's but the Director's, or of a brick Card does not read (`<kind>:<ref>`, kept and never looked into)."""
        return self._homes.of(session)[0]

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
            c = self._reading.need(key)
        about = f"À propos de la carte {c.id} « {c.title} » : debussy card show --id {c.id}"
        return self._agents.tell(
            Conversation(agent=agent, text=text, conversation=conversation, new=new, files=list(files), preface=about), caller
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

    def _view(self, c: CardEntry) -> CardView:
        return self._reading.card(c, self._reading.names(rd.parties([c])))
