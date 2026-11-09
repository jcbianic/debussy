"""probe: the machine read now, without a dependency: the load and the cores from the kernel (`os`), the disk of the instance's state
(`shutil`), and on Linux the memory, the swap and the CPU pressure from /proc. A number that cannot be read is left None, never an
error: on macOS, or in a container without /proc/pressure, the reading simply holds less.

    read(disk, at)    a `Reading` at `at`, its disk the one that holds the folder `disk`; `proc` another root, for the tests"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from debussy.host.model import Reading

PROC = Path("/proc")


def read(disk: Path, at: str, *, proc: Path = PROC) -> Reading:
    mem = _meminfo(proc)
    swap_total = mem.get("SwapTotal") or None  # no swap: no measure
    used, free = _disk(disk)
    return Reading(
        at=at,
        cores=os.cpu_count() or 1,
        load=_load(proc),
        cpu_wait=_pressure(proc),
        mem_total=mem.get("MemTotal"),
        mem_available=mem.get("MemAvailable"),
        swap_total=swap_total,
        swap_used=swap_total - mem["SwapFree"] if swap_total and "SwapFree" in mem else None,
        disk_used=used,
        disk_free=free,
    )


def _text(path: Path) -> str:
    try:
        return path.read_text(errors="replace")
    except OSError:
        return ""


def _load(proc: Path) -> float | None:
    raw = _text(proc / "loadavg").split()
    try:
        return float(raw[0]) if raw else os.getloadavg()[0]  # no /proc (macOS): the kernel's
    except OSError, ValueError:
        return None


def _pressure(proc: Path) -> float | None:
    """avg60 of /proc/pressure/cpu's `some` line, in %; None without PSI."""
    for line in _text(proc / "pressure" / "cpu").splitlines():
        if line.startswith("some "):
            fields = dict(f.partition("=")[::2] for f in line.split()[1:])
            try:
                return float(fields["avg60"])
            except KeyError, ValueError:
                return None
    return None


def _meminfo(proc: Path) -> dict[str, int]:
    """/proc/meminfo's lines, in bytes (it counts in kB)."""
    out = {}
    for line in _text(proc / "meminfo").splitlines():
        k, _, v = line.partition(":")
        if v.split() and v.split()[0].isdigit():
            out[k] = int(v.split()[0]) * 1024
    return out


def _disk(folder: Path) -> tuple[int | None, int | None]:
    """(used, free to a user) of the disk that holds `folder`, or the nearest folder above it that exists."""
    for p in (folder, *folder.parents):
        if p.exists():
            try:
                du = shutil.disk_usage(p)
            except OSError:
                return None, None
            return du.used, du.free
    return None, None
