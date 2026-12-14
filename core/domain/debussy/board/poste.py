"""poste: the model of a post's board (ADR 0051), pure. A board whose file says `model = "poste"` takes its whole definition from `TEXT`,
the core's, the same for every post; its cards are the **requests** made of the post, and its `for` says whose: `"instance"` or
`"steward:<board>"` (card 58: the id of such a board says nothing, `for` does). `stub(name, for)` is the file such a board starts from;
`addressee_of(text)` reads whose requests a file holds, even a file that no longer reads. A board of post has an id emitted like any
board's (ADR 0076); `MODELS` the models a file may take."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Mapping
from functools import lru_cache

NAME = "poste"
ID_MAX = 40  # the longest id of a board, `card.BOARD_ID_MAX` (this module is pure and leans on none)
ID = re.compile(rf"[a-z0-9][a-z0-9._-]{{0,{ID_MAX - 1}}}")  # what an id of a board is, `card.BOARD_ID`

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


@lru_cache(maxsize=64)
def _board_table(text: str) -> Mapping[str, object]:
    """The `[board]` table of a file, read once per text (as `service._parsed` reads a definition): the pass asks it of every file at each
    pass. Shared by its callers, so read-only."""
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
