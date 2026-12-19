"""lock_bench: how far can the ledger's single lock be lifted under the GIL? (card 155, T1b). A manual tool, outside CI.

Three modes, all on a COPY of the ledger (card 146's D2, see tools/perf/README.md on that card's branch), never the live one:

    DEBUSSY_RUNTIME=<copy> DEBUSSY_INSTANCE=<instance> python tools/lock_bench.py http    --slow /agents/<id> [--reps 20]
    DEBUSSY_RUNTIME=<copy> DEBUSSY_INSTANCE=<instance> python tools/lock_bench.py inproc  --slow agent=<id>   [--reps 20]
    DEBUSSY_RUNTIME=<copy> DEBUSSY_INSTANCE=<instance> python tools/lock_bench.py profile --slow agent=<id>   [--top 15]

`http` serves the copy on a local port with no background loop (`sweep_every=0`), times the short routes alone (p50, p95), then
while the slowest read loops (one client, then two), and says the ratio and the `lock-wait` of `Server-Timing`.
`inproc` is the experiment of the two Debussy: two `build()` on the same copy in one process, never a `sweep()`; thread 1 loops on
the slowest read of the first, thread 2 times `cards.reads.counts()` on the second (two connections, two locks: the design of T2 with no
code of it), against a witness with both threads on one Debussy (today). Its ratio is the ceiling T2 and T3 can reach under the GIL.
`profile` runs `cProfile` over the slowest read, and gives the SQL share: the own time of the C methods of `sqlite3`, which a
Python callback (`card_fold`) is not part of, over the total.

The pure arithmetic (percentiles, ratio, the conclusion, `Server-Timing`, the SQL share) is tested in `tools/tests`; the rest is
run by hand. Standard library only, but the modes that serve or build reach Debussy and uvicorn, as the core's environment has them.
The `DEBUSSY_SESSION_ID` and `DEBUSSY_RUN_ID` of the caller are dropped: a measure is no session."""

from __future__ import annotations

import argparse
import cProfile
import json
import os
import pstats
import socket
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from typing import Any

THRESHOLD = 1.2  # the card's bar: a short read under a slow one stays within this ratio of its time alone
SHELL = (  # the seven reads of the console's shell; each is a composable of its own, so they leave together
    "/boards?q&limit=200",
    "/instance/upkeep",
    "/cards/counts",
    "/cards/awaiting",
    "/sessions?limit=1",
    "/director",
    "/host",
)
SQLITE_METHODS = ("execute", "executemany", "executescript", "fetchone", "fetchmany", "fetchall")


# ── pure ────────────────────────────────────────────────────────────────────────────────────────────────────────


def percentile(durations: Sequence[float], q: float) -> float:
    """The q-th percentile (0 to 100) by linear interpolation between the two nearest durations."""
    if not durations:
        raise ValueError("no duration")
    xs = sorted(durations)
    at = (len(xs) - 1) * q / 100
    low = int(at)
    high = min(low + 1, len(xs) - 1)
    return xs[low] + (xs[high] - xs[low]) * (at - low)


def ratio(alone: Sequence[float], during: Sequence[float]) -> dict[str, float]:
    """`during` over `alone` at p50 and at p95."""
    out = {}
    for name, q in (("p50", 50), ("p95", 95)):
        base = percentile(alone, q)
        if base <= 0:
            raise ValueError("a time alone of zero has no ratio")
        out[name] = percentile(during, q) / base
    return out


def conclusion(r: dict[str, float]) -> str:
    """Whether the worse of the two percentiles is within the card's bar."""
    return "<= 1.2x" if max(r["p50"], r["p95"]) <= THRESHOLD else "> 1.2x"


def server_timing(header: str) -> dict[str, float]:
    """The metrics of a `Server-Timing` header that carry a duration, in seconds."""
    out: dict[str, float] = {}
    for item in header.split(","):
        name, *params = (p.strip() for p in item.split(";"))
        for p in params:
            if p.startswith("dur="):
                out[name] = float(p[4:]) / 1000
    return out


def sql_share(entries: Sequence[tuple[str, float]], total: float) -> dict[str, float]:
    """`entries`: (function, own time) of a profile. SQL is the own time of the methods of `sqlite3`, Python the rest of `total`."""
    if total <= 0:
        raise ValueError("an empty profile has no share")
    sql = sum(t for name, t in entries if "sqlite3." in name and any(f"'{m}'" in name for m in SQLITE_METHODS))
    return {"sql": sql, "python": total - sql, "share": sql / total, "total": total}


# ── http ────────────────────────────────────────────────────────────────────────────────────────────────────────


def free_port() -> int:
    """A port nobody listens on."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def serve(port: int) -> None:
    """The gateway of the copy on `port`, with no lifespan: no sweep, no update check, no watch."""
    if not os.environ.get("DEBUSSY_RUNTIME"):
        raise SystemExit("DEBUSSY_RUNTIME must name the runtime of a COPY of the ledger")
    import uvicorn

    from debussy_gateway.app import create_app

    app = create_app(sweep_every=0, update_every=0, repository_every=0, watch_every=0)
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off", log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    while not srv.started:
        if not th.is_alive():
            raise SystemExit(f"the gateway could not listen on port {port}")
        time.sleep(0.05)


def get(port: int, path: str) -> tuple[int, float, dict[str, float]]:
    """(status, seconds, Server-Timing) of one GET."""
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=900) as h:
            status, timing = h.status, h.headers.get("Server-Timing", "")
            h.read()
    except urllib.error.HTTPError as e:
        status, timing = e.code, e.headers.get("Server-Timing", "")
        e.read()
    return status, time.perf_counter() - t, server_timing(timing)


def shell(port: int) -> tuple[float, dict[str, float]]:
    """The seven reads of the shell launched together, as the console does: the time of the last, and the worst lock-wait."""
    out: list[tuple[int, float, dict[str, float]]] = []
    ts = [threading.Thread(target=lambda p=p: out.append(get(port, p))) for p in SHELL]
    t = time.perf_counter()
    for th in ts:
        th.start()
    for th in ts:
        th.join()
    return time.perf_counter() - t, {"lock-wait": max(o[2].get("lock-wait", 0.0) for o in out)}


def measure(port: int, what: str, reps: int) -> tuple[list[float], list[float]]:
    """`reps` times of a route, or of the whole shell (`what == "shell"`), and the lock-wait of each."""
    times: list[float] = []
    waits: list[float] = []
    for _ in range(reps):
        if what == "shell":
            t, timing = shell(port)
        else:
            _, t, timing = get(port, what)
        times.append(t)
        waits.append(timing.get("lock-wait", 0.0))
    return times, waits


def loop_slow(port: int, path: str, stop: threading.Event) -> threading.Thread:
    """A client that reads `path` again and again until `stop`."""

    def run() -> None:
        while not stop.is_set():
            get(port, path)

    th = threading.Thread(target=run, daemon=True)
    th.start()
    return th


def http(a: argparse.Namespace) -> dict[str, Any]:
    a.port = a.port or free_port()
    serve(a.port)
    get(a.port, "/health")
    get(a.port, a.slow)  # warm: the app's state is built once
    targets = ["/cards/counts", "shell"]
    alone = {t: measure(a.port, t, a.reps) for t in targets}
    slow_alone = [get(a.port, a.slow)[1] for _ in range(3)]
    rows: dict[str, Any] = {"slow_alone_s": slow_alone, "alone": {t: _summ(*alone[t]) for t in targets}, "during": {}}
    for clients in (1, 2):
        stop = threading.Event()
        loops = [loop_slow(a.port, a.slow, stop) for _ in range(clients)]
        time.sleep(a.head_start)
        during = {t: measure(a.port, t, a.reps) for t in targets}
        stop.set()
        for th in loops:
            th.join()
        rows["during"][clients] = {
            t: {**_summ(*during[t]), "ratio": ratio(alone[t][0], during[t][0]), "conclusion": conclusion(ratio(alone[t][0], during[t][0]))}
            for t in targets
        }
    return rows


def _summ(times: list[float], waits: list[float]) -> dict[str, float]:
    return {
        "p50": percentile(times, 50),
        "p95": percentile(times, 95),
        "lock_wait_p50": percentile(waits, 50),
        "lock_wait_p95": percentile(waits, 95),
    }


# ── inproc ──────────────────────────────────────────────────────────────────────────────────────────────────────


def slow_call(debussy: Any, spec: str) -> Callable[[], object]:
    """`agent=<id>` is `assignments.agent(<id>)`, the page Agent's read: the slowest of the copy measured by routes.py on card 146;
    `stays=<board>` is `cards.reads.stays(<board>)`, the board's statistics (card 577)."""
    kind, _, ref = spec.partition("=")
    calls: dict[str, Callable[[], object]] = {
        "agent": lambda: debussy.assignments.agent(ref),
        "stays": lambda: debussy.cards.reads.stays(ref),
        "counts": lambda: _fresh(debussy).counts(),
        "awaiting": lambda: _fresh(debussy).awaiting(),
        "lines": lambda: debussy.cards.reads.lines(),
        "plan": lambda: _plan(debussy),
        "upkeep": lambda: debussy.instance.state(),
        "conversations": lambda: debussy.instance.conversations(),
        "sessions": lambda: debussy.sessions.list(archived=False, limit=1),
    }
    if kind not in calls:
        raise SystemExit(f"--slow {spec!r}: known: {', '.join(f'{k}=<id>' for k in calls)}")
    return calls[kind]


def _plan(debussy: Any) -> object:
    """`GET /plan`'s read, the default cut."""
    from debussy.plan import Cut

    return debussy.plans.read(Cut())


def _fresh(debussy: Any) -> Any:
    """The card reads with `awaiting`'s memory emptied, so that each call reads the boards."""
    reads = debussy.cards.reads
    reads._awaited.clear()
    return reads


def timed_counts(debussy: Any, reps: int, during: threading.Event) -> list[float]:
    ts: list[float] = []
    for _ in range(reps):
        t = time.perf_counter()
        debussy.cards.reads.counts()
        ts.append(time.perf_counter() - t)
    during.set()
    return ts


def run_pair(slow_on: Any, counts_on: Any, spec: str, reps: int, head_start: float) -> list[float]:
    """Thread 1 loops on the slow read of `slow_on`; thread 2 times `counts_on.cards.reads.counts()`."""
    stop, done = threading.Event(), threading.Event()
    call = slow_call(slow_on, spec)

    def loop() -> None:
        while not stop.is_set():
            call()

    th = threading.Thread(target=loop, daemon=True)
    th.start()
    time.sleep(head_start)
    ts = timed_counts(counts_on, reps, done)
    stop.set()
    th.join()
    return ts


def inproc(a: argparse.Namespace) -> dict[str, Any]:
    from debussy.build import build
    from debussy.kernel.settings import Settings
    from debussy.schema import open_ledger

    settings = Settings.from_env()
    open_ledger(settings.ledger, migrate=True)  # a copy behind its schema is migrated once, by hand, never by `debussy start`
    first, second = build(settings), build(settings)
    for d in (first, second):
        d.cards.reads.counts()
        slow_call(d, a.slow)()
    alone = [_once(second.cards.reads.counts) for _ in range(a.reps)]
    witness = run_pair(first, first, a.slow, a.reps, a.head_start)
    two = run_pair(first, second, a.slow, a.reps, a.head_start)
    r_today, r_ceiling = ratio(alone, witness), ratio(alone, two)
    return {
        "alone": _p(alone),
        "one_debussy": {**_p(witness), "ratio": r_today, "conclusion": conclusion(r_today)},
        "two_debussy": {**_p(two), "ratio": r_ceiling, "conclusion": conclusion(r_ceiling)},
    }


def _once(fn: Callable[[], object]) -> float:
    t = time.perf_counter()
    fn()
    return time.perf_counter() - t


def _p(ts: list[float]) -> dict[str, float]:
    return {"p50": percentile(ts, 50), "p95": percentile(ts, 95)}


# ── profile ─────────────────────────────────────────────────────────────────────────────────────────────────────


def profile(a: argparse.Namespace) -> dict[str, Any]:
    from debussy.build import build

    d = build()
    call = slow_call(d, a.slow)
    call()  # warm
    pr = cProfile.Profile()
    pr.enable()
    for _ in range(a.reps):
        call()
    pr.disable()
    st = pstats.Stats(pr)
    entries = [(f"{f[0]}:{f[1]}({f[2]})" if f[0] != "~" else f[2], v[2]) for f, v in st.stats.items()]  # type: ignore[attr-defined]
    share = sql_share(entries, st.total_tt)  # type: ignore[attr-defined]
    top = sorted(entries, key=lambda e: -e[1])[: a.top]
    return {"calls": a.reps, **share, "top": top}


# ── main ────────────────────────────────────────────────────────────────────────────────────────────────────────


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("http", "inproc", "profile"))
    ap.add_argument(
        "--slow",
        required=True,
        help="http: the slowest route; inproc, profile: `agent=<id>`, `stays=<board>`, `counts`, `awaiting`, `lines`, `plan`, `upkeep`, `conversations` or `sessions`",
    )
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--head-start", type=float, default=0.3, help="seconds the slow read runs before the timing starts")
    ap.add_argument("--port", type=int, default=0, help="0: any free port")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--out", help="write the result as JSON there")
    a = ap.parse_args()
    for var in ("DEBUSSY_SESSION_ID", "DEBUSSY_RUN_ID"):
        os.environ.pop(var, None)
    result = {"http": http, "inproc": inproc, "profile": profile}[a.mode](a)
    text = json.dumps(result, indent=1, ensure_ascii=False)
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    main()
