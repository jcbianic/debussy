"""A text of a card compared with the version before it (card 415): `Cards.deposits.source(...).revision`, what the console's « Changements » view
reads. Through `Cards`, on an in-memory ledger."""

import pytest

from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR, Caller

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "notes"
label = "Les notes"

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "done"
end = "success"
"""

HANDLER = Caller("session", "id-0001")
V1 = "un\ndeux\ntrois\n"
V2 = "un\nDEUX\ntrois\nquatre\n"
V3 = "un\nDEUX\ntrois\nquatre\ncinq\n"


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    world.dir = tmp_path
    return world


def put(card, text, name="notes.md"):
    f = card.dir / name
    f.write_text(text)
    return card.cards.deposits.deposit("1", "notes", [f], HANDLER)[0].id


def revision(card, n):
    return card.cards.deposits.source("1", str(n)).revision


@pytest.mark.proves("415:C2")
def test_the_second_version_is_compared_with_the_first(card):
    put(card, V1)
    n2 = put(card, V2)
    r = revision(card, n2)
    assert (r.against, r.added, r.removed) == (1, 2, 1)
    assert [(x.kind, x.new, x.text) for x in r.rows if x.kind != "ctx"] == [("del", None, "deux"), ("add", 2, "DEUX"), ("add", 4, "quatre")]
    assert card.cards.deposits.source("1", str(n2)).lines == ["un", "DEUX", "trois", "quatre"]


@pytest.mark.proves("415:C1")
def test_the_first_version_has_nothing_to_compare_with(card):
    assert revision(card, put(card, V1)) is None


@pytest.mark.proves("415:C5")
def test_a_renamed_version_is_compared_with_nothing(card):
    put(card, V1)
    assert revision(card, put(card, V2, name="autre.md")) is None


@pytest.mark.proves("415:C6")
def test_the_shown_version_is_compared_with_the_one_just_before_it(card):
    n1 = put(card, V1)
    n2 = put(card, V2)
    n3 = put(card, V3)
    assert revision(card, n2).against == 1
    r = revision(card, n3)
    assert (r.against, r.added, r.removed) == (2, 1, 0)
    assert revision(card, n1) is None


def test_a_first_version_pruned_or_not_text_gives_nothing(card):
    n1 = put(card, V1)
    n2 = put(card, V2)
    card.cards.set("1", Change.to_state("done"))
    card.cards.recap("1", "Le récap.")
    card.cards.deposits.prune("1", DIRECTOR)
    assert revision(card, n2) is None  # v1 is pruned
    assert n1 != n2


def test_a_first_version_that_is_not_utf8_gives_nothing(card):
    f = card.dir / "notes.md"
    f.write_bytes(b"\xff\xfe\x00bad")
    card.cards.deposits.deposit("1", "notes", [f], HANDLER)
    assert revision(card, put(card, V2)) is None


def test_a_text_too_long_to_compare_is_served_with_its_lines_alone(card):
    put(card, "a\n" * 6000)
    n2 = put(card, "b\n" * 6000)
    assert len(card.cards.deposits.source("1", str(n2)).lines) == 6000
    assert revision(card, n2) is None
