"""`tools/lock_bench.py`: the arithmetic of the lock bench (percentiles, ratio, Server-Timing, SQL share). Nothing here is timed:
the script is a manual tool, loaded from its file."""

import importlib.util
import sys
from pathlib import Path

import pytest

CORE = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("debussy_lock_bench", CORE / "tools" / "lock_bench.py")
assert spec and spec.loader
lb = importlib.util.module_from_spec(spec)
sys.modules["debussy_lock_bench"] = lb
spec.loader.exec_module(lb)


def test_a_percentile_interpolates_between_the_two_nearest_durations():
    xs = [4.0, 1.0, 3.0, 2.0]
    assert lb.percentile(xs, 50) == 2.5
    assert lb.percentile(xs, 0) == 1.0
    assert lb.percentile(xs, 100) == 4.0
    assert lb.percentile(list(range(1, 22)), 95) == 20.0


def test_a_percentile_of_one_duration_is_that_duration_and_of_none_is_refused():
    assert lb.percentile([0.3], 95) == 0.3
    with pytest.raises(ValueError, match="no duration"):
        lb.percentile([], 50)


def test_the_ratio_compares_p50_and_p95_of_the_same_route_alone_and_under_load():
    alone = [0.1] * 19 + [0.2]
    during = [0.2] * 19 + [0.6]
    r = lb.ratio(alone, during)
    assert r["p50"] == pytest.approx(2.0)
    assert r["p95"] == pytest.approx(lb.percentile(during, 95) / lb.percentile(alone, 95))


def test_a_ratio_over_a_zero_floor_is_refused_not_infinite():
    with pytest.raises(ValueError, match="no ratio"):
        lb.ratio([0.0, 0.0], [0.1, 0.1])


def test_the_conclusion_is_the_worst_of_the_two_percentiles_against_the_threshold():
    assert lb.conclusion({"p50": 1.1, "p95": 1.2}) == "<= 1.2x"
    assert lb.conclusion({"p50": 1.1, "p95": 1.21}) == "> 1.2x"


def test_the_lock_wait_is_read_from_the_server_timing_header_in_seconds():
    header = "lock-wait;dur=12.5, lock-hold;dur=3.0, total;dur=40.1"
    assert lb.server_timing(header) == pytest.approx({"lock-wait": 0.0125, "lock-hold": 0.003, "total": 0.0401})
    assert lb.server_timing("") == {}
    assert lb.server_timing("cache;desc=hit, total;dur=2") == pytest.approx({"total": 0.002})


def test_the_sql_share_is_the_own_time_of_sqlite_methods_over_the_total():
    entries = [
        ("{method 'execute' of 'sqlite3.Connection' objects}", 0.30),
        ("{method 'fetchall' of 'sqlite3.Cursor' objects}", 0.10),
        ("{method 'execute' of 'sqlite3.Cursor' objects}", 0.05),
        ("{method 'append' of 'list' objects}", 0.20),
        ("card.py:12(fold)", 0.35),
    ]
    s = lb.sql_share(entries, total=1.0)
    assert s["sql"] == pytest.approx(0.45)
    assert s["python"] == pytest.approx(0.55)
    assert s["share"] == pytest.approx(0.45)


def test_the_sql_share_of_an_empty_profile_is_refused():
    with pytest.raises(ValueError, match="no share"):
        lb.sql_share([], total=0.0)
