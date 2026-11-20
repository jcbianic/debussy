"""poste: the model of a post's board (ADR 0051), pure. A board whose file says `model = "poste"` takes its whole definition from `TEXT`,
the core's, the same for every post; its cards are the **requests** made of the post, and its `for` says whose: `"instance"` or
`"steward:<board>"` (card 58: the id of such a board says nothing, `for` does). `stub(name, for)` is the file such a board starts from;
`addressee_of(text)` reads whose requests a file holds, even a file that no longer reads. `INSTANCE` and `master_of(board)` are the ids
the core composed for these boards before `for`, kept for the transition that gives their files a `for`; a new board of post has an
id emitted like any board's (ADR 0076); `MODELS` the models a file may take."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Mapping

NAME = "poste"
INSTANCE = "poste-instance"  # the board of the Instance Steward's requests
MODEL_LINE = re.compile(rf'^model\s*=\s*"{NAME}"[ \t]*(?:#[^\n]*)?$', re.MULTILINE)  # the line of `[board]` that takes the model
ID_MAX = 40  # the longest id of a board, `model.ID_MAX` (this module is pure and leans on none)
ID = re.compile(rf"[a-z0-9][a-z0-9._-]{{0,{ID_MAX - 1}}}")  # what an id of a board is, `model.ID`
COMPOSED = "poste-"  # what the core composed these ids from before `for`, to remove with them (card 58, tranche 5)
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
    return f"{COMPOSED}{STORED}{board}"


def composed_for(old: str, boards: Mapping[str, str]) -> str | None:
    """What the `for` of a post's board at the id the core composed (`poste-instance`, `poste-master-<board>`) would say, with the ids the
    migration drew (`boards`: new id by old id; a board that is gone is cited as it was); None for any other id. The migration writes it to the
    files that predate `for`, to remove with the transition (card 58)."""
    if old == INSTANCE:
        return "instance"
    if old.startswith(f"{COMPOSED}{STORED}") and (board := old[len(f"{COMPOSED}{STORED}") :]):
        return f"steward:{boards.get(board, board)}"
    return None


def stub(name: str, requests_for: str = "") -> str:
    """The file of a post's board: the model it takes, the name it is shown by and, unless empty, whose requests it holds (`for`)."""
    text = f'[board]\nmodel = "{NAME}"\nname = {json.dumps(name, ensure_ascii=False)}\n'
    return text + (f'for = "{requests_for}"\n' if requests_for else "")


def addressed(value: object) -> tuple[str, str] | None:
    """What a `for` says: `("instance", "")`, or `("steward", <board>)` for `"steward:<board>"`; None for any other value."""
    if value == "instance":
        return ("instance", "")
    if isinstance(value, str) and value.startswith("steward:") and ID.fullmatch(board := value[len("steward:") :]):
        return ("steward", board)
    return None


def _board_table(text: str) -> dict[str, object]:
    try:
        head = tomllib.loads(text).get("board")
    except tomllib.TOMLDecodeError:
        return {}
    return head if isinstance(head, dict) else {}


def takes_model(text: str) -> bool:
    """A file says `model = "poste"`: read as TOML alone, so a file whose definition no longer reads is still a post's board."""
    return _board_table(text).get("model") == NAME


def addressee_of(text: str) -> tuple[str, str] | None:
    """Whose requests the file `text` holds, by its `for`; None for a file that is no post's board or says nothing yet."""
    return addressed(_board_table(text).get("for")) if takes_model(text) else None


def with_for(text: str, requests_for: str) -> str | None:
    """`text`, a file that takes the model, with the line `for` after its `model` line and nothing else touched; None when there is no such line."""
    return found.sub(lambda m: f'{m[0]}\nfor = "{requests_for}"', text, count=1) if (found := MODEL_LINE).search(text) else None
