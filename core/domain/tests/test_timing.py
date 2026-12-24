"""The relevé (`debussy.timing`): what is recorded is written by the minute, and `top` reads it back as the contract of schema 1."""

import asyncio
import datetime
import json
import logging
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from debussy import timing

NOON = datetime.datetime(2026, 11, 24, 12, 0, 30, tzinfo=datetime.UTC)
FIELDS = {
    1: SimpleNamespace(
        envelope={"schema", "from", "to", "resolution", "versions", "mixed_versions", "truncated", "rows"},
        row={
            "kind", "name", "calls", "total_s", "mean_ms", "p50_ms", "p95_ms", "max_ms", "errors", "wait_share", "held_share",
            "outside_share", "statements_per_call", "where", "versions", "slowest",
        },
    )
}  # fmt: skip


class Clock:
    def __init__(self, at: datetime.datetime = NOON) -> None:
        self.at = at.timestamp()

    def __call__(self) -> float:
        return self.at


def took(elapsed: float, waited: float = 0.0, held: float = 0.0, statements: int = 0) -> SimpleNamespace:
    return SimpleNamespace(elapsed=elapsed, waited=waited, held=held, statements=statements)


def window(minutes: int = 60, end: datetime.datetime = NOON) -> dict[str, Any]:
    return {"start": end - datetime.timedelta(minutes=minutes), "end": end}


def lines(directory: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for f in sorted(directory.glob("*.jsonl")) for x in f.read_text().splitlines()]


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def recorder(tmp_path: Path, clock: Clock) -> timing.Recorder:
    return timing.wire(tmp_path / "timings", version="0.1.0@abc", clock=clock)


def test_a_flush_writes_a_line_per_minute_kind_name_and_version_and_top_adds_two_flushes(recorder, tmp_path):
    recorder.record("route", "GET /a", 0.010)
    recorder.record("route", "GET /a", 0.030)
    recorder.record("route", "GET /b", 0.020)
    recorder.flush()
    recorder.record("route", "GET /a", 0.020)
    recorder.flush()
    written = [x for x in lines(tmp_path / "timings") if x["k"] == "route"]
    assert sorted((x["x"], x["c"]) for x in written) == [("GET /a", 1), ("GET /a", 2), ("GET /b", 1)]
    assert (tmp_path / "timings" / "2026-11-24.jsonl").is_file()
    rows = {r["name"]: r for r in timing.top(tmp_path / "timings", **window())["rows"]}
    assert rows["GET /a"]["calls"] == 3 and rows["GET /a"]["total_s"] == pytest.approx(0.060)


def test_top_ranks_by_total_time_and_computes_the_figures_of_a_row(recorder, tmp_path):
    recorder.record("route", "GET /fast", 0.001)
    for ms in (10, 10, 10, 10, 2000):
        recorder.record(
            "route",
            "GET /slow",
            ms / 1000,
            took(ms / 1000, waited=ms / 4000, held=ms / 2000, statements=4 if ms == 2000 else 2),
            error=ms == 2000,
            slow="/slow/1?q=x",
        )
    recorder.flush()
    doc = timing.top(tmp_path / "timings", **window())
    slow = next(r for r in doc["rows"] if r["name"] == "GET /slow")
    assert [r["name"] for r in doc["rows"] if r["kind"] == "route"] == ["GET /slow", "GET /fast"]
    assert (slow["calls"], slow["errors"], slow["max_ms"]) == (5, 1, 2000.0)
    assert slow["mean_ms"] == pytest.approx(408.0)
    assert slow["p50_ms"] == pytest.approx(10 ** (4 * 4 / 13), abs=0.01)  # the upper bound of the case 10 ms falls in
    assert slow["p95_ms"] >= 2000
    assert (slow["wait_share"], slow["held_share"]) == (0.25, 0.5) and slow["wait_share"] + slow["held_share"] + slow[
        "outside_share"
    ] == pytest.approx(1)
    assert slow["slowest"] == {"path": "/slow/1", "ms": 2000.0}
    assert slow["versions"] == ["0.1.0@abc"] and slow["statements_per_call"] == 2.4 and slow["where"] is None


def test_a_name_that_is_not_a_scope_s_has_no_statements_per_call(recorder, tmp_path):
    recorder.record("command", "card show", 0.01)
    recorder.flush()
    rows = {r["name"]: r for r in timing.top(tmp_path / "timings", **window())["rows"]}
    assert rows["card show"]["statements_per_call"] is None


def test_top_bounds_its_window_to_the_minute(recorder, clock, tmp_path):
    for minute in (0, 1, 2, 3):
        clock.at = NOON.replace(second=0).timestamp() + 60 * minute
        recorder.record("route", "GET /a", 0.010)
    recorder.flush()
    calls = lambda doc: next(r for r in doc["rows"] if r["name"] == "GET /a")["calls"]  # noqa: E731
    start = NOON.replace(second=0)
    assert (
        calls(timing.top(tmp_path / "timings", start=start + datetime.timedelta(minutes=1), end=start + datetime.timedelta(minutes=3))) == 2
    )
    assert calls(timing.top(tmp_path / "timings", start=start, end=start + datetime.timedelta(minutes=4))) == 4


def test_a_window_with_two_versions_says_so(tmp_path, clock):
    # two processes of two versions write their own lines
    for version in ("0.1.0@a", "0.2.0@b"):
        r = timing.wire(tmp_path / "timings", version=version, clock=clock)
        r.record("route", "GET /a", 0.01)
        r.flush()
    doc = timing.top(tmp_path / "timings", **window())
    assert doc["mixed_versions"] is True and doc["versions"] == ["0.1.0@a", "0.2.0@b"]
    assert timing.top(tmp_path / "timings", **window(end=NOON - datetime.timedelta(days=1)))["mixed_versions"] is False


def test_the_json_schema_is_frozen_until_schema_changes(recorder, tmp_path):
    recorder.record("route", "GET /a", 0.01, took(0.01))
    recorder.flush()
    doc = timing.top(tmp_path / "timings", **window())
    assert set(doc) == FIELDS[doc["schema"]].envelope
    assert doc["rows"] and all(set(r) == FIELDS[doc["schema"]].row for r in doc["rows"])
    assert (doc["resolution"], doc["truncated"]) == ("minute", None)
    assert json.loads(json.dumps(doc)) == doc


def test_what_precedes_the_last_flush_survives_a_crash(recorder, tmp_path):
    async def go() -> None:
        recorder.record("route", "GET /before", 0.01)
        task = asyncio.create_task(recorder.run(every=0.01))
        for _ in range(500):
            if any("GET /before" in p.read_text() for p in (tmp_path / "timings").glob("*.jsonl")):
                break
            await asyncio.sleep(0.01)
        recorder.record("route", "GET /after", 0.01)
        task.cancel()  # the process dies: no flush

    asyncio.run(go())
    names = {r["name"] for r in timing.top(tmp_path / "timings", **window())["rows"]}
    assert "GET /before" in names and "GET /after" not in names


def test_a_failing_relevé_raises_nothing_and_warns_once(tmp_path, clock, caplog):
    blocked = tmp_path / "timings"
    blocked.write_text("a file where the folder should be")
    recorder = timing.wire(blocked, version="v", clock=clock)
    with caplog.at_level(logging.WARNING, logger="debussy.timing"):
        recorder.record("route", "GET /a", 0.01)
        recorder.flush()
        recorder.record("route", "GET /a", 0.01)
        recorder.flush()
        recorder.routes({"GET /a": lambda: None})
    assert len([r for r in caplog.records if r.name == "debussy.timing"]) == 1


def test_the_folder_is_resolved_at_the_first_write_only(tmp_path: Path, clock: Clock):
    asked: list[int] = []

    def folder() -> Path:
        asked.append(1)
        return tmp_path / "timings"

    recorder = timing.wire(folder, version="v", clock=clock)
    recorder.record("route", "GET /a", 0.01)
    assert asked == [] and not (tmp_path / "timings").exists()
    recorder.flush()
    assert asked == [1] and (tmp_path / "timings").is_dir()


def test_the_purge_removes_the_files_older_than_yesterday_at_the_start(recorder, tmp_path):
    folder = tmp_path / "timings"
    folder.mkdir()
    for day in ("2026-11-21", "2026-11-22", "2026-11-23"):
        (folder / f"{day}.jsonl").write_text("")

    async def go() -> None:
        task = asyncio.create_task(recorder.run(every=60))
        for _ in range(500):
            if len(list(folder.glob("*.jsonl"))) < 3:
                break
            await asyncio.sleep(0.01)
        task.cancel()  # the purge under way, a thread's, is ended by `asyncio.run`

    asyncio.run(go())
    assert sorted(p.name for p in folder.glob("*.jsonl")) == ["2026-11-23.jsonl"]


def test_the_relevé_times_itself_under_timing(recorder, tmp_path):
    recorder.record("route", "GET /a", 0.01)
    recorder.flush()
    recorder.flush()
    own = next(r for r in timing.top(tmp_path / "timings", **window())["rows"] if r["kind"] == "timing")
    assert own["name"] == "timing" and own["calls"] > 0 and own["where"] is None


def test_a_query_string_never_reaches_a_file_or_the_output(recorder, tmp_path):
    recorder.record("route", "GET /x", 0.5, slow="/x?q=secret")
    recorder.flush()
    doc = timing.top(tmp_path / "timings", **window())
    assert doc["rows"][0]["slowest"]["path"] == "/x"
    everything = timing.render(doc) + json.dumps(doc) + "".join(p.read_text() for p in (tmp_path / "timings").iterdir())
    assert "secret" not in everything


def test_routes_say_where_their_code_is_and_top_reads_it_back(recorder, tmp_path):
    def outer():
        def show() -> None: ...

        return show

    recorder.routes({"GET /cards/{card_id}": outer()})
    recorder.record("route", "GET /cards/{card_id}", 0.01)
    recorder.flush()
    row = timing.top(tmp_path / "timings", **window())["rows"][0]
    assert row["where"].endswith("test_timing.py::show")  # its file and its function, nothing of the function around it


def test_render_draws_a_table_with_its_header(recorder, tmp_path):
    recorder.record("route", "GET /a", 0.01, took(0.01, held=0.004))
    recorder.flush()
    text = timing.render(timing.top(tmp_path / "timings", **window()))
    head, columns, *rows = text.splitlines()
    assert "versions: 0.1.0@abc" in head and columns.split()[:4] == ["KIND", "NAME", "CALLS", "TOTAL_S"]
    assert rows[0].split()[:3] == ["route", "GET", "/a"]


def test_a_command_that_records_imports_no_asyncio():
    """The CLI records each command through the relevé; asyncio (and ssl under it) serves the gateway's loop alone (`Recorder.run`)."""
    probe = "import sys, debussy.timing; print('asyncio' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True).stdout.split() == ["False"]
