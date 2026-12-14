"""cycle: the module Cycle (ADR 0065, D10; a module, not a brick: it names none, has no table). A board's rules, pure, in the words of a
board's file: the states of a cycle, in order, the one a card is born in, their columns, its end states and how each ends a card, its
types and their paths, what a type carries (its types of artifact, its decisions, the kinds of line of its journal, the post of its
handlers), the conditions of a state and their judgement, and how a board weighs a card's activity. The grammar that reads a board's file into it is the Board brick's.

Its interface is this package:

    from debussy.cycle import Cycle, Cycles, Facts
    cycles = Cycles.of(cards, columns, activity, watch, targets)    # what a board's file gives: its cycle, its columns; a card reads
                                                   # its board's through `cycle_for(board)`, which the composition root hands it
    cycles.columns; Cycles.none()                  # its cards' states grouped for the console; the cycles of a card on no board
    rules = cycles.cards                           # (`CycleRules`) a cycle's judgement read once, in views
    rules.targets.gaps(type, state, cost=, lead_s=, stay_s=)    # a board's targets (ADR 0078), `Targets`: each figure read against its
                                                   # target; a `Gap` says whether it is `over` and by how much (`delta`); `.usual`: the figures
                                                   # it tracks, `Usual`, the `SIDES` that worry (ADR 0078, card 260)
    rules.targets.learn(history)                   # the kernel's `UsualRange` (low, high, n) of each tracked figure with no fixed target, from its history,
                                                   # most recent first: Hampel over the last 30, none under 8 (ADR 0078, card 261)
    rules.targets.read(name, value, frozen)        # a tracked figure against its range, a `Reading`: `out` (a watched bound crossed), `delta`, `side`,
                                                   # `source` (usual range or fixed target); None when absent or untracked (card 262)
    rules.start; rules.states; rules.types         # where a card is born, its states (`StateView`, `end`), its types (`CardTypeView`)
    rules.admit(Facts(state="todo"), "doing")      # a card with these facts may enter `doing`, or the refusal says why
    rules.moves(facts); rules.awaited(facts)       # each other state and why it may not enter it now; the decisions it awaits
    rules.gates(facts)                             # the gate of each state ahead of the card: open, or who holds it (`GateView`) and what is missing
    cycle.entry("review")                          # (on `Cycle`) what entering a state takes, with no card: a `Need` per condition (kind, label, hand)
    cycle.gated(t)                                 # (on `Cycle`) the gates of a type's path that ask each of its artifacts: state, label, by (deposit, verdict, demand)
    rules.type("idea"); rules.type_of(facts)       # a type ("" the first; none: refused); a card's (`OFF` once undeclared)
    rules.retype(facts, "idea"); rules.retypes(facts)    # a type the card may take (its state on the new path), or why not
    rules.outcome("done"); rules.on_path(facts)    # how a card at an end state finished; whether a card stands on its path
    rules.artifact(facts, "diff")                  # a type of artifact the card's type declares, or refused
    rules.allow(facts, "framing", "go", ""); rules.allow_write(facts, "question", "session")
    rules.allow_write(facts, "answer", "director", to=7)    # an answer names the line it answers (`answers`)
    rules.course(facts)                            # the shape of the card's type's course (`StageShape`: stages cut by its decisions, the
                                                   # decisions before the state each opens, the place of each type of artifact), built once per type
    rules.sort("doing")                            # a state's `Sort` (`Sort()` when it declares none): the order of its cards, `.key(number, entered, word)`
    rules.writable(facts, "director"); rules.waiting(facts); rules.weighed    # the kinds it may write; the lines that wait
    rules.demand(facts, "", ["shots"], ["proto"]); rules.ask_steps(facts); rules.demands(facts); rules.pending(facts)    # a demand, its steps, what was demanded, what is still awaited
    rules.doing(facts, awaited, asked, Works(handler_status="idle", waits=(Wait(...),)), at=stamps, entered=t, now=now)    # what a card is doing
                                                   # now (`Doing`: its activity, since when, late, stalled)
    fold(lines)                                    # what a cycle reads of a journal (any brick's lines): the last deposit of each type,
                                                   # the last decision of each, the last demand for each state (`Facts`)

    Cycle, State, CardType, Column, Post, Activity, Watch, Sort, Targets, Usual, Gap, the conditions    what a board's grammar builds a cycle of

Behind it, its files, all pure: model.py (the words and their rules), judge.py (`Cycle`, its judgement), course.py (the shape of a type's course), views.py (what crosses the
interface), rules.py (`CycleRules`, `Cycles`). Refusals are `kernel.errors.DomainError`s."""

from debussy.cycle.judge import Cycle
from debussy.cycle.model import (
    AWAITS,
    DIRECTOR_ONLY,
    DIRECTOR_WORDS,
    FAILED,
    OUTCOMES,
    SESSION_ONLY,
    SIDES,
    WATCH_POOL,
    WATCH_TRIES,
    Activity,
    ActivityWord,
    CardType,
    Child,
    ChildrenDecided,
    ChildrenEnded,
    Column,
    Condition,
    Decided,
    Decision,
    Demanded,
    Deposited,
    Doing,
    Facts,
    Gap,
    JournalKind,
    Line,
    Option,
    Post,
    Reading,
    Sort,
    State,
    Targets,
    Tested,
    Usual,
    Wait,
    Watch,
    Works,
    fold,
)
from debussy.cycle.rules import Cycles
from debussy.cycle.views import (
    ArtifactTypeView,
    CardTypeView,
    ColumnView,
    DecisionShape,
    DecisionView,
    DemandedView,
    GateView,
    JournalKindView,
    MoveView,
    PieceView,
    PostView,
    RetypeView,
    StageShape,
    StateView,
    StepView,
    WaitingView,
)
from debussy.kernel.usual import USUAL_MIN

__all__ = [
    "AWAITS",
    "DIRECTOR_ONLY",
    "DIRECTOR_WORDS",
    "FAILED",
    "OUTCOMES",
    "SESSION_ONLY",
    "SIDES",
    "USUAL_MIN",
    "WATCH_POOL",
    "WATCH_TRIES",
    "Activity",
    "ActivityWord",
    "ArtifactTypeView",
    "CardType",
    "CardTypeView",
    "Child",
    "ChildrenDecided",
    "ChildrenEnded",
    "Column",
    "ColumnView",
    "Condition",
    "Cycle",
    "Cycles",
    "Decided",
    "Decision",
    "DecisionShape",
    "DecisionView",
    "Demanded",
    "DemandedView",
    "Deposited",
    "Doing",
    "Facts",
    "Gap",
    "GateView",
    "JournalKind",
    "JournalKindView",
    "Line",
    "MoveView",
    "Option",
    "PieceView",
    "Post",
    "PostView",
    "Reading",
    "RetypeView",
    "Sort",
    "StageShape",
    "State",
    "StateView",
    "StepView",
    "Targets",
    "Tested",
    "Usual",
    "Wait",
    "WaitingView",
    "Watch",
    "Works",
    "fold",
]
