"""POST /api/presence (SUP-4) : le battement de présence du Directeur. Il réécrit runtime/presence.json (le dernier état) et, quand un
écart entre deux battements actifs dépasse PRESENCE_GAP_S (ou qu'un battement inactif arrive), ajoute UN événement `presence.span` au
journal d'événements. Le corps n'admet que {route, active} : jamais de texte. Mêmes gardes que /api/command. Sur l'état factice."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from conftest import HOME
from test_commands import JSON, gw, restore, signed_in  # noqa: F401

from guildery_gateway import presence

FILE = HOME / "runtime/presence.json"
T0 = datetime(2026, 11, 5, 9, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def clock(monkeypatch, restore):   # noqa: F811 (après `restore` : le journal du jour est rendu tel quel avant sa vérification)
    logs = {p: p.read_bytes() for p in (HOME / "memory/log/events").glob("*.jsonl")}
    now = {"t": T0}
    monkeypatch.setattr(presence, "_now", lambda: now["t"])
    monkeypatch.delenv("PRESENCE_GAP_S", raising=False)
    yield now
    FILE.unlink(missing_ok=True)
    for p in (HOME / "memory/log/events").glob("*.jsonl"):
        if p in logs:
            p.write_bytes(logs[p])
        else:
            p.unlink()


def beat(body, minutes=None, clock=None, c=None, headers=None):
    if minutes is not None:
        clock["t"] = T0 + timedelta(minutes=minutes)
    return (c or gw()).post("/api/presence", content=body if isinstance(body, str) else json.dumps(body), headers=headers or JSON)


def spans():
    out = []
    for f in sorted((HOME / "memory/log/events").glob("*.jsonl")):
        out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "presence.span"]
    return out


def test_beats_write_the_last_state_and_no_event(clock):
    for m in (0, 1, 2):
        r = beat({"route": "board-kind", "active": True}, m, clock)
        assert r.status_code == 204, r.text
    doc = json.loads(FILE.read_text())
    assert doc == {"span_start": "2026-11-05T09:00:00Z", "last_active_at": "2026-11-05T09:02:00Z", "last_seen_at": "2026-11-05T09:02:00Z",
                   "route": "board-kind", "device": "127.0.0.1"}
    assert spans() == []


def test_a_gap_ends_the_span_with_exactly_one_event(clock):
    for m in (0, 1, 2, 20, 21, 22):
        assert beat({"route": "index", "active": True}, m, clock).status_code == 204
    ev = spans()
    assert len(ev) == 1
    assert {k: ev[0][k] for k in ("start", "end", "minutes", "device")} == {"start": "2026-11-05T09:00:00Z", "end": "2026-11-05T09:02:00Z",
                                                                            "minutes": 2.0, "device": "127.0.0.1"}
    assert set(ev[0]) == {"ts", "kind", "start", "end", "minutes", "device"}   # rien d'autre : ni route, ni texte
    assert json.loads(FILE.read_text())["span_start"] == "2026-11-05T09:20:00Z"


def test_the_gap_threshold_comes_from_the_settings(clock, monkeypatch):
    monkeypatch.setenv("PRESENCE_GAP_S", "1200")
    for m in (0, 15):
        beat({"route": "index", "active": True}, m, clock)
    assert spans() == []
    monkeypatch.setenv("PRESENCE_GAP_S", "60")
    beat({"route": "index", "active": True}, 17, clock)
    assert len(spans()) == 1


def test_a_hidden_page_closes_the_span_once(clock):
    beat({"route": "index", "active": True}, 0, clock)
    beat({"route": "index", "active": True}, 1, clock)
    assert beat({"route": "index", "active": False}, 1.5, clock).status_code == 204
    assert beat({"route": "index", "active": False}, 2, clock).status_code == 204
    beat({"route": "index", "active": True}, 30, clock)
    assert [(e["start"], e["end"]) for e in spans()] == [("2026-11-05T09:00:00Z", "2026-11-05T09:01:00Z")]


@pytest.mark.parametrize("body", [
    {"route": "index", "active": True, "text": "ce que le Directeur écrit"},
    {"route": "index", "active": True, "x": 120, "y": 40},
    {"route": "ce que le Directeur écrit", "active": True},
    {"route": "a" * 61, "active": True},
    {"route": "index", "active": "yes"},
    {"active": True},
    ["index"],
    "pas du json",
])
def test_a_body_with_anything_but_a_route_name_and_a_flag_is_refused_and_nothing_written(clock, body):
    r = beat(body, 0, clock)
    assert r.status_code == 400, r.text
    assert not FILE.exists() and spans() == []


def test_the_guards_of_every_write_apply(clock):
    assert beat({"route": "index", "active": True}, 0, clock, c=gw(session=False)).status_code == 401
    assert beat({"route": "index", "active": True}, 0, clock, headers={"content-type": "text/plain"}).status_code == 415
    assert beat({"route": "index", "active": True}, 0, clock, headers={**JSON, "origin": "http://evil"}).status_code == 403
    assert beat({"route": "index", "active": True, "pad": "x" * 600}, 0, clock).status_code == 413
    assert not FILE.exists()


def test_no_beat_ever_carries_text_to_the_disk(clock):
    beat({"route": "board-tasks-id", "active": True}, 0, clock)
    beat({"route": "board-tasks-id", "active": False}, 1, clock)
    written = FILE.read_text() + "".join(json.dumps(e) for e in spans())
    assert set(json.loads(FILE.read_text())) == {"span_start", "last_active_at", "last_seen_at", "route", "device"}
    assert "Directeur" not in written
