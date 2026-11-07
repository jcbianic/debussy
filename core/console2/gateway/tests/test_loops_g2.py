"""G2 : les tâches de fond tenues par la passerelle (loops.py) : l'accès distant et le quota. Faux `Ledger.usage`, horloge simulée.
Rien n'est écrit hors de l'état factice."""
import time

import pytest

from guildery.service.ledger import Ledger
from guildery_gateway.loops import Loops, Task


class Clock:
    def __init__(self, t=2_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture()
def usage(monkeypatch):
    """Ledger.usage factice (la tâche `pace` : jamais le réseau, jamais le vrai compte) : la liste de ses appels."""
    calls = []
    monkeypatch.setattr(Ledger, "usage", lambda self, source=None, **kw: calls.append(kw))
    return calls


def gateway_loops(clock, **kw):
    """Une passerelle en `auto`, avec les vraies tâches, exécutées en ligne : elle tient la main dès son premier tour."""
    return Loops(clock=clock, sync=True, **kw)


@pytest.fixture()
def auto(monkeypatch):
    monkeypatch.setenv("GATEWAY_LOOPS", "auto")


def test_the_default_tasks_are_remote_access_and_quota_only():
    from guildery_gateway import loops
    assert set(loops.default_tasks()) == {"remote", "pace"}


def test_pace_refreshes_the_quota_every_300_s_only(auto, usage):
    clock = Clock()
    lp = gateway_loops(clock)
    lp.step()
    assert usage == [{"fetch": True}]                # premier passage : dû ; Ledger.usage, ce que fait bin/usage (le cache relu au réseau s'il est périmé)
    for dt in (60, 120, 100):                        # 280 s au total
        clock.t += dt
        lp.step()
    assert len(usage) == 1
    clock.t += 21                                    # > 300 s depuis le dernier
    lp.step()
    assert len(usage) == 2
    assert lp.health()["errors"] == {}


def test_a_task_that_raises_lands_in_health_errors(auto):
    def boom():
        raise RuntimeError("quota en panne")
    clock = Clock()
    lp = Loops(clock=clock, sync=True,
               tasks={"remote": Task(lambda: None), "pace": Task(boom, threaded=True)}, on_takeover=[])
    lp.step(); clock.t += 11; lp.step()
    assert lp.health()["errors"] == {"pace": "RuntimeError: quota en panne"} and "pace" in lp.health()["last"]


def test_off_starts_nothing_even_with_everything_due(usage, monkeypatch):
    monkeypatch.delenv("GATEWAY_LOOPS", raising=False)
    clock = Clock()
    lp = Loops(clock=clock, sync=True)
    assert lp.start() is False
    for _ in range(3):
        clock.t += 200
        assert lp.step() == set()
    assert usage == []


def test_slow_task_runs_in_its_own_thread_and_does_not_double_start(auto):
    import threading
    release, started = threading.Event(), []
    def slow():
        started.append(1)
        release.wait(5)
    clock = Clock()
    lp = Loops(clock=clock, tasks={"remote": Task(lambda: None), "pace": Task(slow, threaded=True)}, on_takeover=[])
    assert "pace" in lp.step()
    clock.t += 310                                   # pace dû à nouveau mais le précédent tourne encore
    assert "pace" not in lp.step() and len(started) == 1
    release.set()
    for _ in range(100):                             # le tour fini, la tâche peut repartir (elle ne tourne plus)
        clock.t += 310
        if "pace" in lp.step():
            break
        time.sleep(0.02)
    else:
        raise AssertionError("pace ne repart pas après sa fin")
    assert len(started) == 2
