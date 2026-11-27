"""`Cards.request`: a request for an evolution is a card of the instance's own board, asked from a place (`board:<id>`, `agent:<id>`,
`card:<n>` or `instance`), born at the board's first type, its text its brief, its handler started (ADR 0101). Through the interface, on
the world's ledger (a FakeAgent runs nothing)."""

import pytest

from debussy.board import HANDLER_ROLE
from debussy.card import NewCard, NewRequest
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

SELF = """
[board]
name = "Auto-amélioration"
self = true

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""

OTHER = """
[board]
name = "Autre"

[[types]]
id = "work"

[[states]]
id = "todo"

[[states]]
id = "done"
end = "success"
"""


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


@pytest.fixture
def instance(world):
    """An instance whose own board is `own`, and another board `other`."""
    world.define("own", SELF)
    world.define("other", OTHER)
    return world


def test_a_request_is_a_card_of_the_own_board_at_its_first_type_that_says_where_it_was_asked_from(instance):
    w = instance
    got = w.cards.request(NewRequest(text="Ajoute un filtre\n\nSur la liste.", asked_from="board:other"))
    card = got.card
    assert (card.board, card.board_name, card.type, card.state) == ("own", "Auto-amélioration", "work", "framing")
    assert (card.requester, card.brief, card.asked_from) == ("director", "Ajoute un filtre\n\nSur la liste.", "board:other")
    assert card.title == "Ajoute un filtre"
    created = w.journal.last([f"card:{card.id}"], ["created"])[f"card:{card.id}"]
    assert created.data["asked_from"] == "board:other"
