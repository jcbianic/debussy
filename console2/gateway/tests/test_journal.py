"""Le journal des coupures (journal.py) et /api/health enrichi : une ligne par événement, jamais le contenu d'une requête."""
import asyncio
import json
import re
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from guildery_gateway import journal, stream
from guildery_gateway.app import app
from guildery_gateway.state import SOURCE, Source

from conftest import HOME

STAMP = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z"


def lines(capsys) -> list[str]:
    return [l for l in capsys.readouterr().err.splitlines() if " gateway " in l]


def test_health_says_how_the_gateway_is_doing(client):
    client.get("/api/state")
    h = client.get("/api/health").json()
    assert h["ok"] is True and h["v"] == 1
    assert set(h) == {"ok", "v", "pid", "uptimeS", "recomputeMs", "snapshotAgeS", "sseClients", "waiting", "loops"}
    assert h["uptimeS"] >= 0 and h["recomputeMs"] > 0 and 0 <= h["snapshotAgeS"] < 5 and h["sseClients"] == 0 and h["waiting"] == 0


def test_health_never_recomputes_the_snapshot(client, monkeypatch):
    monkeypatch.setattr(SOURCE, "compute", lambda: (_ for _ in ()).throw(AssertionError("la santé ne recalcule pas")))
    assert client.get("/api/health").status_code == 200


def test_a_slow_request_is_logged_with_the_snapshot_context_and_no_content(client, capsys, monkeypatch):
    monkeypatch.setattr(journal, "SLOW_S", 0)
    client.get("/api/state?secret=hunter2")
    (line,) = [l for l in lines(capsys) if " slow " in l]
    assert re.match(rf"{STAMP} gateway slow GET /api/state status=200 ms=\d+ recompute_ms=\d+ waiting=0 threads=\d+$", line)
    assert "hunter2" not in line and "?" not in line


def test_a_fast_request_is_not_logged(client, capsys):
    client.get("/api/health")
    assert [l for l in lines(capsys) if " slow " in l] == []


def test_an_exception_is_logged_and_still_raised(capsys, monkeypatch):
    monkeypatch.setattr(SOURCE, "pair", lambda: (_ for _ in ()).throw(OSError("disque plein")))
    c = TestClient(app, raise_server_exceptions=False)
    assert c.get("/api/sessions").status_code == 500
    (line,) = [l for l in lines(capsys) if " error " in l]
    assert re.match(rf"{STAMP} gateway error GET /api/sessions exc=OSError: disque plein ms=\d+ ", line)


def test_start_and_clean_stop_say_pid_and_version(capsys):
    import os
    with TestClient(app) as c:
        c.get("/api/health")
    ls = [l for l in lines(capsys) if re.search(r" (start|stop) ", l)]
    assert len(ls) == 2 and f" start pid={os.getpid()} version=" in ls[0] and "contract=1" in ls[0]
    assert f" stop pid={os.getpid()} version=" in ls[1] and re.search(r"uptime_s=\d+ recompute_ms=\d+ waiting=0 threads=\d+$", ls[1])


def test_sse_clients_are_counted_and_their_coming_and_going_logged(capsys):
    async def run():
        gen = stream.events(Source(ttl=0), keep_alive=5, poll=0.05)
        await gen.__anext__()
        during = stream.CLIENTS
        await gen.aclose()
        return during
    during = asyncio.run(run())
    assert during == 1 and stream.CLIENTS == 0
    ls = [l for l in lines(capsys) if "sse-" in l]
    assert " sse-open clients=1" in ls[0] and re.search(r" sse-close clients=0 open_s=\d+$", ls[1])


def test_threads_waiting_for_the_snapshot_are_counted():
    import threading
    import time
    src = Source(ttl=0)
    seen = []
    src._lock.acquire()   # un recalcul en cours (un autre thread tient le verrou)
    t = threading.Thread(target=src.pair)
    t.start()
    time.sleep(0.2)
    seen.append(src.waiting)
    src._lock.release()
    t.join(10)
    assert seen == [1] and src.waiting == 0



@pytest.fixture()
def events(tmp_path, monkeypatch):
    """Les incident.core écrits pendant le test, dans un état à lui (jamais l'état partagé de la session), dans l'ordre écrit."""
    monkeypatch.setattr(journal, "state_home", lambda: tmp_path)
    return lambda: [e for f in sorted((tmp_path / "memory/log/events").glob("*.jsonl"))
                    for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "incident.core"]


def test_slow_requests_over_five_seconds_are_one_incident_core_per_minute_and_path_once_the_minute_is_over(events):
    t = datetime(2026, 11, 4, 8, 14, 3, tzinfo=timezone.utc).timestamp()
    box = journal.Incidents()
    box.add("GET", "/api/host", 11.2, t)
    box.add("GET", "/api/host", 6.0, t + 20)
    box.add("GET", "/api/state", 5.5, t + 30)
    box.flush(t + 40)   # la minute n'est pas finie : rien encore
    assert events() == []
    box.add("GET", "/api/host", 7.0, t + 60)   # la minute suivante
    box.flush(t + 61)
    got = events()
    assert [(e["method"], e["path"], e["ms"], e["count"]) for e in got] == [("GET", "/api/host", 11200, 2), ("GET", "/api/state", 5500, 1)]
    assert got[0]["ts"] == "2026-11-04T09:14:03+01:00"
    box.flush(None)   # la passerelle s'arrête : la minute ouverte aussi
    assert [(e["path"], e["count"]) for e in events()[2:]] == [("/api/host", 1)]


def test_a_request_over_the_incident_threshold_is_written_when_a_later_request_closes_its_minute(events, monkeypatch):
    async def ok(scope, receive, send):   # le middleware seul, sur une application minimale : rien du snapshot
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"{}"})
    client = TestClient(journal.Journal(ok, source=type("S", (), {"last_compute_s": None, "waiting": 0})()))
    t = datetime(2026, 11, 4, 9, 0, 0, tzinfo=timezone.utc).timestamp()
    clock = iter([t, t + 100])
    monkeypatch.setattr(journal, "INCIDENT_S", 0)
    monkeypatch.setattr(journal, "clock", lambda: next(clock))
    client.get("/api/host?secret=hunter2")
    assert events() == []
    monkeypatch.setattr(journal, "INCIDENT_S", 1e9)   # la requête suivante est rapide : elle ne fait que clore la minute
    client.get("/api/health")
    (e,) = events()
    assert (e["method"], e["path"], e["count"]) == ("GET", "/api/host", 1) and e["ms"] >= 0 and "hunter2" not in json.dumps(e)


def test_an_unwritable_ledger_is_a_warn_line_never_an_error(capsys, monkeypatch):
    monkeypatch.setattr(journal, "state_home", lambda: HOME / "nope" / "\0")
    box = journal.Incidents()
    box.add("GET", "/api/host", 6.0, 0)
    box.flush(None)
    assert any(" warn incident what=incident.core non écrit" in l for l in lines(capsys))
