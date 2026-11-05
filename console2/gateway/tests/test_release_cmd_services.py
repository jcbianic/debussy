"""`services-restart` : redémarrer la console v2 et/ou la passerelle depuis POST /api/command. Les unités sont une liste blanche (console2, gateway ; le tick
se réveille par `wake`), la passerelle est toujours la dernière (elle coupe la réponse), et le redémarrage part après le reçu, jamais dans la requête.
Jamais les vraies unités : le Host est le FakeHost de conftest (`no_real_tick`), le retard est un `_later` injecté (ni Timer ni sommeil)."""
import json

import pytest
from conftest import HOME
from test_commands import gw, post, restore, signed_in  # noqa: F401

from guildery.repository.state_store import StateStore

from guildery_gateway import release_cmd_services as svc
from guildery_gateway import release_cmd_switch as sw
from guildery_gateway import release_commands as rc
from guildery_gateway import switches


@pytest.fixture(autouse=True)
def now(monkeypatch, restore):   # après `restore` : le journal d'événements du jour, auquel services-restart ajoute, est rendu tel quel avant sa vérification
    monkeypatch.setattr(svc, "_later", lambda fn: fn())
    sw._recent.clear()
    logs = {p: p.read_bytes() for p in (HOME / "memory/log/events").glob("*.jsonl")}
    yield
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
