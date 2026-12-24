"""The relevé's compaction: days older than yesterday fold into hours, deterministically, and the caps hold."""

import asyncio
import datetime
import gzip
import os
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from debussy import timing
from debussy.timing import store

DAY = datetime.datetime(2026, 11, 20, 0, 0, tzinfo=datetime.UTC)


class Clock:
    def __init__(self, at: datetime.datetime) -> None:
        self.at = at.timestamp()

    def __call__(self) -> float:
        return self.at


def took(elapsed: float, waited: float = 0.0, held: float = 0.0, statements: int = 0) -> SimpleNamespace:
    return SimpleNamespace(elapsed=elapsed, waited=waited, held=held, statements=statements)


def at(day: datetime.datetime, hour: int, minute: int = 0) -> datetime.datetime:
    return day.replace(hour=hour, minute=minute)


def make(tmp_path: Path, now: datetime.datetime) -> tuple[timing.Recorder, Clock, Path]:
    clock = Clock(now)
    folder = tmp_path / "timings"
    return timing.wire(folder, version="0.1.0@abc", clock=clock), clock, folder


def synthetic_day(recorder: timing.Recorder, clock: Clock, day: datetime.datetime, folder: Path) -> None:
    """A day of calls, keys that repeat across minutes and across flushes, and a torn last line."""
    for i in range(0, 24 * 60, 7):
        clock.at = (day + datetime.timedelta(minutes=i)).timestamp()
        for j in range(3):
            ms = 2 + (i * 13 + j * 101) % 400
            recorder.record(
                "route",
                f"GET /r{j % 2}",
                ms / 1000,
                took(ms / 1000, waited=ms / 4000, held=ms / 3000, statements=ms % 7),
                slow=f"/r{j % 2}?x=1",
            )
        if i % 14 == 0:
            recorder.flush()
            recorder.record("route", "GET /r0", 0.004, took(0.004))
            recorder.flush()
    recorder.flush()
    with (folder / f"{day.date().isoformat()}.jsonl").open("a") as f:
        f.write('{"t": 12, "k": "route", "x": "GET /r0", "v"')


FIGURES = ("calls", "total_s", "max_ms", "p95_ms", "wait_share", "held_share", "outside_share", "statements_per_call")


def figures(doc: dict[str, Any]) -> dict[tuple[str, str], tuple[Any, ...]]:
    return {(r["kind"], r["name"]): tuple(r[k] for k in FIGURES) for r in doc["rows"] if r["kind"] != "timing"}


def test_compaction_keeps_the_figures_of_every_hour_aligned_window(tmp_path):
    recorder, clock, folder = make(tmp_path, DAY)
    synthetic_day(recorder, clock, DAY, folder)
    windows = [(0, 24), (3, 4), (14, 17), (23, 24)]
    bound = lambda h: DAY + datetime.timedelta(hours=h)  # noqa: E731
    before = [timing.top(folder, start=bound(a), end=bound(b)) for a, b in windows]
    clock.at = datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC).timestamp()
    recorder.maintain()
    assert not (folder / "2026-11-20.jsonl").exists() and (folder / "2026-11-20.h.jsonl.gz").is_file()
    for (a, b), doc in zip(windows, before, strict=True):
        after = timing.top(folder, start=bound(a), end=bound(b))
        assert after["resolution"] == "hour" and doc["resolution"] == "minute"
        assert figures(after) == figures(doc), (a, b)
        for r in after["rows"]:
            # The relevé's own `timing` row is measured by the real clock (a loaded machine may take 200 ms); it has no slow path.
            if r["kind"] != "timing" and r["slowest"] is None:
                assert r["max_ms"] < 200


def test_two_compactions_of_one_file_give_the_same_bytes(tmp_path):
    recorder, clock, folder = make(tmp_path, DAY)
    synthetic_day(recorder, clock, DAY, folder)
    minute = folder / "2026-11-20.jsonl"
    copy = minute.read_bytes()
    clock.at = datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC).timestamp()
    recorder.maintain()
    first = (folder / "2026-11-20.h.jsonl.gz").read_bytes()
    minute.write_bytes(copy)
    recorder.maintain()
    assert (folder / "2026-11-20.h.jsonl.gz").read_bytes() == first and not minute.exists()


def test_a_tmp_left_by_a_crash_is_cleaned(tmp_path):
    recorder, _, folder = make(tmp_path, datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC))
    folder.mkdir()
    stale = folder / "2026-11-19.h.jsonl.gz.tmp-99-1"
    stale.write_bytes(b"half")
    os.utime(stale, (0, 0))
    recorder.maintain()
    assert not stale.exists()


def test_two_threads_compacting_the_same_day_leave_one_gz_and_no_exception(tmp_path):
    recorder, clock, folder = make(tmp_path, DAY)
    synthetic_day(recorder, clock, DAY, folder)
    clock.at = datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC).timestamp()
    errors: list[BaseException] = []
    barrier = threading.Barrier(2)

    def go() -> None:
        try:
            barrier.wait()
            store.compact_day(folder, DAY.date())
        except BaseException as e:
            errors.append(e)

    threads = [threading.Thread(target=go) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert [p.name for p in folder.iterdir()] == ["2026-11-20.h.jsonl.gz"]
    assert timing.top(folder, start=DAY, end=DAY + datetime.timedelta(days=1))["rows"]


def test_a_gz_beside_its_minute_file_is_computed_again_and_the_minute_file_goes(tmp_path):
    recorder, clock, folder = make(tmp_path, DAY)
    synthetic_day(recorder, clock, DAY, folder)
    clock.at = datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC).timestamp()
    gz = folder / "2026-11-20.h.jsonl.gz"
    minute = folder / "2026-11-20.jsonl"
    keep = minute.read_bytes()
    recorder.maintain()
    good = gz.read_bytes()
    minute.write_bytes(keep)
    gz.write_bytes(b"not a gzip")  # a crash between the two steps
    recorder.maintain()
    assert gz.read_bytes() == good and not minute.exists()


def test_the_minute_file_wins_when_both_exist_in_a_read(tmp_path):
    recorder, clock, folder = make(tmp_path, DAY)
    synthetic_day(recorder, clock, DAY, folder)
    (folder / "2026-11-20.h.jsonl.gz").write_bytes(gzip.compress(b""))
    doc = timing.top(folder, start=DAY, end=DAY + datetime.timedelta(days=1))
    assert doc["resolution"] == "minute" and doc["rows"]


def test_nothing_is_compacted_at_00_04_and_the_day_before_yesterday_at_00_05(tmp_path):
    d = datetime.datetime(2026, 11, 24, tzinfo=datetime.UTC)
    recorder, clock, folder = make(tmp_path, at(d, 0, 4))
    folder.mkdir()
    for day in (21, 22, 23):  # the day before yesterday is the 22nd, yesterday the 23rd; the 21st was done at 00:05 of the 23rd
        (folder / f"2026-11-{day}.jsonl").write_text("")
    (folder / "2026-11-21.jsonl").unlink()
    (folder / "2026-11-21.h.jsonl.gz").write_bytes(gzip.compress(b""))
    recorder.maintain()
    assert (folder / "2026-11-22.jsonl").exists()
    clock.at = at(d, 0, 5).timestamp()
    recorder.maintain()
    assert not (folder / "2026-11-22.jsonl").exists() and (folder / "2026-11-22.h.jsonl.gz").exists()
    assert (folder / "2026-11-23.jsonl").exists()


def test_the_start_compacts_every_day_that_is_late(tmp_path):
    recorder, _, folder = make(tmp_path, datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC))
    folder.mkdir()
    for day in (17, 18, 19, 22, 23):
        (folder / f"2026-11-{day}.jsonl").write_text("")

    async def go() -> None:
        task = asyncio.create_task(recorder.run(every=60))
        for _ in range(500):
            if len(list(folder.glob("*.jsonl"))) < 5:
                break
            await asyncio.sleep(0.01)
        task.cancel()  # the compaction under way, a thread's, is ended by `asyncio.run`

    asyncio.run(go())
    assert sorted(p.name for p in folder.iterdir()) == [f"2026-11-{d}.h.jsonl.gz" for d in (17, 18, 19, 22)] + ["2026-11-23.jsonl"]


def test_the_time_of_a_compaction_counts_under_timing(tmp_path):
    recorder, clock, folder = make(tmp_path, DAY)
    synthetic_day(recorder, clock, DAY, folder)
    noon = datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC)
    clock.at = noon.timestamp()
    recorder.maintain()
    recorder.flush()
    row = next(r for r in timing.top(folder, start=noon, end=noon + datetime.timedelta(minutes=1))["rows"] if r["kind"] == "timing")
    assert row["calls"] == 1 and row["total_s"] > 0


def test_the_day_in_progress_is_cut_at_its_cap_and_the_output_says_when(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DAY_CAP", 600)
    now = datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC)
    recorder, clock, folder = make(tmp_path, now)
    for i in range(30):
        clock.at = (now + datetime.timedelta(minutes=i)).timestamp()
        recorder.record("route", f"GET /r{i}", 0.01)
        recorder.flush()
    written = (folder / "2026-11-24.jsonl").stat().st_size
    assert 600 <= written < 1200
    doc = timing.top(folder, start=now, end=now + datetime.timedelta(minutes=40))
    assert doc["truncated"] is not None and doc["truncated"].endswith("Z")
    clock.at = (now + datetime.timedelta(minutes=50)).timestamp()
    recorder.record("route", "GET /late", 0.01)
    recorder.flush()
    assert (folder / "2026-11-24.jsonl").stat().st_size == written


def test_a_day_that_is_not_cut_says_nothing(tmp_path):
    now = datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC)
    recorder, _, folder = make(tmp_path, now)
    recorder.record("route", "GET /a", 0.01)
    recorder.flush()
    assert timing.top(folder, start=now - datetime.timedelta(hours=1), end=now)["truncated"] is None


def fill(folder: Path, day: str, size: int) -> Path:
    path = folder / f"{day}.h.jsonl.gz"
    path.write_bytes(b"x" * size)
    return path


def test_the_history_loses_its_oldest_days_first_and_the_total_never_passes_its_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "HISTORY_CAP", 250)
    monkeypatch.setattr(store, "TOTAL_CAP", 1000)
    recorder, _, folder = make(tmp_path, datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC))
    folder.mkdir()
    for day in ("2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13"):
        fill(folder, day, 100)
    recorder.maintain()
    assert sorted(p.name[:10] for p in folder.glob("*.gz")) == ["2026-11-12", "2026-11-13"]
    (folder / "2026-11-23.jsonl").write_bytes(b"y" * 900)
    recorder.maintain()
    assert sum(p.stat().st_size for p in folder.iterdir()) <= 1000


def test_a_day_older_than_90_days_is_removed(tmp_path):
    recorder, _, folder = make(tmp_path, datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC))
    folder.mkdir()
    fill(folder, "2026-08-25", 10)  # 91 days
    fill(folder, "2026-08-26", 10)  # 90 days
    recorder.maintain()
    assert [p.name[:10] for p in folder.glob("*.gz")] == ["2026-08-26"]


def test_a_window_on_a_compacted_day_is_rounded_to_the_hour_and_says_so(tmp_path):
    recorder, clock, folder = make(tmp_path, DAY)
    synthetic_day(recorder, clock, DAY, folder)
    clock.at = datetime.datetime(2026, 11, 24, 12, tzinfo=datetime.UTC).timestamp()
    recorder.maintain()
    doc = timing.top(folder, start=at(DAY, 14, 20), end=at(DAY, 16, 40))
    assert doc["resolution"] == "hour"
    assert (doc["from"], doc["to"]) == ("2026-11-20T14:00:00Z", "2026-11-20T17:00:00Z")
