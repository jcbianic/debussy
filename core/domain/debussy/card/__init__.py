"""card: the Card brick. A card carries a piece of work that will be delivered: what is asked, the board it sits on, a state (a word
the core keeps without understanding it), an append-only journal, and the assignments it owns (its handler). The core holds its shape; what its states
mean is the board's, declared by the instance (the Board brick).

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.card import Cards, NewCard
    cards.create(NewCard(title="Le tableau des sessions", board="self"), caller)     # CardView: id, title, state…
    cards.create(NewCard(title="Pour Boris", board="self", director="boris"), caller)  # born in boris's name, its handler at his runner, never the creator's;
                                                                       # a session that fixes `director` is refused (`DIRECTOR`), `Arm` takes it too (card 424)
    cards.arming.pulls("self", "remises")          # the open pull requests of one of its pull groups (by labels), each with the card that arms or holds it (ARMED, HELD) or its refusal (FORK…)
    cards.arming.pull("self", "42")                # one pull request read by its address (a number, owner/name#42 or its URL): the same row, a refusal said and nothing armed
    cards.arming.issues("self", "backlog")         # the issues of one of its board's groups, read on GitHub now, each with its card
    cards.write("12", Ask(required=["shots"], optional=["proto"]))    # the Director asks for artifacts for the next step (`to`: another ahead); a gate's
                                                                       # decision may carry it (`Decide.ask`), a new card too (`NewCard.ask`): the board judges the entry
    cards.create(Learn("lead", Learning(among="all")), caller)              # an agent made to learn: a card of the instance's own board, `learning_brief` its brief,
                                                                       # the agent kept (`learns`, ADR 0042, D8); one open at a time, refused without a board `self`
    cards.create(Arm(board="self", group="backlog", issue=12), caller) # a card armed from an issue: its title and text, the issue kept
    cards.get("12"); cards.list(board="self", query="tableau")   # the list: the cards not archived (archived=None: all); ids=[3, 5]: only those numbers
    cards.search("#99", limit=8)                   # what a palette or a mention proposes: the cards of every board by number, title or brief (case and accents ignored), the exact number first, the archived last; the ledger alone
    cards.reads.on_board("self", only=[3, 5])            # (only: just those cards of the board, none cut)
    cards.reads.on_board("self")                         # its cards in its columns, each with its activity (ADR 0023), who works and who waits (`turns`)
    cards.trace.relations("12")                    # who worked on it, with whom, and what they said: parties, runs, states, exchanges word for word (the registry alone)
    cards.trace.instruments("12", party="archi-12")  # the tools (Bash by command), skills and connectors one party used on it, over its sessions: read from their traces, on demand, never polled
    cards.trace.delegations("12")                  # the delegations of it that work or gave back and wait to be read (`CardDelegations`), for the block at the end of its conversation; the ledger alone
    cards.works("satie")                           # the work of each handler post it holds: each card of the type, its outcome, the Director's interventions
    cards.reads.waiting("self")                         # what waits on a board: the Director's first (asks, awaits), then by reason (capacity, start, state, paused, barrier), whatever its search
    cards.reads.delivered("self")                       # what it delivered, in clusters by theme (ADR 0111): cards at a successful end, the mothers not delivered; the ledger alone
    cards.tuning("self", "idea")                   # the tuning a new card of this type is offered (ADR 0115, `Tuned`): its agent's defaults and where each comes from, the harnesses it may be tuned to;
                                                   # INVALID `NOT_TUNABLE` when the type offers none; read once when the form opens. `NewCard(tuning=Tuning(model="sonnet"))` asks one
    cards.reads.stats("self")                           # what a board has cost and delivered: cost by window, the mean per card, the median delivery, the failure rate
    cards.reads.awaiting(board="")                       # the cards that await the Director, every board or one, the longest wait first, and each board's tally
    cards.reads.doing(["self"], ended_days=7)            # the cards of some boards in progress, and those ended these last days, each in the few words the Home's list draws
    cards.reads.served("self")                           # what each agent serves on a board, and whether it works there (its team's)
    cards.reads.lines()                                  # every working board on one line: awaiting, running, queued, failed, delivered over 7 days (the Home's, card 205; the ledger alone)
    cards.progress(ids=[12], issues=["acme/produit#7"])    # how far each card has come, by number, in one batch: its state, column, activity word, outcome (success, failure, none), archived, its sub-cards counted; the ledger alone, an unknown one left out (the Plan brick follows its entries with it, card 265)
    cards.reads.counts()                                 # every board's cards not archived, by state (the sidebar's bars)
    cards.set("12", Change.to_state("building"), caller)    # one field of its record changed, the journal says who and why: its state, a word its board admits (any, on no board);
    cards.set("12", Change.to_type("fix")); cards.set("12", Change.titled("Le tableau"))    # its type, one whose path holds its state; its title, one line;
    cards.set("12", Change.archived(reason="en double"), caller)    # archived: out of the lists and off its board, kept (`on=False`: back, at its state);
    cards.set("12", Change.following("7"))   # card 12 follows card 7: its handler is told each passage of 7, once (`on=False`: no more, card 531)
    cards.set("12", Change.aside(reason="le temps de réfléchir"))   # put aside by the Director alone, soft (`on=False`: back by its number, ADR 0059)
    cards.servers.switch("12", "app", True); cards.servers.read("12", "app")    # a card's server launched (False: stopped), the Director's; read (ADR 0097)
    cards.merges.publish("12", 40, caller)         the Director's unpublished comments on lines of the diff published on the pull request of the deposit 40, one review (card 545)
    cards.merges.merge("12", 40, caller)           # the pull request of the deposit 40 merged with the recipe its type cites, the Director's (card 471)
    cards.servers.live(); cards.servers.halt()     # the servers that live in the instance, each with its card; all of them told to end (the gateway going down)
    cards.deposits.deposit("12", "demo", [Path("demo.gif")], caller)    # an artifact of a type its board declares, kept in the media: its files, or a link's `url`, a server's `commit`
    cards.write("12", Decide(decision="validation", option="fix", seen=41), caller)   # in the journal, told to its handler; STALE if a line changed its gate after 41
    cards.deposits.deposit("12", "screens", [Path("plan.toml"), Path("a.png")], caller)   # captures: its manifest, its images, tied to the commit of the card's branch
    cards.write("12", Comment(artifact=8, text="Le bandeau déborde."), caller)   # a comment on a capture, told too
    cards.write("12", Walk(artifact=8, step=2), director)   # the Director validates the step 2 of a walkthrough the card holds (`on=False`: reopens), a line `walk`, told to no one
    cards.write("12", Review(comments=[ReviewComment(path="a.py", line=3, text="Pourquoi ?")]), caller)   # comments on lines of the diff, told in one message
    cards.write("12", Answer(artifact=7, question="mobile", option="keep"), caller)   # a questionnaire's question answered, told too
    cards.deposits.deposited("12", "plan")                  # the last version of a type as it was deposited: its files' text, a link's address
    cards.deposits.deposited("12", "plan", 3)               # … or the version 3 of it, which a brief cites
    cards.deposits.handoffs([12, 14])                       # of each card whose type declares a handoff: the last version a green decision closed (0: none)
    cards.deposits.artifact("12", "7"); cards.tell("12", "Où en es-tu ?", caller)    # an artifact's file; a message to its handler
    cards.write("12", Write(kind="question", text="…"), caller)    # a line of a kind its type declares, told to its handler
    cards.diffs.diff("12")                         # the files its branch changed, each with its numbered rows (none without a branch)
    cards.clones.tree("self")                      # the shape of the clone of a board's repository (`repository=` its id; the default one else): its trunk and its branches, at work (a worktree) or at rest, read from its refs, never fetched (card 254)
    cards.home("card-12")                          # where a session belongs: its card and board, or its board (a steward), or nothing
    cards.write("12", Write(kind="answer", text="…", to=9), caller)    # a kind that answers another names the line it answers
    cards.reader()                                 # what the module Journal reads its lines with (`debussy.journal`, `journal.page("board:self")`)
    cards.relaunch("12", caller)                   # its handler asked where the card is (started if it has none)
    cards.sweep()                                  # the engine's pass: the cards in line started, the oldest first, while a place is left
    cards.reads.lotted("self")                           # how many cards each lot of a board carries, archived ones too (card 568; Board counts them and refuses to remove one that carries a card)
    cards.reads.routined("self")                         # what a board's routines read of its cards: the places taken, each routine's newest card (Board runs them, ADR 0065 D5)
    cards.create(RoutineRun("self", "hygiene"), caller)    # a routine's card opened now
    cards.write("12", Progress(text="Plan validé, deux sous-sessions construisent"), caller)    # where it is, a line of the core's kind `progress`
    cards.write("12", Measure(tree, report, timings), caller)    # its tree measured, a line of the core's kind `measured` (ADR 0072)
    cards.trace.timeline("12")                     # its journal told as time: a phase per state, its time as work, wait and system
    cards.recap("12", "Ce qui a été fait…", caller)    # a finished card's recap: those words, then the figures Debussy computes, kept in the runtime
    cards.recap_of("12")                           # the last recap written, or None

    wire(ledger, settings, sessions, assignments, boards)    the brick on the ledger, above the Agent brick (a card's handler is an
                                        agent it owns, born with it) and below the Board brick, which it names no more (ADR 0065, D1):
                                        `boards` is the port `board.py` declares, the brick itself as `build.py` hands it; its artifacts
                                        in `<runtime>/media/cards`
    SCHEMA_V1…SCHEMA_V34               its tables, entries of the one ledger's migrations (`debussy.schema`)
    DENIED                              the tools no agent has, its verbs that are the Director's alone (`debussy card decide`,
                                        ADR 0065, D6): handed to Agent by `build.py`, added to each assignment's at its birth

    DEBUSSY_GH                          the `gh` executable that reads a board's issues and a link's pull request on GitHub, through the
                                        module Git, logged in on this machine (default: gh)

Behind it, the brick's own files: model.py (the words and the rules, pure), board.py (what a card still reads of its board: the port, and the words of a board it keeps, pure), change.py (what `Cards.set` is asked: a field of a card's record and its value, pure), births.py (what `Cards.create` is asked: the birth of a card, a type per way of being born, and the entry each one's rule makes, pure), lines.py (what `Cards.write` is asked: a line of a card's journal, a type per kind, who may write it and the words it is written and told in, pure), journal.py (the journal read: its kinds of line, written
and read back; every view of a card is folded from it, pure), timeline.py (its journal told as time, pure), recap.py (what a finished
card keeps of itself, pure), marks.py (its deposits placed in its handler's thread, pure), relations.py (who worked on it and what they said, pure), store.py (its tables), service.py (`Cards`, the door to a card: who may act on it, then the module
that holds the rule of the act; its journal kept by the module Journal, `debussy.journal`, as
the owner `card:<n>`; its artifacts by the module Artefact; its recaps' files by `kernel.media`), views.py (what crosses the interface). Refusals are `kernel.errors.DomainError`s.

`boxes.py`: what a card says of the boxes of a dag it holds (ADR 0025, D2 quater): their states from its deposits and its
    answers, what may be sent and rewritten, how a box sent is followed, and the one message the handler is told.
`proposals.py`: where each `[Pn]` proposal of a markdown text stands (ADR 0113), from the marks made on its line, pure.
`clone.py`: the tree of a board's clone as the Director reads it, pure (card 254): each branch's side, the fifteen drawn and the others counted.
`clones.py`: the clones of a board's repositories as the Director sees and tidies them (`Clones`, what `Cards.clones` is; cards 254 and 554): what that rule is
    judged on, read in git, on GitHub, in the sessions and in the ledger, and the worktrees of the branches it says spent retired.
`branches.py`: on what the diff of a card is read, repository by repository, pure (ADR 0103).
`measure.py`: what a card's tree measures, as the core computes it (ADR 0072): the kind of each file (source, test, or not
    measured), the lines of each kind and what the card added and removed in each.
`contract.py`: the grid of a card's contract (card 308, ADR 0072), pure: a row per criterion of the last deposit of the type that
    declares one, its promised cells, and the count.
`pass_.py`: The engine's pass, in the brick Card: what a pass reads of the ledger and the board's rules to decide who works, who
    waits and what is due: the board's line (`Pass.line`: its capacity held against its cards), a card's handler started (`start`), how it
    is addressed (`handler`, `address`), whether it is at work (`at_work`) and what it is told (`tells`, `tell_handler`).
`arming.py`: what GitHub offers a board to arm a card from, and which card already holds it (`Arming`, what `Cards.arming` is; ADR 0029): the issues of a group,
    the pull requests of another, one pull request by its address, each with the card armed from it or what arming it would meet.
`merges.py`: the merge of a card's pull requests (`Merges`, what `Cards.merges` is; card 471): which pull request, which recipe, who, what blocks it, the two lines `merge` of the journal.
`deposits.py`: a card's deposits, written and read back (`Deposits`, what `Cards.deposits` is; card 515): a file or a link deposited as a version of a type, by hand or by its recipe, the earlier versions pruned; an artifact's file, its text and its revision, a version of a type as it was deposited, the handoff a green decision closed.
`diffs.py`: what a card's branch and its pull requests hold (`Diffs`, what `Cards.diffs` is; ADR 0103): the files changed, each with its comments, and
    where they were read; what GitHub says of the links deposited; what a review, a walkthrough or a publication is held against.
`servers.py`: the servers of the cards (`Servers`, what `Cards.servers` is; ADR 0097): what Card knows of a server (its type's
    declaration, its last deposit, its folder in the card's worktree, the drift from the deposit, the Director's right, the card
    each one serves), the process being the module Chantier's.
`reads.py`: the reads of a board (`BoardReads`, what `Cards.reads` is; card 469): `on_board`, its cards in their columns, each with its activity, and the other reads of a board (stays, stats, delivered, releases, waiting, lines, awaiting, agent_work, counts, signals, routined, trend).
`reading.py`: what a card is read with (`Reading`, private to the brick, neither exported nor pinned; card 469): a card by its key, its journal and
    its facts, the words and the names it is shown by, who works for it, what each agent serves.
`activity.py`: what a card is doing now (`Activity`, private to the brick, neither exported nor pinned; card 234): its activity, its place in its board's
    line, its cost, the Director's waits on it, what the engine's pass may have to tell of it; the one that keeps what it read, until it moves.
`journal_reader.py`: what the module Journal reads the lines of the cards with (`JournalReader`, what `Cards.reader` gives, neither exported nor pinned).
`placing.py`: the cards of one or many boards placed in their columns (`Placing`, private to the brick, neither exported nor pinned), each with what its tile
    shows of it, the splits drawn, what each follows, waits for and frees, where the answers told stand: one pass over the ledger.
`workplace.py`: at which runner and in which folder a card works (`Workplace` and `folder`, private to the brick, neither exported nor pinned): what the
    worksites, the servers, the deposits, the diff and the clone's tree ask of the handlers and of the register of the runners (ADR 0106).
`homes.py`: which card a session belongs to, and so what it may write (`Homes`, private to the brick, neither exported nor pinned; ADR 0047): the home
    `Cards.home` says, the write verbs of another card refused.
`record.py`: one field of a card's record changed (`Record`, private to the brick, neither exported nor pinned): the rule of each field `Cards.set`
    takes, its one line of journal, and what follows it; the links a birth poses.
`writing.py`: a line written to a card's journal (`Writing`, private to the brick, neither exported nor pinned): the rule of each kind `Cards.write` takes, what
    it reads first, the one transaction, the files kept, and the one message to whom the line is for; an answer told again.
`creation.py`: how a card is born (`Creation`, private to the brick, neither exported nor pinned): what each birth `Cards.create` takes reads first, the one
    transaction that writes the card, its handler started.
`trace.py`: what a card shows of the work done on it (`CardTrace`, what `Cards.trace` is): its time, its cost, who worked on it, what each used, the
    delegations under way, the tree of its sessions; each read in the ledger, the sessions and the assignments, and given to the pure file that
    holds its rule.
`page.py`: the page of a card (`Page`, private to the brick, neither exported nor pinned): what `Cards.get` answers, all that is said of a card at once.
`prune.py`: which files of a card's earlier versions can go, and which stay (pure; ADR 0055).
`stats.py`: what a board has cost and delivered, pure.
`delegations.py`: which delegation of a card its conversation shows now, and in what state, pure (card 453).
`delivered.py`: which cards a board has delivered, in which order, and their mothers not delivered, pure (ADR 0111).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence

from debussy.agent import Assignments
from debussy.card.births import Learn, RoutineRun
from debussy.card.board import BOARD_ID, BOARD_ID_MAX, WORD, Board, checked_state
from debussy.card.change import Change, checked_lot, fold
from debussy.card.lines import Measure
from debussy.card.measure import TRACKABLE
from debussy.card.model import DENIED, ENTRY_KINDS, TARGET_PROOF, Job, stop_told, target_key
from debussy.card.service import Cards
from debussy.card.store import (
    SCHEMA_V1,
    SCHEMA_V2,
    SCHEMA_V3,
    SCHEMA_V4,
    SCHEMA_V5,
    SCHEMA_V6,
    SCHEMA_V7,
    SCHEMA_V8,
    SCHEMA_V9,
    SCHEMA_V10,
    SCHEMA_V11,
    SCHEMA_V12,
    SCHEMA_V13,
    SCHEMA_V14,
    SCHEMA_V15,
    SCHEMA_V16,
    SCHEMA_V17,
    SCHEMA_V18,
    SCHEMA_V19,
    SCHEMA_V20,
    SCHEMA_V21,
    SCHEMA_V22,
    SCHEMA_V23,
    SCHEMA_V24,
    SCHEMA_V25,
    SCHEMA_V26,
    SCHEMA_V27,
    SCHEMA_V28,
    SCHEMA_V29,
    SCHEMA_V30,
    SCHEMA_V31,
    SCHEMA_V32,
    SCHEMA_V33,
    SCHEMA_V34,
)
from debussy.card.views import (
    AgentWork,
    Answer,
    Answered,
    Answers,
    Arm,
    ArmableIssue,
    ArmableIssues,
    ArmablePull,
    ArmablePulls,
    Ask,
    AwaitingCards,
    BoardDelivered,
    BoardDoing,
    BoardLines,
    BoardReleases,
    BoardStats,
    BoardStays,
    Branch,
    CardActivity,
    CardCost,
    CardCounts,
    CardDelegations,
    CardDetail,
    CardDiff,
    CardHead,
    CardInstruments,
    CardLinks,
    CardListing,
    CardRelations,
    CardsOnBoard,
    CardSplit,
    CardView,
    CloneBranch,
    CloneTidied,
    CloneTree,
    CloneWorktree,
    Comment,
    Commented,
    Comments,
    Decide,
    Decided,
    Deposited,
    FoundCards,
    IssueGroupView,
    MergeRun,
    NewCard,
    NewRequest,
    Progress,
    Pruned,
    PublishRun,
    Pulled,
    QualityTrend,
    RecapView,
    Released,
    Requested,
    Review,
    ReviewComment,
    Reviewed,
    ServersView,
    ServerView,
    SessionHome,
    StateLineView,
    Timeline,
    TimelineRow,
    TimeSplit,
    TurnsView,
    WaitingCards,
    Walk,
    Write,
    Written,
)
from debussy.cycle import Cycles
from debussy.git import GH, Gh
from debussy.kernel.caller import Caller
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.kernel.work import Work
from debussy.runners import Runners
from debussy.session import Sessions


def wire(
    ledger: Ledger,
    settings: Settings,
    sessions: Sessions,
    assignments: Assignments,
    boards: Board,
    *,
    cycle_for: Callable[[str], Cycles],
    post_of: Callable[[str], str | None],
    confined: Callable[[str], bool],
    wake: Callable[[str, str], Callable[[str, Caller], bool] | None] = lambda board, state: None,
    jobs: Callable[[], Sequence[Job]] = lambda: (),
    history: Callable[[Sequence[str]], Sequence[Job]] = lambda owners: (),
    runners: Runners | None = None,
    mark: Callable[[], str] | None = None,
) -> Cards:
    """The brick on the ledger, its handler an agent of the Agent brick, its boards read through the Board brick, the
    names of the sessions it shows through the Session brick, its artifacts kept in the runtime. `wake`: whom a card entering a state of a board is told to, if anyone (the composition root hands the posts': Card names
    none). `cycle_for`: the cycles of a board, what its cards are judged by (the composition root hands `Boards.cycles`: ADR 0065,
    D10). `post_of`: the post a steward holds by its thread (Board's rule, handed by the composition root: Card cuts no name). `jobs`: the live jobs of the queue (the composition root hands `card_jobs`: Card names no Queue), each a wait of the card its
    session belongs to. `history`: every job these sessions asked, live or ended (the composition root hands `card_history`), the
    lines of a card's timeline. `mark`: where the ledger and the files that name the agents stand (the composition root hands `Debussy.mark`).
    The issues a card is armed from and the state of a pull request it links are read by `gh` (DEBUSSY_GH)."""
    gh = Gh(settings.env.get("DEBUSSY_GH", GH))
    return Cards(
        ledger,
        sessions,
        assignments,
        boards,
        cycle_for=cycle_for,
        post_of=post_of,
        confined=confined,
        media=settings.runtime / "media" / "cards",
        wake=wake,
        jobs=jobs,
        history=history,
        gh=gh,
        folders=settings.runtime / "cards",
        benches=settings.benches,
        env=lambda: Work.of(settings).apart(os.environ),
        copies=settings.runtime / "copies",
        runners=runners,  # a card works where its handler was born, else at its Director's atelier (ADR 0106, D8)
        mark=mark,
    )


__all__ = [
    "BOARD_ID",
    "BOARD_ID_MAX",
    "DENIED",
    "ENTRY_KINDS",
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "SCHEMA_V4",
    "SCHEMA_V5",
    "SCHEMA_V6",
    "SCHEMA_V7",
    "SCHEMA_V8",
    "SCHEMA_V9",
    "SCHEMA_V10",
    "SCHEMA_V11",
    "SCHEMA_V12",
    "SCHEMA_V13",
    "SCHEMA_V14",
    "SCHEMA_V15",
    "SCHEMA_V16",
    "SCHEMA_V17",
    "SCHEMA_V18",
    "SCHEMA_V19",
    "SCHEMA_V20",
    "SCHEMA_V21",
    "SCHEMA_V22",
    "SCHEMA_V23",
    "SCHEMA_V24",
    "SCHEMA_V25",
    "SCHEMA_V26",
    "SCHEMA_V27",
    "SCHEMA_V28",
    "SCHEMA_V29",
    "SCHEMA_V30",
    "SCHEMA_V31",
    "SCHEMA_V32",
    "SCHEMA_V33",
    "SCHEMA_V34",
    "TARGET_PROOF",
    "TRACKABLE",
    "WORD",
    "AgentWork",
    "Answer",
    "Answered",
    "Answers",
    "Arm",
    "ArmableIssue",
    "ArmableIssues",
    "ArmablePull",
    "ArmablePulls",
    "Ask",
    "AwaitingCards",
    "BoardDelivered",
    "BoardDoing",
    "BoardLines",
    "BoardReleases",
    "BoardStats",
    "BoardStays",
    "Branch",
    "CardActivity",
    "CardCost",
    "CardCounts",
    "CardDelegations",
    "CardDetail",
    "CardDiff",
    "CardHead",
    "CardInstruments",
    "CardLinks",
    "CardListing",
    "CardRelations",
    "CardSplit",
    "CardView",
    "Cards",
    "CardsOnBoard",
    "Change",
    "CloneBranch",
    "CloneTidied",
    "CloneTree",
    "CloneWorktree",
    "Comment",
    "Commented",
    "Comments",
    "Decide",
    "Decided",
    "Deposited",
    "FoundCards",
    "IssueGroupView",
    "Job",
    "Learn",
    "Measure",
    "MergeRun",
    "NewCard",
    "NewRequest",
    "Progress",
    "Pruned",
    "PublishRun",
    "Pulled",
    "QualityTrend",
    "RecapView",
    "Released",
    "Requested",
    "Review",
    "ReviewComment",
    "Reviewed",
    "RoutineRun",
    "ServerView",
    "ServersView",
    "SessionHome",
    "StateLineView",
    "TimeSplit",
    "Timeline",
    "TimelineRow",
    "TurnsView",
    "WaitingCards",
    "Walk",
    "Write",
    "Written",
    "checked_lot",
    "checked_state",
    "fold",
    "stop_told",
    "target_key",
    "wire",
]
