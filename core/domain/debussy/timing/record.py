"""record: the relevé's writing side. Every call is counted, aggregated by minute, and appended to the day's file in one write.

A line is the aggregate of (minute, kind, name, version): `t` the epoch minute, `k`, `x`, `v`, `c` calls, `s` seconds, `w` waited and
`h` held (seconds, of the ledger's lock), `e` errors, `b` the histogram (14 cases, 1 ms to 10 s), `m` the slowest call in ms and
`slow` its path (without a query string). Lines are additive: two of one key add up, so the gateway and the CLI may both write.
`record`, `routes` and `flush` never raise: the first failure is logged once, and the relevé goes on."""

from __future__ import annotations

import asyncio
import contextlib
import datetime
import inspect
import json
import logging
import os
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol

LOG = logging.getLogger("debussy.timing")
BOUNDS = tuple(10 ** (4 * i / 13) for i in range(14))  # ms: the upper bound of each case, 1 ms to 10 s
KEEP_DAYS = 2  # the minute files kept: today's and yesterday's
EPOCH = datetime.datetime(1970, 1, 1, tzinfo=datetime.UTC)


class Took(Protocol):
    """What a scope took (the kernel's `LedgerTime` fits it without an import)."""

    elapsed: float
    waited: float
    held: float


def case(ms: float) -> int:
    """The histogram case a duration falls in: the first whose bound is not under it, the last for anything longer."""
    return next((i for i, b in enumerate(BOUNDS) if ms <= b), len(BOUNDS) - 1)


def day_of(minute: int) -> datetime.date:
    return (EPOCH + datetime.timedelta(minutes=minute)).date()


def file_of(directory: Path, day: datetime.date) -> Path:
    return directory / f"{day.isoformat()}.jsonl"


def where_of(endpoint: Callable[..., object]) -> str:
    """Where a function lives, as `package/file.py::qualname`: the same installed or in a checkout, nothing of its enclosing function."""
    fn = inspect.unwrap(endpoint)
    module = getattr(fn, "__module__", "") or "?"
    qualname = getattr(fn, "__qualname__", repr(fn)).rsplit("<locals>.", 1)[-1]
    return f"{module.replace('.', '/')}.py::{qualname}"


def _blank() -> dict[str, object]:
    return {"c": 0, "s": 0.0, "w": 0.0, "h": 0.0, "e": 0, "b": [0] * len(BOUNDS), "m": 0.0, "slow": None}


class Recorder:
    """The relevé of one process. Its own lock is not the ledger's: `flush` swaps the buckets under it and writes outside it."""

    def __init__(self, directory: Path | Callable[[], Path], version: str, clock: Callable[[], float] = time.time) -> None:
        self._directory, self._version, self._clock = directory, version, clock
        self._lock = threading.Lock()
        self._buckets: dict[tuple[int, str, str], dict[str, object]] = {}
        self._warned = False

    def _dir(self) -> Path:
        return self._directory() if callable(self._directory) else self._directory  # asked at a write, never at the wiring

    def _failed(self) -> None:
        if not self._warned:
            self._warned = True
            LOG.warning("the timing relevé failed; it goes on without it", exc_info=True)

    def _add(self, kind: str, name: str, seconds: float, took: Took | None, error: bool, slow: str | None) -> None:
        """Counted under the lock, which the caller holds."""
        minute = int(self._clock() // 60)
        b = self._buckets.setdefault((minute, kind, name), _blank())
        ms = seconds * 1000
        b["c"] += 1  # type: ignore[operator]
        b["s"] += seconds  # type: ignore[operator]
        b["e"] += 1 if error else 0  # type: ignore[operator]
        b["b"][case(ms)] += 1  # type: ignore[index]
        if took is not None:
            b["w"] += took.waited  # type: ignore[operator]
            b["h"] += took.held  # type: ignore[operator]
        if ms >= b["m"]:  # type: ignore[operator]
            b["m"], b["slow"] = ms, (slow.split("?", 1)[0] if slow else None)

    def record(
        self, kind: str, name: str, seconds: float, took: Took | None = None, *, error: bool = False, slow: str | None = None
    ) -> None:
        began = time.perf_counter()
        try:
            with self._lock:
                self._add(kind, name, seconds, took, error, slow)
                self._add("timing", "timing", time.perf_counter() - began, None, False, None)
        except Exception:
            self._failed()

    def routes(self, endpoints: Mapping[str, Callable[..., object]]) -> None:
        """Where each route's code is, written beside the days' files for `top` to read."""
        try:
            where = {name: where_of(endpoint) for name, endpoint in endpoints.items()}
            directory = self._dir()
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "where.json").write_text(json.dumps({"route": where}, sort_keys=True, separators=(",", ":")))
        except Exception:
            self._failed()

    def flush(self) -> None:
        began = time.perf_counter()
        with self._lock:
            taken, self._buckets = self._buckets, {}
        try:
            days: dict[datetime.date, list[str]] = {}
            for (minute, kind, name), b in sorted(taken.items()):
                line = {"t": minute, "k": kind, "x": name, "v": self._version, **b}
                days.setdefault(day_of(minute), []).append(json.dumps(line, sort_keys=True, separators=(",", ":")))
            if days:
                directory = self._dir()
                directory.mkdir(parents=True, exist_ok=True)
                for day, lines in days.items():
                    data = ("\n".join(lines) + "\n").encode()
                    fd = os.open(file_of(directory, day), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
                    try:
                        os.write(fd, data)  # one write per batch: the CLI and the gateway share the file
                    finally:
                        os.close(fd)
        except Exception:
            self._failed()
        try:
            with self._lock:
                self._add("timing", "timing", time.perf_counter() - began, None, False, None)
        except Exception:
            self._failed()

    def purge(self) -> None:
        """The minute files older than yesterday's go: the relevé is bounded."""
        try:
            directory = self._dir()
            today = day_of(int(self._clock() // 60))
            for path in directory.glob("*.jsonl"):
                with contextlib.suppress(ValueError, OSError):
                    if (today - datetime.date(*map(int, path.stem.split("-")))).days >= KEEP_DAYS:
                        path.unlink()
        except Exception:
            self._failed()

    async def run(self, every: float = 60.0) -> None:
        """The gateway's task: purge at the start and at each new day, flush every `every` seconds."""
        await asyncio.to_thread(self.purge)
        day = day_of(int(self._clock() // 60))
        while True:
            await asyncio.sleep(every)
            await asyncio.to_thread(self.flush)
            if (today := day_of(int(self._clock() // 60))) != day:
                day = today
                await asyncio.to_thread(self.purge)


def wire(directory: Path | Callable[[], Path], *, version: str, clock: Callable[[], float] = time.time) -> Recorder:
    """The relevé of this process, writing in `directory` (or where the function says, at the first write), its lines marked `version`."""
    return Recorder(directory, version, clock)
