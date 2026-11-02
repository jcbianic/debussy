"""GET /api/host : la machine, échantillonnée à la demande (contract/host.ts). Lecture de /proc, rien d'écrit."""
from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone

from . import v1
from .models import HostCpu, HostMem, HostSessions, HostView

GIB = 1024 ** 3


def _sh(*cmd: str) -> str:
    """Sortie d'une commande (LC_ALL=C : points décimaux, mois en anglais), "" si elle échoue : lecteur sans /proc (macOS)."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10, env={**os.environ, "LC_ALL": "C"}).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _cpu_times() -> tuple[int, int]:
    """(inactif, total) des jiffies de la ligne `cpu` de /proc/stat."""
    with open("/proc/stat") as f:
        parts = [int(x) for x in f.readline().split()[1:]]
    idle = parts[3] + (parts[4] if len(parts) > 4 else 0)   # idle + iowait
    return idle, sum(parts[:8])


_last: tuple[float, tuple[int, int]] | None = None


def cpu_percent(window: float = 0.25) -> float:
    """% d'occupation depuis l'échantillon précédent ; au premier appel, mesuré sur `window` secondes."""
    global _last
    if not os.path.exists("/proc/stat"):   # macOS : deux échantillons de top, le second est l'occupation depuis le premier
        m = re.findall(r"CPU usage:.*?([0-9.]+)% idle", _sh("top", "-l", "2", "-n", "0", "-s", "1"))
        return round(100 - float(m[-1]), 1) if m else 0.0
    now, cur = time.monotonic(), _cpu_times()
    if _last is None or now - _last[0] < 0.05:
        time.sleep(window)
        _last, now, cur = (now, cur), time.monotonic(), _cpu_times()
    prev = _last[1]
    _last = (now, cur)
    d_total = cur[1] - prev[1]
    return round(100 * (1 - (cur[0] - prev[0]) / d_total), 1) if d_total > 0 else 0.0


def _meminfo_darwin() -> dict[str, int]:
    """Les clés de /proc/meminfo qu'on lit, en octets, d'après sysctl et vm_stat : disponible = libre + inactif + spéculatif."""
    vm = _sh("vm_stat")
    page = int((re.search(r"page size of (\d+) bytes", vm) or [0, 16384])[1])
    pages = lambda k: int((re.search(rf"^{k}:\s+(\d+)\.", vm, re.M) or [0, 0])[1]) * page   # noqa: E731
    out = {"MemTotal": int(_sh("sysctl", "-n", "hw.memsize").strip() or 0),
           "MemAvailable": pages("Pages free") + pages("Pages inactive") + pages("Pages speculative")}
    sw = re.search(r"total = ([0-9.]+)M\s+used = ([0-9.]+)M", _sh("sysctl", "-n", "vm.swapusage"))
    if sw:
        out["SwapTotal"], out["SwapFree"] = int(float(sw[1]) * 2**20), int((float(sw[1]) - float(sw[2])) * 2**20)
    return out


def meminfo() -> dict[str, int]:
    out = {}
    if not os.path.exists("/proc/meminfo"):
        return _meminfo_darwin()
    with open("/proc/meminfo") as f:
        for line in f:
            k, _, v = line.partition(":")
            out[k] = int(v.split()[0]) * 1024
    return out


def sessions_view(running: int) -> HostSessions:
    """Le pool de Guildery (guildery.conf : POOL_MAX, dont IMPROVE_MAX réservés à improve-*), jamais deviné."""
    c = v1.conf("POOL_MAX", "IMPROVE_MAX")
    pool, reserved = int(c["POOL_MAX"]), int(c["IMPROVE_MAX"])
    return HostSessions(running=running, shared=pool - reserved, reserved=reserved, max=pool)


def host_view(running: int) -> HostView:
    mi = meminfo()
    total = mi["MemTotal"]
    swap = mi.get("SwapTotal", 0) - mi.get("SwapFree", 0)
    load = os.getloadavg()
    return HostView(
        at=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        name=platform.node(), os=f"{platform.system()} {platform.release()}", cores=os.cpu_count() or 1,
        cpu=HostCpu(percent=cpu_percent(), load=(round(load[0], 2), round(load[1], 2), round(load[2], 2))),
        mem=HostMem(usedGb=round((total - mi["MemAvailable"]) / GIB, 1), totalGb=round(total / GIB, 1),
                    swapGb=round(swap / GIB, 1) if "SwapTotal" in mi else None),
        diskFreeGb=round(shutil.disk_usage(v1.state_home()).free / GIB, 1),
        sessions=sessions_view(running),
    )
