"""events: the closed vocabulary of what the console's layer may tell (pure). Each event is a JSON line with no timestamp (the day
is its file's name); a key, a type, a format or a duration outside what is written here refuses the whole batch."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_EVENTS = 200
MAX_MS = 86_400_000
MAX_BLOCKS = 50
MAX_FILES = 20
MAX_UP = 4
Word = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]
Ms = Annotated[int, Field(ge=0, le=MAX_MS)]
CommandId = Annotated[str, Field(max_length=64, pattern=r"^[a-z][a-zA-Z0-9]*(\.[a-z][a-zA-Z0-9-]*)*$")]


class _Event(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Click(_Event):
    type: Literal["click"]
    page: Word
    el: Annotated[str, Field(max_length=200)] | None  # whatever the layer found; the service keeps it only if the catalogue has it
    up: Annotated[list[Annotated[str, Field(max_length=200)]], Field(max_length=MAX_UP)] | None = None  # the names above it; never written
    role: Literal["button", "link", "tab", "checkbox", "radio", "switch", "menuitem", "option", "field", "other"]


class Visit(_Event):
    type: Literal["visit"]
    page: Word
    active_ms: Ms
    width: Literal["narrow", "medium", "wide"]
    rail: Literal["none", "open", "folded", "squeezed"]
    lang: Annotated[str, Field(pattern=r"^[a-z]{2}$")]
    depth: Annotated[int, Field(ge=0, le=10)] | None = None  # the deepest decile; absent from the visits of T2
    blocks: Annotated[dict[Word, Ms], Field(max_length=MAX_BLOCKS)] | None = None  # the folds present, by the ms each was seen


class Draft(_Event):
    """A draft written under a surface of the composer: never its text, nor its length."""

    type: Literal["draft"]
    page: Word
    surface: Word
    outcome: Literal["sent", "abandoned"]
    reword: Literal["none", "asked", "accepted"]
    first_ms: Ms
    active_ms: Ms
    files: Annotated[int, Field(ge=0, le=MAX_FILES)]


class Command(_Event):
    type: Literal["command"]
    page: Word
    id: CommandId
    via: Literal["key", "palette"]


class Capped(_Event):
    """Written by the extension alone, never accepted from the client."""

    type: Literal["capped"]


Event = Annotated[Click | Visit | Draft | Command, Field(discriminator="type")]


class Batch(_Event):
    events: list[Event] = Field(max_length=MAX_EVENTS)
