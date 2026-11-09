"""board: the Board brick. A board says what its cards' states mean: its states, in order, whence a card may enter each, which ones
end a card (its outcome), its card types (each a path among its states, where a card is born in the first), its columns, its types of
artifact, the repository its cards move forward (the instance's Product by default), and its
master, the session it owns that watches over it. Its definition is a TOML file of the instance (`boards/<id>.toml`, the grammar is
`model`'s): a session writes it when the Director asks for a board, and the Director edits it; the ledger keeps that the board exists,
its active definition, the last valid text of its file, and the path designated for its **clone**, a git clone of its repository on
this machine (Debussy's, in the instance's runtime, when none is). Boards live in an instance only.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.board import Boards, NewBoard
    boards.create(NewBoard(id="livraison", name="Livraison", brief="…"), caller)   # its author session writes boards/livraison.toml
    boards.check(text)                           # a definition read as a board, or its first mistake
    boards.get("livraison"); boards.list(query="livr"); boards.active()   # active(): from the ledger alone, cheap to poll
    boards.edit("livraison", text, caller)       # the whole definition, checked; a mistake is refused, the file left as it was
    boards.tell("livraison", "Où en est-on ?", caller)    # its master, started on the first message
    boards.designate("livraison", "/srv/livraison", caller); boards.clone("livraison", caller)   # its clone on this machine
    boards.ask_type("livraison", NewType(id="analyse", brief="…"), caller)   # its author session writes the type in its file
    boards.birth("livraison", "analyse")         # what the Card brick asks: the type and the state a new card is born in,
    boards.admit("livraison", "analyse", "todo", "doing")    # whether a card may move, or change type, and why not
    boards.moves("livraison", "analyse", "todo"); boards.retype(…); boards.retypes(…); boards.outcome("livraison", "done")
    checked_id("livraison"); checked_state("doing"); checked_type("analyse")   # their form, the words a card speaks too
    boards.sync()                                # the engine's pass over the boards' folder

    wire(ledger, settings, sessions)    the brick on the ledger and on the instance's `boards/` folder, beside the Session brick
    SCHEMA_V1, SCHEMA_V2                its tables, entries of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (the grammar and the rules, pure), store.py (its tables), files.py (the definitions' files),
clones.py (its clone, a git clone of its repository), service.py (`Boards`), views.py (what crosses the interface). Refusals are `kernel.errors.DomainError`s."""

from __future__ import annotations

from debussy.board.files import FOLDER, BoardFiles
from debussy.board.model import AUTHOR_ROLE, MASTER_ROLE, Outcome, checked_id, checked_state, checked_type
from debussy.board.service import Boards
from debussy.board.store import SCHEMA_V1, SCHEMA_V2
from debussy.board.views import (
    ArtifactTypeView,
    BoardDetail,
    BoardListing,
    BoardView,
    Checked,
    CloneView,
    ColumnView,
    Designate,
    FileView,
    MasterView,
    MoveView,
    NewBoard,
    NewType,
    Pending,
    RetypeView,
    StateView,
    Synced,
    TypeView,
    Unloaded,
)
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


def wire(ledger: Ledger, settings: Settings, sessions: Sessions) -> Boards:
    """The brick on the ledger and on the instance's folder of boards (`boards/` in its repository), where its sessions work too.
    Without an instance, there is no folder: boards are read from the ledger, none is created or edited."""
    inst = settings.instance
    if inst is None:
        return Boards(ledger, sessions, None)
    return Boards(
        ledger,
        sessions,
        BoardFiles(inst.folder / FOLDER),
        cwd=str(inst.folder),
        instance=inst.name,
        product=inst.product or "",
        clones_at=settings.runtime / "clones",
    )


__all__ = [
    "AUTHOR_ROLE",
    "MASTER_ROLE",
    "SCHEMA_V1",
    "SCHEMA_V2",
    "ArtifactTypeView",
    "BoardDetail",
    "BoardFiles",
    "BoardListing",
    "BoardView",
    "Boards",
    "Checked",
    "CloneView",
    "ColumnView",
    "Designate",
    "FileView",
    "MasterView",
    "MoveView",
    "NewBoard",
    "NewType",
    "Outcome",
    "Pending",
    "RetypeView",
    "StateView",
    "Synced",
    "TypeView",
    "Unloaded",
    "checked_id",
    "checked_state",
    "checked_type",
    "wire",
]
