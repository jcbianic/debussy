"""`services-restart` : redémarrer la console v2 et/ou la passerelle depuis POST /api/command. Les unités sont une liste blanche (console2, gateway ; le tick
se réveille par `wake`), la passerelle est toujours la dernière (elle coupe la réponse), et le redémarrage part après le reçu, jamais dans la requête.
Jamais les vraies unités : le Host est le FakeHost de conftest (`no_real_tick`), le retard est un `_later` injecté (ni Timer ni sommeil)."""
import json
import subprocess

import pytest
from conftest import HOME
from test_commands import gw, post, restore, signed_in  # noqa: F401

from guildery.repository.state_store import StateStore

from guildery_gateway import release_cmd_services as svc
from guildery_gateway import release_cmd_switch as sw
from guildery_gateway import release_commands as rc
from guildery_gateway import switches


BUILD_JSON = HOME / "runtime/console2-build.json"


@pytest.fixture(autouse=True)
def now(monkeypatch, restore):   # après `restore` : le journal d'événements du jour, auquel services-restart ajoute, est rendu tel quel avant sa vérification
    monkeypatch.setattr(svc, "_later", lambda fn: fn())
    monkeypatch.setattr(svc, "_rebuild", lambda home: (sw.HOST.calls.append(("rebuild",)), (0, ""))[1])   # jamais le vrai bin/console2 rebuild ; dans la liste du Host : l'ordre se lit
    BUILD_JSON.unlink(missing_ok=True)
    sw._recent.clear()
    logs = {p: p.read_bytes() for p in (HOME / "memory/log/events").glob("*.jsonl")}
    yield
    BUILD_JSON.unlink(missing_ok=True)
    sw._recent.clear()
    for p in (HOME / "memory/log/events").glob("*.jsonl"):
        if p in logs:
            p.write_bytes(logs[p])
        else:
            p.unlink()


def events():
    out = []
    for f in sorted((HOME / "memory/log/events").glob("*.jsonl")):
        out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "services.restart"]
    return out


def restart(**kw):
    return post(gw(), {"kind": "services-restart", **kw})


def test_both_units_restart_with_the_gateway_last_whatever_the_order_sent():
    r = restart(units=["gateway", "console2"])
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == "services", r.json()
    assert sw.HOST.calls == [("restart", ("guildery-console2", "guildery-gateway"), 3)]


def test_one_unit_restarts_alone():
    assert restart(units=["console2"]).status_code == 200
    assert sw.HOST.calls == [("restart", ("guildery-console2",), 3)]


def test_the_tick_is_refused_and_points_to_the_wake_button():
    r = restart(units=["tick"])
    body = r.json()
    assert r.status_code == 400 and body["error"]["field"] == "units" and "Réveiller" in body["error"]["message"]
    assert sw.HOST.calls == []


@pytest.mark.parametrize("raw", [{"units": ["foo"]}, {"units": []}, {}, {"units": "console2"}, {"units": ["console2", "console2"]}, {"units": [3]}])
def test_a_bad_list_of_units_is_a_400_and_restarts_nothing(raw):
    r = restart(**raw)
    assert r.status_code == 400 and r.json()["error"]["field"] == "units", r.json()
    assert sw.HOST.calls == []


def test_an_unknown_field_is_a_400():
    r = restart(units=["gateway"], now=True)
    assert r.status_code == 400 and "champ inconnu" in r.json()["error"]["message"]
    assert sw.HOST.calls == []


def test_the_restart_runs_after_the_receipt_never_inline(monkeypatch):
    later = []
    monkeypatch.setattr(svc, "_later", later.append)
    r = restart(units=["console2", "gateway"])
    assert r.status_code == 200 and r.json()["ok"] is True
    assert len(later) == 1 and sw.HOST.calls == []   # le reçu est revenu, rien n'a encore redémarré
    later[0]()
    assert sw.HOST.calls == [("restart", ("guildery-console2", "guildery-gateway"), 3)]


def test_a_host_that_fails_after_the_receipt_does_not_raise(monkeypatch):
    def boom(*units, settle=0):
        raise OSError("systemctl absent")
    monkeypatch.setattr(sw.HOST, "restart", boom)
    assert restart(units=["gateway"]).status_code == 200   # le reçu est déjà parti : l'échec se journalise, il ne remonte pas


def test_the_kind_is_served_and_announced():
    assert "services-restart" in rc.HANDLERS and "services-restart" in switches.SWITCH_KINDS
    assert "services-restart" in switches.view().dump()["commands"]


def test_the_module_has_no_host_of_its_own():
    assert not hasattr(svc, "HOST")


def test_a_landing_holding_its_lock_refuses_the_restart_and_writes_nothing():
    with StateStore(HOME).lock("runtime/land.lock", wait=False) as held:
        assert held
        r = restart(units=["console2", "gateway"])
    body = r.json()
    assert r.status_code == 409 and body["error"]["code"] == "conflict" and "atterrissage" in body["error"]["message"], body
    assert sw.HOST.calls == [] and events() == []
    assert restart(units=["console2"]).status_code == 200   # le verrou rendu : la relance passe (et ne reste pas retenue par le refus)


def test_a_second_click_within_thirty_seconds_is_a_409_even_with_other_units():
    assert restart(units=["console2", "gateway"]).status_code == 200
    for units in (["console2", "gateway"], ["console2"]):
        r = restart(units=units)
        assert r.status_code == 409 and "vient d'être envoyée" in r.json()["error"]["message"]
    assert sw.HOST.calls == [("restart", ("guildery-console2", "guildery-gateway"), 3)]   # un seul redémarrage
    assert len(events()) == 1


def test_a_restart_leaves_an_event_and_a_refusal_leaves_none():
    assert restart(units=["gateway", "console2"]).status_code == 200
    got = events()
    assert len(got) == 1 and got[0]["units"] == ["console2", "gateway"] and got[0]["by"] == "director via console2" and got[0]["ts"]
    assert restart(units=["tick"]).status_code == 400 and restart(units=["console2"]).status_code == 409
    assert len(events()) == 1


def test_the_land_lock_is_not_held_during_the_restart(monkeypatch):
    seen = []

    def probe(*units, settle=0):
        with StateStore(HOME).lock("runtime/land.lock", wait=False) as free:
            seen.append(free)
        return []
    monkeypatch.setattr(sw.HOST, "restart", probe)
    assert restart(units=["gateway"]).status_code == 200
    assert seen == [True]


def build_state():
    return json.loads(BUILD_JSON.read_text())


def test_build_rebuilds_the_console_then_restarts_it_in_that_order():
    r = restart(units=["console2"], build=True)
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == "services", r.json()
    assert sw.HOST.calls == [("rebuild",), ("restart", ("guildery-console2",), 3)]


def test_a_failed_rebuild_restarts_nothing_says_why_on_stderr_and_closes_the_build_state(monkeypatch, capsys):
    monkeypatch.setattr(svc, "_rebuild", lambda home: (1, "console2 build: pnpm introuvable dans le PATH"))
    assert restart(units=["console2"], build=True).status_code == 200   # le reçu est déjà parti
    assert sw.HOST.calls == []
    assert "pnpm introuvable" in capsys.readouterr().err
    got = build_state()
    assert got["state"] == "failed" and got["error"] and "pnpm" not in got["error"]   # une raison courte et fixe, jamais la sortie brute


def test_a_rebuild_that_closed_its_own_state_is_not_overwritten(monkeypatch):
    def done(home):
        BUILD_JSON.write_text(json.dumps({"state": "failed", "sha": "abc1234", "at": "x", "error": "la construction a échoué"}))
        return 1, "boom"
    monkeypatch.setattr(svc, "_rebuild", done)
    assert restart(units=["console2"], build=True).status_code == 200
    assert build_state()["sha"] == "abc1234"


def test_a_rebuild_that_raises_counts_as_a_failure(monkeypatch, capsys):
    def boom(home):
        raise OSError("bin/console2 absent")
    monkeypatch.setattr(svc, "_rebuild", boom)
    assert restart(units=["console2"], build=True).status_code == 200
    assert sw.HOST.calls == [] and build_state()["state"] == "failed" and "bin/console2 absent" in capsys.readouterr().err


def test_the_default_rebuild_runs_bin_console2_rebuild_with_a_timeout_and_a_timeout_is_a_failure(monkeypatch):
    seen = {}

    def run(argv, **kw):
        seen.update(argv=argv, **kw)
        raise subprocess.TimeoutExpired(argv, kw["timeout"])
    monkeypatch.setattr(svc.subprocess, "run", run)
    code, out = svc._run_rebuild(HOME)
    assert seen["argv"] == [str(HOME / "bin/console2"), "rebuild"] and seen["timeout"] == svc.REBUILD_TIMEOUT_S == 900
    assert code != 0 and out


@pytest.mark.parametrize("held_build", [True, False])
def test_a_rebuild_holding_its_lock_refuses_every_restart_and_writes_nothing(held_build):
    with StateStore(HOME).lock("runtime/console2-build.lock", wait=False) as held:
        assert held
        r = restart(units=["console2"], **({"build": True} if held_build else {}))
    body = r.json()
    assert r.status_code == 409 and body["error"]["code"] == "conflict" and "reconstruction est en cours" in body["error"]["message"], body
    assert sw.HOST.calls == [] and events() == [] and not BUILD_JSON.exists()
    assert restart(units=["console2"]).status_code == 200   # le verrou rendu : la relance passe (le refus ne l'a pas retenue)


@pytest.mark.parametrize("raw", [
    {"units": ["console2"], "build": False},
    {"units": ["console2"], "build": "yes"},
    {"units": ["console2"], "build": 1},
    {"units": ["gateway"], "build": True},
    {"units": ["console2", "gateway"], "build": True},
])
def test_build_is_true_and_only_for_the_console_alone(raw):
    r = restart(**raw)
    assert r.status_code == 400 and r.json()["error"]["field"] == "build", r.json()
    assert sw.HOST.calls == [] and events() == [] and not BUILD_JSON.exists()


def test_the_receipt_comes_back_before_the_rebuild_and_the_build_state_and_event_are_there_already(monkeypatch):
    later = []
    monkeypatch.setattr(svc, "_later", later.append)
    r = restart(units=["console2"], build=True)
    assert r.status_code == 200 and r.json()["ok"] is True
    assert len(later) == 1 and sw.HOST.calls == []   # ni reconstruit ni redémarré
    got = build_state()
    assert got["state"] == "building" and got["sha"] and got["at"]
    assert [e["build"] for e in events()] == [True]
    later[0]()
    assert sw.HOST.calls == [("rebuild",), ("restart", ("guildery-console2",), 3)]


def test_a_restart_without_build_leaves_no_build_state_and_no_build_in_its_event():
    assert restart(units=["console2"]).status_code == 200
    assert not BUILD_JSON.exists() and "build" not in events()[0]


def test_the_build_lock_is_not_held_by_the_gateway_during_the_rebuild(monkeypatch):
    seen = []

    def probe(home):
        with StateStore(HOME).lock("runtime/console2-build.lock", wait=False) as free:   # bin/console2 rebuild le prend lui-même
            seen.append(free)
        return 0, ""
    monkeypatch.setattr(svc, "_rebuild", probe)
    assert restart(units=["console2"], build=True).status_code == 200
    assert seen == [True]
