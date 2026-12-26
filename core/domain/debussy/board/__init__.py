"""board: the Board brick. A board says what its cards' states mean: its states, in order, the one a card is born in, whence a card
may enter each and what it takes (its conditions), its columns, its card types (what each card carries: artifacts, decisions, journal
kinds, a handler), the repositories its cards move forward (one by default, the instance's Product when its file names none: ADR 0056), its look (an icon and a colour,
to tell it apart), and its steward, the agent it owns that watches over it. Its definition is a TOML file of the instance (`boards/<id>.toml`, the grammar is
`grammar`'s): an agent writes it when the Director asks for a board, and the Director edits it; the ledger keeps that the board exists,
its active definition, the last valid text of its file, the path designated for the **clone** of each of its repositories, its folder
on this machine (in the instance's runtime when none is designated, made there by whoever works on its cards), its **issue groups**, the issues of its repository on GitHub,
by their filters, that a card may be armed from (both this machine's, never in the file), and its **journal**, what happened to it,
each line signed. Boards live in an instance only. An instance that has an own board (`self = true`) has no board of post: the requests of its
posts are the own board's cards (ADR 0101), `sync` writes no file of post and `delete` lets the remaining ones go.

A board carries its own context (ADR 0121): a **guide**, a Markdown file of the instance (`[board] guide`), and for each agent of its team the
instructions it gives it (`[team.<agent>] instructions`). `Boards.guidance(board, agent)` gives the first, what a lot means on the board (`[lots] meaning`, ADR 0123 D8), then the second, which the launch of
a session born under the board appends to the agent's own instructions.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension). `Boards` is the boards themselves: their files, their definitions, what is said to their stewards; what has
another reason to change is an interface it holds: `templates`, `stewards`, `routines`, `recruits`, `lots`, `issue_groups` and `pace`:

    from debussy.board import Boards, NewBoard
    made = boards.create(NewBoard(name="Livraison", brief="…"), caller)   # the system emits its id (`made.board`, `k7m2qx`: ADR 0076); its Board Steward, an agent, writes boards/k7m2qx.toml
    boards.check(text)                           # a definition read as a board, with its workflow (states placed, edges), or its first mistake
    boards.get("livraison"); boards.list(query="livr")    # what the ledger keeps: cheap, the console polls them; `list` says of each board what a list draws, `get` a board whole
    boards.issue_groups.on_every_board()         # the issue groups of every board, by its id: one read of the ledger, for who asks them all
    boards.recruits.recruitable("livraison")     # (`Recruitable`) the agents of the instance that are not of its team; boards.recruits.recruit("livraison", NewRecruit(agent="ravel"))  # into the team
    boards.recruits.dismiss("livraison", "ravel")    # out of its `recruits`; refused for a holder
    boards.recruits.on_board("livraison")        # (`Recruit`) its team (ADR 0079): the agents that hold its posts, each once, its steward's holder first, then those its `recruits` lists: a read of the agents' files, of its own
    boards.recruits.talk("livraison", "ravel", "Où en est-on ?", DIRECTOR)   # the Director's conversation with a recruit, held at the board and read-only (card 42); boards.recruits.talks("livraison", "ravel") says them, and how it is held to read
    boards.lots.on_board("livraison"); boards.lots.set("livraison", SetLot(name="1.9.0", goal="…"), caller)   # its lots (ADR 0123), the ledger's; `rename`, `remove`, and `talk`, the conversations with a lot's steward
    boards.conversations()                       # (`BoardConversation`) the conversations with the steward and the recruits of every working board, from the ledger alone: the Home's (card 205)
    boards.versions("livraison")                 # (`BoardVersions`) the last versions of its file, who wrote each and its lines, or why there is none
    boards.file("livraison")                     # its file beside its active definition: a read of the folder, of its own
    boards.edit("livraison", text, caller)       # the whole definition, checked; a mistake is refused, the file left as it was
    boards.tell("livraison", "Où en est-on ?", caller)    # its steward, started on the first message; the journal keeps it
    boards.hide("livraison", True, caller)       # the board hidden from the sidebar of this named Director, and no one else's (card 287); `list(caller=caller)` says `hidden` for them
    boards.pace.set_capacity("livraison", SetCapacity(value=3), caller); boards.pace.capacity("livraison")    # how many cards work at once (0: no limit)
    boards.pace.set_queue_share("livraison", SetQueueShare(value=1), caller); boards.pace.queue_share("livraison")   # how many of its jobs the queue runs at once (0: none)
    boards.templates.offered(); boards.templates.preview("flux", "acme/boards"); boards.templates.pull("flux", DIRECTOR, "acme/boards", version)   # the library's kind `board` (ADR 0093, D5): what a source offers, its screen of trust (written nowhere), and the file pulled at an emitted id
    boards.test_steps("livraison")               # [TestStepView]: the steps `debussy test` runs for its cards, in order (`[[test]]`, ADR 0052)
    boards.pace.set_capacity("livraison", SetCapacity(value=1, state="landing"))  # how many may be at one state; boards.pace.state_capacity("livraison")
    boards.pace.set_pause("livraison", SetPause(state="landing", paused=True))   # no card is placed at it any more; boards.pace.state_pause("livraison")
    boards.pace.apply_preset("livraison", ApplyPreset(preset="cadrage"))   # a preset of its file applied at once (ADR 0054)
    boards.pace.set_pause("livraison", SetPause(paused=True))                    # the board starts nothing new (ADR 0048); boards.pace.paused("livraison")
    boards.ask_type("livraison", NewType(id="analyse", brief="…"), caller)   # its steward writes the card type in its file
    boards.note("livraison", "Deux cartes attendent la revue.", caller)    # a line of its journal, a session's (never the Director's)
    boards.designate("livraison", "/srv/livraison", caller)    # where its default repository's clone is on this machine
    boards.repositories("livraison")             # its repositories, the default one first, each with its clone's path and whether it is there
    boards.routines.on_board("livraison")        # (`Routines`) its routines, each where it is: its last card, when it is due, what holds it back (ADR 0041)
    boards.routines.switch("livraison", "hygiene", False, caller)    # a routine switched off on this machine (the ledger's, never the board's file)
    boards.stewards.on_board("livraison")        # what watches a board: each steward, its post, its cost, its keepers and the cards each keeps, the try n of N, the reliefs of a stage steward (cards 56, 80, 410)
    boards.stewards.relieve("livraison", "watch", "why", "task-livraison-1", caller)   # a steward relieved now by the Director (card 80)
    boards.stewards.switch("livraison", "watch", False, caller)   # a steward's post (`watch`, `stage:<state>`) switched off on this machine, and what watches the board as it is now (card 410); boards.holding("livraison") says what is set aside: the ledger alone, which Card reads
    boards.sweep()                               # (`Opened`) its pass over the routines: each one due opens its card, through Card (ADR 0065, D5)
    boards.own()                                 # the id of the instance's own board, the one whose file says `self = true`, "" when none does (card 168)
    rules = boards.rules("livraison")            # what is its own, its active definition read once (`Rules`): its name, its icon, its routines
    rules.cards.handler("idea"); rules.cards.stage("review"); rules.cards.watch()    # (`Posts`) what its posts give: a handler,
                                                 # a stage steward, a task steward, each an agent drawn and its brief
    rules.routines                               # (`RoutineView`) the routines it declares: every, type, title, brief, when quota and places
    cycles = boards.cycles("livraison")          # (`debussy.cycle.Cycles`) its cycles, read the same way: the module Cycle's judgement of its
                                                 # cards, what `build.py` hands Card as `cycle_for` (ADR 0065, D10)
    boards.workflow("livraison")                 # (`WorkflowText`) its states, whence each is entered, what it takes, its card types, in words
    boards.card_type("livraison", "idea")        # (`CardTypeText`) one card type in words ("" the first): artifacts, decisions, journal; both
                                                 # from the active definition alone, what a handler is sent to read, not told
    boards.workdir("livraison")                  # where its cards' handlers work: its clone once there, else the instance's
    boards.issue_groups.set("livraison", GroupIssues(id="backlog", assignee="@me", milestone="v5")); boards.issue_groups.remove("livraison", "backlog")
    boards.issue_groups.source("livraison", "backlog")  # (`IssueSource`) one of its issue groups and the repository it reads: what Card reads GitHub by
    cycles.cards.demand(facts, "", ["shots"], ["proto"])    # a demand for the next step (or `to` one ahead): artifacts required or optional, or refused
    cycles.cards.ask_steps(facts)                 # (`StepView`) the steps a demand may aim at: ahead on the path, applying demands
    cycles.cards.demands(facts)                   # (`DemandedView`) the artifacts demanded for the card: required, deposited, missing, asked anyway
    cycles.cards.pending(facts)                   # the types demanded and not served yet, their step still ahead: {type: "required"|"optional"}
    ICONS; COLORS                                # the icons and the colours a board may take for its look
    boards.sync()                                # the engine's pass over the boards' folder
    boards.orphans()                             # (`Orphan`) the references of the files and of `[[groups]]` that lead nowhere (card 322): a `for`, a post, a recruit, a group; it says, corrects nothing
    BoardLimits()                                # the most a caller may type where the console asks it: an id's length (a card's board)

    read_post(value, at, function, agents)   a post declared outside a board's file (the instance's), in the grammar of a board's
    FUNCTIONS                           the posts a board gives (board-steward, stage-steward, task-steward, handler), the words of
                                         an agent's function, which `build.py` hands to Agent (ADR 0042)
    THREADS                             what a thread a board gives its agents says (`steward`, `stage:<state>`, `task:<n>`), which `build.py`
                                         hands to Agent for a session's label (card 87)
    wire(ledger, settings, assignments)    the brick on the ledger and on the instance's `boards/` folder, above Card (ADR 0065, D1): it
                                         names no Session (its agents' sessions, their names and what they said are read through Agent)
    SCHEMA_V1…SCHEMA_V25                its tables, entries of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (its words that are not its cycle's, pure), definition.py and grammar.py (its file, read
into a definition and the module Cycle's values), records.py (what the ledger keeps of a
board, pure), store.py (its tables), files.py (the definitions' files),
service.py (`Boards`), reading.py (what every part of the brick reads of one board: its row, its active definition, its place on this machine), journal.py (`BoardJournal`, its lines written, and read back for the module Journal), definitions.py (`Definitions`, the boards' files kept in step with the ledger), templates.py (`BoardTemplates`, the board templates a library offers and their pull), handover.py (`Handover`, the conversations that hold a board's posts, from birth to relief), rules.py (`Rules`, what is its own on a definition read once), stewards.py (`BoardStewards`, what watches the board, read, relieved or switched, and the two passes that tell its stewards what enters their state or stalls) with notices.py (what each is told, pure) and reliefs.py (what the view shows of them, pure), routines.py (`BoardRoutines`, the cards a board opens by itself), recruits.py (`BoardRecruits`, its team, chosen then spoken with), lots.py (`BoardLots`, its lots, and the conversations with their stewards), issue_groups.py (`BoardIssueGroups`, the groups of issues and of pull requests its cards are armed from), pace.py (`BoardPace`, how much of its work this machine lets go on at once), views.py (what crosses the interface).
Refusals are `kernel.errors.DomainError`s.

`versions.py`: the commits of a board's file made into its versions (card 677), pure: authors, message, lines.
`poste.py`: the model of a post's board (ADR 0051), pure.
`preview.py`: the screen of trust of a board a library offers (ADR 0093, D5), pure: what the grammar read of its file, what the
    instance answers for each agent its posts take, and the tree of what it depends on, put in one view.
`prompts.py`: what the Board brick tells its agents first (the data of their birth, where to read it again and, for now, the
    grammars pushed to the stewards that write a board's file; never what to do, which is their agent's instructions, written in
    the instance's agent from a template: ADR 0017, A12), pure: the steward of a board (`brief`; when its board is initiated,
    `founding`; when its file no longer reads, `unreadable` and `repair`; when it is asked a card type, `type_prompt`), the
    handler of a card (`handler`, which sends it to `workflow` and `card_type`, the board's two reads), the stage steward of a
    state (`stage`) and a task steward (`task_steward`).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from debussy.agent import Assignments
from debussy.board.files import FOLDER, BoardFiles
from debussy.board.grammar import post as read_post
from debussy.board.model import (
    COLORS,
    CORE_KINDS,
    FUNCTIONS,
    HANDLER_ROLE,
    ICONS,
    STEWARD_ROLE,
    THREADS,
    confined,
    post_of,
)
from debussy.board.poste import ENTRY as REQUEST_ENTRY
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
)
from debussy.board.views import (
    CAPACITY_MAX,
    ApplyPreset,
    BoardConversation,
    BoardCreated,
    BoardDetail,
    BoardLimits,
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
    Designate,
    FileView,
    GroupIssues,
    IssueGroups,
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
    PresetView,
    QueueShareView,
    Recruit,
    Recruitable,
    Removal,
    Routines,
    RoutineState,
    SetCapacity,
    SetLot,
    SetPause,
    SetQueueShare,
    Stewards,
    Synced,
    Talks,
    TestStepView,
    WorkflowText,
)
from debussy.card import Cards, IssueGroupView
from debussy.kernel.draft import Draft
from debussy.kernel.errors import DomainError
from debussy.kernel.instance import FILE, Group, artifacts_first, routines_live
from debussy.kernel.instance import read as read_instance
from debussy.kernel.settings import Settings
from debussy.kernel.signature import Revision
from debussy.kernel.sqlite import Ledger
from debussy.kernel.stamp import stat_stamp
from debussy.library import Upstream


def _groups_of(folder: Path) -> tuple[Group, ...]:
    """The instance's `[[groups]]`; none while its file does not read."""
    try:
        return read_instance(folder).groups
    except DomainError:
        return ()


def _first_of(folder: Path) -> tuple[str, ...]:
    """The instance's `[artifacts] first`; none while its file does not read."""
    return tuple(artifacts_first(folder).first)


def _as_it_stands[T](folder: Path, read: Callable[[Path], T]) -> Callable[[], T]:
    """What `read` reads in the instance's file, as the file says it now (no restart): opened once it moved, a `stat` else, since what the
    console polls asks it."""
    kept: tuple[str, T] | None = None

    def asked() -> T:
        nonlocal kept
        at = stat_stamp([folder / FILE])  # before the read: a write meanwhile is read again, never missed
        if kept is None or kept[0] != at:
            kept = at, read(folder)
        return kept[1]

    return asked


def wire(
    ledger: Ledger,
    settings: Settings,
    assignments: Assignments,
    *,
    history: Callable[[Path, str, int], list[Revision] | None],
    cards: Callable[[], Cards] | None = None,
    quota: Callable[[str], bool] = lambda worst: True,
    upstream: Upstream | None = None,
    draft: Draft | None = None,
    stamp: Callable[[], str] = lambda: "",
) -> Boards:
    """The brick on the ledger and on the instance's folder of boards (`boards/` in its repository), where its assignments work too.
    Without an instance, there is no folder: boards are read from the ledger, none is created or
    edited. On a ledger created now, the boards already in the folder, at the form of an emitted id, are adopted. `cards`: the Card brick, below (ADR 0065, D1), handed late (it is wired after Board), and `quota`: whether the account's quota is at worst a level (`Accounts.within`), what a board's routines, its deletion, its team and its stewards' relief ask of its cards (by their brick's names); Debussy's pause is the settings'. `stamp`: where the instance's files stand, so that `sync` reads them again once one was written. `history`: the commits of a
    file of the instance's repository (`git.history`), what `versions` reads; with no instance, no file has any."""
    inst = settings.instance
    if inst is None:
        return Boards(
            ledger,
            assignments,
            None,
            cards=cards,
            paused=settings.paused,
            quota=quota,
        )
    return Boards(
        ledger,
        assignments,
        BoardFiles(inst.folder / FOLDER),
        cwd=str(inst.folder),
        instance=inst.name,
        product=inst.product or "",
        clones_at=settings.runtime / "clones",
        folders_at=settings.runtime / "boards",
        groups=_as_it_stands(inst.folder, _groups_of),
        first=_as_it_stands(inst.folder, _first_of),
        bound=_as_it_stands(inst.folder, routines_live),
        archive=lambda: inst.archive,
        cards=cards,
        paused=settings.paused,
        quota=quota,
        upstream=upstream,
        draft=draft,
        stamp=stamp,
        history=history,
    )


__all__ = [
    "CAPACITY_MAX",
    "COLORS",
    "CORE_KINDS",
    "FUNCTIONS",
    "HANDLER_ROLE",
    "ICONS",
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
    "STEWARD_ROLE",
    "THREADS",
    "ApplyPreset",
    "BoardConversation",
    "BoardCreated",
    "BoardDetail",
    "BoardFiles",
    "BoardLimits",
    "BoardLineView",
    "BoardListing",
    "BoardOffer",
    "BoardPreview",
    "BoardVersions",
    "BoardView",
    "Boards",
    "CapacityView",
    "CardTypeText",
    "Checked",
    "CloneView",
    "Describe",
    "Designate",
    "FileView",
    "GroupIssues",
    "IssueGroupView",
    "IssueGroups",
    "LotTalk",
    "LotView",
    "Lots",
    "NewBoard",
    "NewIncident",
    "NewRecruit",
    "NewType",
    "Opened",
    "Orphan",
    "PauseView",
    "PresetView",
    "QueueShareView",
    "Recruit",
    "Recruitable",
    "Removal",
    "RoutineState",
    "Routines",
    "SetCapacity",
    "SetLot",
    "SetPause",
    "SetQueueShare",
    "Stewards",
    "Synced",
    "Talks",
    "TestStepView",
    "WorkflowText",
    "confined",
    "post_of",
    "read_post",
    "wire",
]
