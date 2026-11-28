"""bench_cli: what does `/cli` cost a command? (card 221, 221-7, criterion 6). A manual tool, outside CI, in Python's standard library only.

It times 50 cold calls (one process each) of three commands, `card show --json`, `card progress` and `whoami`, twice: direct, with the
instance's `debussy` and its named context, as the former launcher ran it; then through the launcher, which sends the command to `POST /cli`.
The overhead of a verb is the launcher's median (and p95) less the direct one. The bar: median overhead <= 100 ms and p95 <= 250 ms.

It runs inside a run of a dev instance (`instance init --dev`), whose `claude` is the fake, so that the token is alive and `card progress`
writes on the run's card (a line `RUN <cmd>` of the fake's prompt):

    python tools/bench_cli.py --card N --debussy <the instance's debussy> --runtime <runtime> --instance <instance> [--calls 50] [--report FILE]

The launcher is the first `debussy` on the PATH of the run, `DEBUSSY_TOKEN` its only variable. It refuses to start when the machine is not at
rest (load of the last minute per core above `REST`), notes the load at the start and at the end, and exits 1 when the bar is broken.
The arithmetic is tested in `tools/tests`; the timing is run by hand. Neither Hub nor Runner are named here."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

BAR_MEDIAN = 0.100  # seconds: the median overhead the card allows
BAR_P95 = 0.250
REST = 0.25  # load of the last minute, per core, under which the machine is at rest


def percentile(durations: Sequence[float], q: float) -> float:
    """The `q`-th percentile of `durations`, interpolated between the two nearest."""
    if not durations:
        raise ValueError("no duration to measure")
    xs = sorted(durations)
    at = (len(xs) - 1) * q / 100
    low = int(at)
    high = min(low + 1, len(xs) - 1)
    return xs[low] + (xs[high] - xs[low]) * (at - low)


def median(durations: Sequence[float]) -> float:
    return percentile(durations, 50)


def p95(durations: Sequence[float]) -> float:
    return percentile(durations, 95)


@dataclass(frozen=True)
class Overhead:
    median: float
    p95: float


def overhead(direct: Sequence[float], via: Sequence[float]) -> Overhead:
    """What the launcher adds to a verb: its median and its p95 less the direct call's, in seconds."""
    return Overhead(median(via) - median(direct), p95(via) - p95(direct))


def verdict(over: Overhead) -> list[str]:
    """The bars an overhead breaks (none: it holds)."""
    return [name for name, value, bar in (("median", over.median, BAR_MEDIAN), ("p95", over.p95, BAR_P95)) if value > bar]


def at_rest(load: Sequence[float], cpus: int, limit: float = REST) -> bool:
    """The machine is at rest when the load of its last minute, per core, is under `limit`."""
    return load[0] / cpus <= limit


def summary(durations: Sequence[float]) -> dict[str, float]:
    return {"median_ms": median(durations) * 1000, "p95_ms": p95(durations) * 1000}


# --- what is timed (run by hand) ---------------------------------------------------------------------------------------------------


def timed(argv: Sequence[str], env: Mapping[str, str]) -> float:
    """One cold call: a process of its own, its seconds; a non-zero exit is no measure."""
    start = time.perf_counter()
    done = subprocess.run(argv, env=dict(env), capture_output=True, text=True, stdin=subprocess.DEVNULL)
    seconds = time.perf_counter() - start
    if done.returncode != 0:
        raise SystemExit(f"{' '.join(argv)} exits {done.returncode}: {(done.stderr or done.stdout).strip()}")
    return seconds


def direct_env(args: argparse.Namespace, who: Mapping[str, str]) -> dict[str, str]:
    """What the former launcher gave Debussy: the named context and who asks."""
    base = {k: v for k, v in os.environ.items() if not k.startswith("DEBUSSY_")}
    return {**base, "DEBUSSY_RUNTIME": args.runtime, "DEBUSSY_INSTANCE": args.instance, **who}


def verbs(card: str) -> dict[str, list[str]]:
    return {
        "card show --json": ["card", "show", "--id", card, "--json"],
        "card progress": ["card", "progress", "--id", card, "bench"],
        "whoami": ["whoami"],
    }


def asked(launcher: str, argv: Sequence[str], env: Mapping[str, str]) -> str:
    out = subprocess.run([launcher, *argv], env=dict(env), capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if out.returncode != 0:
        raise SystemExit(f"the launcher does not answer {' '.join(argv)} ({out.returncode}): {out.stderr.strip()}")
    return out.stdout


def who_asks(launcher: str, env: Mapping[str, str]) -> dict[str, str]:
    """The session and the live run the token proves, told by the gateway (`whoami`, then the session's last run)."""
    session = asked(launcher, ["whoami"], env).split()[1]
    runs = json.loads(asked(launcher, ["session", "show", "--id", session, "--json"], env))["runs"]
    return {"DEBUSSY_SESSION_ID": session, "DEBUSSY_RUN_ID": runs[-1]["id"]}


def measure(args: argparse.Namespace) -> dict[str, object]:
    cpus = os.cpu_count() or 1
    start = os.getloadavg()
    if not at_rest(start, cpus):
        raise SystemExit(f"the machine is not at rest: load {start[0]:.2f} over {cpus} cores (the bench starts under {REST * cpus:.2f})")
    launcher = shutil.which("debussy")
    if not launcher or not os.environ.get("DEBUSSY_TOKEN"):
        raise SystemExit("the bench runs inside a run: no launcher on the PATH or no DEBUSSY_TOKEN")
    work = dict(os.environ)
    who = who_asks(launcher, work)
    results: dict[str, dict[str, list[float]]] = {}
    for name, argv in verbs(args.card).items():
        for _ in range(3):  # warm-up of the disk cache, not measured
            timed([args.debussy, *argv], direct_env(args, who))
        direct = [timed([args.debussy, *argv], direct_env(args, who)) for _ in range(args.calls)]
        via = [timed([launcher, *argv], work) for _ in range(args.calls)]
        results[name] = {"direct": direct, "via": via}
    end = os.getloadavg()
    rows = {
        name: {"direct": summary(r["direct"]), "via": summary(r["via"]), "overhead": overhead(r["direct"], r["via"])}
        for name, r in results.items()
    }
    return {"rows": rows, "start": start, "end": end, "cpus": cpus, "calls": args.calls}


def report(done: Mapping[str, object]) -> str:
    rows: Mapping[str, Mapping[str, object]] = done["rows"]  # type: ignore[assignment]
    lines = [
        "| verb | direct median | direct p95 | /cli median | /cli p95 | overhead median | overhead p95 | bar |",
        "|---|---|---|---|---|---|---|---|",
    ]
    broken: list[str] = []
    for name, row in rows.items():
        d, v, o = row["direct"], row["via"], row["overhead"]
        bad = verdict(o)  # type: ignore[arg-type]
        broken += [f"{name}: {b}" for b in bad]
        lines.append(
            f"| {name} | {d['median_ms']:.0f} ms | {d['p95_ms']:.0f} ms | {v['median_ms']:.0f} ms | {v['p95_ms']:.0f} ms "  # type: ignore[index]
            f"| {o.median * 1000:+.0f} ms | {o.p95 * 1000:+.0f} ms | {'HELD' if not bad else 'BROKEN ' + ','.join(bad)} |"  # type: ignore[attr-defined]
        )
    head = "BAR HELD" if not broken else "BAR BROKEN: " + "; ".join(broken)
    fmt = lambda load: "/".join(f"{x:.2f}" for x in load)  # noqa: E731
    return (
        f"{head} (median overhead <= {BAR_MEDIAN * 1000:.0f} ms, p95 <= {BAR_P95 * 1000:.0f} ms)\n\n"
        f"{done['calls']} cold calls per verb and per way; load 1/5/15 min at the start {fmt(done['start'])}, at the end {fmt(done['end'])} "  # type: ignore[arg-type]
        f"({done['cpus']} cores)\n\n" + "\n".join(lines) + "\n"
    )


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--card", required=True)
    p.add_argument("--debussy", required=True, help="the instance's own debussy (the direct way)")
    p.add_argument("--runtime", required=True)
    p.add_argument("--instance", required=True)
    p.add_argument("--calls", type=int, default=50)
    p.add_argument("--report", help="also write the report to this file")
    args = p.parse_args(argv)
    text = report(measure(args))
    print(text)
    if args.report:
        with open(args.report, "w") as f:
            f.write(text)
    return 1 if text.startswith("BAR BROKEN") else 0


if __name__ == "__main__":
    sys.exit(main())
