"""Le sélecteur Pause · Lecture · Avance rapide du header de la console v2 (proposition 2026-11-02-d1) : la commande `pace-set` écrit operating/PAUSE et
operating/budget.json en un geste, GET /api/switches dit où il en est (`pace`), chaque bascule est un événement `pace` de memory/log/events. Sur l'état
factice : jamais le vivant (le tick passe par un FakeHost)."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from conftest import HOME
from test_commands import gw, post, restore, signed_in, tree  # noqa: F401

from guildery.repository.host_fake import FakeHost

from guildery_gateway import switch_commands as sw
from guildery_gateway import switches

PAUSE, BUDGET, USAGE, HARDSTOP = HOME / "operating/PAUSE", HOME / "operating/budget.json", HOME / "runtime/usage.json", HOME / "runtime/quota.hardstop"
NOW = datetime.now(timezone.utc).replace(microsecond=0)
WEEK_RESET, FIVE_RESET = NOW + timedelta(days=3), NOW + timedelta(hours=2)
Z = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")   # noqa: E731


@pytest.fixture(autouse=True)
def fresh(monkeypatch, restore):   # après `restore` : le journal d'événements du jour, auquel pace-set ajoute, est rendu tel quel avant sa vérification
    sw._recent.clear()
    monkeypatch.setattr(sw, "HOST", FakeHost())
    before = set(tree())
    logs = {p: p.read_bytes() for p in (HOME / "memory/log/events").glob("*.jsonl")}
    USAGE.parent.mkdir(parents=True, exist_ok=True)
    PAUSE.parent.mkdir(parents=True, exist_ok=True)   # operating/: another test of the shard used to make it
    USAGE.write_text(json.dumps({"seven_day": {"utilization": 40, "resets_at": WEEK_RESET.isoformat()},
                                 "five_hour": {"utilization": 10, "resets_at": FIVE_RESET.isoformat()}}))
    yield
    sw._recent.clear()
    for p in (PAUSE, BUDGET, USAGE, HARDSTOP):
        p.unlink(missing_ok=True)
    for rel in set(tree()) - before:
        (HOME / rel).unlink(missing_ok=True)
    for p, b in logs.items():
        p.write_bytes(b)


def pace(p):
    return post(gw(), {"kind": "pace-set", "pace": p})


def now_pace():
    return switches.view().dump()["pace"]


def inbox(before):
    return [HOME / p for p in set(tree()) - before if "inbox" in p]


def events():
    out = []
    for f in sorted((HOME / "memory/log/events").glob("*.jsonl")):
        out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "pace"]
    return out


def test_announced_and_play_by_default():
    v = switches.view().dump()
    assert "pace-set" in v["commands"] and v["pace"] == "play"


def test_fast_forward_burns_both_levels_until_their_reset_and_lifts_the_stops():
    PAUSE.write_text("paused\n")
    HARDSTOP.write_text("hard stop\n")
    before = set(tree())
    r = pace("ff")
    assert r.status_code == 200 and r.json()["task"] == "pace", r.json()
    assert not PAUSE.exists() and not HARDSTOP.exists()
    doc = json.loads(BUDGET.read_text())
    assert doc["week"] == {"mode": "burn", "until": Z(WEEK_RESET)} and doc["five_hour"] == {"mode": "burn", "until": Z(FIVE_RESET)}
    msgs = inbox(before)
    assert len(msgs) == 1 and "budget: week=burn five_hour=burn" in msgs[0].read_text()
    assert sw.HOST.calls == [("start", "guildery-tick.service")]   # un seul réveil : celui du courrier
    assert now_pace() == "ff"


def test_fast_forward_keeps_the_deadline_in_force_and_the_pool():
    kept = Z(NOW + timedelta(days=1))
    BUDGET.write_text(json.dumps({"week": {"mode": "frugal", "until": kept, "cap_pct": 80}, "max_workers": 6}))
    assert now_pace() == "custom"
    assert pace("ff").status_code == 200
    doc = json.loads(BUDGET.read_text())
    assert doc["week"] == {"mode": "burn", "until": kept} and doc["five_hour"]["until"] == Z(FIVE_RESET) and doc["max_workers"] == 6


def test_pause_keeps_the_budget():
    assert pace("ff").status_code == 200
    doc = BUDGET.read_text()
    assert pace("pause").status_code == 200
    assert PAUSE.read_text().startswith("paused by Director via console ") and BUDGET.read_text() == doc and now_pace() == "pause"


def test_play_lifts_the_pause_and_brings_the_budget_back_to_normal():
    assert pace("ff").status_code == 200
    assert pace("pause").status_code == 200
    before = set(tree())
    assert pace("play").status_code == 200
    assert not PAUSE.exists() and not BUDGET.exists() and now_pace() == "play"
    msgs = inbox(before)
    assert len(msgs) == 1 and "retour au rythme normal" in msgs[0].read_text()


def test_play_from_a_plain_pause_tells_nobody_but_wakes_the_tick():
    PAUSE.write_text("paused\n")
    before = set(tree())
    assert pace("play").status_code == 200
    assert inbox(before) == [] and sw.HOST.calls == [("start", "guildery-tick.service")]


def test_the_same_pace_again_is_refused_without_writing():
    r = pace("play")
    assert r.status_code == 409 and "déjà en lecture" in r.json()["error"]["message"]
    assert pace("ff").status_code == 200
    before = sorted(tree())
    assert pace("ff").status_code == 409 and sorted(tree()) == before


def test_each_switch_is_an_event():
    for p in ("ff", "pause", "play"):
        assert pace(p).status_code == 200
    assert [(e["from"], e["to"]) for e in events()[-3:]] == [("play", "ff"), ("ff", "pause"), ("pause", "play")]


@pytest.mark.parametrize("raw", [{"pace": "rewind"}, {"pace": None}, {}, {"pace": "ff", "x": 1}])
def test_invalid_paces_are_refused_without_writing(raw):
    before = sorted(tree())
    r = post(gw(), {"kind": "pace-set", **raw})
    assert r.status_code == 400 and sorted(tree()) == before
