"""What the relevé costs a request: a metered scope and its record stay under 20 µs (the best of 40 short passes: a loaded machine
spoils a pass, rarely all of them, and the best pass is the cost without the noise)."""

import sqlite3
import time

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


PER_STATEMENT = 1e-6


def test_a_counted_statement_costs_at_most_1_microsecond_more_than_a_raw_one():
    ledger = Ledger(":memory:", ())
    counted, raw = ledger._writer, sqlite3.connect(":memory:")  # off the `ledger.db` proxy, whose cost predates the card
    best_counted = best_raw = float("inf")
    for _ in range(PASSES):
        with ledger.metered() as t:
            began = time.perf_counter()
            for _ in range(N):
                counted.execute("SELECT 1")
            best_counted = min(best_counted, (time.perf_counter() - began) / N)
        began = time.perf_counter()
        for _ in range(N):
            raw.execute("SELECT 1")
        best_raw = min(best_raw, (time.perf_counter() - began) / N)
    assert t.statements == N
    assert best_counted - best_raw <= PER_STATEMENT, f"{(best_counted - best_raw) * 1e6:.2f} µs more per statement"
