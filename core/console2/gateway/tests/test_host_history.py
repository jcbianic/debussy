"""GET /api/host/history (host_history.py) : les relevés de la machine pour la page Machine. 24 h et 7 j : runtime/host-samples.jsonl
(un relevé toutes les 5 min, bin/observe) ; 30 j : les événements horaires host.sample du journal. Lecture seule."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from guildery_gateway import host_history

NOW = datetime(2026, 11, 6, 12, 0, tzinfo=timezone.utc)


def at(**ago) -> str:
    return (NOW - timedelta(**ago)).isoformat()


def fine(home, *rows):
    (home / "runtime").mkdir(parents=True, exist_ok=True)
    (home / "runtime/host-samples.jsonl").write_text("".join(r if isinstance(r, str) else json.dumps(r) + "\n" for r in rows))


def test_24h_keeps_the_readings_of_the_last_day_sorted(tmp_path):
    fine(tmp_path, {"ts": at(hours=1), "load": 2.0, "cores": 4}, {"ts": at(hours=30), "load": 9.0}, {"ts": at(hours=2), "load": 1.0, "cores": 4})
    d = host_history.history(tmp_path, "24h", NOW)
    assert d == {"period": "24h", "source": "fine", "stepS": 300, "since": at(hours=2),
                 "points": [{"at": at(hours=2), "load": 1.0, "cores": 4}, {"at": at(hours=1), "load": 2.0, "cores": 4}]}


def test_two_readings_of_the_same_instant_are_both_kept(tmp_path):
    fine(tmp_path, {"ts": at(hours=1), "load": 2.0}, {"ts": at(hours=1), "load": 3.0})
    d = host_history.history(tmp_path, "24h", NOW)
    assert [p["load"] for p in d["points"]] == [2.0, 3.0]


def test_7d_includes_a_reading_of_3_days_ago(tmp_path):
    fine(tmp_path, {"ts": at(days=3), "load": 1.0}, {"ts": at(days=8), "load": 1.0})
    d = host_history.history(tmp_path, "7d", NOW)
    assert [p["at"] for p in d["points"]] == [at(days=3)] and d["source"] == "fine" and d["stepS"] == 300


def test_30d_reads_only_the_host_sample_events_and_skips_a_malformed_line(tmp_path):
    ev = tmp_path / "memory/log/events"
    ev.mkdir(parents=True)
    (ev / "2026-11-01.jsonl").write_text("\n".join([
        json.dumps({"ts": at(days=5), "kind": "host.sample", "load": 3.0, "swap_pct": 8.9, "workers": 1}),
        json.dumps({"ts": at(days=5), "kind": "quota.sample", "week_pct": 4}),
        "{pas du json",
        json.dumps({"ts": at(days=40), "kind": "host.sample", "load": 7.0}),
    ]) + "\n")
    d = host_history.history(tmp_path, "30d", NOW)
    assert d == {"period": "30d", "source": "hourly", "stepS": 3600, "since": at(days=5),
                 "points": [{"at": at(days=5), "load": 3.0, "swap_pct": 8.9, "workers": 1}]}


def test_nothing_recorded_yet_is_an_empty_answer(tmp_path):
    d = host_history.history(tmp_path, "24h", NOW)
    assert (d["points"], d["since"]) == ([], None)


def test_the_route_answers_400_on_an_unknown_period_and_200_with_the_keys_without_writing(client, tmp_path, monkeypatch):
    monkeypatch.setenv("GUILDERY_STATE_HOME", str(tmp_path))
    fine(tmp_path, {"ts": datetime.now(timezone.utc).isoformat(), "load": 1.0})
    before = sorted(p for p in tmp_path.rglob("*"))
    assert client.get("/api/host/history?period=1y").status_code == 400
    r = client.get("/api/host/history?period=24h")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert set(r.json()) == {"period", "source", "stepS", "since", "points"} and len(r.json()["points"]) == 1
    assert sorted(p for p in tmp_path.rglob("*")) == before
