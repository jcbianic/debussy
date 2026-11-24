"""What the relevé costs a request: a metered scope and its record stay under 20 µs (the best of 5 passes)."""

import time

from debussy import timing
from debussy.kernel.sqlite import Ledger

PER_SCOPE = 20e-6
N = 10_000


def test_a_scope_and_its_record_cost_at_most_20_microseconds(tmp_path):
    ledger = Ledger(":memory:", ())
    recorder = timing.wire(tmp_path / "timings", version="v")
    best = float("inf")
    for _ in range(5):
        began = time.perf_counter()
        for _ in range(N):
            with ledger.metered() as t:
                pass
            recorder.record("route", "GET /x", t.elapsed, t)
        best = min(best, (time.perf_counter() - began) / N)
    assert best <= PER_SCOPE, f"{best * 1e6:.1f} µs per scope"
