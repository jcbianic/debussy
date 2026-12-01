"""A board's targets (ADR 0078): `[targets]` in its file, checked whole when it is read. Pure grammar."""

import pytest

from debussy.board import grammar
from debussy.card import TRACKABLE
from debussy.cycle import SIDES, Targets, Usual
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
        ('[targets.usual]\nfoo = { side = "low" }\n', "targets.usual.foo : "),  # a name outside the vocabulary
        ("[targets]\nusual = 3\n", "targets.usual : une table est attendue"),
        ("[targets.usual]\ncoverage = 3\n", "targets.usual.coverage : "),  # not a table
        ('[targets.usual]\ncoverage = { side = "low", colour = 1 }\n', "targets.usual.coverage.colour : clé inconnue"),
        ('[targets.usual]\ncoverage.patch = { side = "low" }\n', "targets.usual.coverage.patch : clé inconnue"),  # written unquoted
        ("[targets.usual]\ncoverage = { low = 80 }\n", "targets.usual.coverage.side : "),  # the side is required
        ('[targets.usual]\ncoverage = { side = "up" }\n', "targets.usual.coverage.side : "),
        ('[targets.usual]\ncost = { side = "high", high = 5 }\n', "targets.usual.cost.high : "),
        ('[targets.usual]\nlead = { side = "high", high = 5 }\n', "targets.usual.lead.high : "),
        ('[targets.usual]\nstay = { side = "high", low = 5 }\n', "targets.usual.stay.low : "),
        ('[targets.usual]\ncoverage = { side = "low", low = nan }\n', "targets.usual.coverage.low : "),
        ('[targets.usual]\ncoverage = { side = "low", low = inf }\n', "targets.usual.coverage.low : "),
        ('[targets.usual]\ncoverage = { side = "low", low = true }\n', "targets.usual.coverage.low : "),
        ('[targets.usual]\ncoverage = { side = "low", low = "80" }\n', "targets.usual.coverage.low : "),
        ('[targets.usual]\ncoverage = { side = "low", high = 90 }\n', "targets.usual.coverage.high : "),  # the side not watched
        ('[targets.usual]\ncoverage = { side = "high", low = 90 }\n', "targets.usual.coverage.low : "),
        ('[targets.usual]\ncoverage = { side = "both", low = 90, high = 80 }\n', "targets.usual.coverage : "),
        ('[targets.usual]\ncoverage = { side = "both", low = 80, high = 80 }\n', "targets.usual.coverage : "),
    ],
)
def test_a_target_that_means_nothing_is_refused_with_its_place(targets, says):
    assert refusal(targets).startswith(says)


def test_the_refusal_of_a_duration_names_its_bounds():
    assert "1m à 7d" in refusal('[targets]\nstay = { landing = "8d" }\n')
    assert "1m à 90d" in refusal('[targets]\nlead = { m = "91d" }\n')


def usual(body):
    return grammar.parse(BOARD + "[targets.usual]\n" + body).targets.usual


def test_tracked_figures_are_read_in_the_order_of_the_vocabulary():
    found = usual('debts = { side = "high" }\ncoverage = { side = "low", low = 80 }\ncost = { side = "high" }\n')
    assert [u.name for u in found] == ["cost", "coverage", "debts"] and [u.name for u in found] == sorted(
        (u.name for u in found), key=TRACKABLE.index
    )


def test_a_tracked_figure_takes_targets_on_its_side_only():
    assert usual('coverage = { side = "low", low = 80 }\n') == (Usual("coverage", "low", low=80.0),)
    assert usual('debts = { side = "high", high = 5 }\n') == (Usual("debts", "high", high=5.0),)
    assert usual('tests = { side = "both", low = 1.5, high = 9 }\n') == (Usual("tests", "both", low=1.5, high=9.0),)
    assert usual('tests = { side = "both" }\n') == (Usual("tests", "both"),)


def test_a_name_no_report_gives_yet_is_accepted():
    assert [u.name for u in usual('structure = { side = "high" }\nhotspots = { side = "both" }\n')] == ["hotspots", "structure"]


def test_cost_lead_and_stay_are_tracked_without_a_target():
    assert [(u.name, u.low, u.high) for u in usual('cost = { side = "high" }\nlead = { side = "high" }\nstay = { side = "both" }\n')] == [
        ("cost", None, None),
        ("lead", None, None),
        ("stay", None, None),
    ]


def test_usual_alone_declares_no_target_and_is_kept():
    t = grammar.parse(BOARD + '[targets.usual]\ncoverage = { side = "low" }\n').targets
    assert not t and len(t.usual) == 1


def test_the_refusals_list_what_to_write():
    why = refusal('[targets.usual]\nfoo = { side = "low" }\n')
    assert all(n in why for n in TRACKABLE) and len(TRACKABLE) == 11
    why = refusal('[targets.usual]\ncoverage = { side = "up" }\n')
    assert all(f'"{s}"' in why for s in SIDES)
    assert "targets.cost" in refusal('[targets.usual]\ncost = { side = "high", high = 5 }\n')
    assert "targets.lead" in refusal('[targets.usual]\nlead = { side = "high", high = 5 }\n')
    assert "targets.stay" in refusal('[targets.usual]\nstay = { side = "high", high = 5 }\n')


def test_a_tracked_figure_with_an_unknown_key_is_refused_by_name():
    why = refusal('[targets.usual]\ncoverage = { side = "low", lows = 80 }\n')
    assert "targets.usual.coverage.lows" in why and "clé inconnue" in why
