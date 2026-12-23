"""What the relevé costs a request: a metered scope and its record stay under 20 µs (the best of 40 short passes: a loaded machine
spoils a pass, rarely all of them, and the best pass is the cost without the noise)."""

import sqlite3
import time
from statistics import median

import pytest

from debussy import timing
from debussy.kernel.sqlite import Ledger

pytestmark = pytest.mark.slow  # a test that times what it asserts is slow: the fast track's machine is the CI's, loaded

PER_SCOPE = 20e-6
N = 1_000
PASSES = 40


def test_a_scope_and_its_record_cost_at_most_20_microseconds(tmp_path):
    ledger = Ledger(":memory:", ())
    recorder = timing.wire(tmp_path / "timings", version="v")
    best = float("inf")
    for _ in range(PASSES):
        began = time.perf_counter()
        for _ in range(N):
            with ledger.metered() as t:
                pass
            recorder.record("route", "GET /x", t.elapsed, t)
        best = min(best, (time.perf_counter() - began) / N)
    assert best <= PER_SCOPE, f"{best * 1e6:.1f} µs per scope"


def test_counting_a_statement_costs_less_than_the_cheapest_statement():
    """Against `SELECT 1`, the least SQLite can be asked, run beside it: each pass is a pair, so a slow machine slows both sides alike, and
    the median pair is one that nothing else on the machine spoiled."""
    ledger = Ledger(":memory:", ())
    counted, raw = ledger._writer, sqlite3.connect(":memory:")  # off the `ledger.db` proxy, whose cost predates the card

    def took(db: sqlite3.Connection) -> float:
        began = time.perf_counter()
        for _ in range(N):
            db.execute("SELECT 1")
        return time.perf_counter() - began

    ratios = []
    for _ in range(PASSES):
        with ledger.metered() as t:
            seconds = took(counted)
        ratios.append(seconds / took(raw))
    assert t.statements == N
    assert median(ratios) <= 2, f"a counted statement costs {median(ratios):.2f} times a raw one"
