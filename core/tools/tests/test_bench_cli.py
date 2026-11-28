"""`tools/bench_cli.py`: the arithmetic of the latency bench of `/cli` (card 221, 221-7): median, p95, overhead, the verdict against the
threshold, and the machine at rest. Nothing here is timed: the script is a manual tool, loaded from its file."""

import importlib.util
import sys
from pathlib import Path

import pytest

CORE = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("debussy_bench_cli", CORE / "tools" / "bench_cli.py")
assert spec and spec.loader
bc = importlib.util.module_from_spec(spec)
sys.modules["debussy_bench_cli"] = bc
spec.loader.exec_module(bc)


def test_the_median_is_the_middle_duration_or_the_mean_of_the_two_middle_ones():
    assert bc.median([3.0, 1.0, 2.0]) == 2.0
    assert bc.median([4.0, 1.0, 3.0, 2.0]) == 2.5


def test_p95_interpolates_between_the_two_nearest_durations():
    assert bc.p95(list(range(1, 22))) == 20.0
    assert bc.p95([0.3]) == 0.3


def test_no_duration_is_refused():
    with pytest.raises(ValueError, match="no duration"):
        bc.median([])
    with pytest.raises(ValueError, match="no duration"):
        bc.p95([])


def test_the_overhead_is_the_launcher_less_the_direct_call_at_the_median_and_at_the_p95():
    direct = [0.100 + 0.001 * i for i in range(21)]  # median 0.110, p95 0.119
    via = [d + 0.050 for d in direct]
    over = bc.overhead(direct, via)
    assert over.median == pytest.approx(0.050)
    assert over.p95 == pytest.approx(0.050)


def test_the_verdict_holds_when_both_bars_hold_and_says_which_one_broke_when_not():
    assert bc.verdict(bc.Overhead(0.100, 0.250)) == []
    assert bc.verdict(bc.Overhead(0.101, 0.200)) == ["median"]
    assert bc.verdict(bc.Overhead(0.050, 0.251)) == ["p95"]
    assert bc.verdict(bc.Overhead(0.2, 0.3)) == ["median", "p95"]


def test_a_machine_is_at_rest_when_its_load_per_core_is_low():
    assert bc.at_rest((0.5, 0.5, 0.5), cpus=8)
    assert not bc.at_rest((6.0, 1.0, 1.0), cpus=8)
    assert bc.at_rest((0.5, 0.5, 4.0), cpus=8)  # only the last minute's load decides


def test_the_summary_of_a_verb_gives_its_median_and_p95_in_milliseconds():
    s = bc.summary([0.1, 0.2, 0.3])
    assert s == {"median_ms": pytest.approx(200.0), "p95_ms": pytest.approx(290.0)}
