"""G1 : les boucles de la passerelle (loops.py). Horloge simulée : aucun thread, aucun `gh`, rien hors de l'état factice."""
import json
import time

import pytest

from conftest import HOME
from guildery_gateway import access, journal, loops
from guildery_gateway.loops import Loops, Task

REMOTE_HOLD = HOME / "operating/REMOTE_HOLD"
EVENTS = HOME / "memory/log/events"


class Clock:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture()
def auto(monkeypatch):
    monkeypatch.setenv("GATEWAY_LOOPS", "auto")


def owner(lp):
    return lp.health()["owner"]


def mk(clock, ticks, **kw):
    return Loops(clock=clock, tasks={"remote": Task(lambda: ticks.append(clock()))}, on_takeover=[], sync=True, **kw)


def test_off_runs_nothing(monkeypatch):
    monkeypatch.delenv("GATEWAY_LOOPS", raising=False)
    ticks, clock = [], Clock()
    lp = mk(clock, ticks)
    assert lp.start() is False and lp.thread is None   # aucun thread créé
    assert lp.step() == set() and ticks == []
    assert lp.health() == {"mode": "off", "owner": "off", "last": {}, "errors": {}}
    monkeypatch.setenv("GATEWAY_LOOPS", "n'importe quoi")
    assert loops.mode() == "off"


def test_module_default_is_inert(monkeypatch):
    monkeypatch.delenv("GATEWAY_LOOPS", raising=False)
    assert loops.LOOPS.start() is False and loops.LOOPS.thread is None


def test_auto_holds_the_hand_from_the_first_turn(auto):
    """Le câblage : les tours de la passerelle suivent la main (les règles fines, le service : tests/guildery/test_watcher.py)."""
    ticks, clock = [], Clock()
    lp = mk(clock, ticks)
    assert lp.step() == {"remote"} and owner(lp) == "gateway"
    clock.t += 2
    lp.step()
    assert len(ticks) == 2


def test_a_failing_task_is_kept_in_health(auto):
    clock = Clock()
    n = []
    def bad():
        n.append(1)
        raise ValueError("boum")
    lp = Loops(clock=clock, tasks={"remote": Task(bad)}, on_takeover=[], sync=True)
    lp.step(); clock.t += 2; lp.step()
    assert lp.health()["errors"] == {"remote": "ValueError: boum"} and len(n) == 2   # la boucle continue
    assert lp.health()["errors"]["remote"] == "ValueError: boum"


def test_owner_change_is_journaled_once(auto, capfd):
    clock = Clock()
    lp = mk(clock, [])
    lp.step(); clock.t += 2; lp.step(); clock.t += 2; lp.step()
    err = capfd.readouterr().err
    lines = [l for l in err.splitlines() if " gateway loops " in l]
    assert len(lines) == 1 and lines[0].endswith("owner=gateway was=off")


# --- l'accès distant, sur l'état factice, avec le vrai Audit de la passerelle -------------------------------------------------------------

TEL = "192.168.27.99"      # un appareil autorisé (operating/remote-devices.json) : hors LAN_NET, donc distant
STRANGER = "203.0.113.9"
STATE = HOME / "runtime/remote.json"


@pytest.fixture()
def remote(auto, monkeypatch):
    access.reset()
    for p in (REMOTE_HOLD, STATE, HOME / "operating/remote-devices.json"):
        p.unlink(missing_ok=True)
    (HOME / "operating").mkdir(exist_ok=True)
    (HOME / "operating/remote-devices.json").write_text(json.dumps({TEL: "tel"}))
    (HOME / "memory/log/events").mkdir(parents=True, exist_ok=True)
    journal_before = {p: p.read_bytes() for p in EVENTS.glob("*.jsonl")}
    yield access.audit()
    for p in (REMOTE_HOLD, STATE, HOME / "operating/remote-devices.json"):
        p.unlink(missing_ok=True)
    for p in EVENTS.glob("*.jsonl"):   # le journal rendu tel quel (les événements d'accès ne sont pas ceux des autres tests)
        p.unlink()
    for p, data in journal_before.items():
        p.write_bytes(data)
    access.reset()


def events(kind):
    out = []
    for f in (HOME / "memory/log/events").glob("*.jsonl"):
        out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == kind]
    return out


def takeover():
    """Une passerelle qui vient de prendre la main, avec les vraies tâches (Audit.flush) et le vrai rechargement de l'état."""
    clock = Clock(time.time())
    lp = Loops(clock=clock, sync=True, tasks={"remote": loops.default_tasks()["remote"]}, on_takeover=[loops._takeover])
    assert lp.step() == {"remote"} and owner(lp) == "gateway"
    return lp, clock


def test_a_cut_made_from_the_console_is_logged_once_and_state_is_saved(remote):
    REMOTE_HOLD.parent.mkdir(exist_ok=True)
    REMOTE_HOLD.write_text("remote off by Director via console\n")   # la coupure de la console
    before = len(events("remote.cut"))
    lp, clock = takeover()
    assert len(events("remote.cut")) == before + 1 and events("remote.cut")[-1]["by"] == "console"
    assert STATE.exists() and json.loads(STATE.read_text())["hold"]["by"] == "console"
    assert remote.admit(TEL) == "closed"
    clock.t += 2
    lp.step(); clock.t += 2; lp.step()
    assert len(events("remote.cut")) == before + 1     # une seule fois
    REMOTE_HOLD.unlink()   # REMOTE ON
    clock.t += 2; lp.step()
    assert events("remote.reopen")[-1]["by"] == "console" and remote.admit(TEL) == ""


def test_a_device_in_use_is_saved_by_the_loop(remote):
    assert remote.admit(TEL) == ""     # /api/access : l'appareil entre sans ouverture, l'usage est compté dans ce processus
    takeover()
    saved = json.loads(STATE.read_text())
    assert saved["last"]["tel"] > time.time() - 60   # et enfin écrit (admit() ne fait que marquer)


def test_takeover_rereads_what_a_previous_process_wrote(remote):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps({"last": {"tel": time.time()}, "refused": {"1.2.3.4": {"count": 3, "last": "x"}}, "recent": [], "hold": None}))
    takeover()
    assert remote.refused["1.2.3.4"]["count"] == 3 and remote.last["tel"] > time.time() - 60


def test_refusals_due_are_written_by_the_loop(remote):
    t0 = time.time()
    remote._clock = lambda: t0
    assert remote.admit(STRANGER) == "unknown" and remote.admit(STRANGER) == "unknown"
    before = [e["count"] for e in events("remote.refused") if e["ip"] == STRANGER]
    assert before[-1:] == [1]   # la première tout de suite, la seconde attend la minute
    remote._clock = lambda: t0 + 61
    takeover()
    assert [e["count"] for e in events("remote.refused") if e["ip"] == STRANGER] == before + [1]


def test_loop_thread_does_not_delay_startup(monkeypatch):
    from fastapi.testclient import TestClient
    from guildery_gateway.app import app
    monkeypatch.setenv("GATEWAY_LOOPS", "auto")
    def slow():
        time.sleep(3)
    lp = Loops(tasks={"remote": Task(slow)})
    monkeypatch.setattr(loops, "LOOPS", lp)
    t = time.monotonic()
    with TestClient(app) as c:
        r = c.get("/api/health")
        took = time.monotonic() - t
        assert r.status_code == 200 and took < 2.0
        assert r.json()["loops"]["mode"] == "auto"
    assert lp.thread is None   # arrêté au finally du lifespan
