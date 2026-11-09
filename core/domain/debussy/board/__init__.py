"""board: the Board brick. A board says what its cards' states mean: its states, in order, the one a card is born in, whence a card
may enter each and what it takes (its conditions), its columns, its card types (what each card carries: artifacts, decisions, journal
kinds, an orchestrator), the repository its cards move forward (the instance's Product by default), its look (an icon and a colour,
to tell it apart), and its master, the agent it owns that watches over it. Its definition is a TOML file of the instance (`boards/<id>.toml`, the grammar is
`model`'s): an agent writes it when the Director asks for a board, and the Director edits it; the ledger keeps that the board exists,
its active definition, the last valid text of its file, and the path designated for its **clone**, a git clone of its repository on
this machine (Debussy's, in the instance's runtime, when none is). Boards live in an instance only.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.board import Boards, Facts, NewBoard
    boards.create(NewBoard(id="livraison", name="Livraison", brief="…"), caller)   # its author, an agent, writes boards/livraison.toml
    boards.check(text)                           # a definition read as a board, or its first mistake
    boards.get("livraison"); boards.list(query="livr")    # what the ledger keeps: cheap, the console polls them
    boards.file("livraison")                     # its file beside its active definition: a read of the folder, of its own
    boards.edit("livraison", text, caller)       # the whole definition, checked; a mistake is refused, the file left as it was
    boards.tell("livraison", "Où en est-on ?", caller)    # its master, started on the first message
    boards.designate("livraison", "/srv/livraison", caller); boards.clone("livraison", caller)   # its clone on this machine
    boards.view("livraison"); boards.first("livraison"); boards.admit("livraison", Facts(state="todo"), "doing")    # what the Card brick asks
    boards.moves("livraison", facts)             # each other state, and why the card may not enter it now (empty: it may)
    boards.card_type("livraison", "idea"); boards.artifact("livraison", facts, "diff")    # a card type; a type of artifact of the card's
    boards.allow("livraison", facts, "framing", "go", "", director=True); boards.write("livraison", facts, "question", "session")
    boards.awaited("livraison", facts); boards.orchestration("livraison", "idea")    # the decisions a card awaits; its orchestrator
    checked_id("livraison"); checked_state("doing")    # a board's id, a state: their form, the words a card speaks too
    ICONS; COLORS                                # the icons and the colours a board may take for its look
    boards.sync()                                # the engine's pass over the boards' folder
    BoardLimits()                                # the most a caller may type where the console asks it: an id's length

    wire(ledger, settings, sessions, agents, cards=)    the brick on the ledger and on the instance's `boards/` folder, above
                                         Agent and Session; `cards`: what its master is told of a board's cards, the Card brick's words
    SCHEMA_V1, SCHEMA_V2                its tables, entries of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (the grammar and the rules, pure), store.py (its tables), files.py (the definitions' files),
clones.py (its clone, a git clone of its repository), service.py (`Boards`), views.py (what crosses the interface). Refusals are `kernel.errors.DomainError`s."""

from __future__ import annotations

from collections.abc import Callable

from debussy.agent import Agents
from debussy.board.files import FOLDER, BoardFiles
from debussy.board.model import (
    AUTHOR_ROLE,
    AWAITS,
    COLORS,
    CORE_KINDS,
    DIRECTOR_ONLY,
    FAILED,
    ICONS,
    MASTER_ROLE,
    ORCHESTRATOR_ROLE,
    Facts,
    checked_id,
    checked_state,
)
from debussy.board.service import Boards
from debussy.board.store import SCHEMA_V1, SCHEMA_V2
from debussy.board.views import (
    ActivityView,
    Allowed,
    ArtifactTypeView,
    BoardDetail,
    BoardLimits,
    BoardListing,
    BoardView,
    CardTypeView,
    Checked,
    CloneView,
    ColumnView,
    DecisionView,
    Designate,
    FileView,
    JournalKindView,
    MasterView,
    MoveView,
    NewBoard,
    OptionView,
    Orchestration,
    OrchestratorView,
    Pending,
    StateView,
    Synced,
    Unloaded,
)
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


def wire(ledger: Ledger, settings: Settings, sessions: Sessions, agents: Agents, *, cards: Callable[[str], str]) -> Boards:
    """The brick on the ledger and on the instance's folder of boards (`boards/` in its repository), where its agents work too.
    Without an instance, there is no folder: boards are read from the ledger, none is created or edited. `cards`: what a board's
    master is told of its cards, in the Card brick's words, which the composition root hands it (a brick names none above it)."""
    inst = settings.instance
    if inst is None:
        return Boards(ledger, sessions, agents, None, cards=cards)
    return Boards(
        ledger,
        sessions,
        agents,
        BoardFiles(inst.folder / FOLDER),
        cwd=str(inst.folder),
        instance=inst.name,
        product=inst.product or "",
        clones_at=settings.runtime / "clones",
        cards=cards,
    )


__all__ = [
    "AUTHOR_ROLE",
    "AWAITS",
    "COLORS",
    "CORE_KINDS",
    "DIRECTOR_ONLY",
    "FAILED",
    "ICONS",
    "MASTER_ROLE",
    "ORCHESTRATOR_ROLE",
    "SCHEMA_V1",
    "SCHEMA_V2",
    "ActivityView",
    "Allowed",
    "ArtifactTypeView",
    "BoardDetail",
    "BoardFiles",
    "BoardLimits",
    "BoardListing",
    "BoardView",
    "Boards",
    "CardTypeView",
    "Checked",
    "CloneView",
    "ColumnView",
    "DecisionView",
    "Designate",
    "Facts",
    "FileView",
    "JournalKindView",
    "MasterView",
    "MoveView",
    "NewBoard",
    "OptionView",
    "Orchestration",
    "OrchestratorView",
    "Pending",
    "StateView",
    "Synced",
    "Unloaded",
    "checked_id",
    "checked_state",
    "wire",
]
