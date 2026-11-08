"""host — the machine's vital signs (État › Machine, AIOps signal `host`).

Read from /proc, /sys and nvidia-smi without a dependency. Each measure
carries a level ok|warn|bad; a reading that fails is left out, never an error
in the state. On macOS (DARWIN), without those sources: CPU from
os.getloadavg(), disks as anywhere, RAM, temperatures, GPU and exposure read
« indisponible ». host() is what bin/console shows (cached HOST_TTL s); sample()
the numbers of one hourly host.sample event (bin/observe), SAMPLE_KEYS, a
missing measure omitted. Imported by bin/console and bin/observe.
"""
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parent.parent.parent)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))   # the guildery package (src/)
from guildery.repository.settings import Settings  # noqa: E402
PARIS = ZoneInfo("Europe/Paris")
DARWIN = sys.platform == "darwin"   # a measure whose Linux source is missing there reads « indisponible »
HWMON = Path("/sys/class/hwmon")


def _conf(name: str) -> str:
    return Settings.load(HOME).get(name)


def read(p: Path) -> str:
    try:
        return p.read_text(errors="replace")
    except OSError:
        return ""


def now_iso() -> str:
    return datetime.now(PARIS).isoformat(timespec="seconds")


HOST_TTL, GPU_TTL = 10, 60   # s between two readings (nvidia-smi costs ~100 ms)
HOST_LIMITS = {   # (warn, bad), None: no such level. To recalibrate after a week of use.
    "cpu": (50, 80),         # the higher of CPU pressure (% of the time some task waits for a CPU, avg60) and load / cores, %
    "mem": (15, 5),          # RAM available, % of the total: below is worse
    "swap": (80, None),      # swap used, %
    "disk": (90, 95),        # disk used, % (df's: of what a user can fill)
    "temp_cpu": (85, 95), "temp_gpu": (80, None), "temp_nvme": (70, None),   # °C
}
HOST_SENSORS = {"coretemp": ("temp_cpu", "Température CPU"), "nvme": ("temp_nvme", "Température NVMe"),
                "acpitz": ("temp_acpi", "Température ACPI")}
HOST_LEVELS = ("ok", "warn", "bad")
_HOST = {"at": 0.0, "v": None}
_GPU = {"at": 0.0, "v": None}


def host_level(key: str, x: float) -> str:
    warn, bad = HOST_LIMITS.get(key, (None, None))
    hit = lambda t: t is not None and (x < t if key == "mem" else x >= t)   # noqa: E731
    return "bad" if hit(bad) else "warn" if hit(warn) else "ok"


def _dec(x: float, n: int = 1) -> str:
    return f"{x:.{n}f}".replace(".", ",")


def _unavailable(key: str, label: str) -> list[dict]:
    return [{"key": key, "label": label, "value": "indisponible", "short": f"{label} indisponible", "level": "ok"}]


def _psi(res: str, kind: str) -> float | None:
    """avg60 of /proc/pressure/<res>'s `some` or `full` line (None: no PSI)."""
    for line in read(Path("/proc/pressure") / res).splitlines():
        if line.startswith(kind + " "):
            return float(dict(f.split("=") for f in line.split()[1:])["avg60"])
    return None


def _host_cpu() -> list[dict]:
    raw = read(Path("/proc/loadavg"))
    load = float(raw.split()[0]) if raw else os.getloadavg()[0]   # no /proc/loadavg (macOS): the kernel's
    cores, p = os.cpu_count() or 1, _psi("cpu", "some")
    lp = 100 * load / cores   # the load as a % of the cores: what PSI misses (absent on macOS or in a container, 0 under load)
    by_load = p is None or lp > p
    return [{"key": "cpu", "label": "CPU", "load": load, "cores": cores, "pressure": p, "load_pct": round(lp, 1),
             "value": f"charge {_dec(load, 2)} / {cores} cœurs ({lp:.0f} %)" + (f" · {p:.0f} % en attente" if p is not None else ""),
             "short": f"CPU charge {lp:.0f} %" if by_load else f"CPU {p:.0f} % en attente",
             "level": host_level("cpu", lp if by_load else p)}]


def _host_mem() -> list[dict]:
    meminfo = read(Path("/proc/meminfo"))
    if DARWIN and not meminfo:
        return _unavailable("mem", "RAM")
    kb = {k: int(v.split()[0]) for k, _, v in (l.partition(":") for l in meminfo.splitlines()) if v}
    gib = lambda k: kb[k] / 2**20   # noqa: E731
    tot, av = gib("MemTotal"), gib("MemAvailable")
    pct, p = av / tot * 100, _psi("memory", "full")
    out = [{"key": "mem", "label": "RAM", "available_pct": round(pct, 1), "pressure": p,
            "value": f"{_dec(tot - av)} / {tot:.0f} Gio · {_dec(av)} Gio disponibles ({pct:.0f} %)"
                     + (f" · pression {_dec(p, 2)} %" if p is not None else ""),
            "short": f"RAM {pct:.0f} % disponible", "level": host_level("mem", pct)}]
    if kb.get("SwapTotal"):
        st, used = gib("SwapTotal"), gib("SwapTotal") - gib("SwapFree")
        out.append({"key": "swap", "label": "Swap", "used_pct": round(used / st * 100, 1),
                    "value": f"{_dec(used)} / {_dec(st)} Gio ({used / st * 100:.0f} %)",
                    "short": f"swap {used / st * 100:.0f} %", "level": host_level("swap", used / st * 100)})
    return out


def _host_disks() -> list[dict]:
    out = []
    for key, label, path in (("disk_root", "Disque /", "/"), ("disk_home", "Disque Guildery", HOME)):
        try:
            du = shutil.disk_usage(path)
        except OSError:
            continue
        pct = -(-du.used * 100 // (du.used + du.free))   # df's Use%, rounded up like df; root-reserved blocks are not free to us
        out.append({"key": key, "label": label, "path": str(path), "used_pct": pct,
                    "value": f"{du.used / 2**30:.0f} / {du.total / 2**30:.0f} Gio · {_dec(du.free / 2**30)} Gio libres ({pct} %)",
                    "short": f"d{label[1:]} {pct} %", "level": host_level("disk", pct)})
    return out


def _host_temps() -> list[dict]:
    if DARWIN and not HWMON.is_dir():
        return _unavailable("temps", "Températures")
    hot = {}
    for d in sorted(HWMON.glob("hwmon*")):
        name = read(d / "name").strip()
        if name not in HOST_SENSORS:
            continue
        for t in d.glob("temp*_input"):
            try:
                hot[name] = max(hot.get(name, -273.0), int(read(t).strip()) / 1000)
            except ValueError:
                pass
    out = []
    for name, (key, label) in HOST_SENSORS.items():
        if name in hot:
            c = hot[name]
            out.append({"key": key, "label": label, "celsius": round(c, 1), "value": f"{c:.0f} °C",
                        "short": f"{label} {c:.0f} °C", "level": host_level(key, c)})
    return out


def _host_gpu() -> list[dict]:
    """nvidia-smi's first GPU, read at most once a minute; nothing without it (macOS: « indisponible »)."""
    if DARWIN and not shutil.which("nvidia-smi"):
        return _unavailable("temp_gpu", "GPU")
    if time.time() - _GPU["at"] >= GPU_TTL:
        v = None
        if shutil.which("nvidia-smi"):
            try:
                r = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total",
                                    "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=2)
                if r.returncode == 0:
                    c, u, mu, mt = (float(x) for x in r.stdout.splitlines()[0].split(","))
                    v = {"key": "temp_gpu", "label": "GPU", "celsius": c, "util_pct": u, "mem_used_mib": mu, "mem_total_mib": mt,
                         "value": f"{c:.0f} °C · {u:.0f} % · {_dec(mu / 1024)} / {mt / 1024:.0f} Gio",
                         "short": f"GPU {c:.0f} °C", "level": host_level("temp_gpu", c)}
            except (OSError, subprocess.SubprocessError, ValueError, IndexError):
                v = None
        _GPU.update(at=time.time(), v=v)
    return [_GPU["v"]] if _GPU["v"] else []


EXPOSED_OK = [(int(lo), int(hi or lo)) for lo, _, hi in (r.partition("-") for r in _conf("EXPOSED_OK").split())]


def _host_exposure(tables: tuple = (Path("/proc/net/tcp"), Path("/proc/net/tcp6"))) -> list[dict]:
    """TCP ports listening off loopback, which the LAN (so the Freebox VPN) reaches; bad if one is
    outside EXPOSED_OK. Read from /proc without root; a dual-stack port counts once; UDP not covered."""
    ports = set()
    if DARWIN and not any(t.exists() for t in tables):
        return _unavailable("exposure", "Exposition")
    for t in tables:
        if t.name == "tcp6" and not t.exists():   # kernel without IPv6: nothing listens there
            continue
        for f in (line.split() for line in t.read_text().splitlines()[1:]):
            if len(f) < 4 or f[3] != "0A":   # 0A: LISTEN
                continue
            addr, _, port = f[1].partition(":")   # address as 32-bit words in host byte order, port big-endian
            raw = b"".join(int(addr[i:i + 8], 16).to_bytes(4, sys.byteorder) for i in range(0, len(addr), 8))
            loopback = (raw[0] == 127) if len(raw) == 4 else (
                raw == bytes(15) + b"\1" or (raw[:12] == bytes(10) + b"\xff\xff" and raw[12] == 127))
            if not loopback:
                ports.add(int(port, 16))

    def runs(ps: list[int]) -> str:   # [22, 3201, 3202, 3203] → "22, 3201–3203"
        out = []
        for p in ps:
            if out and out[-1][1] == p - 1:
                out[-1][1] = p
            else:
                out.append([p, p])
        return ", ".join(f"{a}–{b}" if b > a else str(a) for a, b in out)
    ok = sorted(p for p in ports if any(lo <= p <= hi for lo, hi in EXPOSED_OK))
    bad = sorted(ports - set(ok))
    parts = ([runs(ok)] if ok else []) + ([f"imprévu : {runs(bad)}"] if bad else [])
    return [{"key": "exposure", "label": "Exposition", "ports": sorted(ports), "unexpected": bad,
             "value": " · ".join(parts) or "aucun port ouvert au réseau",
             "short": f"exposé {runs(bad)}" if bad else "exposition prévue", "level": "bad" if bad else "ok"}]


def host() -> dict:
    """The measures, the worst level and which measure it is (cached HOST_TTL s)."""
    if _HOST["v"] and time.time() - _HOST["at"] < HOST_TTL:
        return _HOST["v"]
    ms = []
    for reader in (_host_cpu, _host_mem, _host_disks, _host_temps, _host_gpu, _host_exposure):
        try:
            ms += reader()
        except Exception:   # a reading that fails is left out
            pass
    worst = max(ms, key=lambda m: HOST_LEVELS.index(m["level"]), default=None)
    v = {"at": now_iso(), "level": worst["level"] if worst else "ok", "worst": worst and worst["key"], "measures": ms}
    _HOST.update(at=time.time(), v=v)
    return v


# host.sample's numbers: (event key, measure key, field, decimals).
SAMPLE = (("load", "cpu", "load", 2), ("cores", "cpu", "cores", 0), ("cpu_wait_pct", "cpu", "pressure", 1),
          ("mem_avail_pct", "mem", "available_pct", 1), ("swap_pct", "swap", "used_pct", 1),
          ("disk_root_pct", "disk_root", "used_pct", 0), ("disk_home_pct", "disk_home", "used_pct", 0),
          ("temp_cpu", "temp_cpu", "celsius", 0), ("temp_nvme", "temp_nvme", "celsius", 0),
          ("temp_gpu", "temp_gpu", "celsius", 0), ("gpu_util_pct", "temp_gpu", "util_pct", 0))
SAMPLE_KEYS = tuple(k for k, *_ in SAMPLE) + ("workers",)


def sample() -> dict:
    """host()'s numbers under SAMPLE's keys; a measure not read is omitted."""
    by = {m["key"]: m for m in host()["measures"]}
    out = {}
    for k, key, field, n in SAMPLE:
        x = (by.get(key) or {}).get(field)
        if isinstance(x, (int, float)):
            out[k] = round(x, n) if n else round(x)
    return out
