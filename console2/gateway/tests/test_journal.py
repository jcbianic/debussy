"""Le journal des coupures (journal.py) et /api/health enrichi : une ligne par événement, jamais le contenu d'une requête."""
import asyncio
import re

from fastapi.testclient import TestClient

from guildery_gateway import journal, stream
from guildery_gateway.app import app
from guildery_gateway.state import SOURCE, Source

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
