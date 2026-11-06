"""Les places d'auto-amélioration (IMPROVE_MAX) réglées depuis le board : la commande `pool-set` (bornes 0 <= improve <= pool - 1, operating/workers.json écrit d'un
bloc et sans perdre les autres clés, créé s'il manque) et sa lecture (GET /api/switches `pool`). Sur l'état factice, jamais le vivant."""
import json
import os

import pytest
from conftest import HOME, proposal
from test_commands import gw, post, restore, signed_in, tree  # noqa: F401

from guildery.repository.host_fake import FakeHost

from guildery_gateway import release_cmd_switch as sw
from guildery_gateway import switches

WORKERS = HOME / "operating/workers.json"
IMPROVE_DIR = HOME / "runtime/pool/improve"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    sw._recent.clear()
    monkeypatch.setattr(sw, "HOST", FakeHost())
    WORKERS.unlink(missing_ok=True)
    yield
    WORKERS.unlink(missing_ok=True)
    for p in IMPROVE_DIR.glob("*") if IMPROVE_DIR.exists() else []:
        p.unlink()


def cmd(**kw):
    return post(gw(), {"kind": "pool-set", **kw})


def pool():
    return switches.view().dump()["pool"]


def test_the_pool_is_read_from_the_conf_in_force():
    p = pool()
    assert p["max"] >= 2 and 0 <= p["improve"] < p["max"] and p["running"] == 0 and p["full"] is False


def test_the_pool_has_no_queue_of_go_any_more():
    """A full pool refuses an improve-* and queues nothing: the view has places and counts, no `queued`."""
    assert set(pool()) == {"max", "improve", "running", "workers", "full"}


def test_a_value_is_written_with_who_and_when_and_shown_at_once():
    WORKERS.parent.mkdir(parents=True, exist_ok=True)
    WORKERS.write_text(json.dumps({"pool": 12, "improve": 3}))
    r = cmd(improve=6)
    assert r.status_code == 200 and r.json()["ok"] is True, r.json()
    doc = json.loads(WORKERS.read_text())
    assert doc["improve"] == 6 and doc["pool"] == 12 and doc["by"] == "director via console" and doc["at"].endswith("Z")
    assert pool()["improve"] == 6 and pool()["max"] == 12


def test_the_other_keys_of_workers_json_are_kept():
    WORKERS.parent.mkdir(parents=True, exist_ok=True)
    other = {"pool": 12, "improve": 3, "drive_every_min": 7, "auto": "idle", "auto_max": 2, "build": {"model": "slow", "alert_usd": 4, "hard_usd": None}}
    WORKERS.write_text(json.dumps(other))
    assert cmd(improve=0).status_code == 200
    doc = json.loads(WORKERS.read_text())
    assert {k: v for k, v in doc.items() if k not in ("improve", "by", "at")} == {k: v for k, v in other.items() if k != "improve"} and doc["improve"] == 0


def test_an_absent_file_is_created_with_the_pool_in_force():
    assert not WORKERS.exists()
    in_force = pool()["max"]
    assert cmd(improve=1).status_code == 200
    doc = json.loads(WORKERS.read_text())
    assert doc["pool"] == in_force and doc["improve"] == 1 and pool()["improve"] == 1 and not list(WORKERS.parent.glob(".workers.json*"))


def test_a_file_without_a_pool_gets_the_pool_in_force_or_the_value_would_be_ignored():
    WORKERS.parent.mkdir(parents=True, exist_ok=True)
    WORKERS.write_text(json.dumps({"drive_every_min": 7}))
    in_force = pool()["max"]
    assert cmd(improve=1).status_code == 200
    assert json.loads(WORKERS.read_text())["pool"] == in_force and pool()["improve"] == 1


@pytest.mark.parametrize("value", [-1, 12, 13, 2.5, "3", None, True])
def test_a_value_out_of_bounds_is_refused_without_writing(value):
    WORKERS.parent.mkdir(parents=True, exist_ok=True)
    WORKERS.write_text(json.dumps({"pool": 12, "improve": 3}))
    r = cmd(improve=value)
    assert r.status_code == 400 and r.json()["error"]["field"] == "improve", r.json()
    assert json.loads(WORKERS.read_text()) == {"pool": 12, "improve": 3}


def test_an_unknown_field_is_refused():
    assert cmd(improve=2, pool=9).status_code == 400 and not WORKERS.exists()


def test_an_unreadable_workers_file_is_refused_not_overwritten():
    WORKERS.parent.mkdir(parents=True, exist_ok=True)
    WORKERS.write_text("{ pas du json")
    assert cmd(improve=2).status_code == 400 and WORKERS.read_text() == "{ pas du json"


def test_the_pool_is_full_when_the_improve_places_are_taken():
    WORKERS.parent.mkdir(parents=True, exist_ok=True)
    WORKERS.write_text(json.dumps({"pool": 12, "improve": 1}))
    IMPROVE_DIR.mkdir(parents=True, exist_ok=True)
    (IMPROVE_DIR / str(os.getpid())).write_text("")   # un pid vivant : le nôtre
    p = pool()
    assert (p["running"], p["improve"], p["full"]) == (1, 1, True)
    assert cmd(improve=2).status_code == 200 and pool()["full"] is False


def test_the_command_is_served_and_announced():
    assert "pool-set" in switches.SWITCH_KINDS and "pool-set" in switches.view().dump()["commands"]


# ── une carte sans session que la taille du pool retient ──
from test_card_exchanges import ID, QUESTIONS, line, write   # noqa: E402
from test_orchestrated_gestures import cards, view, wakes   # noqa: E402,F401  (fixtures : les cartes factices)


def fill_improve_places(improve=1):
    WORKERS.parent.mkdir(parents=True, exist_ok=True)
    WORKERS.write_text(json.dumps({"pool": 12, "improve": improve}))
    IMPROVE_DIR.mkdir(parents=True, exist_ok=True)
    (IMPROVE_DIR / str(os.getpid())).write_text("")


def stalled_in_build():
    write(line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context=""), line(3, "answer", "director", verdict="go"))


def test_a_stalled_card_says_the_pool_is_full_instead_of_stalled(wakes):   # noqa: F811
    stalled_in_build()
    fill_improve_places(improve=1)
    b = view(ID)["blocked"]
    assert b["reason"] == "en attente d'une place : pool d'auto-amélioration plein (1/1)" and b["kind"] == "delivery" and b["pool"] == {"running": 1, "max": 1}
    assert view(ID)["orchestrated"]["why"].startswith("calée")   # ce que dit le moteur ne change pas : seul le blocage montre la cause


def test_a_stalled_card_stays_stalled_while_the_pool_has_a_free_place(wakes):   # noqa: F811
    stalled_in_build()
    fill_improve_places(improve=3)
    b = view(ID)["blocked"]
    assert b["reason"].startswith("calée") and "pool" not in b


def test_a_card_framed_by_a_gone_orchestrator_shows_the_full_pool_too(wakes):   # noqa: F811
    write(line(0, "armed", "engine", mode="orchestrated", idea="Une idée", context=""))
    (HOME / f"memory/log/proposals/{ID}.json").unlink()   # pas encore de cadrage : l'idée seule
    fill_improve_places(improve=1)
    b = view(ID)["blocked"]
    assert b["kind"] == "framing" and b["pool"] == {"running": 1, "max": 1} and b["reason"].startswith("en attente d'une place")
    proposal(ID, "Carte orchestrée", questions=QUESTIONS)   # rendue à la fixture des cartes
