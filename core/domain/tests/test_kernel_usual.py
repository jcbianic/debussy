"""The usual range, computed once in the kernel (ADR 0078, D12; card 264, T0): Hampel over every value the caller hands over."""

import pytest

from debussy.kernel.usual import USUAL_MIN, UsualRange, usual_range

TEN = [10.0, 12.0, 11.0, 13.0, 12.0, 11.0, 10.0, 12.0, 13.0, 11.0]  # median 11.5, MAD 0.5


def test_the_range_is_the_median_within_three_scaled_mads():
    r = usual_range(TEN)  # 11.5 -+ 3 * 1.4826 * 0.5, worked by hand
    assert r.n == 10 and r.low is not None and r.high is not None
    assert r.low == pytest.approx(9.2761, abs=1e-4) and r.high == pytest.approx(13.7239, abs=1e-4)


def test_under_eight_values_there_is_no_range_only_how_many():
    assert USUAL_MIN == 8
    assert usual_range(TEN[:7]) == UsualRange(None, None, 7)
    assert usual_range(TEN[:8]).low is not None
    assert usual_range([]) == UsualRange(None, None, 0)


def test_a_nil_mad_gives_a_range_of_one_point():
    assert usual_range([5.0] * 9) == UsualRange(5.0, 5.0, 9)


def test_every_value_received_counts_the_cut_is_the_callers():
    assert usual_range(TEN * 3 + [1000.0] * 5).n == 35
