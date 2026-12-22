"""A card is made a sub-card of another, moved to another parent card, or detached, at any state (card 642). Through `Cards`, on an
in-memory ledger."""

import json

import pytest

from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Suivi"
steward = "steward"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "build"

[[states]]
id = "validation"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""


@pytest.fixture
def cards(world):
    world.define("suivi", BOARD)
    world.define("libre", BOARD.replace('name = "Suivi"', 'name = "Libre"'))
    return world


def new(w, board="suivi"):
    return w.cards.create(NewCard(title="Une carte", board=board)).id


def handler_of(w, card):
    return Caller("session", w.cards.get(str(card)).handler.id)


def attach(w, card, mother, caller=DIRECTOR):
    w.cards.set(str(card), Change.parented(str(mother)), caller)


def detach(w, card, caller=DIRECTOR):
    w.cards.set(str(card), Change.parented(on=False), caller)


def parent(w, card):
    split = w.cards.get(str(card)).split
    return split.parent if split and split.parent != card else 0


def subs(w, card):
    split = w.cards.get(str(card)).split
    return [x.id for x in split.cards] if split and split.parent == card else []


def lines(w, card):
    sql = "SELECT text, data FROM journal WHERE owner_kind='card' AND owner_ref=? AND kind='parent' ORDER BY id"
    return [(text, json.loads(data)) for text, data in w.ledger.db.execute(sql, (str(card),))]


def refused(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.mark.proves("642:C3")
def test_cards_at_work_are_attached_moved_and_detached_and_the_journal_says_it(cards):
    a, b, c = new(cards), new(cards), new(cards)
    for n in (a, c):
        cards.cards.set(str(n), Change.to_state("build"))
    attach(cards, c, a)
    assert parent(cards, c) == a and subs(cards, a) == [c]
    attach(cards, c, b)
    assert parent(cards, c) == b and not subs(cards, a)
    detach(cards, c)
    assert not parent(cards, c) and not subs(cards, b)
    assert lines(cards, c) == [
        (f"sous-carte de la carte {a}", {"card": str(a), "from": ""}),
        (f"sous-carte de la carte {b}, et non plus de la carte {a}", {"card": str(b), "from": str(a)}),
        (f"n'est plus sous-carte de la carte {b}", {"card": "", "from": str(b)}),
    ]
