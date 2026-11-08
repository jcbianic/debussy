"""_verify_run: running a make of the verification queue and measuring it: the load profile of a run (`run_profiled`: the machine's
load, CPU and memory pressure sampled while it runs, its process tree's resident memory, a cut at a timeout that leaves no orphan), the
test Postgres lock (`take_pg_lock`: every pytest and full vitest on the machine takes it) and the shell the git and ci steps run through.

Stateless functions with every input as an argument (no file of runtime/verify/, which `_verify_queue` owns). The users: the queue's
worker (`_verify_worker`), `PullRequests.run_tests` (bin/testrun) and, through `_verify_queue` which re-exports the names, the
console v1 and bin/release-watch."""
from __future__ import annotations

import fcntl
import os
import re
import resource
import signal
import subprocess
import time
from datetime import datetime
from pathlib import Path

# Every pytest and full vitest on the machine takes it: they share the test Postgres.
PG_LOCK = os.environ.get("PRODUCT_PG_LOCK") or "/tmp/product-pg-tests.lock"   # the product's own test Postgres lock (its `make ci-fast` takes it): PRODUCT_PG_LOCK names it
POLL_S = 3          # run_profiled's sampling period once a run is past its first seconds
KILL_GRACE_S = 5    # SIGTERM → SIGKILL when a run is cut short
GIB = 1024 ** 3
PAGE = os.sysconf("SC_PAGE_SIZE")
MIN_FREE_GIB = 8   # free on / for a run to start (norms/L5 « Norms from the 1.3.11 review », 2); bin/ci-prep and guildery.conf hold the same number


def root_free_gib() -> float:
    vfs = os.statvfs("/")
    return vfs.f_bavail * vfs.f_frsize / GIB


# ---- load profile of a run -----------------------------------------------------

def _proc_text(path: str) -> str:
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def machine_sample() -> dict:
    """The whole machine now, other work included: 1-min load average, CPU pressure
    (`some avg10`: % of time a runnable task waited for a core), memory pressure
    (`full avg10`: % of time every task stalled on memory), MemAvailable in bytes.
    A source the kernel lacks (no PSI) is just missing from the sample."""
    s: dict = {}
    try:
        s["load"] = float(_proc_text("/proc/loadavg").split()[0])
    except (IndexError, ValueError):
        try:
            s["load"] = os.getloadavg()[0]   # no /proc/loadavg (macOS): the kernel's
        except OSError:
            pass
    for key, path, kind in (("cpu_wait", "/proc/pressure/cpu", "some"), ("mem_stall", "/proc/pressure/memory", "full")):
        if m := re.search(rf"^{kind} avg10=([0-9.]+)", _proc_text(path), re.M):
            s[key] = float(m[1])
    if m := re.search(r"^MemAvailable:\s+(\d+) kB", _proc_text("/proc/meminfo"), re.M):
        s["mem_avail"] = int(m[1]) * 1024
    return s


def _procs() -> dict[int, tuple[int, str, int, int]]:
    """Every process now, read in /proc: pid → (ppid, state, start time in ticks, RSS in
    bytes). A process gone meanwhile is just missing."""
    out: dict[int, tuple[int, str, int, int]] = {}
    if not os.path.isdir("/proc"):   # macOS: ps, start time to the second (epoch), RSS in KiB
        try:
            txt = subprocess.run(["ps", "-axo", "pid=,ppid=,stat=,rss=,lstart="], capture_output=True, text=True,
                                 timeout=10, env={**os.environ, "LC_ALL": "C"}).stdout
        except (OSError, subprocess.SubprocessError):
            return out
        for line in txt.splitlines():
            f = line.split(None, 4)
            try:
                start = int(datetime.strptime(" ".join(f[4].split()), "%a %b %d %H:%M:%S %Y").timestamp())
                out[int(f[0])] = (int(f[1]), f[2], start, int(f[3]) * 1024)
            except (ValueError, IndexError):
                continue
        return out
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/stat", "rb") as f:
                st = f.read()
            # from field 3 (state): ppid is 4, starttime 22, rss (pages) 24
            fields = st[st.rindex(b")") + 2:].split()
            out[int(d)] = (int(fields[1]), fields[0].decode(), int(fields[19]), int(fields[21]) * PAGE)
        except (OSError, ValueError, IndexError):
            continue   # gone meanwhile
    return out


def _tree(roots: list[int], procs: dict) -> set[int]:
    """`roots` still in `procs` and their descendants there."""
    kids: dict[int, list[int]] = {}
    for pid, (ppid, *_) in procs.items():
        kids.setdefault(ppid, []).append(pid)
    seen: set[int] = set()
    todo = [r for r in roots if r in procs]
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo += kids.get(p, [])
    return seen


def tree_rss(root: int) -> int:
    """Bytes resident, summed over `root` and its descendants (the run's tree; a process
    that detached from it is lost). Shared pages count once per process."""
    procs = _procs()
    return sum(procs[p][3] for p in _tree([root], procs))


def _stop_tree(proc: subprocess.Popen, grace_s: float | None = None) -> None:
    """Cut a run that shares its caller's process group (that group is the caller's too):
    SIGTERM its descendants, read in /proc, and itself; SIGKILL whatever of them is left
    after KILL_GRACE_S, read again until none is. A process once seen stays followed (pid and
    start time), the child a dying parent left to init included; a zombie is dead. A process
    that detached from the tree (setsid, systemd-run) is not reached, as for rss_peak."""
    seen: dict[int, int] = {}   # pid → start time: a pid reused meanwhile is not followed

    def alive() -> list[int]:
        procs = _procs()
        # proc.pid is not reaped before the end: dead, it stays a zombie and its pid is not reused.
        tree = _tree([proc.pid] + [p for p, start in seen.items() if p in procs and procs[p][2] == start], procs)
        for p in tree:
            seen.setdefault(p, procs[p][2])
        return sorted((p for p in tree if procs[p][1][:1] != "Z"), key=lambda p: p == proc.pid)   # itself last

    def send(sig) -> list[int]:
        live = alive()
        for p in live:
            try:
                os.kill(p, sig)
            except (ProcessLookupError, PermissionError):
                pass
        return live

    send(signal.SIGTERM)
    end = time.monotonic() + (KILL_GRACE_S if grace_s is None else grace_s)
    while alive() and time.monotonic() < end:
        time.sleep(0.1)
    while send(signal.SIGKILL):
        time.sleep(0.1)
    proc.wait()


def _stop(proc: subprocess.Popen, group: bool, grace_s: float | None = None) -> None:
    """SIGTERM the run (its whole process group when it leads one), then SIGKILL (after
    KILL_GRACE_S if it lingers): a group member that outlived the leader is killed too."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig) if group else proc.send_signal(sig)
        except (ProcessLookupError, PermissionError):
            pass   # the group is gone: macOS answers EPERM, not ESRCH, for a group of zombies only
        try:
            proc.wait(timeout=(KILL_GRACE_S if grace_s is None else grace_s) if sig == signal.SIGTERM else None)
        except subprocess.TimeoutExpired:
            pass


def run_profiled(cmd: list[str], cwd, env: dict, out, timeout: float | None = None,
                 new_session: bool = True, pass_fds=(), kill_grace_s: float | None = None) -> tuple[int | None, dict]:
    """Run argv `cmd` in `cwd`, stdout and stderr to the file object `out`, and sample the
    load while it runs: every POLL_S, faster during its first seconds so a short run is
    measured too. Returns (exit code, profile); exit code None = cut after `timeout` s,
    negative = killed by that signal.
    new_session (the queue's worker): the run leads its own session, a timeout kills its
    whole group. new_session=False (bin/testrun): it stays in the caller's process group,
    so a signal to that group (an agent's bash timeout, Ctrl-C) reaches it as before; a
    timeout then cuts its tree read in /proc (_stop_tree), never the group, the caller's
    too. Any other way out before the run ended (an exception, a signal the
    caller turned into one) stops it too and lets the exception through: never an orphan.
    pass_fds: open fds the run inherits (Popen's), the Postgres lock's (take_pg_lock): the
    run and its children hold that lock as long as one of them has it open.

    profile, the run itself: cpu_s (user+sys of the waited children, getrusage),
    cores_avg (cpu_s / wall time), rss_peak_gib (peak of the summed RSS of its tree).
    The whole machine during the run, other work included: load_peak (1-min load average),
    cpu_wait_peak_pct (PSI cpu some avg10), mem_stall_peak_pct (PSI memory full avg10),
    mem_avail_min_gib (MemAvailable)."""
    ru0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.monotonic()
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out,
                            stderr=subprocess.STDOUT, start_new_session=new_session, pass_fds=pass_fds)
    samples: list[dict] = []
    rss_peak, rc, step = 0, None, 0.25
    try:
        while True:
            rss_peak = max(rss_peak, tree_rss(proc.pid))
            samples.append(machine_sample())
            left = None if timeout is None else t0 + timeout - time.monotonic()
            if left is not None and left <= 0:
                if not new_session:
                    _stop_tree(proc, kill_grace_s)
                break   # timed out: the finally kills a run of its own session (its group)
            try:
                rc = proc.wait(timeout=step if left is None else min(step, left))
                break
            except subprocess.TimeoutExpired:
                pass
            step = min(POLL_S, step * 2)
    finally:
        if proc.returncode is None:
            _stop(proc, new_session, kill_grace_s)
    wall = time.monotonic() - t0
    ru1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = (ru1.ru_utime + ru1.ru_stime) - (ru0.ru_utime + ru0.ru_stime)

    def peak(k: str):
        vals = [s[k] for s in samples if k in s]
        return max(vals) if vals else None

    avail = [s["mem_avail"] for s in samples if "mem_avail" in s]
    return rc, {"cpu_s": round(cpu, 1), "cores_avg": round(cpu / wall, 2) if wall > 0 else None,
                "rss_peak_gib": round(rss_peak / GIB, 2), "load_peak": peak("load"),
                "cpu_wait_peak_pct": peak("cpu_wait"), "mem_stall_peak_pct": peak("mem_stall"),
                "mem_avail_min_gib": round(min(avail) / GIB, 2) if avail else None, "samples": len(samples)}


def take_pg_lock(max_wait_s: float, path: str | None = None):
    """The test Postgres lock (PG_LOCK), held when this returns its open file; None when it
    is not taken within `max_wait_s` (its fd closed, nothing held). Free: taken at once.
    Otherwise a blocking flock in the kernel, in the same wait queue as bin/testrun's and
    flock(1)'s (never a polling loop, which would go behind the blocked ones), bounded by an
    ITIMER_REAL timer whose SIGALRM raises TimeoutError in it; the timer and the previous
    SIGALRM handler are given back on every way out. Main thread only (signals).
    The lock taken as the timer fires: fd closed, None; never a lock kept by mistake."""
    fd = open(path or PG_LOCK, "a")
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except BlockingIOError:
        pass
    except BaseException:
        fd.close()
        raise

    def alarm(_signum, _frame):
        raise TimeoutError

    old = signal.signal(signal.SIGALRM, alarm)
    try:
        if max_wait_s <= 0:   # setitimer(0) would disarm, never fire: no wait at all
            raise TimeoutError
        signal.setitimer(signal.ITIMER_REAL, max_wait_s)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    except TimeoutError:
        fd.close()
        return None
    except BaseException:
        fd.close()
        raise
    finally:
        signal.signal(signal.SIGALRM, old)
    return fd


def run_shell(cmd: list[str], cwd: Path, env: dict, timeout: float) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise TimeoutError(str(e)) from e
    return p.returncode, p.stdout + p.stderr
