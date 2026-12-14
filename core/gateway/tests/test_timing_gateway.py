"""The gateway records every request it serves (card 162): its generic route, where its code is, and what it took of the ledger."""

import datetime
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from debussy import timing
from debussy_gateway.app import create_app


def folder(world: Any) -> Path:
    return Path(world.debussy.settings.runtime) / "timings"


def report(world: Any, minutes: int = 2) -> dict[str, Any]:
    now = datetime.datetime.now(datetime.UTC)
    return timing.top(folder(world), start=now - datetime.timedelta(minutes=minutes), end=now + datetime.timedelta(minutes=1))


def rows(world: Any) -> dict[str, Any]:
    return {r["name"]: r for r in report(world)["rows"]}


def test_a_request_appears_under_its_route_with_where_its_code_is_without_any_command(world):
    with TestClient(
        create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0, timing_every=0.05)
    ) as client:
        assert client.get("/cards/counts").status_code == 200
        deadline = time.monotonic() + 3
        while "GET /cards/counts" not in rows(world) and time.monotonic() < deadline:
            time.sleep(0.05)  # the task wrote it: no stop yet
        row = rows(world)["GET /cards/counts"]
    assert row["calls"] == 1 and row["where"].startswith("debussy_gateway/card.py::")


@pytest.mark.parametrize("path", ["/account", "/palettes"])
def test_a_route_of_a_router_mounted_under_a_prefix_has_its_whole_path_and_its_where(world, path):
    with TestClient(create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0)) as client:
        client.get(path)
    prefixed = [r for r in report(world)["rows"] if r["name"].startswith(f"GET {path}")]
    assert prefixed and all(r["where"] and r["where"].startswith("debussy_gateway/") for r in prefixed)


def test_the_minute_under_way_is_on_disk_when_the_gateway_stops(world):
    with TestClient(
        create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0)
    ) as client:  # no tick will come
        client.get("/cards/counts")
        assert not list(folder(world).glob("*.jsonl"))
    assert "GET /cards/counts" in rows(world)


def test_a_request_without_a_route_is_recorded_under_none_and_a_stream_is_not_recorded(world):
    with TestClient(create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0)) as client:
        assert client.get("/nowhere/at/all?q=secret").status_code == 404
        client.get("/health")
    found = rows(world)
    assert found["(none)"]["slowest"] is None and found["(none)"]["calls"] == 1
    assert "GET /health" in found and not [n for n in found if "changes" in n]
    assert "secret" not in "".join(p.read_text() for p in folder(world).iterdir())


def test_a_route_that_raises_counts_an_error_and_goes_on_raising(world):
    app = create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0)

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("no")

    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/boom").status_code == 500
    assert rows(world)["GET /boom"]["errors"] == 1


@pytest.mark.slow  # it times what it asserts
def test_a_stream_is_timed_to_the_start_of_its_answer(world):
    app = create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0)

    @app.get("/stream")
    def stream() -> StreamingResponse:
        def body() -> Iterator[bytes]:
            time.sleep(0.3)
            yield b"done"

        return StreamingResponse(body())

    with TestClient(app) as client:
        r = client.get("/stream")
    assert r.text == "done"
    assert float(r.headers["server-timing"].rsplit("total;dur=", 1)[1]) < 300 and rows(world)["GET /stream"]["max_ms"] < 300


STEPS = ["quota", "runners", "sessions", "assignments", "rewordings", "boards", "plan", "cards", "board", "host", "queue", "jobs"]


def test_every_step_of_the_pass_is_recorded_with_its_three_parts_and_where_sweep_is(world):
    with TestClient(
        create_app(world.debussy, sweep_every=0.05, update_every=0, repository_every=0, watch_every=0, timing_every=0)
    ) as client:
        client.get("/health")
        time.sleep(0.5)
    now = datetime.datetime.now(datetime.UTC)
    found = timing.top(folder(world), start=now - datetime.timedelta(minutes=2), end=now + datetime.timedelta(minutes=1), by="step")["rows"]
    assert sorted(r["name"] for r in found) == sorted(STEPS)
    for row in found:
        assert row["kind"] == "step" and row["where"] == "debussy/build.py::Debussy.sweep"
        assert None not in (row["wait_share"], row["held_share"], row["outside_share"])
