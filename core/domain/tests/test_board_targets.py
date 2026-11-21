"""A board's targets (ADR 0078): `[targets]` in its file, checked whole when it is read. Pure grammar."""

import pytest

from debussy.board import grammar
from debussy.cycle import Targets
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Cibles"

[[types]]
id = "m"

[[types]]
id = "s"

[[states]]
id = "build"

[[states]]
id = "landing"

[[states]]
id = "delivered"
end = "success"
"""

TARGETS = """
[targets]
cost = { m = 8, s = 2.5 }
lead = { m = "2d" }
stay = { landing = "15m" }
"""


def parse(targets=TARGETS):
    return grammar.parse(BOARD + targets).cards


def refusal(targets):
    with pytest.raises(DomainError) as e:
        grammar.parse(BOARD + targets)
    assert e.value.kind is Kind.INVALID and e.value.code == "DEFINITION"
    return e.value.why


def test_targets_are_read_by_type_and_by_state():
    t = grammar.parse(BOARD + TARGETS).targets
    assert t == Targets(cost=(("m", 8.0), ("s", 2.5)), lead=(("m", 2 * 24 * 3600),), stay=(("landing", 900),))


def test_a_board_without_targets_has_none():
    t = grammar.parse(BOARD).targets
    assert t == Targets() and not t


def test_an_empty_table_is_no_targets_either():
    assert not grammar.parse(BOARD + "[targets]\n").targets


def test_the_longest_lead_is_ninety_days_and_the_longest_stay_a_week():
    t = grammar.parse(BOARD + '[targets]\nlead = { m = "90d" }\nstay = { build = "7d" }\n').targets
    assert (t.lead, t.stay) == ((("m", 90 * 86400),), (("build", 7 * 86400),))


@pytest.mark.parametrize(
    ("targets", "says"),
    [
        ("[targets]\ncost = { x = 1 }\n", "targets.cost.x : "),  # an unknown type
        ('[targets]\nlead = { x = "1d" }\n', "targets.lead.x : "),
        ('[targets]\nstay = { x = "1d" }\n', "targets.stay.x : "),  # an unknown state
        ('[targets]\nstay = { delivered = "1d" }\n', "targets.stay.delivered : "),  # an end state: a card there is done
        ("[targets]\ncost = { m = 0 }\n", "targets.cost.m : "),
        ("[targets]\ncost = { m = -1 }\n", "targets.cost.m : "),
        ("[targets]\ncost = { m = true }\n", "targets.cost.m : "),
        ('[targets]\ncost = { m = "8" }\n', "targets.cost.m : "),
        ("[targets]\ncost = { m = inf }\n", "targets.cost.m : "),
        ('[targets]\nlead = { m = "0m" }\n', "targets.lead.m : "),
        ('[targets]\nlead = { m = "91d" }\n', "targets.lead.m : "),
        ('[targets]\nstay = { landing = "8d" }\n', "targets.stay.landing : "),
        ("[targets]\nstay = { landing = 15 }\n", "targets.stay.landing : "),
        ("[targets]\nbudget = 3\n", "targets.budget : clé inconnue"),
        ("[targets]\ncost = 8\n", "targets.cost : une table est attendue"),
    ],
)
def test_a_target_that_means_nothing_is_refused_with_its_place(targets, says):
    assert refusal(targets).startswith(says)


def test_the_refusal_of_a_duration_names_its_bounds():
    assert "1m à 7d" in refusal('[targets]\nstay = { landing = "8d" }\n')
    assert "1m à 90d" in refusal('[targets]\nlead = { m = "91d" }\n')
