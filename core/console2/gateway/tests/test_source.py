"""Source : recalcul seulement quand le jeton change, stale-while-revalidate, un recalcul à la fois (state.py)."""
import threading
import time

from conftest import DAY, HOME, message, stamp

from guildery_gateway.state import Source


def wait_for(cond, s=10.0):
    end = time.monotonic() + s
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_an_unchanged_state_is_served_from_cache_without_recomputing():
    src = Source(ttl=0.01, safety=3600)
    first = src.pair()
    for _ in range(5):
        time.sleep(0.02)
        assert src.pair() is first
    assert src.recomputes == 1


def test_a_changed_source_triggers_one_background_recompute_and_readers_keep_the_old_snapshot():
    src = Source(ttl=0.01, safety=3600)
    first = src.pair()
    message("source-later", {"from": "director", "proposal": f"{DAY}-a1", "answer": "later", "at": stamp(1)}, "Pas maintenant.")
    try:
        time.sleep(0.05)
        assert src.pair() is first or src.recomputes >= 1   # jamais d'attente : l'ancien (ou le nouveau déjà prêt)
        assert wait_for(lambda: src.recomputes == 2)
        assert src.pair().snap.rev == first.snap.rev + 1
    finally:
        (HOME / "bridge/inbox/processed/source-later.md").unlink(missing_ok=True)


def test_the_safety_recompute_happens_even_when_the_token_is_unchanged():
    src = Source(ttl=0.01, safety=0.05)
    src.pair()
    time.sleep(0.1)
    src.pair()
    assert wait_for(lambda: src.recomputes == 2)


def test_readers_do_not_wait_for_a_running_recompute_and_only_one_runs(monkeypatch):
    src = Source(ttl=0.01, safety=0.0)
    first = src.pair()
    gate, started, calls = threading.Event(), threading.Event(), []
    real = src.compute

    def slow():
        calls.append(1)
        started.set()
        gate.wait(10)
        return real()
    monkeypatch.setattr(src, "compute", slow)
    time.sleep(0.05)
    t0 = time.monotonic()
    got = [src.pair() for _ in range(20)]   # le premier lance le recalcul, les autres ne l'attendent pas
    assert started.wait(5) and time.monotonic() - t0 < 1.0
    assert all(g is first for g in got) and len(calls) == 1
    gate.set()
    assert wait_for(lambda: src.recomputes == 2) and len(calls) == 1


def test_fresh_recomputes_now_and_a_failing_background_keeps_the_old_snapshot(monkeypatch):
    src = Source(ttl=0.01, safety=0.0)
    first = src.pair()
    assert src.fresh().rev == first.snap.rev and src.recomputes == 2
    monkeypatch.setattr(src, "compute", lambda: (_ for _ in ()).throw(OSError("disque")))
    time.sleep(0.05)
    assert src.pair().snap.rev == first.snap.rev
    time.sleep(0.2)
    assert src.pair().snap.rev == first.snap.rev   # la panne n'efface rien
