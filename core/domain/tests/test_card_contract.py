"""The contract a framing promises, checked at its deposit on a card (ADR 0072, amendment of card 308): the card's type decides, by
the declaration its board gives, whether the framing is checked. A refusal writes nothing. Through `Cards`, on an in-memory ledger."""

import pytest

from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Cadrage"
contract = "Critères d'acceptation"

[[types]]
id = "quick"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Cadrage"

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "done"
end = "success"
"""

HANDLER = Caller("session", "id-0001")
GOOD = "## Critères d'acceptation\n\n- [C1: test] un\n- [C2: capture, structure] deux\n"
BAD = "# Cadrage\n\n## Critères d'acceptation\n\n- [C1: test] un\n- sans repère\n"


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self", type="work"))
    world.cards.create(NewCard(title="Le rapide", board="self", type="quick"))
    return world


def file(tmp_path, text):
    f = tmp_path / "cadrage.md"
    f.write_text(text)
    return f


def test_a_framing_whose_type_declares_a_contract_is_refused_with_the_line_and_nothing_is_written(card, tmp_path):
    before = card.cards.get("1")
    with pytest.raises(DomainError) as e:
        card.cards.deposit("1", "framing", [file(tmp_path, BAD)], HANDLER)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CONTRACT")
    assert "ligne 6" in e.value.why
    after = card.cards.get("1")
    assert after.artifacts == before.artifacts == []
    assert after.journal == before.journal  # no line of the journal
    assert not [f for f in card.media.rglob("*") if f.is_file()]  # nothing in the media


def test_a_framing_whose_type_declares_a_contract_is_deposited_when_well_formed(card, tmp_path):
    assert card.cards.deposit("1", "framing", [file(tmp_path, GOOD)], HANDLER)


def test_a_framing_whose_type_declares_none_is_not_checked(card, tmp_path):
    assert card.cards.deposit("2", "framing", [file(tmp_path, BAD)], DIRECTOR)


# ------------------------------------------------------------------------------------------------------------ the grid, read back

THREE = "## Critères d'acceptation\n\n- [C1: test] un\n- [C2: capture, structure] deux\n- [C5: structure, test, capture] cinq\n"
ONE = "## Critères d'acceptation\n\n- [C9: test] neuf\n"


def test_there_is_no_contract_before_the_framing(card):
    assert card.cards.get("1").contract is None


def test_the_grid_has_a_row_per_criterion_in_file_order_with_its_promised_cells_only(card, tmp_path):
    card.cards.deposit("1", "framing", [file(tmp_path, THREE)], HANDLER)
    view = card.cards.get("1").contract
    assert view.type == "framing"
    assert [(r.id, r.text) for r in view.rows] == [("C1", "un"), ("C2", "deux"), ("C5", "cinq")]
    assert [[c.proof for c in r.cells] for r in view.rows] == [["test"], ["capture", "structure"], ["test", "capture", "structure"]]
    assert {c.state for r in view.rows for c in r.cells} == {"promised"}


def test_the_last_framing_makes_the_grid(card, tmp_path):
    card.cards.deposit("1", "framing", [file(tmp_path, THREE)], HANDLER)
    card.cards.deposit("1", "framing", [file(tmp_path, ONE)], HANDLER)
    assert [r.id for r in card.cards.get("1").contract.rows] == ["C9"]


def test_a_card_whose_type_declares_no_contract_has_no_grid_even_with_markers(card, tmp_path):
    card.cards.deposit("2", "framing", [file(tmp_path, THREE)], DIRECTOR)
    assert card.cards.get("2").contract is None


def test_a_framing_deposited_before_the_contract_has_no_grid(card, tmp_path):
    card.cards.deposit("2", "framing", [file(tmp_path, THREE)], DIRECTOR)  # a type that declares none: nothing read
    card.cards.set("2", Change.to_type("work"))
    assert card.cards.get("2").contract is None


def test_the_count_is_the_criteria_and_the_promised_proofs(card, tmp_path):
    card.cards.deposit("1", "framing", [file(tmp_path, THREE)], HANDLER)
    view = card.cards.get("1").contract
    assert (view.criteria, view.promised) == (3, 6)
