"""verify_queue — state of the single-slot verification queue (bin/verify).

Design: operating/verify-queue.md. Everything is a file under runtime/verify/:

  queue/<id>.json     a request waiting its turn (FIFO by id, ids start with a ns timestamp)
  current.json        the request the worker is running now
  results/<id>.json   the answer, written once, never edited
  logs/<id>.log       a run's output: inklyne's scripts/ci.sh prints `[STATE] <check>` lines
                      (WAITING → RUNNING → SUCCESS|FAIL|WARN|SKIP) as each check moves
  slot.lock           flock held by the one worker; its pid is written inside
  queue.lock          flock around enqueue/dequeue (dedup of a commit queued twice)

A finished run also has inklyne's ledger (the result's `ledger`, logs/ci/runs/<sha>.fast
in the PR's worktree): check_<slug>=<STATE>|<seconds> per check, fact_<slug>=<text>.

bin/verify writes this state; the console (Usine, Labo) reads it through snapshot().
"""
import json
import os
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median

HISTORY = 20   # finished runs the waits are taken over; results the Labo lists
STATE_LINE = re.compile(r"\[(WAITING|RUNNING|SUCCESS|FAIL|WARN|SKIP)\] (.+)")


def vdir(runtime: Path) -> Path:
    return runtime / "verify"


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def secs_since(iso: str | None, now: datetime | None = None) -> int | None:
    try:
        return max(0, int(((now or datetime.now().astimezone()) - datetime.fromisoformat(iso)).total_seconds()))
    except (TypeError, ValueError):
        return None


def read_json(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def write_json(p: Path, data: dict) -> None:
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, p)


def worker_pid(runtime: Path) -> int | None:
    """The pid the slot's worker wrote into slot.lock, if it is still alive."""
    try:
        pid = int((vdir(runtime) / "slot.lock").read_text().strip())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def queued(runtime: Path) -> list[dict]:
    return [r for p in sorted((vdir(runtime) / "queue").glob("*.json")) if (r := read_json(p))]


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


def result_row(r: dict) -> dict:
    """One answer for the Labo: its checks in failure from the ledger, else (worktree gone,
    ledger rewritten by a later run of the commit) from the run's own [FAIL] lines."""
    led = read_ledger(r.get("ledger"))
    if led and led.get("result") != r.get("status"):
        led = None
    failed = [{"check": c, "seconds": x["seconds"]} for c, x in led["checks"].items() if x["state"] == "FAIL"] if led else []
    if r.get("status") == "red" and not failed and r.get("output_log"):
        failed = [{"check": c["check"], "seconds": None} for c in log_checks(Path(r["output_log"])) if c["state"] == "FAIL"]
    return {**{k: r.get(k) for k in ("id", "pr", "branch", "sha", "status", "source", "requester", "requested_at",
                                     "finished_at", "wait_s", "duration_s", "reason", "failures_tail")},
            "failed": failed, "facts": led["facts"] if led else {}}


def snapshot(runtime: Path) -> dict:
    """Depth, the run in the slot with its checks, the waits and the last HISTORY answers,
    for `bin/verify status` and the console."""
    now = datetime.now().astimezone()
    v = vdir(runtime)
    waiting = [{**r, "waiting_s": secs_since(r.get("requested_at"), now)} for r in queued(runtime)]
    cur = read_json(v / "current.json")
    if cur:
        cur = {**cur, "running_s": secs_since(cur.get("started_at"), now),
               "checks": log_checks(v / "logs" / f"{cur.get('id')}.log")}
    done = [r for p in sorted((v / "results").glob("*.json"), key=lambda p: p.stat().st_mtime) if (r := read_json(p))]
    waits = [r["wait_s"] for r in done if r.get("source") == "run" and r.get("wait_s") is not None][-HISTORY:]
    rows = [result_row(r) for r in done[-HISTORY:]][::-1]
    runs = [x for x in rows if x["source"] == "run" and x["status"] in ("green", "red")]
    red = sum(x["status"] == "red" for x in runs)
    top = Counter(f["check"] for x in rows for f in x["failed"]).most_common(1)
    return {"depth": len(waiting) + (1 if cur else 0), "queued": waiting, "current": cur,
            "worker_pid": worker_pid(runtime),
            "avg_wait_s": round(sum(waits) / len(waits)) if waits else None,
            "median_wait_s": round(median(waits)) if waits else None,
            "last_wait_s": waits[-1] if waits else None,
            "max_wait_s": max(waits) if waits else None, "runs_counted": len(waits),
            "recent": {"results": rows, "runs": len(runs), "red": red,
                       "red_rate": round(red / len(runs), 2) if runs else None,
                       "top_failing": {"check": top[0][0], "count": top[0][1]} if top else None}}
