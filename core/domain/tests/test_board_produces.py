"""What a state produces (card 530): `[[states]] produces`, the artifact types expected there, read by `grammar.parse`, refused by
`Boards.check` in two ways, resolved once into `Definition.produced` and carried by the workflow view. An expectation: a deposit ignores it."""

import pytest

from debussy.board import grammar
from debussy.card import NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Livraison"

[[types]]
id = "work"
handler = "card-handler"
states = ["framing", "plan"]

[[types.artifacts]]
id = "build-plan"
label = "Le plan de construction"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[types]]
id = "quick"
states = ["framing"]

[[types.artifacts]]
id = "build-plan"
label = "Un autre plan"

[[types.artifacts]]
id = "note"
label = "La note"

[[states]]
id = "framing"

[[states]]
id = "plan"
produces = ["build-plan", "pr"]

[[states]]
id = "done"
"""


def with_produces(value: str, state: str = "plan") -> str:
    head = f'id = "{state}"\n'
    lines = BOARD.replace('produces = ["build-plan", "pr"]\n', "")
    return lines.replace(head, head + f"produces = {value}\n")


def refused(text: str) -> str:
    with pytest.raises(DomainError) as e:
        grammar.parse(text)
    assert e.value.kind is Kind.INVALID
    return e.value.why


@pytest.mark.proves("530:C1")
def test_a_state_declares_what_it_produces_and_the_check_accepts_it(world):
    world.boards.check(BOARD)
    x = grammar.parse(BOARD)
    assert [a.id for a in x.produced["plan"]] == ["build-plan", "pr"]
    assert x.produced["plan"][0].label == "Le plan de construction"  # the first type that declares it, in the file's order


@pytest.mark.proves("530:C1")
def test_an_artifact_unknown_to_the_board_is_refused_naming_the_state_and_the_id():
    why = refused(with_produces('["ghost"]'))
    assert "states[1].produces" in why and "ghost" in why and "plan" in why


@pytest.mark.proves("530:C1")
def test_an_artifact_no_type_through_the_state_declares_is_refused_naming_the_types_that_do():
    why = refused(with_produces('["note"]'))
    assert "states[1].produces" in why and "note" in why and "plan" in why and "quick" in why


@pytest.mark.proves("530:C1")
@pytest.mark.parametrize("value", ['"pr"', "[]", '["pr", "pr"]', "[1]"])
def test_produces_is_a_non_empty_list_of_words_each_once(value):
    assert "states[1].produces" in refused(with_produces(value))


def test_the_same_artifact_may_be_produced_in_two_states():
    text = with_produces('["build-plan"]').replace('id = "framing"\n', 'id = "framing"\nproduces = ["build-plan"]\n')
    assert set(grammar.parse(text).produced) == {"framing", "plan"}


@pytest.mark.proves("530:C1")
def test_the_workflow_carries_what_each_state_produces_with_its_label_and_form(world):
    states = {s.id: s for s in world.boards.check(BOARD).workflow.states}
    assert [p.model_dump() for p in states["plan"].produces] == [
        {"id": "build-plan", "label": "Le plan de construction", "form": "file"},
        {"id": "pr", "label": "La PR", "form": "link"},
    ]


@pytest.mark.proves("530:C5")
def test_a_board_without_the_key_reads_and_draws_as_before(world):
    text = BOARD.replace('produces = ["build-plan", "pr"]\n', "")
    assert grammar.parse(text).produced == {}
    assert all(s.produces == [] for s in world.boards.check(text).workflow.states)


@pytest.mark.proves("530:C4")
def test_a_deposit_ignores_what_a_state_produces(world):
    world.define("livraison", BOARD)
    world.cards.create(NewCard(title="Une carte", board="livraison"))  # in framing, which produces nothing
    handler = Caller("session", "id-0001")
    assert world.cards.deposits.deposit("1", "pr", caller=handler, url="https://github.com/acme/x/pull/1")[0].type == "pr"
