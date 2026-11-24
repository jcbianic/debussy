"""store: the relevé's files. A day is written by the minute, then folded into hours and compressed; the caps keep the folder bounded.

`<day>.jsonl` holds the lines of a day at the minute, appended by whoever records (the gateway, the CLI); `<day>.h.jsonl.gz` holds the
same day folded by (hour, kind, name, version), its lines sorted and its bytes a function of the minute file alone (no mtime, a fixed
level), written aside then moved in place. `slow` is kept only for an hour whose slowest call reached `SLOW_MS`. The caps are read at
each call, so a test may lower them: a day stops being written at `DAY_CAP`, the history keeps `HISTORY_DAYS` days within `HISTORY_CAP`,
the folder as a whole within `TOTAL_CAP`, the oldest going first."""

from __future__ import annotations

import datetime
import gzip
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

EPOCH = datetime.datetime(1970, 1, 1, tzinfo=datetime.UTC)
DAY_CAP = 10 * 1024 * 1024
HISTORY_CAP = 5 * 1024 * 1024
TOTAL_CAP = 25 * 1024 * 1024
HISTORY_DAYS = 90
SLOW_MS = 200.0  # under it an hour's slowest path is dropped by the compaction
STALE_TMP = 60.0  # seconds: a half-written file older than this was left by a crash


def day_of(minute: int) -> datetime.date:
    return (EPOCH + datetime.timedelta(minutes=minute)).date()


def file_of(directory: Path, day: datetime.date) -> Path:
    return directory / f"{day.isoformat()}.jsonl"


def history_of(directory: Path, day: datetime.date) -> Path:
    return directory / f"{day.isoformat()}.h.jsonl.gz"


def _day_named(path: Path) -> datetime.date | None:
    found = re.match(r"(\d{4})-(\d{2})-(\d{2})\.", path.name)
    try:
        return datetime.date(*map(int, found.groups())) if found else None
    except ValueError:
        return None


def parse(text: str) -> list[dict[str, Any]]:
    """The lines of a file; one that does not read (the last of a crash) is left out."""
    found: list[dict[str, Any]] = []
    for raw in text.splitlines():
        try:
            line = json.loads(raw)
        except ValueError:
            continue
        if isinstance(line, dict):
            found.append(line)
    return found


def read(path: Path) -> list[dict[str, Any]]:
    """A minute file's lines, or a history file's; nothing when it is missing or unreadable."""
    try:
        data = path.read_bytes()
        return parse((gzip.decompress(data) if path.suffix == ".gz" else data).decode(errors="replace"))
    except OSError, EOFError, gzip.BadGzipFile:
        return []


def append(directory: Path, day: datetime.date, data: bytes) -> bool:
    """One write to the day's file, unless the day reached its cap (a `stat` before): False then, nothing written."""
    path = file_of(directory, day)
    try:
        if path.stat().st_size >= DAY_CAP:
            return False
    except FileNotFoundError:
        pass
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, data)  # one write per batch: the CLI and the gateway share the file
    finally:
        os.close(fd)
    return True


def cut(path: Path) -> int | None:
    """The epoch minute of the last line of a day that reached its cap, else None."""
    try:
        if path.stat().st_size < DAY_CAP:
            return None
    except OSError:
        return None
    minutes = [int(x["t"]) for x in read(path) if isinstance(x.get("t"), int)]
    return max(minutes) if minutes else None


def fold(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Lines added by (hour, kind, name, version), sorted; the figures are exact and only `slow` may go."""
    folded: dict[tuple[int, str, str, str], dict[str, Any]] = {}
    for line in lines:
        try:
            key = (int(line["t"]) // 60 * 60, str(line["k"]), str(line["x"]), str(line["v"]))
            cases = [int(n) for n in line["b"]]
            calls, errors = int(line["c"]), int(line["e"])
            seconds, waited, held, longest = (float(line[k]) for k in ("s", "w", "h", "m"))
            statements = int(line.get("q", 0))
        except KeyError, TypeError, ValueError:
            continue
        slow = line.get("slow") if isinstance(line.get("slow"), str) and line["slow"] else None
        out = folded.get(key)
        if out is None:
            folded[key] = dict(
                zip(("t", "k", "x", "v"), key, strict=True),
                c=calls,
                s=seconds,
                w=waited,
                h=held,
                q=statements,
                e=errors,
                b=cases,
                m=longest,
                slow=slow,
            )
            continue
        out["c"] += calls
        out["s"] += seconds
        out["w"] += waited
        out["h"] += held
        out["q"] += statements
        out["e"] += errors
        out["b"] = [a + b for a, b in zip(out["b"], cases, strict=False)]
        if longest >= out["m"]:
            out["m"], out["slow"] = longest, slow or out["slow"]
    for out in folded.values():
        if out["m"] < SLOW_MS:
            out["slow"] = None
    return [folded[key] for key in sorted(folded)]


def compact_day(directory: Path, day: datetime.date) -> None:
    """The day's minute file folded into its history file, which is replaced whole; then the minute file goes. Safe to repeat or race."""
    source = file_of(directory, day)
    try:
        raw = source.read_bytes()
    except FileNotFoundError:
        return  # another one did it
    rows = fold(parse(raw.decode(errors="replace")))
    text = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in rows)
    data = gzip.compress(text.encode(), compresslevel=9, mtime=0)
    target = history_of(directory, day)
    temporary = target.with_name(f"{target.name}.tmp-{os.getpid()}-{threading.get_ident()}")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    source.unlink(missing_ok=True)


def compact(directory: Path, before: datetime.date) -> None:
    """Every minute file of a day before `before` compacted, after the leftovers of a crash are cleaned."""
    if not directory.is_dir():
        return
    for path in directory.glob("*.tmp-*"):
        try:
            if time.time() - path.stat().st_mtime > STALE_TMP:
                path.unlink()
        except OSError:
            pass
    for path in sorted(directory.glob("*.jsonl")):
        day = _day_named(path)
        if day and day < before:
            compact_day(directory, day)


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def enforce(directory: Path, today: datetime.date) -> None:
    """The history within its days and its cap, the folder within its own, the oldest days going first."""
    if not directory.is_dir():
        return
    history = sorted((d, p) for p in directory.glob("*.h.jsonl.gz") if (d := _day_named(p)))
    for day, path in list(history):
        if (today - day).days > HISTORY_DAYS:
            path.unlink(missing_ok=True)
            history.remove((day, path))
    while history and sum(_size(p) for _, p in history) > HISTORY_CAP:
        history.pop(0)[1].unlink(missing_ok=True)

    def total() -> int:
        return sum(_size(p) for p in directory.iterdir() if p.is_file())

    minutes = sorted((d, p) for p in directory.glob("*.jsonl") if (d := _day_named(p)) and d < today)
    while total() > TOTAL_CAP and (history or minutes):
        (history or minutes).pop(0)[1].unlink(missing_ok=True)
