"""poste: the model of a post's board (ADR 0051), pure. A board whose file says `model = "poste"` takes its whole definition from `TEXT`,
the core's, the same for every post; its cards are the **requests** made of the post. `stub(name)` is the three-line file such a board
starts from; `INSTANCE` and `master_of(board)` are the ids of the boards the core gives the posts, and `MODELS` the models a file may take."""

from __future__ import annotations

import json

NAME = "poste"
INSTANCE = "poste-instance"  # the board of the Instance Steward's requests
PREFIX = "poste-"  # what no board of the instance's own may begin with: the core's
STORED = "master-"  # what follows the prefix in the id of a Board Steward's board, `poste-master-<board>`: a board's id is its key in the ledger, its file and its
# owner (`board:<id>`), so it keeps the word it was born with (ADR 0074, the one exception to the word steward); read and written by `master_of` alone

TEXT = """[board]
name = "Requêtes"
icon = "inbox"
steward = false

[[types]]
id = "requete"
label = "Requête"

[[states]]
id = "cadrage"
label = "Cadrage"
from = ["en-cours", "sans-suite"]

[[states]]
id = "en-cours"
label = "En cours"
from = ["cadrage", "fait"]

[[states]]
id = "fait"
label = "Fait"
from = ["en-cours"]
end = "success"
fold = true

[[states]]
id = "sans-suite"
label = "Sans suite"
from = ["cadrage", "en-cours"]
end = "failure"
fold = true

[[columns]]
id = "cadrage"
label = "Cadrage"
states = ["cadrage"]

[[columns]]
id = "en-cours"
label = "En cours"
states = ["en-cours"]

[[columns]]
id = "termine"
label = "Terminé"
states = ["fait", "sans-suite"]
"""

ENTRY = "cadrage"  # where a request is born and reopened: entering it wakes the post
MODELS = {NAME: TEXT}  # by the name a file gives to `model`
OWN = ("name", "description", "icon", "color")  # what a file that takes a model still says: its look; the rest is the model's


def master_of(board: str) -> str:
    """The id of the board of `board`'s Board Steward's requests: its stored id, which keeps the former word (`STORED`)."""
    return f"{PREFIX}{STORED}{board}"


def stub(name: str) -> str:
    """The file of a post's board: the model it takes and the name it is shown by."""
    return f'[board]\nmodel = "{NAME}"\nname = {json.dumps(name, ensure_ascii=False)}\n'


def addressee(board: str) -> tuple[str, str] | None:
    """Whose requests the core's board `board` holds: `("instance", "")`, or `("steward", <board>)` for a Board Steward's; None for another id."""
    if board == INSTANCE:
        return ("instance", "")
    head = master_of("")
    return ("steward", board.removeprefix(head)) if board.startswith(head) and len(board) > len(head) else None
