"""G1 : les boucles de la passerelle (loops.py). Horloge simulée, svc simulé : aucun thread, aucun `systemctl`, aucun `gh`, rien hors de l'état factice."""
import json
import os
import stat
import time

import pytest

from conftest import HOME
from guildery_gateway import journal, loops, v1
from guildery_gateway.loops import Loops, Task, due

REMOTE_ON = HOME / "operating/REMOTE_ON"
EVENTS = HOME / "memory/log/events"


class Clock:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


class Svc:
    """Le faux `bin/lib/svc is-active guildery-console` : up = la v1 tourne."""
    def __init__(self, up=True):
        self.up, self.calls = up, 0

    def __call__(self):
        self.calls += 1
        return self.up


@pytest.fixture()
def auto(monkeypatch):
    monkeypatch.setenv("GATEWAY_LOOPS", "auto")


def mk(svc, clock, ticks, **kw):
    return Loops(clock=clock, active=svc, tasks={"remote": Task(lambda: ticks.append(clock()))}, on_takeover=[], sync=True, **kw)


def test_due_every_period():
    assert due(1000.0, {}) == {"remote", "gh", "summaries", "pace", "gates"}   # rien lancé encore : tout est dû (comme au démarrage de la v1)
    last = {"gh": 1000.0, "summaries": 1000.0, "pace": 1000.0, "gates": 1000.0}
    assert due(1002.0, last) == {"remote"}
    assert "gh" not in due(1120.0, last) and "gh" in due(1120.5, last)
    assert "pace" not in due(1300.0, last) and "pace" in due(1301.0, last)
    assert "gates" not in due(1600.0, last) and "gates" in due(1601.0, last)


def test_summaries_follow_a_github_read():
    last = {"gh": 1000.0, "summaries": 900.0, "pace": 1000.0, "gates": 1000.0}
    assert "summaries" in due(1030.0, last)            # moins de 60 s après la lecture, et le dernier résumé date de plus de 60 s
    assert "summaries" not in due(1061.0, last | {"summaries": 1000.0})
    assert "summaries" not in due(1070.0, last | {"gh": 1000.0})   # plus de 60 s après la lecture : attend la prochaine
    assert "summaries" in due(1200.0, {"gh": 1000.0, "summaries": 0.0, "pace": 1200.0, "gates": 1200.0})   # gh dû dans ce tour : la suit aussitôt


def test_off_runs_nothing(monkeypatch):
    monkeypatch.delenv("GATEWAY_LOOPS", raising=False)
    ticks, svc, clock = [], Svc(up=False), Clock()
    lp = mk(svc, clock, ticks)
    assert lp.start() is False and lp.thread is None   # aucun thread créé
    assert lp.step() == set() and ticks == [] and svc.calls == 0   # svc même pas interrogé
    assert lp.health() == {"mode": "off", "owner": "off", "last": {}, "errors": {}}
    monkeypatch.setenv("GATEWAY_LOOPS", "n'importe quoi")
    assert loops.mode() == "off"


def test_module_default_is_inert(monkeypatch):
    monkeypatch.delenv("GATEWAY_LOOPS", raising=False)
    assert loops.LOOPS.start() is False and loops.LOOPS.thread is None


def test_auto_with_v1_up_changes_nothing(auto):
    ticks, svc, clock = [], Svc(up=True), Clock()
    lp = mk(svc, clock, ticks)
    for _ in range(10):
        clock.t += 11
        assert lp.step() == set()
    assert ticks == [] and lp.owner == "v1"


def test_takeover_needs_two_readings_and_handback_is_prompt(auto):
    ticks, svc, clock = [], Svc(up=False), Clock()
    lp = mk(svc, clock, ticks)
    assert lp.step() == set() and lp.owner == "v1"        # un constat : pas encore
    clock.t += 3
    assert lp.step() == set() and svc.calls == 1           # le constat est gardé 10 s (pas d'appel de plus)
    clock.t += 8                                           # 11 s après le premier constat
    assert lp.step() == {"remote"} and lp.owner == "gateway"
    clock.t += 2
    lp.step()
    assert len(ticks) == 2
    svc.up = True                                          # la v1 redémarre
    clock.t += 2
    lp.step()
    assert len(ticks) == 3                                 # constat encore en cache : un dernier tour (fenêtre de 10 s, documentée)
    clock.t += 9
    assert lp.step() == set() and lp.owner == "v1"
    clock.t += 2
    lp.step()
    assert len(ticks) == 3                                 # plus rien : un seul écrivain à la fois
    # (aucune exécution double) chaque tick a eu lieu pendant que svc disait inactif, ou dans la fenêtre de cache de 10 s
    svc.up = False
    clock.t += 11
    lp.step()
    clock.t += 11
    assert lp.step() == {"remote"} and lp.owner == "gateway"


def test_doubt_means_v1_runs(auto):
    ticks, clock = [], Clock()
    def boom():
        raise OSError("svc introuvable")
    lp = mk(boom, clock, ticks)
    for _ in range(5):
        clock.t += 11
        lp.step()
    assert ticks == [] and lp.owner == "v1"


def test_svc_exit_codes(auto, tmp_path, monkeypatch):
    for code, expect in ((0, True), (3, False), (2, True), (127, True)):
        f = tmp_path / f"svc{code}"
        f.write_text(f"#!/bin/sh\nexit {code}\n")
        f.chmod(f.stat().st_mode | stat.S_IXUSR)
        monkeypatch.setenv("GATEWAY_LOOPS_SVC", str(f))
        assert loops.svc_active() is expect
    monkeypatch.setenv("GATEWAY_LOOPS_SVC", str(tmp_path / "absent"))
    assert loops.svc_active() is True


def test_a_failing_task_is_kept_in_health(auto):
    clock, svc = Clock(), Svc(up=False)
    n = []
    def bad():
        n.append(1)
        raise ValueError("boum")
    lp = Loops(clock=clock, active=svc, tasks={"remote": Task(bad)}, on_takeover=[], sync=True)
    lp.step(); clock.t += 11; lp.step(); clock.t += 2; lp.step()
    assert lp.errors == {"remote": "ValueError: boum"} and len(n) == 2   # la boucle continue
    assert lp.health()["errors"]["remote"] == "ValueError: boum"


def test_owner_change_is_journaled_once(auto, capfd):
    clock, svc = Clock(), Svc(up=False)
    lp = mk(svc, clock, [])
    lp.step(); clock.t += 11; lp.step(); clock.t += 2; lp.step()
    err = capfd.readouterr().err
    lines = [l for l in err.splitlines() if " gateway loops " in l]
    assert len(lines) == 1 and lines[0].endswith("owner=gateway was=v1")


# --- l'accès distant, sur l'état factice, avec le vrai Remote de la v1 ------------------------------------------------------------------

@pytest.fixture()
def remote(auto, monkeypatch):
    m = v1.load()
    for p in (m.REMOTE_ON, m.REMOTE_HOLD, m.REMOTE_STATE, HOME / "operating/remote.json", HOME / "operating/remote-devices.json"):
        p.unlink(missing_ok=True)
    r = m.REMOTE
    saved = (r.since, r.open_at, dict(r.last), r.hold, r.dirty)
    r.since = r.open_at = r.hold = None
    r.last, r.dirty = {}, False
    monkeypatch.setattr(m, "devices", lambda: {"10.8.0.2": "tel"})
    monkeypatch.setattr(m, "client", lambda ip: (ip, ip.startswith("10.8.")))
    (HOME / "memory/log/events").mkdir(parents=True, exist_ok=True)
    yield m
    for p in (m.REMOTE_ON, m.REMOTE_HOLD, m.REMOTE_STATE, HOME / "operating/remote.json"):
        p.unlink(missing_ok=True)
    r.since, r.open_at, r.last, r.hold, r.dirty = saved


def events(kind):
    out = []
    for f in (HOME / "memory/log/events").glob("*.jsonl"):
        out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == kind]
    return out


def takeover(m):
    """Une passerelle qui vient de prendre la main, avec les vraies tâches (Remote.tick) et le vrai rechargement de l'état."""
    clock, svc = Clock(time.time()), Svc(up=False)
    lp = Loops(clock=clock, active=svc, sync=True, tasks={"remote": loops.default_tasks()["remote"]}, on_takeover=[lambda: loops.reload_remote(v1.load())])
    lp.step(); clock.t += 11
    assert lp.step() == {"remote"} and lp.owner == "gateway"
    return lp, clock


def test_idle_remote_access_closes_once_and_state_is_saved(remote):
    m = remote
    REMOTE_ON.parent.mkdir(exist_ok=True)
    REMOTE_ON.write_text("console\n")
    old = time.time() - (m.remote_settings()["idle_min"] * 60 + 600)
    os.utime(REMOTE_ON, (old, old))
    before = len(events("remote.close"))
    m.REMOTE.since = m.REMOTE.open_at = None   # la passerelle ne l'a pas encore vu ouvert
    lp, clock = takeover(m)
    assert not REMOTE_ON.exists()
    assert len(events("remote.close")) == before + 1
    assert m.REMOTE_STATE.exists() and json.loads(m.REMOTE_STATE.read_text())["since"] is None
    clock.t += 2
    lp.step(); clock.t += 2; lp.step()
    assert len(events("remote.close")) == before + 1     # une seule fois


def test_a_device_in_use_postpones_the_closing(remote):
    m = remote
    REMOTE_ON.parent.mkdir(exist_ok=True)
    REMOTE_ON.write_text("console\n")
    old = time.time() - (m.remote_settings()["idle_min"] * 60 + 600)
    os.utime(REMOTE_ON, (old, old))
    assert m.REMOTE.admit("10.8.0.2") == ""     # /api/access : l'appareil sert, l'usage est compté dans ce processus
    lp, clock = takeover(m)
    assert REMOTE_ON.exists()                    # vu par tick() : même objet Remote
    saved = json.loads(m.REMOTE_STATE.read_text())
    assert saved["last"]["tel"] > old            # et enfin écrit (admit() ne fait que marquer)


def test_takeover_rereads_what_the_v1_wrote_meanwhile(remote):
    m = remote
    m.REMOTE_STATE.parent.mkdir(exist_ok=True)
    m.REMOTE_STATE.write_text(json.dumps({"since": None, "open_at": None, "last": {"tel": time.time()}, "refused": {"1.2.3.4": {"count": 3, "last": "x"}}, "recent": [], "hold": None}))
    takeover(m)
    assert m.REMOTE.refused["1.2.3.4"]["count"] == 3 and m.REMOTE.last["tel"] > time.time() - 60


def test_time_window_opens_the_access(remote, monkeypatch):
    m = remote
    (HOME / "operating").mkdir(exist_ok=True)
    (HOME / "operating/remote.json").write_text(json.dumps({"window": {"start": "00:00", "end": "23:59", "days": [1, 2, 3, 4, 5, 6, 7]}}))
    assert m.remote_settings()["window"]
    takeover(m)
    assert REMOTE_ON.exists() and REMOTE_ON.read_text().strip() == "plage horaire"


def test_loop_thread_does_not_delay_startup(monkeypatch):
    from fastapi.testclient import TestClient
    from guildery_gateway.app import app
    monkeypatch.setenv("GATEWAY_LOOPS", "auto")
    gate = {"n": 0}
    def slow():
        gate["n"] += 1
        time.sleep(3)
        return True
    lp = Loops(active=slow)
    monkeypatch.setattr(loops, "LOOPS", lp)
    t = time.monotonic()
    with TestClient(app) as c:
        r = c.get("/api/health")
        took = time.monotonic() - t
        assert r.status_code == 200 and took < 2.0
        assert r.json()["loops"]["mode"] == "auto" and r.json()["loops"]["owner"] == "v1"
    assert lp.thread is None   # arrêté au finally du lifespan
