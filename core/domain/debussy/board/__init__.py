"""board: the Board brick. A board says what its cards' states mean: its states, in order, the one a card is born in, whence a card
may enter each and what it takes (its conditions), its columns, its card types (what each card carries: artifacts, decisions, journal
kinds, an orchestrator), the cycle of its lanes (ADR 0024), the repositories its cards move forward (one by default, the instance's Product when its file names none: ADR 0056), its look (an icon and a colour,
to tell it apart), and its master, the agent it owns that watches over it. Its definition is a TOML file of the instance (`boards/<id>.toml`, the grammar is
`grammar`'s): an agent writes it when the Director asks for a board, and the Director edits it; the ledger keeps that the board exists,
its active definition, the last valid text of its file, the path designated for the **clone** of each of its repositories, a git clone
on this machine (Debussy's, in the instance's runtime, when none is), its **issue groups**, the issues of its repository on GitHub,
by their filters, that a card may be armed from (both this machine's, never in the file), and its **journal**, what happened to it,
each line signed. Boards live in an instance only.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.board import Boards, Facts, NewBoard
    boards.create(NewBoard(id="livraison", name="Livraison", brief="…"), caller)   # its author, an agent, writes boards/livraison.toml
    boards.check(text)                           # a definition read as a board, with its workflow (states placed, edges), or its first mistake
    boards.get("livraison"); boards.list(query="livr")    # what the ledger keeps: cheap, the console polls them
    boards.recruits("livraison")                 # (`Recruit`) the agents that hold its posts, each once, its master's holder first: a read of the agents' files, of its own
    boards.file("livraison")                     # its file beside its active definition: a read of the folder, of its own
    boards.edit("livraison", text, caller)       # the whole definition, checked; a mistake is refused, the file left as it was
    boards.tell("livraison", "Où en est-on ?", caller)    # its master, started on the first message; the journal keeps it
    boards.set_capacity("livraison", SetCapacity(value=3), caller); boards.capacity("livraison")    # how many cards work at once (0: no limit)
    boards.set_queue_share("livraison", SetQueueShare(value=1), caller); boards.queue_share("livraison")   # how many of its jobs the queue runs at once (0: none)
    boards.test_steps("livraison")               # [TestStepView]: the steps `debussy test` runs for its cards, in order (`[[test]]`, ADR 0052)
    boards.set_capacity("livraison", SetCapacity(value=1, state="landing"))  # how many may be at one state; boards.state_capacity("livraison")
    boards.set_pause("livraison", SetPause(state="landing", paused=True))   # no card is placed at it any more; boards.state_pause("livraison")
    boards.apply_preset("livraison", ApplyPreset(preset="cadrage"))   # a preset of its file applied at once (ADR 0054)
    boards.set_pause("livraison", SetPause(paused=True))                    # the board starts nothing new (ADR 0048); boards.paused("livraison")
    boards.ask_type("livraison", NewType(id="analyse", brief="…"), caller)   # its master writes the card type in its file
    boards.note("livraison", "Deux cartes attendent la revue.", caller)    # a line of its journal
    boards.designate("livraison", "/srv/livraison", caller); boards.clone("livraison", caller)   # its default repository's clone on this machine
    boards.repositories("livraison")             # its repositories, the default one first, each with its clone's path and whether it is there
    boards.clone("livraison", caller, repository="api")           # a connected repository's, at <runtime>/clones/livraison+api
    boards.routined()                            # the boards whose active definition declares routines (ADR 0041): the cards they open by themselves
    rules = boards.rules("livraison")            # what the Card brick asks: its rules, its active definition read once (`Rules`)
    rules.cards.start; rules.cards.states; rules.columns    # (`CycleRules`) where a card is born, its states (`end`), their columns
    rules.cards.doing(facts, awaited, asked, Works(orchestrator_status="idle"), at=stamps, entered=t, now=now)    # what a card is doing
                                                 # now (`Doing`: its activity, since when, late), by the cycle's end states and the board's
                                                 # `[activity]` (`first`, `late`: the board's, not the cycle's; ADR 0023, 0024 D14)
    rules.routines                               # (`RoutineView`) the routines it declares: every, type, title, brief, when quota and places
    Rules.none()                                 # the rules of a card on no board: no end state, the default weighing
    rules.cards.admit(Facts(state="todo"), "doing")    # a card with these facts may enter `doing`, or the refusal says why
    rules.cards.moves(facts); rules.cards.awaited(facts)    # each other state and why it may not enter it now; the decisions it awaits
    rules.cards.type("idea"); rules.cards.type_of(facts)    # a card type ("" the first; none: refused); a card's (OFF once undeclared)
    rules.cards.retype(facts, "idea"); rules.cards.retypes(facts)    # a type the card may take (its state on the new path), or why not
    rules.cards.outcome("done"); rules.cards.on_path(facts)    # how a card at an end state finished; whether a card stands on its path
    rules.cards.artifact(facts, "diff")          # a type of artifact the card's type declares, or refused
    rules.cards.allow(facts, "framing", "go", "", director=True); rules.cards.allow_write(facts, "question", "session")
    rules.cards.writable(facts, "director"); rules.cards.orchestration("idea")    # the kinds it may write on its own; its orchestrator, briefed
    rules.cards.allow_write(facts, "answer", "director", to=7)    # an answer names the line it answers (`answers`, ADR 0024 D13)
    rules.cards.waiting(facts); rules.cards.weighed    # the lines of its journal that wait for an answer; the kinds read to know it
    rules.lanes                                  # (`CycleRules`, the same verbs) the cycle of its lanes, judging a lane on its facts, which gain the
                                                 # states of its cards and of the lanes that land in it (`Facts.cards`, `.lanes`); `rules.lanes.type()`
                                                 # is refused when the board declares no lane type (ADR 0024, D3)
    boards.workflow("livraison")                 # (`WorkflowText`) its states, whence each is entered, what it takes, its card types, in words
    boards.card_type("livraison", "idea")        # (`CardTypeText`) one card type in words ("" the first): artifacts, decisions, journal; both
                                                 # from the active definition alone, what an orchestrator is sent to read, not told
    boards.workdir("livraison")                  # where its cards' orchestrators work: its clone once there, else the instance's
    boards.group("livraison", GroupIssues(id="backlog", assignee="@me", milestone="v5")); boards.ungroup("livraison", "backlog")
    boards.issues("livraison", "backlog")       # the issues of one of its issue groups, read on GitHub now: what a card is armed from
    checked_id("livraison"); checked_state("doing")    # a board's id, a state: their form, the words a card speaks too
    rules.cards.demand(facts, "", ["shots"], ["proto"])    # a demand for the next step (or `to` one ahead): artifacts required or optional, or refused
    rules.cards.ask_steps(facts)                 # (`StepView`) the steps a demand may aim at: ahead on the path, applying demands
    rules.cards.demands(facts)                   # (`DemandedView`) the artifacts demanded for the card: required, deposited, missing, asked anyway
    fold(lines)                                  # what a board reads of a journal (any brick's lines): the last deposit of each type, the last decision of each,
                                                 # the last demand for each state
    ICONS; COLORS                                # the icons and the colours a board may take for its look
    boards.sync()                                # the engine's pass over the boards' folder
    BoardLimits()                                # the most a caller may type where the console asks it: an id's length

    Issue, IssueGroup, Pull             what the seams that read GitHub take and give (`Boards(github=…, pulls=…)`, fakes in the tests)
    boards.is_pull(url)                 whether a link is a pull request of GitHub
    boards.pull(url)                    the state of a pull request, read on GitHub now (None when it cannot be said)
    read_post(value, at, function, agents)   a post declared outside a board's file (the instance's), in the grammar of a board's
    FUNCTIONS                           the posts a board gives (board-master, stage-master, task-master, orchestrator, lane-master), the words of
                                         an agent's function, which `build.py` hands to Agent (ADR 0042)
    wire(ledger, settings, sessions, assignments, cards=)    the brick on the ledger and on the instance's `boards/` folder, above
                                         Agent and Session; `cards`: what its master is told of a board's cards, the Card brick's words
    SCHEMA_V1…SCHEMA_V13                its tables, entries of the one ledger's migrations (`debussy.schema`)

    DEBUSSY_GH                          the `gh` executable that reads the issues on GitHub, logged in on this machine (default: gh)

Behind it, the brick's own files: model.py (the grammar and the rules of a cycle, pure), records.py (what the ledger keeps of a
board, pure), store.py (its tables), files.py (the definitions' files), clones.py (its clone, a git clone of its repository),
github.py (its repository's issues, read by `gh`), service.py (`Boards`), rules.py (`Rules`, the rules a definition read once judges
by), views.py (what crosses the interface).
Refusals are `kernel.errors.DomainError`s."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from debussy.agent import Assignments
from debussy.board.files import FOLDER, BoardFiles
from debussy.board.github import Gh
from debussy.board.grammar import post as read_post
from debussy.board.model import (
    AUTHOR_ROLE,
    AWAITS,
    COLORS,
    CORE_KINDS,
    DIRECTOR_ONLY,
    FUNCTIONS,
    ICONS,
    MASTER_ROLE,
    ORCHESTRATOR_ROLE,
    ActivityWord,
    Doing,
    Facts,
    Issue,
    IssueGroup,
    Line,
    Post,
    Pull,
    Works,
    checked_id,
    checked_state,
    fold,
)
from debussy.board.poste import ENTRY as REQUEST_ENTRY
from debussy.board.poste import INSTANCE as POSTE_INSTANCE
from debussy.board.rules import Rules, core_agents
from debussy.board.service import Boards
from debussy.board.store import (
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
)
from debussy.board.views import (
    CAPACITY_MAX,
    ApplyPreset,
    ArtifactTypeView,
    BoardDetail,
    BoardLimits,
    BoardLineView,
    BoardListing,
    BoardView,
    CapacityView,
    CardTypeText,
    CardTypeView,
    Checked,
    CloneView,
    ColumnView,
    DecisionView,
    DemandedView,
    Describe,
    Designate,
    FileView,
    GroupIssues,
    IssueGroups,
    IssueGroupView,
    IssueView,
    JournalKindView,
    MakeClone,
    MoveView,
    NewBoard,
    NewType,
    Orchestration,
    PauseView,
    PresetView,
    QueueShareView,
    Recruit,
    RetypeView,
    RoutineView,
    SetCapacity,
    SetPause,
    SetQueueShare,
    StateView,
    StepView,
    Synced,
    TestStepView,
    WaitingView,
    WorkflowText,
)
from debussy.kernel.errors import DomainError
from debussy.kernel.instance import Group
from debussy.kernel.instance import read as read_instance
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


def _groups_of(folder: Path) -> tuple[Group, ...]:
    """The instance's `[[groups]]` as its file says them now (read at each ask: no restart); none while the file does not read."""
    try:
        return read_instance(folder).groups
    except DomainError:
        return ()


def wire(ledger: Ledger, settings: Settings, sessions: Sessions, assignments: Assignments, *, cards: Callable[[str], str]) -> Boards:
    """The brick on the ledger and on the instance's folder of boards (`boards/` in its repository), where its assignments work too, its
    issues read by `gh` (DEBUSSY_GH). Without an instance, there is no folder: boards are read from the ledger, none is created or
    edited. `cards`: what a board's master is told of its cards, in the Card brick's words, which the composition root hands it (a
    brick names none above it)."""
    gh = Gh(settings.env.get("DEBUSSY_GH", "gh"))
    inst = settings.instance
    if inst is None:
        return Boards(ledger, sessions, assignments, None, cards=cards, github=gh.issues, pulls=gh.pull)
    return Boards(
        ledger,
        sessions,
        assignments,
        BoardFiles(inst.folder / FOLDER),
        cwd=str(inst.folder),
        instance=inst.name,
        product=inst.product or "",
        clones_at=settings.runtime / "clones",
        groups=lambda: _groups_of(inst.folder),
        archive=lambda: inst.archive,
        cards=cards,
        github=gh.issues,
        pulls=gh.pull,
    )


__all__ = [
    "AUTHOR_ROLE",
    "AWAITS",
    "CAPACITY_MAX",
    "COLORS",
    "CORE_KINDS",
    "DIRECTOR_ONLY",
    "FUNCTIONS",
    "ICONS",
    "MASTER_ROLE",
    "ORCHESTRATOR_ROLE",
    "POSTE_INSTANCE",
    "REQUEST_ENTRY",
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
    "ActivityWord",
    "ApplyPreset",
    "ArtifactTypeView",
    "BoardDetail",
    "BoardFiles",
    "BoardLimits",
    "BoardLineView",
    "BoardListing",
    "BoardView",
    "Boards",
    "CapacityView",
    "CardTypeText",
    "CardTypeView",
    "Checked",
    "CloneView",
    "ColumnView",
    "DecisionView",
    "DemandedView",
    "Describe",
    "Designate",
    "Doing",
    "Facts",
    "FileView",
    "GroupIssues",
    "Issue",
    "IssueGroup",
    "IssueGroupView",
    "IssueGroups",
    "IssueView",
    "JournalKindView",
    "Line",
    "MakeClone",
    "MoveView",
    "NewBoard",
    "NewType",
    "Orchestration",
    "PauseView",
    "Post",
    "PresetView",
    "Pull",
    "QueueShareView",
    "Recruit",
    "RetypeView",
    "RoutineView",
    "Rules",
    "SetCapacity",
    "SetPause",
    "SetQueueShare",
    "StateView",
    "StepView",
    "Synced",
    "TestStepView",
    "WaitingView",
    "WorkflowText",
    "Works",
    "checked_id",
    "checked_state",
    "core_agents",
    "fold",
    "read_post",
    "wire",
]
