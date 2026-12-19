"""The bounds of a mother card (card 573, ADR 0069): while a sub-card is at work, the mother may not enter a state before the least
advanced one or after the most advanced one, unless it is an end."""

import pytest

from debussy.board import grammar
from debussy.cycle import Child, Facts
from debussy.cycle.rules import CycleRules
from debussy.kernel.errors import DomainError

BOARD = """
[board]
name = "Mères"

[[types]]
id = "large"
label = "Large"
states = ["framing", "go", "plan", "implement", "validation", "delivered", "closed"]

[[types]]
id = "work"
label = "Travail"

[[types]]
id = "quick"
label = "Rapide"
states = ["framing", "go", "implement", "validation", "delivered", "closed"]

[[states]]
id = "framing"

[[states]]
id = "go"

[[states]]
id = "plan"

[[states]]
id = "implement"

[[states]]
id = "validation"

[[states]]
id = "delivered"
end = "success"
when = { children = "ended" }

[[states]]
id = "closed"
end = "failure"
"""

cycle = grammar.parse(BOARD).cards
rules = CycleRules(cycle)


def mother(state, *kids):
    return Facts(state, type="large", children=tuple(Child(n, cycle.outcome(s), state=s) for n, s in kids))


def refusal(facts, to):
    with pytest.raises(DomainError) as e:
        cycle.admit(facts, to)
    return e.value


@pytest.mark.proves("573:C5")
def test_a_mother_may_not_go_before_her_least_advanced_sub_card():
    err = refusal(mother("plan", (1, "plan"), (2, "validation")), "go")
    assert (err.kind.name, err.code) == ("REFUSED", "BOUNDS")
    assert "plan (1)" in err.why and "validation (2)" in err.why


def test_a_mother_may_not_go_after_her_most_advanced_sub_card():
    assert refusal(mother("plan", (1, "plan"), (2, "implement")), "validation").code == "BOUNDS"


def test_a_mother_may_move_inside_her_bounds():
    cycle.admit(mother("plan", (1, "plan"), (2, "validation")), "implement")


def test_a_single_sub_card_gives_two_equal_bounds():
    f = mother("implement", (1, "implement"))
    assert refusal(f, "plan").code == "BOUNDS"
    assert refusal(f, "validation").code == "BOUNDS"


@pytest.mark.proves("573:C4")
@pytest.mark.parametrize("end", ["delivered", "closed"])
def test_a_finished_sub_card_is_not_a_bound(end):
    f = mother("plan", (1, end), (2, "plan"))
    assert refusal(f, "go").code == "BOUNDS"
    assert refusal(f, "implement").code == "BOUNDS"  # both bounds are plan: the finished one pulls nothing


@pytest.mark.proves("573:C2")
def test_a_mother_before_the_least_advanced_sub_card_is_brought_up_to_it():
    assert rules.clamp(mother("go", (1, "plan"), (2, "validation"))) == "plan"
    assert rules.clamp(mother("plan", (1, "implement"), (2, "validation"))) == "implement"


@pytest.mark.proves("573:C3")
def test_a_mother_after_the_most_advanced_sub_card_is_brought_down_to_it():
    assert rules.clamp(mother("validation", (1, "plan"), (2, "implement"))) == "implement"


def test_a_mother_between_her_bounds_stays_where_she_is():
    assert rules.clamp(mother("implement", (1, "plan"), (2, "validation"))) == ""


@pytest.mark.proves("573:C4")
def test_a_finished_sub_card_does_not_bring_the_mother_back():
    assert rules.clamp(mother("validation", (1, "closed"), (2, "plan"))) == "plan"
    assert rules.clamp(mother("go", (1, "delivered"))) == ""  # no sub-card at work: no bounds


def test_a_mother_whose_bound_is_off_her_path_is_not_brought_back():
    other = grammar.parse(
        BOARD.replace(
            'states = ["framing", "go", "plan", "implement", "validation", "delivered", "closed"]',
            'states = ["framing", "go", "validation", "delivered", "closed"]',
            1,
        )
    ).cards
    f = Facts("framing", type="large", children=(Child(1, other.outcome("plan"), state="plan"),))
    assert CycleRules(other).clamp(f) == ""  # `plan` is not on the path of `large`
