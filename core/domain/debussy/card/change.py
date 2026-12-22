"""change: what `Cards.set` is asked, one field of a card's record and its new value. Pure.

    Change.to_state("build")            its state becomes a word its board admits
    Change.to_type("fix")               its type, one its board declares whose path holds its state (ADR 0030)
    Change.titled("Le tableau")         its title, one line
    Change.themed("La conversation")    its theme, one short line (ADR 0111); empty: none
    Change.lotted("1.9.0")              the lot of its board that carries it (card 568); empty: none
    Change.archived(reason="en double") out of the lists and off its board; `on=False`: back
    Change.aside(reason="plus tard")    put aside, the Director's alone (ADR 0059); `on=False`: back at work
    Change.following("7")               follows card 7, told each of its passages (card 531); `on=False`: no more
    Change.blocked("7")                 waits for card 7, which blocks it (card 641); `on=False`: no more
    Change.parented("7")                a sub-card of card 7, whatever it was (card 642); `on=False`: of none

What a change says of itself is held here, before the ledger is read: `permitted(change, caller)`, who may ask it (aside is the
Director's alone, `model.director_only`), and `checked(change)`, its value as it is kept (a well-formed word, a title of one line, a
reason trimmed and bounded, a theme of one folded line). What depends on the card (its board admits the state, its type's path holds it, the Director gave its
title or its theme, it is archived already) is the service's, in its transaction. `Field` is every field a change names: the ownership rule's test
walks it, so a new change is guarded as it is born."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, replace
from typing import Literal

from debussy.card.board import checked_state
from debussy.card.model import LINE_MAX, director_only, key
from debussy.kernel.caller import Caller
from debussy.kernel.errors import invalid
from debussy.kernel.text import checked_title

Field = Literal["state", "type", "title", "theme", "lot", "archived", "aside", "following", "blocked", "parent"]
THEME_MAX = 40
LOT_MAX = 40  # a lot's name, on its board and on a card: written here once (Board's `checked_lot` reads it)


@dataclass(frozen=True)
class Change:
    """One field of a card's record and what it becomes: `to` for a word or a title, `on` for a flag, `reason` for the journal. Built
    by its nine constructors, one per field, never by hand."""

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
    def themed(cls, theme: str) -> Change:
        return cls("theme", theme)

    @classmethod
    def lotted(cls, lot: str) -> Change:
        return cls("lot", lot)

    @classmethod
    def archived(cls, *, on: bool = True, reason: str = "") -> Change:
        return cls("archived", on=on, reason=reason)

    @classmethod
    def aside(cls, *, on: bool = True, reason: str = "") -> Change:
        return cls("aside", on=on, reason=reason)

    @classmethod
    def following(cls, card: str, *, on: bool = True) -> Change:
        return cls("following", card, on=on)

    @classmethod
    def blocked(cls, by: str, *, on: bool = True) -> Change:
        return cls("blocked", by, on=on)

    @classmethod
    def parented(cls, mother: str = "", *, on: bool = True) -> Change:
        return cls("parent", mother, on=on)


def permitted(change: Change, caller: Caller) -> None:
    """Putting a card aside, and taking it back, is the Director's: a session is refused, its own card's included (ADR 0059)."""
    if change.field == "aside":
        director_only(caller, "mettre une carte en pause" if change.on else "reprendre une carte")


def checked_theme(text: str) -> str:
    """A theme as it is kept: its whitespace folded to single spaces, `THEME_MAX` characters at most, on one line; empty is allowed
    (no theme). INVALID otherwise."""
    if "\n" in text.strip() or "\r" in text.strip():
        raise invalid("TEXT", "un thème tient sur une ligne")
    text = " ".join(text.split())
    if len(text) > THEME_MAX:
        raise invalid("TEXT", f"un thème : {THEME_MAX} caractères au plus")
    return text


def checked_lot(text: str) -> str:
    """A lot's name, the one rule of Board and of Card: its whitespace folded to single spaces, `LOT_MAX` characters at most, on one line,
    no `/` (the word of its address); empty detaches the card (a board refuses it). INVALID otherwise (which lots exist is its board's)."""
    if "\n" in text.strip() or "\r" in text.strip():
        raise invalid("TEXT", "un lot tient sur une ligne")
    if "/" in text:
        raise invalid("TEXT", "un lot ne porte pas de « / » : c'est un mot de son adresse")
    text = " ".join(text.split())
    if len(text) > LOT_MAX:
        raise invalid("TEXT", f"un lot : {LOT_MAX} caractères au plus")
    return text


def fold(theme: str) -> str:
    """A theme as a comparison reads it: lower case, no accent, single spaces. Two spellings that fold alike are one theme."""
    plain = unicodedata.normalize("NFKD", theme)
    return " ".join("".join(ch for ch in plain if not unicodedata.combining(ch)).casefold().split())


def checked(change: Change) -> Change:
    """The change with its value as it is kept, or INVALID: a well-formed word, a title of one line, a reason trimmed and bounded."""
    if change.field in ("state", "type"):
        return replace(change, to=checked_state(change.to))
    if change.field == "title":
        return replace(change, to=checked_title(change.to, required=True))
    if change.field == "theme":
        return replace(change, to=checked_theme(change.to))
    if change.field == "lot":
        return replace(change, to=checked_lot(change.to))
    if change.field in ("following", "blocked"):
        return replace(change, to=str(key(change.to)))
    if change.field == "parent":
        return replace(change, to=str(key(change.to)) if change.on else "")
    if change.field == "archived":
        return replace(change, reason=change.reason.strip())
    why = change.reason.strip() if change.on else ""
    if len(why) > LINE_MAX:
        raise invalid("TEXT", f"une raison de pause : {LINE_MAX} caractères au plus")
    return replace(change, reason=why)
