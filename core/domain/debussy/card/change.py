"""change: what `Cards.set` is asked, one field of a card's record and its new value. Pure.

    Change.to_state("build")            its state becomes a word its board admits
    Change.to_type("fix")               its type, one its board declares whose path holds its state (ADR 0030)
    Change.titled("Le tableau")         its title, one line
    Change.archived(reason="en double") out of the lists and off its board; `on=False`: back
    Change.aside(reason="plus tard")    put aside, the Director's alone (ADR 0059); `on=False`: back at work

What a change says of itself is held here, before the ledger is read: `permitted(change, caller)`, who may ask it (aside is the
Director's alone, `model.director_only`), and `checked(change)`, its value as it is kept (a well-formed word, a title of one line, a
reason trimmed and bounded). What depends on the card (its board admits the state, its type's path holds it, the Director gave its
title, it is archived already) is the service's, in its transaction. `Field` is every field a change names: the ownership rule's test
walks it, so a new change is guarded as it is born."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

from debussy.board import checked_state
from debussy.card.model import director_only
from debussy.kernel.caller import Caller
from debussy.kernel.errors import invalid
from debussy.kernel.text import checked_title

Field = Literal["state", "type", "title", "archived", "aside"]
REASON_MAX = 4000  # why a card is put aside: a line written to a journal, a few paragraphs at most


@dataclass(frozen=True)
class Change:
    """One field of a card's record and what it becomes: `to` for a word or a title, `on` for a flag, `reason` for the journal. Built
    by its five constructors, one per field, never by hand."""

    field: Field
    to: str = ""
    on: bool = True
    reason: str = ""

    @classmethod
    def to_state(cls, to: str) -> Change:
        return cls("state", to)

    @classmethod
    def to_type(cls, to: str) -> Change:
        return cls("type", to)

    @classmethod
    def titled(cls, title: str) -> Change:
        return cls("title", title)

    @classmethod
    def archived(cls, *, on: bool = True, reason: str = "") -> Change:
        return cls("archived", on=on, reason=reason)

    @classmethod
    def aside(cls, *, on: bool = True, reason: str = "") -> Change:
        return cls("aside", on=on, reason=reason)


def permitted(change: Change, caller: Caller) -> None:
    """Putting a card aside, and taking it back, is the Director's: a session is refused, its own card's included (ADR 0059)."""
    if change.field == "aside":
        director_only(caller, "mettre une carte en pause" if change.on else "reprendre une carte")


def checked(change: Change) -> Change:
    """The change with its value as it is kept, or INVALID: a well-formed word, a title of one line, a reason trimmed and bounded."""
    if change.field in ("state", "type"):
        return replace(change, to=checked_state(change.to))
    if change.field == "title":
        return replace(change, to=checked_title(change.to, required=True))
    if change.field == "archived":
        return replace(change, reason=change.reason.strip())
    why = change.reason.strip() if change.on else ""
    if len(why) > REASON_MAX:
        raise invalid("TEXT", f"une raison de pause : {REASON_MAX} caractères au plus")
    return replace(change, reason=why)
