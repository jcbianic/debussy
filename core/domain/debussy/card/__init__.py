"""card: the Card brick. A card carries a piece of work that will be delivered: what is asked, the board it sits on, a state (a word
the core keeps without understanding it), an append-only journal, and the sessions it owns. The core holds its shape; what its states
mean is the board's, declared by the instance.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.card import Cards, NewCard
    cards.create(NewCard(title="Le tableau des sessions", board="self"), caller)     # CardView: id, title, state…
    cards.get("12"); cards.list(board="self", query="tableau")
    cards.set_state("12", "building", caller)      # a word; the journal says who and when
    cards.delete("12", caller)                      # refused while a session is owned by it

    wire(ledger, settings, sessions)    the brick on the ledger, beside the Session brick (a card reads the sessions it owns)
    SCHEMA_V1                           its tables, an entry of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (the words and the rules, pure), store.py (its tables), service.py (`Cards`), views.py
(what crosses the interface). Refusals are `kernel.errors.DomainError`s."""

from __future__ import annotations

from debussy.card.model import ENTRY_KINDS
from debussy.card.service import Cards
from debussy.card.store import SCHEMA_V1
from debussy.card.views import CardDetail, CardListing, CardView, Deleted, EntryView, NewCard
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


def wire(ledger: Ledger, settings: Settings, sessions: Sessions) -> Cards:
    """The brick on the ledger, reading the sessions it owns through the Session brick. It reads no variable of its own yet."""
    del settings
    return Cards(ledger, sessions)


__all__ = [
    "ENTRY_KINDS",
    "SCHEMA_V1",
    "CardDetail",
    "CardListing",
    "CardView",
    "Cards",
    "Deleted",
    "EntryView",
    "NewCard",
    "wire",
]
