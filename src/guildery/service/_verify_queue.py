"""_verify_queue — state of the verification runs: the single-slot queue (bin/verify:
ci-fast per PR, a release's final make ci), the make ci runs by hand (bin/verify import-full)
and the agents' targeted runs (bin/testrun).

Design: operating/verify-queue.md. Everything is a file under runtime/verify/:

  queue/<id>.json     a request waiting its turn (ids start with a ns timestamp); taken in
                      priority() order: the ones the Director put in front (front_at, the latest
                      first), then a release's make ci, a deps lot's, an auto lot's, then ci-fast,
                      FIFO by id in each
  current.json        the request the worker is running now
  results/<id>.json   an answer, written once, never edited; `mode` names its type:
                        fast      <ns>-pr<N>-<sha8>.json, a make ci-fast of the queue
                        full      <ns>-release-<x.y.z>-<sha8>.json, a release's make ci run by
                                  the queue (bin/verify release); full-<sha>-<date>.json, a make ci
                                  ledger copied by import-full
                        targeted  <ns>-targeted-<sha8>.json, a bin/testrun run
                      `profile`: the load run_profiled() measured (the queue's runs, targeted runs).
                      bin/compact deletes it after VERIFY_KEEP_DAYS
  logs/<id>.log       a run's output: inklyne's scripts/ci.sh prints `[STATE] <check>` lines
                      (WAITING → RUNNING → SUCCESS|FAIL|WARN|SKIP) as each check moves
  slot.lock           flock held by the one worker; its pid is written inside
  queue.lock          flock around enqueue/dequeue (dedup of a commit queued twice) and front()
  waiting/<pid>       a bin/testrun waiting for the test Postgres lock (removed once it holds
                      it); the worker holds a ci-fast back while one of a live pid exists

A finished run also has inklyne's ledger (the result's `ledger`, logs/ci/runs/<sha>.<mode>
in the run's worktree): check_<slug>=<STATE>|<seconds> per check, fact_<slug>=<text>.

bin/verify and bin/testrun write this state (through guildery.service.verification and PullRequests.run_tests, the users of this
module); the console (Usine, Labo) reads it through snapshot(), by way of the bin/lib/verify_queue.py shim
that re-exports these names until bin/console is gone.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import resource
import signal
import subprocess
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median

from guildery.repository.state_store import StateStore

HISTORY = 50   # per mode: finished answers the Labo lists; the ci-fast waits and red rate are taken over them
STATE_LINE = re.compile(r"\[(WAITING|RUNNING|SUCCESS|FAIL|WARN|SKIP)\] (.+)")
MODES = ("fast", "full", "targeted")
# Who asked, when it is not a governed session (runtime/sessions/<id>.json names its role).
REQUESTER_LABEL = {"director": "toi", "manual": "à la main"}
# Every pytest and full vitest on the machine takes it: they share the test Postgres.
PG_LOCK = "/tmp/inklyne-pg-tests.lock"
POLL_S = 3          # run_profiled's sampling period once a run is past its first seconds
KILL_GRACE_S = 5    # SIGTERM → SIGKILL when a run is cut short
GIB = 1024 ** 3
PAGE = os.sysconf("SC_PAGE_SIZE")
MIN_FREE_GIB = 8   # free on / for a run to start (norms/L5 « Norms from the 1.3.11 review », 2); bin/ci-prep and guildery.conf hold the same number


def root_free_gib() -> float:
    vfs = os.statvfs("/")
    return vfs.f_bavail * vfs.f_frsize / GIB


def vdir(runtime: Path) -> Path:
    return runtime / "verify"


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def secs_since(iso: str | None, now: datetime | None = None) -> int | None:
    try:
        return max(0, int(((now or datetime.now().astimezone()) - datetime.fromisoformat(iso)).total_seconds()))
    except (TypeError, ValueError):
        return None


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


def read_json(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def write_json(p: Path, data: dict) -> None:
    StateStore(p.parent).write(p, data, indent=2)


def worker_pid(runtime: Path) -> int | None:
    """The pid the slot's worker wrote into slot.lock, if it is still alive."""
    try:
        pid = int((vdir(runtime) / "slot.lock").read_text().strip())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


# The keys of a make ci request, in the queue's order (priority()).
FULL_KINDS = ("release", "deps", "auto")


class NotQueued(LookupError):
    """front() of an id the queue no longer holds (taken by the worker, answered) or never held."""


def priority(r: dict) -> tuple[int, int, int, int]:
    """The queue's one order (bin/verify's worker, `verify status`, the console): the requests
    the Director put in front (`front_at`, ns; the latest put in front first), then a release's
    make ci (the run that unblocks a delivery), a deps lot's, an auto lot's, then ci-fast; FIFO
    by the id's ns timestamp in each."""
    ns = str(r.get("id") or "").split("-", 1)[0]
    at = r.get("front_at")
    at = at if isinstance(at, int) and at > 0 else 0
    kind = next((i for i, k in enumerate(FULL_KINDS) if r.get(k)), len(FULL_KINDS))
    return (0 if at else 1, -at, kind, int(ns) if ns.isdigit() else 0)


def front(runtime: Path, rid: str) -> list[dict]:
    """Put a waiting request in front of the queue (the Director's « Passer en tête »): under
    queue.lock, `front_at` (ns, now) in its file and in each waiting request of the same
    `--repeat` series (same repeat.series: the series keeps its inner order). Nothing running
    is cut. The requests changed, `rid`'s first; NotQueued when the queue no longer holds it."""
    q = vdir(runtime) / "queue"
    if not re.fullmatch(r"[\w][\w.-]*", rid or "") or not q.is_dir():
        raise NotQueued(f"{rid or '?'} n'est pas dans la file")
    with open(vdir(runtime) / "queue.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        p = q / f"{rid}.json"
        req = read_json(p)
        if not isinstance(req, dict):
            raise NotQueued(f"{rid} n'est plus dans la file : déjà pris par le worker ou fini")
        series = (req.get("repeat") or {}).get("series")
        mates = [(x, r) for x in sorted(q.glob("*.json")) if series and x != p and isinstance(r := read_json(x), dict)
                 and (r.get("repeat") or {}).get("series") == series]
        at = time.time_ns()
        for x, r in [(p, req), *mates]:
            r["front_at"] = at
            write_json(x, r)
        return [req, *(r for _, r in mates)]


def queued(runtime: Path) -> list[dict]:
    """The requests waiting, in the order the worker takes them."""
    return sorted((r for p in (vdir(runtime) / "queue").glob("*.json") if (r := read_json(p))), key=priority)


def waiting_dir(runtime: Path) -> Path:
    return vdir(runtime) / "waiting"


def targeted_waiting(runtime: Path) -> list[int]:
    """Pids of the bin/testrun runs waiting for the test Postgres lock now. A marker whose
    pid is dead (testrun killed while waiting) is ignored and removed."""
    pids = []
    for p in waiting_dir(runtime).glob("*"):
        if not p.name.isdigit():
            continue
        try:
            os.kill(int(p.name), 0)
        except ProcessLookupError:
            p.unlink(missing_ok=True)
            continue
        except PermissionError:   # alive, another user's
            pass
        pids.append(int(p.name))
    return pids


def mark_targeted_done(runtime: Path) -> None:
    """A bin/testrun that went for the Postgres lock has let it go: touches
    runtime/verify/targeted.last, the start of the grace targeted_recent() reads."""
    p = vdir(runtime) / "targeted.last"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.touch()


def targeted_recent(runtime: Path, grace_s: float) -> bool:
    """A targeted run let the Postgres lock go less than grace_s ago (mark_targeted_done):
    a builder testing in series (test, fix, test) asks again within seconds."""
    try:
        return time.time() - (vdir(runtime) / "targeted.last").stat().st_mtime < grace_s
    except OSError:
        return False


def check_slug(name: str) -> str:
    """A check's id in the ledger and logs/ci/, as inklyne's scripts/lib/progress.sh _p_slug() makes it."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).rstrip("-")


def log_checks(log: Path) -> list[dict]:
    """Each check's last [STATE] line in a run's output, in the table's order. The lines
    carry no time: a check's seconds are only known from the ledger, once the run ends."""
    last: dict[str, str] = {}
    try:
        with open(log, errors="replace") as f:
            for line in f:
                if m := STATE_LINE.fullmatch(line.rstrip("\n")):
                    last[m[2]] = m[1]
    except OSError:
        return []
    return [{"name": n, "check": check_slug(n), "state": s} for n, s in last.items()]


def read_ledger(path: str | None) -> dict | None:
    """A ledger's key=value lines: its fields, plus checks {slug: {state, seconds}} and facts {slug: text}."""
    try:
        text = Path(path).read_text(errors="replace")
    except (OSError, TypeError):
        return None
    led: dict = {"checks": {}, "facts": {}}
    for line in text.splitlines():
        k, sep, val = line.partition("=")
        if not sep:
            continue
        if k.startswith("check_"):
            state, _, secs = val.partition("|")
            led["checks"][k[6:]] = {"state": state, "seconds": int(secs) if secs.isdigit() else None}
        elif k.startswith("fact_"):
            led["facts"][k[5:]] = val
        else:
            led[k] = val
    return led


def requester_of(runtime: Path, rid: str | None, cache: dict) -> dict:
    """requester_role / requester_dept of a request: « toi » for the Director, « à la main »
    for a shell without a Guildery session, else its session record's role and department."""
    if rid in REQUESTER_LABEL:
        return {"requester_role": REQUESTER_LABEL[rid], "requester_dept": None}
    if rid not in cache:
        s = read_json(runtime / "sessions" / f"{rid}.json") if rid and "/" not in rid else None
        s = s if isinstance(s, dict) else {}
        cache[rid] = {"requester_role": s.get("role"), "requester_dept": s.get("dept") or (s.get("scope") or {}).get("dept")}
    return cache[rid]


def mode_of(name: str) -> str:
    """A result's mode from its file name, so snapshot() reads only the answers it lists:
    full-<sha>-<date>.json (a make ci ledger) and <ns>-release-….json (a release's make ci),
    <ns>-targeted-….json, else a ci-fast request."""
    return ("full" if name.startswith("full-") or "-release-" in name
            else "targeted" if "-targeted" in name else "fast")


def result_row(r: dict) -> dict:
    """One answer for the Labo: its checks in failure from the ledger, else (worktree gone,
    ledger rewritten by a later run of the commit) from the run's own [FAIL] lines; a make ci
    copied by import-full carries its own (`failed`, `facts`: its ledger may be gone)."""
    led = read_ledger(r.get("ledger"))
    if led and led.get("result") != r.get("status"):
        led = None
    failed = [{"check": c, "seconds": x["seconds"]} for c, x in led["checks"].items() if x["state"] == "FAIL"] if led else r.get("failed") or []
    if r.get("status") == "red" and not failed and r.get("output_log"):
        failed = [{"check": c["check"], "seconds": None} for c in log_checks(Path(r["output_log"])) if c["state"] == "FAIL"]
    return {**{k: r.get(k) for k in ("id", "pr", "branch", "sha", "status", "source", "requester", "requested_at",
                                     "finished_at", "wait_s", "yielded_s", "duration_s", "reason", "failures_tail", "profile", "command")},
            "mode": r.get("mode") or "fast", "failed": failed, "facts": led["facts"] if led else r.get("facts") or {}}


def snapshot(runtime: Path) -> dict:
    """Depth, the run in the slot with its checks, the waits, the last HISTORY answers of
    each mode (newest first) and, over the ci-fast ones, the red rate and the top failing
    check; for `bin/verify status` and the console."""
    now = datetime.now().astimezone()
    v = vdir(runtime)
    who: dict = {}
    waiting = [{**r, "waiting_s": secs_since(r.get("requested_at"), now), **requester_of(runtime, r.get("requester"), who)}
               for r in queued(runtime)]
    cur = read_json(v / "current.json")
    if cur:
        cur = {**cur, "running_s": secs_since(cur.get("started_at"), now),
               "checks": log_checks(v / "logs" / f"{cur.get('id')}.log"), **requester_of(runtime, cur.get("requester"), who)}
    files: dict[str, list] = {m: [] for m in MODES}
    for p in (v / "results").glob("*.json"):
        try:
            files[mode_of(p.name)].append((p.stat().st_mtime, p))
        except OSError:
            continue   # purged meanwhile
    done = sorted(((t, r) for m in MODES for t, p in sorted(files[m])[-HISTORY:] if (r := read_json(p))),
                  key=lambda x: x[0], reverse=True)
    rows = [{**result_row(r), **requester_of(runtime, r.get("requester"), who)} for _, r in done]
    fast = [x for x in rows if x["mode"] == "fast"]
    waits = [x["wait_s"] for x in fast if x["source"] == "run" and x["wait_s"] is not None][::-1]
    runs = [x for x in fast if x["source"] == "run" and x["status"] in ("green", "red")]
    red = sum(x["status"] == "red" for x in runs)
    top = Counter(f["check"] for x in fast for f in x["failed"]).most_common(1)
    return {"depth": len(waiting) + (1 if cur else 0), "queued": waiting, "current": cur,
            "worker_pid": worker_pid(runtime),
            "avg_wait_s": round(sum(waits) / len(waits)) if waits else None,
            "median_wait_s": round(median(waits)) if waits else None,
            "last_wait_s": waits[-1] if waits else None,
            "max_wait_s": max(waits) if waits else None, "runs_counted": len(waits),
            "recent": {"results": rows, "history": HISTORY, "fast": len(fast), "runs": len(runs), "red": red,
                       "red_rate": round(red / len(runs), 2) if runs else None,
                       "top_failing": {"check": top[0][0], "count": top[0][1]} if top else None}}


# ---- helpers the queue, its worker and the targeted runs share (they were in service/pull_requests.py)

def tail_of(p: Path, lines: int = 80, chars: int = 8000) -> str | None:
    try:
        text = "\n".join(p.read_text(errors="replace").splitlines()[-lines:])
    except OSError:
        return None
    return text[-chars:] or None


def ledger_path(wt: Path, sha: str, mode: str = "fast") -> str | None:
    p = wt / "logs/ci/runs" / f"{sha}.{mode}"
    return str(p) if p.exists() else None


FULL_ONLY = ("mode full runs only as `verify release <x.y.z>`, `verify deps <YYYY-MM>` or "
              "`verify auto <YYYY-MM-DD>`")


def run_shell(cmd: list[str], cwd: Path, env: dict, timeout: float) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise TimeoutError(str(e)) from e
    return p.returncode, p.stdout + p.stderr
