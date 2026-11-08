"""board: the Board brick. A board says what its cards' states mean: its states, in order, the one a card is born in, whence a card
may enter each and what must hold for it to enter, its columns, its types of artifact, and its master, the session it owns that
watches over it. Its definition is a TOML file of the instance (`boards/<id>.toml`, the grammar is `model`'s), which the Director edits;
the ledger keeps that the board exists and its active definition, the last valid text of its file.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.board import Boards, NewBoard, Facts
    boards.create(NewBoard(id="livraison", name="Livraison"), caller)    # BoardView: its states, columns, master…
    boards.get("livraison"); boards.list(query="livr")
    boards.edit("livraison", text, caller)       # the whole definition, checked; a mistake is refused, the file left as it was
    boards.tell("livraison", "Où en est-on ?", caller)    # its master, started on the first message
    boards.first("livraison"); boards.admit("livraison", Facts(state="todo"), "doing")    # what the Card brick asks
    boards.sync()                                # the engine's pass over the boards' folder

    wire(ledger, settings, sessions)    the brick on the ledger and on the instance's `boards/` folder, beside the Session brick
    SCHEMA_V1                           its table, an entry of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (the grammar and the rules, pure), store.py (its table), files.py (the definitions' files),
service.py (`Boards`), views.py (what crosses the interface). Refusals are `kernel.errors.DomainError`s.

DEBUSSY_BOARDS   the folder of the boards' files (default: the instance's `boards/`; without an instance, <runtime>/boards)"""

from __future__ import annotations

from pathlib import Path

from debussy.board.files import BoardFiles
from debussy.board.model import MASTER_ROLE, Facts
from debussy.board.service import Boards
from debussy.board.store import SCHEMA_V1
from debussy.board.views import (
    ArtifactTypeView,
    BoardDetail,
    BoardListing,
    BoardView,
    ColumnView,
    FileView,
    MasterView,
    NewBoard,
    StateView,
    Synced,
    Unloaded,
)
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


def folder(settings: Settings) -> Path:
    """Where the boards' files are: `DEBUSSY_BOARDS`, else the instance's `boards/`, else the runtime's (Debussy running bare)."""
    if named := settings.env.get("DEBUSSY_BOARDS"):
        return Path(named)
    return (settings.instance.folder if settings.instance else settings.runtime) / "boards"


def wire(ledger: Ledger, settings: Settings, sessions: Sessions) -> Boards:
    """The brick on the ledger and its folder; a board's master works in the instance's folder."""
    cwd = str(settings.instance.folder) if settings.instance else ""
    return Boards(ledger, sessions, BoardFiles(folder(settings)), cwd=cwd)


__all__ = [
    "MASTER_ROLE",
    "SCHEMA_V1",
    "ArtifactTypeView",
    "BoardDetail",
    "BoardFiles",
    "BoardListing",
    "BoardView",
    "Boards",
    "ColumnView",
    "Facts",
    "FileView",
    "MasterView",
    "NewBoard",
    "StateView",
    "Synced",
    "Unloaded",
    "folder",
    "wire",
]
