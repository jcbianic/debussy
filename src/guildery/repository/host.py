"""host: the machine the Guildery runs on, behind one door: its services and its vital signs.

Two real adapters, one per service manager: `Systemd` (Linux, `systemctl --user`, vitals from /proc) and
`Launchd` (macOS, the agent `gui/<uid>/app.guildery.<name>`, vitals from top, vm_stat and sysctl). `for_platform`
picks the one of the running OS. A unit is named the systemd way (`guildery-console.service`, `guildery-tick.service`,
`guildery-stack@<slug>.service`); on launchd `guildery-<name>[.service]` is the agent `app.guildery.<name>`, and only
the services bin/launchd installs (tick, console, responder, sync, gateway, console2) have one: a templated unit
(`name@instance`) is not mapped there, it is never active and cannot be started.

    host = for_platform(state_home)
    host.start("guildery-tick.service")              # wake the tick, don't wait
    down = host.restart("guildery-console.service", "guildery-responder.service", settle=3)   # units not active after
    m = host.metrics()                               # cores, cpu_percent, load, mem, swap, disk
    host.stack_up("1-2-3")                           # the demonstration stack of a release

A command that cannot run (no systemctl, a timeout) is a failure of that verb (False / "inactive"), never an
exception: a host without the tool simply has nothing running. `run` and `sleep` are injected for tests.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional, Protocol

GIB = 1024 ** 3
LAUNCHD_SERVICES = ("tick", "console", "responder", "sync", "gateway", "console2")
Run = Callable[[list], "tuple[int, str]"]   # argv -> (exit code, stdout); (1, "") when it cannot run


@dataclass(frozen=True)
class Metrics:
    """The machine's load, in bytes: `cpu_percent` busy since the previous reading, `load` the 1, 5 and 15 minute averages,
    `swap_*` None when there is no swap (or no reading of it), `disk_free` of the folder the host was built on."""
    name: str
    os: str
    cores: int
    cpu_percent: float
    load: "tuple[float, float, float]"
    mem_total: int
    mem_available: int
    swap_total: Optional[int]
    swap_free: Optional[int]
    disk_free: Optional[int]


@dataclass(frozen=True)
class Load:
    """What the gate of a new start reads: the 1 minute load average and the core count (None: unreadable),
    and the CPU pressure (avg60 of /proc/pressure/cpu's `some` line): `psi` False when the machine has no
    such file (macOS, a kernel without PSI: ignored), else `cpu_wait` in % (None: the file is unreadable)."""
    load1: Optional[float]
    cores: Optional[int]
    psi: bool = False
    cpu_wait: Optional[float] = None


class Host(Protocol):
    def start(self, unit: str) -> bool: ...
    def restart(self, *units: str, settle: float = 0) -> "list[str]": ...
    def state(self, unit: str) -> str: ...
    def is_active(self, unit: str) -> bool: ...
    def metrics(self) -> Metrics: ...
    def load(self) -> Load: ...
    def boot_time(self) -> Optional[datetime]: ...
    def stack_up(self, release: str) -> bool: ...


def stack_unit(release: str) -> str:
    """The templated unit of a release's demonstration stack: bin/stack's `slug_of` (every other character a `-`)."""
    return f"guildery-stack@{re.sub(r'[^A-Za-z0-9]', '-', release)}.service"


def _run(argv: list, timeout: float = 10) -> "tuple[int, str]":
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, env={**os.environ, "LC_ALL": "C"})
        return r.returncode, r.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


class _Base:
    """What both adapters share: restart-then-judge, the derived verbs, the folder whose disk is measured."""

    def __init__(self, home: "Path | str | None" = None, *, run: Optional[Run] = None, sleep: Callable[[float], None] = time.sleep):
        self._home, self._run, self._sleep = Path(home) if home else Path("/"), run or _run, sleep
        self._last: "Optional[tuple[float, tuple[int, int]]]" = None

    def restart(self, *units: str, settle: float = 0) -> "list[str]":
        """Restart each unit, wait `settle` s once (bin/land: LAND_SETTLE_S, 3), then the units that are not active."""
        for u in units:
            self._restart(u)
        if settle:
            self._sleep(settle)
        return [u for u in units if not self.is_active(u)]

    def is_active(self, unit: str) -> bool:
        return self.state(unit) == "active"

    def stack_up(self, release: str) -> bool:
        return self.is_active(stack_unit(release))

    def load(self) -> Load:
        try:
            load1: Optional[float] = os.getloadavg()[0]
        except OSError:
            load1 = None
        return Load(load1, os.cpu_count() or None, *self._pressure())

    def _pressure(self) -> "tuple[bool, Optional[float]]":
        return False, None

    def boot_time(self) -> Optional[datetime]:
        """When the machine booted: `uptime -s` (local time), else `sysctl -n kern.boottime` (macOS); None when neither says."""
        code, out = self._run(["uptime", "-s"])
        if code == 0:
            try:
                return datetime.strptime(out.strip(), "%Y-%m-%d %H:%M:%S").astimezone()
            except ValueError:
                pass
        m = re.match(r"\{ sec = (\d+),", self._run(["sysctl", "-n", "kern.boottime"])[1].strip())
        return datetime.fromtimestamp(int(m[1])).astimezone() if m else None

    def _disk_free(self) -> Optional[int]:
        try:
            return shutil.disk_usage(self._home).free
        except OSError:
            return None


class Systemd(_Base):
    """Linux: `systemctl --user` (the calls bin/lib/svc makes), vitals from /proc (`proc`, for tests another root)."""

    def __init__(self, home=None, *, proc: "Path | str" = "/proc", **kw):
        super().__init__(home, **kw)
        self._proc = Path(proc)

    def start(self, unit: str) -> bool:
        return self._run(["systemctl", "--user", "start", "--no-block", unit])[0] == 0

    def _restart(self, unit: str) -> None:
        self._run(["systemctl", "--user", "restart", unit])

    def state(self, unit: str) -> str:
        """`systemctl is-active`'s word: active, activating, reloading, inactive, failed…; inactive when it says nothing."""
        return self._run(["systemctl", "--user", "is-active", unit])[1].strip() or "inactive"

    def metrics(self) -> Metrics:
        mi = {}
        for line in self._text("meminfo").splitlines():
            k, _, v = line.partition(":")
            if v.split():
                mi[k] = int(v.split()[0]) * 1024
        load = os.getloadavg()
        swap = mi.get("SwapTotal")
        return Metrics(*_ident(), cores=os.cpu_count() or 1, cpu_percent=self._cpu_percent(),
                       load=(round(load[0], 2), round(load[1], 2), round(load[2], 2)),
                       mem_total=mi.get("MemTotal", 0), mem_available=mi.get("MemAvailable", 0),
                       swap_total=swap, swap_free=mi.get("SwapFree") if swap is not None else None, disk_free=self._disk_free())

    def _pressure(self) -> "tuple[bool, Optional[float]]":
        path = self._proc / "pressure" / "cpu"
        if not path.exists():
            return False, None
        try:
            for line in path.read_text().splitlines():
                parts = line.split()
                if parts and parts[0] == "some":
                    return True, next((float(x[6:]) for x in parts[1:] if x.startswith("avg60=")), None)
        except (OSError, ValueError):
            pass
        return True, None

    def _text(self, name: str) -> str:
        try:
            return (self._proc / name).read_text()
        except OSError:
            return ""

    def _times(self) -> "tuple[int, int]":
        """(idle, total) jiffies of the `cpu` line of /proc/stat."""
        parts = [int(x) for x in (self._text("stat").splitlines() or ["cpu"])[0].split()[1:]]
        if len(parts) < 4:
            return 0, 0
        return parts[3] + (parts[4] if len(parts) > 4 else 0), sum(parts[:8])   # idle + iowait

    def _cpu_percent(self, window: float = 0.25) -> float:
        """% busy since the previous reading; the first one is measured over `window` s."""
        now, cur = time.monotonic(), self._times()
        if self._last is None or now - self._last[0] < 0.05:
            self._sleep(window)
            self._last, now, cur = (now, cur), time.monotonic(), self._times()
        prev = self._last[1]
        self._last = (now, cur)
        d_total = cur[1] - prev[1]
        return round(100 * (1 - (cur[0] - prev[0]) / d_total), 1) if d_total > 0 else 0.0


class Launchd(_Base):
    """macOS: the user agents of bin/launchd (`gui/<uid>/app.guildery.<name>`), vitals from top, vm_stat and sysctl."""

    def __init__(self, home=None, *, uid: Optional[int] = None, **kw):
        super().__init__(home, **kw)
        self._uid = os.getuid() if uid is None else uid

    def _target(self, unit: str) -> Optional[str]:
        name = unit.removesuffix(".service").removeprefix("guildery-")
        return f"gui/{self._uid}/app.guildery.{name}" if name in LAUNCHD_SERVICES else None

    def start(self, unit: str) -> bool:
        t = self._target(unit)
        return t is not None and self._run(["launchctl", "kickstart", t])[0] == 0

    def _restart(self, unit: str) -> None:
        if (t := self._target(unit)) is not None:
            self._run(["launchctl", "kickstart", "-k", t])

    def state(self, unit: str) -> str:
        """`active` when the loaded agent says `state = running`, `inactive` otherwise (not loaded, not mapped)."""
        t = self._target(unit)
        out = self._run(["launchctl", "print", t])[1] if t else ""
        return "active" if re.search(r"^\s*state = running$", out, re.M) else "inactive"

    def metrics(self) -> Metrics:
        vm = self._run(["vm_stat"])[1]
        page = int((re.search(r"page size of (\d+) bytes", vm) or [0, 16384])[1])
        pages = lambda k: int((re.search(rf"^{k}:\s+(\d+)\.", vm, re.M) or [0, 0])[1]) * page   # noqa: E731
        total = int(self._run(["sysctl", "-n", "hw.memsize"])[1].strip() or 0)
        sw = re.search(r"total = ([0-9.]+)M\s+used = ([0-9.]+)M", self._run(["sysctl", "-n", "vm.swapusage"])[1])
        load = os.getloadavg()
        return Metrics(*_ident(), cores=os.cpu_count() or 1, cpu_percent=self._cpu_percent(),
                       load=(round(load[0], 2), round(load[1], 2), round(load[2], 2)), mem_total=total,
                       mem_available=pages("Pages free") + pages("Pages inactive") + pages("Pages speculative"),
                       swap_total=int(float(sw[1]) * 2**20) if sw else None,
                       swap_free=int((float(sw[1]) - float(sw[2])) * 2**20) if sw else None, disk_free=self._disk_free())

    def _cpu_percent(self) -> float:
        """Two samples of top: the second is the occupation since the first."""
        m = re.findall(r"CPU usage:.*?([0-9.]+)% idle", self._run(["top", "-l", "2", "-n", "0", "-s", "1"])[1])
        return round(100 - float(m[-1]), 1) if m else 0.0


def _ident() -> "tuple[str, str]":
    import platform
    return platform.node(), f"{platform.system()} {platform.release()}"


def for_platform(home: "Path | str | None" = None, *, platform: Optional[str] = None, **kw) -> Host:
    """The adapter of this OS (or of `platform`, a `sys.platform` value), measuring the disk of `home`."""
    return (Launchd if (platform or sys.platform) == "darwin" else Systemd)(home, **kw)


def lan_ip() -> str:
    """The address this machine has on its LAN (the one a UDP socket toward a private address would leave from); loopback
    when it has none."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()
