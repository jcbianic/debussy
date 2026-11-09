"""probe: the machine read now, without a dependency: the load and the cores from the kernel (`os`), the disk of the instance's state
(`shutil`), the memory and the swap from /proc on Linux and from `sysctl` and `vm_stat` on macOS (no /proc there), and on Linux the
CPU pressure. A number that cannot be read is left None, never an error: on macOS, or in a container without /proc/pressure, the
reading simply holds less.

    read(disk, at)    a `Reading` at `at`, its disk the one that holds the folder `disk`; `proc` another root and `run` another way to
                      run a command, for the tests
    command(argv)     what a command printed, nothing when it failed or could not run"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from debussy.host.model import Reading

PROC = Path("/proc")
TIMEOUT = 2  # seconds a command of the probe may take
MIB = 2**20

type Run = Callable[[Sequence[str]], str]  # what a command printed, "" when it failed
type Memory = tuple[int | None, int | None, int | None, int | None]  # mem_total, mem_available, swap_total, swap_used


def command(argv: Sequence[str]) -> str:
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=TIMEOUT, check=False, stdin=subprocess.DEVNULL)
    except OSError, subprocess.TimeoutExpired:
        return ""
    return r.stdout if r.returncode == 0 else ""


def read(disk: Path, at: str, *, proc: Path = PROC, run: Run = command) -> Reading:
    meminfo = _text(proc / "meminfo")
    mem_total, mem_available, swap_total, swap_used = _meminfo(meminfo) if meminfo else _macos_memory(run)
    used, free = _disk(disk)
    return Reading(
        at=at,
        cores=os.cpu_count() or 1,
        load=_load(proc),
        cpu_wait=_pressure(proc),
        mem_total=mem_total,
        mem_available=mem_available,
        swap_total=swap_total,
        swap_used=swap_used,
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


def _meminfo(text: str) -> Memory:
    """Linux: /proc/meminfo, which counts in kB."""
    mem = {}
    for line in text.splitlines():
        k, _, v = line.partition(":")
        if v.split() and v.split()[0].isdigit():
            mem[k] = int(v.split()[0]) * 1024
    swap_total = mem.get("SwapTotal") or None  # no swap: no measure
    swap_used = swap_total - mem["SwapFree"] if swap_total and "SwapFree" in mem else None
    return mem.get("MemTotal"), mem.get("MemAvailable"), swap_total, swap_used


def _macos_memory(run: Run) -> Memory:
    """macOS: the RAM and the swap from `sysctl`; what is available from `vm_stat`, its free, inactive and speculative pages (the
    former engine's reckoning: what a process may take before the system compresses or swaps)."""
    said = run(["sysctl", "-n", "hw.memsize", "vm.swapusage"])
    total = re.match(r"(\d+)\n", said)
    swap = re.search(r"total = ([0-9.]+)M\s+used = ([0-9.]+)M", said)
    swap_total = int(float(swap[1]) * MIB) if swap else None
    vm = run(["vm_stat"])
    page = re.search(r"page size of (\d+) bytes", vm)
    pages = [re.search(rf"^Pages {k}:\s+(\d+)\.", vm, re.M) for k in ("free", "inactive", "speculative")]
    return (
        int(total[1]) if total else None,
        int(page[1]) * sum(int(p[1]) for p in pages if p) if page and all(pages) else None,
        swap_total or None,  # no swap file: no measure
        int(float(swap[2]) * MIB) if swap and swap_total else None,
    )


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
