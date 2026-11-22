"""store: the day's files of the trace, `<runtime>/usage/AAAA-MM-JJ.jsonl`, appended to and never rewritten (D3 and D8 of ADR 0085)."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

CAP = 20_000  # events a day keeps; beyond it they are dropped and one `capped` line says so
CAPPED = json.dumps({"type": "capped"})


def dump(event: dict[str, Any]) -> str:
    """An event as its line: keys sorted, no space."""
    return json.dumps(event, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def utc_today() -> date:
    return datetime.now(UTC).date()


class Store:
    """The files of `folder`, kept `days` days. Safe among threads; the folder is made at the first write."""

    def __init__(self, folder: Path, days: int, cap: int = CAP, today: Callable[[], date] = utc_today) -> None:
        self.folder, self.days, self.cap, self.today = folder, days, cap, today
        self.lock = threading.Lock()
        self.counts: dict[date, int] = {}
        self.capped: set[date] = set()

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
        """The first write of a day: its count is that of the lines already there, and the files older than `days` go."""
        self.folder.mkdir(parents=True, exist_ok=True)
        existing = self._file(day).read_text(encoding="utf-8").splitlines() if self._file(day).exists() else []
        if CAPPED in existing:
            self.capped.add(day)
        self.counts[day] = len([line for line in existing if line != CAPPED])
        oldest = day - timedelta(days=self.days)
        for f in self.folder.glob("*.jsonl"):
            try:
                if date.fromisoformat(f.stem) < oldest:
                    f.unlink()
            except ValueError:
                continue  # not a day's file: not ours to remove
