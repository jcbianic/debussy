"""card: the Card brick. A card carries a piece of work that will be delivered: what is asked, the board it sits on, a state (a word
the core keeps without understanding it), an append-only journal, and the agents it owns (its orchestrator). The core holds its shape; what its states
mean is the board's, declared by the instance (the Board brick).

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.card import Cards, NewCard
    cards.create(NewCard(title="Le tableau des sessions", board="self"), caller)     # CardView: id, title, state…
    cards.armable("self", "backlog")               # the issues of one of its board's groups, read on GitHub now, each with its card
    cards.arm(Arm(board="self", group="backlog", issue=12), caller)    # a card armed from an issue: its title and text, the issue kept
    cards.get("12"); cards.list(board="self", query="tableau")   # the list: the cards not archived (archived=None: all)
    cards.on_board("self")                         # its cards in its columns, each with its moves and its activity (ADR 0023), who works and who waits (`turns`)
    cards.awaiting()                               # the cards that await the Director, every board, the longest wait first
    cards.set_state("12", "building", caller)      # a word its board admits (any, on no board); the journal says who and when
    cards.archive("12", caller, "en double")       # out of the lists and off its board, kept; the journal says who and why
    cards.unarchive("12", caller, "pas en double") # back in the lists and on its board, at its state; the journal says who and why
    cards.deposit("12", "demo", Path("demo.gif"), caller)    # an artifact of a type its board declares, kept in the media
    cards.decide("12", Decide(decision="validation", option="fix", note="…"), caller)   # in the journal, told to its orchestrator
    cards.deposit_set("12", "screens", [Path("plan.toml"), Path("a.png")], caller)   # a captures version: its manifest, its images
    cards.comment("12", Comment(artifact=8, text="Le bandeau déborde."), caller)   # a comment on a capture, told too
    cards.answer("12", Answer(artifact=7, question="mobile", option="keep"), caller)   # a questionnaire's question answered, told too
    cards.artifact("12", "7"); cards.tell("12", "Où en es-tu ?", caller)    # an artifact's file; a message to its orchestrator
    cards.write("12", Write(kind="question", text="…"), caller)    # a line of a kind its type declares, told to its orchestrator
    cards.diff("12")                               # the files its sessions changed (and what they delegated), each with its diff
    cards.write("12", Write(kind="answer", text="…", to=9), caller)    # a kind that answers another names the line it answers (ADR 0024 D13)
    cards.journal(board="self", state="build")     # a journal at a scope (a card, a board, a state of it, the instance): its last lines
    cards.relaunch("12", caller)                   # its orchestrator asked where the card is (started if it has none)
    cards.sweep()                                  # the engine's pass: the cards in line started, the oldest first, while a place is left
    cards.progress("12", "Plan validé, deux sous-sessions construisent", caller)    # where it is, a line of the core's kind `progress`
    cards.timeline("12")                           # its journal told as time: a phase per state, its time as work, wait and system

    wire(ledger, settings, sessions, agents, boards)    the brick on the ledger, above the Agent brick (a card's orchestrator is an
                                        agent it owns, born with it) and the Board brick (a card's board says which state it may enter,
                                        which artifacts and decisions it takes); its artifacts in `<runtime>/media/cards`
    SCHEMA_V1…SCHEMA_V8                 its tables, entries of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (the words and the rules, pure), journal.py (the journal read: every view of a card is
folded from it, pure), timeline.py (its journal told as time, pure), store.py (its tables), media.py (its artifacts' files),
service.py (`Cards`), views.py (what crosses the interface). Refusals are `kernel.errors.DomainError`s."""

from __future__ import annotations

from debussy.agent import Agents
from debussy.board import Boards
from debussy.card.model import ACTIVITIES, ENTRY_KINDS, commands_on_board
from debussy.card.service import Cards
from debussy.card.store import SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7, SCHEMA_V8
from debussy.card.views import (
    Answer,
    Answered,
    Arm,
    ArmableIssue,
    ArmableIssues,
    ArtifactFile,
    ArtifactView,
    AwaitingCard,
    AwaitingCards,
    CardActivity,
    CardChange,
    CardColumn,
    CardDetail,
    CardDiff,
    CardLinks,
    CardListing,
    CardsAtState,
    CardsOnBoard,
    CardView,
    Comment,
    Commented,
    Decide,
    Decided,
    DecisionTaken,
    DepositCount,
    JournalLine,
    JournalPage,
    LinkState,
    NewCard,
    PlacedCard,
    Released,
    StateLineView,
    Timeline,
    TimelineFriction,
    TimelinePhase,
    TimelineRow,
    TimeSplit,
    TurnsView,
    WaitingLine,
    Write,
    Written,
)
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


def wire(ledger: Ledger, settings: Settings, sessions: Sessions, agents: Agents, boards: Boards) -> Cards:
    """The brick on the ledger, its orchestrator an agent of the Agent brick, its boards' rules read through the Board brick, the
    names of the sessions it shows through the Session brick, its artifacts kept in the runtime. It reads no variable of its own yet."""
    return Cards(ledger, sessions, agents, boards, media=settings.runtime / "media" / "cards")


__all__ = [
    "ACTIVITIES",
    "ENTRY_KINDS",
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "SCHEMA_V4",
    "SCHEMA_V5",
    "SCHEMA_V6",
    "SCHEMA_V7",
    "SCHEMA_V8",
    "Answer",
    "Answered",
    "Arm",
    "ArmableIssue",
    "ArmableIssues",
    "ArtifactFile",
    "ArtifactView",
    "AwaitingCard",
    "AwaitingCards",
    "CardActivity",
    "CardChange",
    "CardColumn",
    "CardDetail",
    "CardDiff",
    "CardLinks",
    "CardListing",
    "CardView",
    "Cards",
    "CardsAtState",
    "CardsOnBoard",
    "Comment",
    "Commented",
    "Decide",
    "Decided",
    "DecisionTaken",
    "DepositCount",
    "JournalLine",
    "JournalPage",
    "LinkState",
    "NewCard",
    "PlacedCard",
    "Released",
    "StateLineView",
    "TimeSplit",
    "Timeline",
    "TimelineFriction",
    "TimelinePhase",
    "TimelineRow",
    "TurnsView",
    "WaitingLine",
    "Write",
    "Written",
    "commands_on_board",
    "wire",
]
