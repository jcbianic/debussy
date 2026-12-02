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

[[types.artifacts]]
id = "build-plan"
label = "Plan"
plan = true

[[types]]
id = "quick"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Cadrage"

[[types.artifacts]]
id = "build-plan"
label = "Plan"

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


# ------------------------------------------------------------------------------------ the plan's block, crossed with the framing (311:C11)

FRAMED = "## Critères d'acceptation\n\n- [C1: test] un\n- [C2: capture, structure] deux\n"
FENCE = "```"


def plan(*tickets, tail=""):
    body = "\n".join(tickets)
    return f"# Plan\n\n{FENCE}toml contract\n{body}\n{FENCE}\n{tail}"


def ticket(id, criteria, **more):
    keys = "".join(f"{k} = {v!r}\n".replace("'", '"') for k, v in more.items())
    return f'[[tickets]]\nid = "{id}"\ncriteria = {list(criteria)!r}\n{keys}'.replace("'", '"')


def planned(tmp_path, text):
    f = tmp_path / "plan.md"
    f.write_text(text)
    return f


@pytest.fixture
def framed(card, tmp_path):
    card.cards.deposit("1", "framing", [file(tmp_path, FRAMED)], HANDLER)
    return card


def refused_plan(world, tmp_path, text, id="1"):
    with pytest.raises(DomainError) as e:
        world.cards.deposit(id, "build-plan", [planned(tmp_path, text)], HANDLER)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CONTRACT")
    return e.value.why


def test_a_plan_without_a_contract_block_is_refused(framed, tmp_path):  # 311:C11
    why = refused_plan(framed, tmp_path, "# Plan\n\nRien.\n")
    assert "toml contract" in why and "C1, C2" in why


def test_a_plan_citing_an_unknown_criterion_is_refused_naming_it(framed, tmp_path):  # 311:C11
    why = refused_plan(framed, tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"]), ticket("T2", ["C9"])))
    assert "T2 cite C9" in why and "C1, C2" in why


def test_a_criterion_no_ticket_carries_is_refused_naming_it(framed, tmp_path):  # 311:C11
    why = refused_plan(framed, tmp_path, plan(ticket("T1", ["C1"])))
    assert "C2 n'est porté par aucun ticket" in why


def test_a_plan_that_drops_a_promised_structure_is_refused_naming_the_criterion_and_its_tickets(framed, tmp_path):  # 311:C11
    why = refused_plan(framed, tmp_path, plan(ticket("T1", ["C1", "C2"]), ticket("T2", ["C2"])))
    assert "C2 promet `structure`" in why and "(T1, T2)" in why


def test_a_plan_that_keeps_every_criterion_and_structure_is_deposited(framed, tmp_path):  # 311:C11
    assert framed.cards.deposit("1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"])))], HANDLER)


def test_a_plan_on_a_type_that_declares_no_contract_is_not_checked(card, tmp_path):  # 311:C11
    card.cards.deposit("2", "framing", [file(tmp_path, FRAMED)], DIRECTOR)
    assert card.cards.deposit("2", "build-plan", [planned(tmp_path, "# Plan\n\nRien.\n")], DIRECTOR)


def test_a_plan_may_add_a_structure_the_framing_did_not_promise(framed, tmp_path):  # 311:C11
    assert framed.cards.deposit(
        "1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"], edges=["+card→artifact"])))], HANDLER
    )


def test_a_plan_is_not_checked_when_the_framing_promises_nothing(card, tmp_path):  # 311:C11
    assert card.cards.deposit("1", "build-plan", [planned(tmp_path, "# Plan\n\nRien.\n")], HANDLER)


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (f"{FENCE}toml contract\n[[tickets]\n{FENCE}\n", "TOML"),
        (plan(ticket("T1", ["C1", "C2"], bricks=["card"]), ticket("T1", ["C1"])), "T1"),
        (plan(ticket("T1", ["C1", "C2"], bricks=["card"], tests=["x"])), "T1"),
        (plan(ticket("T1", ["C1", "C2"], edges=["card->x"])), "T1"),
        (plan(ticket("T1", ["C1", "c2"], bricks=["card"])), "T1"),
        (plan(ticket("T1", ["C1", "C2"], bricks=["card"]), tail=plan(ticket("T2", ["C1"]))), "2 blocs"),
    ],
)
def test_a_malformed_block_is_refused_with_its_ticket(framed, tmp_path, text, said):  # 311:C11
    assert said in refused_plan(framed, tmp_path, text)


def test_a_refused_plan_leaves_no_line_and_no_file(framed, tmp_path):  # 311:C11
    before, files = framed.cards.get("1"), sorted(f for f in framed.media.rglob("*") if f.is_file())
    refused_plan(framed, tmp_path, plan(ticket("T1", ["C1"])))
    after = framed.cards.get("1")
    assert after.journal == before.journal and after.artifacts == before.artifacts
    assert sorted(f for f in framed.media.rglob("*") if f.is_file()) == files


# ------------------------------------------------------------------------------------ the ticket column and the promise's size (311:C12)


def test_the_grid_gains_the_ticket_column_once_the_plan_is_deposited(framed, tmp_path):  # 311:C12
    assert [r.tickets for r in framed.cards.get("1").contract.rows] == [[], []]
    framed.cards.deposit(
        "1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"]), ticket("T2", ["C2"])))], HANDLER
    )
    view = framed.cards.get("1").contract
    assert [r.tickets for r in view.rows] == [["T1"], ["T1", "T2"]]
    assert view.tickets == 2


def test_a_criterion_framed_after_the_plan_has_no_ticket_and_nothing_is_refused(framed, tmp_path):  # 311:C12
    framed.cards.deposit("1", "build-plan", [planned(tmp_path, plan(ticket("T1", ["C1", "C2"], bricks=["card"])))], HANDLER)
    later = FRAMED + "- [C3: test] trois\n"
    framed.cards.deposit("1", "framing", [file(tmp_path, later)], HANDLER)
    assert [r.tickets for r in framed.cards.get("1").contract.rows] == [["T1"], ["T1"], []]


def test_the_promise_is_counted_once_per_brick_edge_and_interface(framed, tmp_path):  # 311:C12
    text = plan(
        ticket("T1", ["C1", "C2"], bricks=["card", "board"], edges=["+card→board"], interfaces=["+card:Cards.contract"]),
        ticket("T2", ["C2"], bricks=["card"], edges=["+card→board"], interfaces=["+card:Cards.contract", "-board:Old"]),
    )
    framed.cards.deposit("1", "build-plan", [planned(tmp_path, text)], HANDLER)
    p = framed.cards.get("1").contract.promise
    assert (p.bricks, p.edges, p.interfaces) == (2, 1, 2)


def test_a_grid_before_any_plan_has_no_promise_size(framed):  # 311:C12
    assert framed.cards.get("1").contract.promise is None
