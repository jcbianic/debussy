"""card: the Card brick. A card carries a piece of work that will be delivered: what is asked, the board it sits on, a state (a word
the core keeps without understanding it), an append-only journal, and the sessions it owns. The core holds its shape; what its states
mean is the board's, declared by the instance (the Board brick).

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.card import Cards, NewCard
    cards.create(NewCard(title="Le tableau des sessions", board="self"), caller)     # CardView: id, title, state…
    cards.get("12"); cards.list(board="self", query="tableau")   # the list: the cards not archived (archived=None: all)
    cards.on_board("self")                         # its cards in its columns, each with the states it may be moved to (and why not)
    cards.types()                                  # every board's card types, each with its cards counted by outcome
    cards.set_state("12", "building", caller)      # a word its board admits (any, on no board); the journal says who and when
    cards.set_type("12", "analyse", caller)        # a type its board admits from where the card is; the journal says who and when
    cards.archive("12", caller, "en double")       # out of the lists and off its board, kept; the journal says who and why

    wire(ledger, settings, sessions, boards)    the brick on the ledger, above the Session brick (a card reads the sessions it owns) and
                                        the Board brick (a card's board says which state it may enter)
    SCHEMA_V1, SCHEMA_V2, SCHEMA_V3     its tables, entries of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (the words and the rules, pure), store.py (its tables), service.py (`Cards`), views.py
(what crosses the interface). Refusals are `kernel.errors.DomainError`s."""

from __future__ import annotations

from debussy.board import Boards
from debussy.card.model import ENTRY_KINDS
from debussy.card.service import Cards
from debussy.card.store import SCHEMA_V1, SCHEMA_V2, SCHEMA_V3
from debussy.card.views import (
    BoardTypes,
    CardColumn,
    CardDetail,
    CardLane,
    CardListing,
    CardsOnBoard,
    CardTypes,
    CardView,
    EntryView,
    NewCard,
    PlacedCard,
    TypeCount,
)
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


def wire(ledger: Ledger, settings: Settings, sessions: Sessions, boards: Boards) -> Cards:
    """The brick on the ledger, reading the sessions it owns through the Session brick and its boards' rules through the Board brick.
    It reads no variable of its own yet."""
    del settings
    return Cards(ledger, sessions, boards)


__all__ = [
    "ENTRY_KINDS",
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "BoardTypes",
    "CardColumn",
    "CardDetail",
    "CardLane",
    "CardListing",
    "CardTypes",
    "CardView",
    "Cards",
    "CardsOnBoard",
    "EntryView",
    "NewCard",
    "PlacedCard",
    "TypeCount",
    "wire",
]
