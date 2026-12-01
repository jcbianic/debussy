"""A board's targets (ADR 0078): what the module Cycle says of a figure against its target, pure; and `Cycles` carrying them."""

import pytest

from debussy.cycle import Cycle, Cycles, State, Targets, Usual
from debussy.cycle import model as c
from debussy.kernel.usual import UsualRange, usual_range

TARGETS = Targets(cost=(("m", 8.0),), lead=(("m", 172800),), stay=(("landing", 900),))


def gaps(targets=TARGETS, type="m", state="landing", **read):
    return targets.gaps(type, state, **{"cost": None, "lead_s": None, "stay_s": None, **read})


def test_a_gap_is_over_only_above_its_target():
    (under,) = gaps(cost=8.0)
    (over,) = gaps(cost=11.2)
    assert (under.measure, under.value, under.target, under.over) == ("cost", 8.0, 8.0, False)
    assert (over.over, round(over.delta, 2)) == (True, 3.2)


def test_a_measure_with_no_target_or_no_value_is_not_read():
    assert gaps(type="s", cost=99.0, lead_s=1e9) == ()  # no target for the type `s`
    assert gaps(state="build", stay_s=1e9) == ()  # none for the state `build`
    assert gaps() == ()  # nothing was read


def test_each_target_that_applies_gives_a_gap_in_the_order_cost_lead_stay():
    found = gaps(cost=1.0, lead_s=2.0, stay_s=3.0)
    assert [(g.measure, g.state) for g in found] == [("cost", ""), ("lead", ""), ("stay", "landing")]


def test_no_targets_is_false_and_reads_nothing():
    assert not Targets() and TARGETS
    assert Targets().gaps("m", "landing", cost=9.0, lead_s=9.0, stay_s=9.0) == ()


def test_the_cycles_of_a_board_carry_its_targets():
    cycle = Cycle("a", (State("a", "A"),), "")
    assert Cycles.of(cycle).cards.targets == Targets()
    assert Cycles.of(cycle, targets=TARGETS).cards.targets == TARGETS
    assert c.Gap("cost", "", 1.0, 2.0).delta == 0  # inside its target: no gap, as for any reading


def test_usual_alone_is_no_target():
    assert not Targets(usual=(Usual("coverage", "low"),))


def test_the_rules_keep_tracked_figures_with_no_target():
    targets = Targets(usual=(Usual("coverage", "low", low=80.0),))
    rules = Cycles.of(Cycle("a", (State("a", "A"),), ""), targets=targets).cards
    assert rules.targets.usual == targets.usual


LEARNS = Targets(usual=(Usual("coverage", "low"), Usual("lines", "high", high=500.0)))
TEN = [10.0, 12.0, 11.0, 13.0, 12.0, 11.0, 10.0, 12.0, 13.0, 11.0]  # median 11.5, MAD 0.5


def test_the_usual_range_is_the_median_within_three_scaled_mads():
    r = LEARNS.learn({"coverage": TEN})["coverage"]  # 11.5 -+ 3 * 1.4826 * 0.5, worked by hand
    assert r.n == 10 and r.low is not None and r.high is not None
    assert r.low == pytest.approx(9.2761, abs=1e-4) and r.high == pytest.approx(13.7239, abs=1e-4)


def test_only_the_thirty_most_recent_values_count():
    old = [1000.0] * 5  # the history is the most recent first: these five are the oldest
    assert LEARNS.learn({"coverage": [*TEN * 3, *old]})["coverage"] == LEARNS.learn({"coverage": TEN * 3})["coverage"]
    assert LEARNS.learn({"coverage": [*TEN * 3, *old]})["coverage"].n == 30


def test_under_eight_values_there_is_no_range_only_how_many():
    assert LEARNS.learn({"coverage": TEN[:7]})["coverage"] == UsualRange(None, None, 7)
    assert LEARNS.learn({"coverage": TEN[:8]})["coverage"].n == 8 and LEARNS.learn({"coverage": TEN[:8]})["coverage"].low is not None
    assert LEARNS.learn({})["coverage"] == UsualRange(None, None, 0)


def test_a_nil_mad_gives_a_range_of_one_point():
    assert LEARNS.learn({"coverage": [5.0] * 9})["coverage"] == UsualRange(5.0, 5.0, 9)


def test_a_figure_with_a_target_is_not_learned_and_an_untracked_name_is_ignored():
    learned = LEARNS.learn({"coverage": TEN, "lines": TEN, "debts": TEN})
    assert set(learned) == {"coverage"}


def test_learning_leaves_the_gaps_as_they_were():
    assert gaps(LEARNS, cost=9.0) == ()
    assert gaps(TARGETS, cost=11.2) == gaps(Targets(**{**TARGETS.__dict__, "usual": LEARNS.usual}), cost=11.2)


# ---------------------------------------------------------------------------------------------------- a figure read against its range


READS = Targets(usual=(Usual("coverage", "low"), Usual("lines", "high"), Usual("tests", "both"), Usual("debts", "high", high=10.0)))
BAND = UsualRange(40.0, 2600.0, 12)


def test_a_figure_above_its_high_is_out_when_the_high_is_watched():
    r = READS.read("lines", 2792.0, BAND)
    assert r is not None and (r.out, r.delta, r.side, r.source, r.low, r.high, r.n) == (True, 192.0, "high", "usual", 40.0, 2600.0, 12)


def test_a_figure_beyond_a_bound_nobody_watches_is_not_out():
    above = READS.read("coverage", 2792.0, BAND)  # coverage is watched below only
    below = READS.read("lines", 3.0, BAND)  # lines are watched above only
    assert above is not None and not above.out and above.delta == 192.0  # the crossing is a fact, the worry is the side's
    assert below is not None and not below.out


def test_a_figure_under_its_low_is_out_when_the_low_is_watched_with_a_negative_delta():
    r = READS.read("tests", 30.0, BAND)
    assert r is not None and (r.out, r.delta) == (True, -10.0)


def test_a_figure_inside_its_range_is_out_nowhere_and_its_delta_is_nil():
    for name in ("coverage", "lines", "tests"):
        r = READS.read(name, 100.0, BAND)
        assert r is not None and (r.out, r.delta) == (False, 0)
    on = READS.read("tests", 2600.0, BAND)  # the bound itself is in the range
    assert on is not None and not on.out


def test_with_no_range_a_figure_is_never_out_and_says_how_many_values_it_has():
    for frozen in (UsualRange(None, None, 5), None):
        r = READS.read("lines", 1e9, frozen)
        assert r is not None and (r.out, r.delta, r.low, r.high) == (False, 0, None, None)
    assert READS.read("lines", 1e9, UsualRange(None, None, 5)).n == 5  # type: ignore[union-attr]


def test_an_absent_figure_or_an_untracked_one_reads_nothing():
    assert READS.read("lines", None, BAND) is None
    assert READS.read("hotspots", 3.0, BAND) is None


def test_a_fixed_target_wins_over_the_range_and_says_so():
    r = READS.read("debts", 12.0, UsualRange(0.0, 100.0, 20))  # the learned range would let 12 pass
    assert r is not None and (r.out, r.delta, r.source, r.low, r.high, r.n) == (True, 2.0, "target", None, 10.0, 0)


def test_the_gap_to_a_bound_carries_no_float_noise():
    r = Targets(usual=(Usual("coverage", "high", high=80.0),)).read("coverage", 85.3, None)
    assert r is not None and r.delta == 5.3  # 85.3 - 80.0 is 5.299999999999997 in floats


def test_a_gap_is_a_reading_against_its_fixed_target_with_the_whole_contract():
    over, under, met = c.Gap("cost", "", 3.2, 2.0), c.Gap("lead", "", 600, 900), c.Gap("stay", "build", 900, 900)
    for g in (over, under, met):
        r = g.reading
        assert (r.low, r.high, r.n, r.side, r.source) == (None, g.target, 0, "high", "target")
    assert (over.reading.out, over.over, over.reading.status, over.delta) == (True, True, "out", 1.2)
    assert (under.reading.out, under.reading.status, under.delta) == (False, "within", 0)
    assert (met.reading.out, met.reading.status, met.delta) == (False, "within", 0)  # a target met exactly is met


def test_a_reading_says_its_status_in_one_word():
    unranged = Targets(usual=(Usual("lines", "high"),)).read("lines", 5.0, UsualRange(None, None, 3))
    inside = READS.read("lines", 100.0, BAND)
    outside = READS.read("lines", 2792.0, BAND)
    assert [r.status for r in (unranged, inside, outside) if r] == ["unranged", "within", "out"]


def test_learning_is_the_kernels_range_of_the_thirty_most_recent():
    history = {"coverage": [*TEN * 3, 1000.0, 1000.0]}
    assert LEARNS.learn(history)["coverage"] == usual_range(history["coverage"][:30])
