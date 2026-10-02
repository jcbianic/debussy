"""verify_queue — state of the single-slot verification queue (bin/verify).

Design: operating/verify-queue.md. Everything is a file under runtime/verify/:

  queue/<id>.json     a request waiting its turn (FIFO by id, ids start with a ns timestamp)
  current.json        the request the worker is running now
  results/<id>.json   the answer, written once, never edited
  slot.lock           flock held by the one worker; its pid is written inside
  queue.lock          flock around enqueue/dequeue (dedup of a commit queued twice)

bin/verify writes this state; the console reads it through snapshot().
"""
import json
import os
from datetime import datetime
from pathlib import Path

HISTORY = 20   # finished runs the average wait is taken over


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


def snapshot(runtime: Path) -> dict:
    """Depth, the run in the slot and the waits, for `bin/verify status` and the console."""
    now = datetime.now().astimezone()
    v = vdir(runtime)
    waiting = [{**r, "waiting_s": secs_since(r.get("requested_at"), now)} for r in queued(runtime)]
    cur = read_json(v / "current.json")
    if cur:
        cur = {**cur, "running_s": secs_since(cur.get("started_at"), now)}
    ran = sorted(((p.stat().st_mtime, r) for p in (v / "results").glob("*.json")
                  if (r := read_json(p)) and r.get("source") == "run" and r.get("wait_s") is not None),
                 key=lambda t: t[0])[-HISTORY:]
    waits = [r["wait_s"] for _, r in ran]
    return {"depth": len(waiting) + (1 if cur else 0), "queued": waiting, "current": cur,
            "worker_pid": worker_pid(runtime),
            "avg_wait_s": round(sum(waits) / len(waits)) if waits else None,
            "last_wait_s": waits[-1] if waits else None,
            "max_wait_s": max(waits) if waits else None, "runs_counted": len(waits)}
