"""views: what the module Journal gives back when it reads at a scope (ADR 0070): a `Line` as a person reads it, a `Page` of them. A line
has a closed vocabulary the module defines and its readers fill (its weight, its role, its tone, the end a state leads to); what a kind
of line means, and the sentence that says it, stay with the owner and the console. Nothing here names what holds a journal."""

from __future__ import annotations

from typing import Literal

from debussy.kernel.views import View

type Weight = Literal["fact", "trace"]
type Role = Literal[
    "opens", "moves", "edits", "holds", "keeps", "attaches", "reports", "judges", "asks", "answers", "says", "hands", "closes"
]
type Tone = Literal["green", "not_green", ""]
type End = Literal["success", "failure", ""]

JOURNAL_MAX = 500  # the most lines a page holds


class FileRef(View):
    """The file a line is about: its name, its label (what its owner calls its type) and whether it is an image."""

    name: str
    label: str = ""
    image: bool = False


class Line(View):
    """One line of a journal, as a person reads it. Its place (`id`), when (`at`), who wrote it (`actor`, its key; `actor_name`), the
    owner it belongs to (`owner`, `<kind>:<ref>`; `owner_name`) and the owner it falls under at the scope read (`parent`, opaque, empty:
    none); its kind (opaque) and what it carries (`text`, `note`, the place of the line it answers, `to`; `label`, the owner's word for
    this kind); its closed vocabulary (`weight`, `role`, `tone`); the state its owner was at (`state`, `state_label`, its `state_rank` in
    the owner's course, -1 for none, `state_ranks`, how many states there are, and `state_end`, the end it leads to); and its `file`."""

    id: int
    at: str
    actor: str
    actor_name: str
    owner: str
    owner_name: str = ""
    parent: str = ""
    kind: str
    text: str = ""
    note: str = ""
    to: int = 0
    label: str = ""
    weight: Weight = "fact"
    role: Role = "says"
    tone: Tone = ""
    state: str = ""
    state_label: str = ""
    state_rank: int = -1
    state_ranks: int = 0
    state_end: End = ""
    file: FileRef | None = None


class Page(View):
    """A page of lines, in the order of their places. `day`: the UTC day it covers (empty for a page read `after`). `more`: lines remain
    past it, older ones for a day, newer ones for a page read `after`."""

    lines: list[Line]
    more: bool = False
    day: str = ""
