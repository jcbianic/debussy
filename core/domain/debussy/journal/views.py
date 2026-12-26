"""views: what the module Journal gives back when it reads at a scope (ADR 0070): a `Line` as a person reads it, a `Page` of them. A line
has a closed vocabulary the module defines and its readers fill (its weight, its role, its tone, the end a state leads to); what a kind
of line means, and the sentence that says it, stay with the owner and the console. Nothing here names what holds a journal."""

from __future__ import annotations

from typing import Literal

from debussy.kernel.views import View

type Weight = Literal["fact", "trace"]
type Role = Literal[
    "opens", "moves", "edits", "holds", "keeps", "attaches", "reports", "judges", "asks", "answers", "says", "hands", "flags", "closes"
]
type Tone = Literal["green", "not_green", ""]
type End = Literal["success", "failure", ""]

JOURNAL_MAX = 500


class FileRef(View):
    """The file a line is about: its name, its label (what its owner calls its type), whether it is an image, the address it is at
    (`url`, empty: not a link) and the `form` its type declares (`file`, `link`, `captures`, `prototype`…)."""

    name: str
    label: str = ""
    image: bool = False
    url: str = ""
    form: str = "file"


class Line(View):
    """One line of a journal, as a person reads it. Its place (`id`), when (`at`), who wrote it (`actor`, its key; `actor_name`), the
    owner it belongs to (`owner`, `<kind>:<ref>`; `owner_name`) and the owner it falls under at the scope read (`parent`, opaque, empty:
    none; `parent_name`); its kind (opaque) and what it carries (`text`, `note`, the place of the line it answers, `to`; `label`, the owner's word for
    this kind); `about`, the owner the line speaks of when it is not its own (`<kind>:<ref>`, opaque, empty: its own); its closed vocabulary (`weight`, `role`, `tone`); the state its owner was at (`state`, `state_label`, its `state_rank` in
    the owner's course, -1 for none, `state_ranks`, how many states there are, and `state_end`, the end it leads to); its `file`, and the `files` its text was written with; who plays the writer (`player`, opaque, empty: nobody;
    `player_name`; `has_face`: it has one to show)."""

    id: int
    at: str
    actor: str
    actor_name: str
    owner: str
    owner_name: str = ""
    parent: str = ""
    parent_name: str = ""
    kind: str
    text: str = ""
    note: str = ""
    to: int = 0
    label: str = ""
    about: str = ""
    weight: Weight = "fact"
    role: Role = "says"
    tone: Tone = ""
    state: str = ""
    state_label: str = ""
    state_rank: int = -1
    state_ranks: int = 0
    state_end: End = ""
    file: FileRef | None = None
    files: list[FileRef] = []
    player: str = ""
    player_name: str = ""
    has_face: bool = False


class Page(View):
    """A page of lines, in the order of their places. `day`: the UTC day it covers (empty for a page read `after`). `more`: lines remain
    past it, older ones for a day, newer ones for a page read `after`."""

    lines: list[Line]
    more: bool = False
    day: str = ""


class Wait(View):
    """A wait on the party that reads (the Director): `owner` is waited on, from `start` to `end`; `open`: still, `end` is then now;
    `what`: for what, in the owner's words."""

    owner: str
    owner_name: str = ""
    start: str
    end: str
    open: bool = False
    what: list[str] = []


class Waiting(View):
    """A wait that is open now: who it is on, since when, for what."""

    owner: str
    owner_name: str = ""
    since: str
    what: list[str] = []


class Ended(View):
    """An owner that reached an end state, and the `end` it leads to."""

    owner: str
    owner_name: str = ""
    end: End


class DigestDay(View):
    """What a UTC `day` did at a scope. `hours`: the lines of each of its 24 hours; `facts`, `traces`: how many of each weight; `roles`:
    how many of each role; `moved`: the owners that changed state (a line of the day with a state other than the owner's previous line,
    even from before the day); `green`, `not_green`: the owners judged; `ended`: the owners that first reached an end state that day;
    `waits`: how many waits began that day, and `longest`, the longest of them in seconds (an open one counts to now)."""

    day: str
    hours: list[int]
    facts: int = 0
    traces: int = 0
    roles: dict[str, int] = {}
    moved: list[str] = []
    green: list[str] = []
    not_green: list[str] = []
    ended: list[Ended] = []
    waits: int = 0
    longest: int = 0


class DigestOwner(View):
    """An owner seen in the window: its name, the owner it falls under with its own, and the waits on it. Only the owners a day or a wait cites are listed."""

    owner: str
    owner_name: str = ""
    parent: str = ""
    parent_name: str = ""
    waits: list[Wait] = []


class Digest(View):
    """What a scope did over some days, the most recent first (`days`), the owners that did it (`owners`) and the waits open now
    (`waiting_now`)."""

    days: list[DigestDay]
    owners: list[DigestOwner]
    waiting_now: list[Waiting]
