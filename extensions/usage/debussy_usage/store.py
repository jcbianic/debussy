"""store: the day's files of the trace, `<runtime>/extensions/usage/AAAA-MM-JJ.jsonl`, appended to and never rewritten (D3 and D8 of ADR 0086)."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from debussy_usage.digest import Tally, tally

CAP = 20_000  # events a day keeps; beyond it they are dropped and one `capped` line says so
CAPPED = json.dumps({"type": "capped"})


def dump(event: dict[str, Any]) -> str:
    """An event as its line: keys sorted, no space."""
    return json.dumps(event, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def utc_today() -> date:
    return datetime.now(UTC).date()


class Store:
    """The files of `folder`; `days` is how long they are kept. Safe among threads; the folder is made at the first write."""

    def __init__(self, folder: Path, days: int, cap: int = CAP, today: Callable[[], date] = utc_today) -> None:
        self.folder, self.days, self.cap, self.today = folder, days, cap, today
        self.lock = threading.Lock()
        self.counts: dict[date, int] = {}
        self.capped: set[date] = set()
        self.tallied: dict[date, tuple[tuple[int, int], Tally]] = {}  # with the file's time and size when it was read

    def add(self, events: Iterable[dict[str, Any]]) -> None:
        """Append the events to today's file, up to the cap of the day: the rest is dropped and a single `capped` line is written."""
        lines = [dump(e) for e in events]
        with self.lock:
            day = self.today()
            if day not in self.counts:
                self._open(day)
            room = max(self.cap - self.counts[day], 0)
            keep = lines[:room]
            if len(lines) > room and day not in self.capped:
                keep.append(CAPPED)
                self.capped.add(day)
            self.counts[day] += min(len(lines), room)
            if keep:
                with self._file(day).open("a", encoding="utf-8") as f:
                    f.write("".join(line + "\n" for line in keep))

    def _file(self, day: date) -> Path:
        return self.folder / f"{day.isoformat()}.jsonl"

    def _open(self, day: date) -> None:
        """The first write of a day: its count is that of the lines already there."""
        self.folder.mkdir(parents=True, exist_ok=True)
        existing = self._file(day).read_text(encoding="utf-8").splitlines() if self._file(day).exists() else []
        if CAPPED in existing:
            self.capped.add(day)
        self.counts[day] = len([line for line in existing if line != CAPPED])

    def _days(self) -> list[tuple[date, Path]]:
        """The day files of the folder, oldest first; whatever else lies there is not ours and is never touched."""
        found = []
        for f in self.folder.glob("????-??-??.jsonl") if self.folder.exists() else []:
            try:
                found.append((date.fromisoformat(f.stem), f))
            except ValueError:
                continue
        return sorted(found)

    def first(self) -> date | None:
        """The day of the oldest file."""
        with self.lock:
            return next((day for day, _ in self._days()), None)

    def purge(self) -> None:
        """Delete the files older than `days` days."""
        limit = self.today() - timedelta(days=self.days)
        with self.lock:
            for day, f in self._days():
                if day < limit:
                    f.unlink(missing_ok=True)
                    self.counts.pop(day, None)
                    self.capped.discard(day)
                    self.tallied.pop(day, None)

    def clear(self) -> None:
        """Delete every day file and forget the counts, so that today's cap starts again."""
        with self.lock:
            for _, f in self._days():
                f.unlink(missing_ok=True)
            self.counts.clear()
            self.capped.clear()
            self.tallied.clear()

    def tallies(self, files: int) -> list[tuple[date, Tally]]:
        """What the lines of each of the last `files` day files add up to, oldest first: a file that has not moved is not read again."""
        with self.lock:
            last = self._days()[-files:] if files > 0 else []
            for day, f in last:
                now = f.stat()
                mark = (now.st_mtime_ns, now.st_size)
                if day not in self.tallied or self.tallied[day][0] != mark:
                    self.tallied[day] = (mark, tally(self._lines(f)))
            return [(day, self.tallied[day][1]) for day, _ in last]

    def _lines(self, f: Path) -> Iterator[dict[str, Any]]:
        """The events of a day's file; a line that does not read is skipped."""
        for text in f.read_text(encoding="utf-8").splitlines():
            try:
                yield json.loads(text)
            except ValueError:
                continue
