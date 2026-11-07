"""_verify_queue: the state of the verification runs, owned by `VerifyQueue`: the single-slot queue (bin/verify:
ci-fast per PR, a release's final make ci), the make ci runs by hand (bin/verify import-full)
and the agents' targeted runs (bin/testrun).

Design: docs/operating/verify-queue.md. Everything is a file under runtime/verify/, and `VerifyQueue` is the one object that knows it: the
paths, the locks, the order (the rules are `domain/verification.py`), the slot, the answers and the console's read model.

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
  logs/<id>.log       a run's output: the product's scripts/ci.sh prints `[STATE] <check>` lines
                      (WAITING → RUNNING → SUCCESS|FAIL|WARN|SKIP) as each check moves
  slot.lock           flock held by the one worker; its pid is written inside
  queue.lock          flock around enqueue/dequeue (dedup of a commit queued twice) and front()
  waiting/<pid>       a bin/testrun waiting for the test Postgres lock (removed once it holds
                      it); the worker holds a ci-fast back while one of a live pid exists

A finished run also has the product's ledger (the result's `ledger`, logs/ci/runs/<sha>.<mode>
in the run's worktree): check_<slug>=<STATE>|<seconds> per check, fact_<slug>=<text>.

The users: `Verifier` and its collaborators (service/verification.py, `_verify_*`) hold a `VerifyQueue`; `PullRequests.run_tests`
(bin/testrun) writes its answers and waiting markers through the module functions below. The module-level names (`queued`, `front`,
`snapshot`, `priority`, `result_row`, `run_profiled`, `take_pg_lock`, ...) stay importable as thin delegates to `VerifyQueue`,
`domain/verification.py` and `_verify_run.py` for what imports this module by name: `PullRequests`, and, by way of the
bin/lib/verify_queue.py shim (`import verify_queue` is this very module), bin/console, bin/release-watch, bin/lib/factory.py, the
console v2's gateway and the tests, until bin/console is gone.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterator

from guildery.domain.verification import (  # noqa: F401  (re-exported: the names the other users import from here)
    FULL_KINDS, check_slug, history_stats, mode_of, parse_check_states, parse_ledger, priority)
from guildery.repository.state_store import StateStore
from guildery.service._verify_run import (  # noqa: F401  (re-exported, as above)
    GIB, KILL_GRACE_S, MIN_FREE_GIB, PAGE, PG_LOCK, POLL_S, _procs, _stop, _stop_tree, _tree, machine_sample, root_free_gib, run_profiled,
    run_shell, take_pg_lock, tree_rss)

HISTORY = 50   # per mode: finished answers the Labo lists; the ci-fast waits and red rate are taken over them
MODES = ("fast", "full", "targeted")
# Who asked, when it is not a governed session (runtime/sessions/<id>.json names its role).
REQUESTER_LABEL = {"director": "toi", "manual": "à la main"}
FULL_ONLY = ("mode full runs only as `verify release <x.y.z>`, `verify deps <YYYY-MM>` or "
              "`verify auto <YYYY-MM-DD>`")


class NotQueued(LookupError):
    """front() of an id the queue no longer holds (taken by the worker, answered) or never held."""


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
    StateStore(p.parent).write(p, data, indent=2)


# ---- what the files say, read one at a time (the read model's pieces) ------------------

def log_checks(log: Path) -> list[dict]:
    """Each check's last [STATE] line in a run's output, in the table's order. The lines
    carry no time: a check's seconds are only known from the ledger, once the run ends."""
    try:
        with open(log, errors="replace") as f:
            return parse_check_states(line.rstrip("\n") for line in f)
    except OSError:
        return []


def read_ledger(path: str | None) -> dict | None:
    """A ledger's key=value lines: its fields, plus checks {slug: {state, seconds}} and facts {slug: text}."""
    try:
        text = Path(path).read_text(errors="replace")
    except (OSError, TypeError):
        return None
    return parse_ledger(text)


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


# ---- the queue ---------------------------------------------------------------------------

class VerifyQueue:
    """runtime/verify/ of one Guildery: the queue of requests, the slot, the answers, the waiting markers of the targeted runs and what
    the console reads of them. Nothing else touches these files (but the module's delegates, which build one per call).

    `store`: the locks and the atomic writes (default: a `StateStore` on `runtime`); `clock`: local time as an aware datetime (default:
    now), read for the instants written in the files and for the waits of `snapshot`; `log(msg)`: where the queue says what it dropped
    (default: nowhere).

    Requests, answers: the waiting ones `waiting()` in the order the worker takes them (`enqueue`, `take_next`, `put_back`, `front`, `has_files`), the
    one in the slot `current()` (`set_current`, `clear_current`, `recover_dead_run`, the exclusive `slot()`), the answers (`answer`,
    `result`, `answered`, `answers`, `result_path`). Under `locked()` the caller reads and writes as one step (a dedup, a yield).
    The targeted runs' markers: `targeted_waiting`, `targeted_recent`, `mark_targeted_done`, `waiting_dir`. The console's view:
    `snapshot`, `worker_pid`."""

    def __init__(self, runtime: Path, store: StateStore | None = None, *, clock: Callable[[], datetime] | None = None,
                 log: Callable[[str], None] | None = None):
        self.runtime = runtime
        v = vdir(runtime)
        self.root = v
        self.queue_dir, self.results_dir, self.logs_dir = v / "queue", v / "results", v / "logs"
        self.slot_file, self.lock_file, self.current_file = v / "slot.lock", v / "queue.lock", v / "current.json"
        self._store = store or StateStore(runtime)
        self._clock = clock or (lambda: datetime.now().astimezone())
        self._log = log or (lambda msg: None)

    def ensure_dirs(self, *more: Path) -> None:
        """The queue's folders (queue, results, logs) and `more`, made."""
        for d in (self.queue_dir, self.results_dir, self.logs_dir, *more):
            d.mkdir(parents=True, exist_ok=True)

    def now_iso(self) -> str:
        """The instant for the files, to the second, in local time."""
        return self._clock().isoformat(timespec="seconds")

    def _write(self, p: Path, data: dict) -> None:
        self._store.write(p, data, indent=2)

    # ---- the waiting requests

    def waiting(self) -> list[dict]:
        """The requests waiting, in the order the worker takes them."""
        return sorted((r for p in self.queue_dir.glob("*.json") if (r := read_json(p))), key=priority)

    def has_files(self) -> bool:
        """A request file is in the queue, readable or not (what `waiting` lists is the readable ones)."""
        return any(self.queue_dir.glob("*.json"))

    def current(self) -> Any:
        """The request in the slot (current.json as it reads: None when there is none or it is unreadable)."""
        return read_json(self.current_file)

    def enqueue(self, req: dict) -> None:
        """A request waiting its turn, under its id."""
        self._write(self.queue_dir / f"{req['id']}.json", req)

    @contextlib.contextmanager
    def locked(self) -> Iterator[bool]:
        """queue.lock held: what is read and then written under it (a dedup, a yield, a take) is one step for every other holder."""
        with self._store.lock(self.lock_file) as held:
            yield held

    def put_back(self, req: dict) -> None:
        """A request the worker took returns to the queue under its own id (without its `started_at`). Under `locked()`."""
        self.enqueue({k: v for k, v in req.items() if k != "started_at"})

    def take_next(self, skip: Callable[[dict], Any] | None = None) -> dict | None:
        """The next request in priority() order, now in the slot (its `started_at` set, current.json written before its queue file goes:
        a dedup never sees a gap), None when the queue has none. A request `skip` answers true for stays where it is; an unreadable
        file is dropped (said through the log), never wedging the queue."""
        with self._store.lock(self.lock_file):
            reqs = []
            for f in self.queue_dir.glob("*.json"):
                req = read_json(f)
                if req is None:   # unreadable: drop, never wedge the queue
                    self._log(f"dropping unreadable {f.name}")
                    f.unlink(missing_ok=True)
                    continue
                if not (skip and skip(req)):
                    reqs.append((priority(req), f, req))
            if not reqs:
                return None
            _, f, req = min(reqs, key=lambda x: x[0])
            req["started_at"] = self.now_iso()
            self._write(self.current_file, req)
            f.unlink()
            return req

    def front(self, rid: str) -> list[dict]:
        """Put a waiting request in front of the queue (the Director's « Passer en tête »): under
        queue.lock, `front_at` (ns, now) in its file and in each waiting request of the same
        `--repeat` series (same repeat.series: the series keeps its inner order). Nothing running
        is cut. The requests changed, `rid`'s first; NotQueued when the queue no longer holds it."""
        q = self.queue_dir
        if not re.fullmatch(r"[\w][\w.-]*", rid or "") or not q.is_dir():
            raise NotQueued(f"{rid or '?'} n'est pas dans la file")
        with self._store.lock(self.lock_file):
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
                self._write(x, r)
            return [req, *(r for _, r in mates)]

    # ---- the slot

    @contextlib.contextmanager
    def slot(self) -> Iterator[bool]:
        """The slot's flock, taken without waiting: True once held (this process's pid written in slot.lock, erased at a clean exit, the
        lock let go at any), False when a worker holds it already (it drains the queue)."""
        fd = open(self.slot_file, "a+")
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                yield False
                return
            fd.seek(0), fd.truncate(), fd.write(str(os.getpid())), fd.flush()
            yield True
            fd.seek(0), fd.truncate()
        finally:
            fd.close()   # releases the slot

    def worker_pid(self) -> int | None:
        """The pid the slot's worker wrote into slot.lock, if it is still alive."""
        try:
            pid = int(self.slot_file.read_text().strip())
            os.kill(pid, 0)
            return pid
        except (OSError, ValueError):
            return None

    def set_current(self, req: dict) -> None:
        self._write(self.current_file, req)

    def clear_current(self) -> None:
        self.current_file.unlink(missing_ok=True)

    def recover_dead_run(self) -> None:
        """current.json left behind while we hold the slot = the previous worker died mid-run: its request is answered `error`."""
        dead = self.current()
        if not dead:
            return
        if not (self.results_dir / f"{dead['id']}.json").exists():
            self.answer({**dead, "status": "error", "source": "run", "duration_s": 0, "finished_at": self.now_iso(),
                         "failures_tail": None, "ledger": None, "reason": "the worker died during this run: request again"})
        self.clear_current()

    # ---- the answers

    def result_path(self, rid: str) -> Path:
        return self.results_dir / f"{rid}.json"

    def answer(self, res: dict) -> None:
        """An answer, under its `id`: written once, never edited."""
        self._write(self.result_path(res["id"]), res)

    def answered(self, rid: str) -> bool:
        return self.result_path(rid).exists()

    def result(self, rid: str) -> Any:
        """The answer of `rid` as it reads: None while there is none (or it is unreadable)."""
        return read_json(self.result_path(rid))

    def answers(self, pattern: str) -> list[dict]:
        """The readable answers whose file name matches `pattern` (a glob of results/)."""
        return [r for x in self.results_dir.glob(pattern) if isinstance(r := read_json(x), dict)]

    # ---- the targeted runs' markers (bin/testrun)

    def waiting_dir(self) -> Path:
        return self.root / "waiting"

    def targeted_waiting(self) -> list[int]:
        """Pids of the bin/testrun runs waiting for the test Postgres lock now. A marker whose
        pid is dead (testrun killed while waiting) is ignored and removed."""
        pids = []
        for p in self.waiting_dir().glob("*"):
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

    def mark_targeted_done(self) -> None:
        """A bin/testrun that went for the Postgres lock has let it go: touches
        runtime/verify/targeted.last, the start of the grace targeted_recent() reads."""
        p = self.root / "targeted.last"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()

    def targeted_recent(self, grace_s: float) -> bool:
        """A targeted run let the Postgres lock go less than grace_s ago (mark_targeted_done):
        a builder testing in series (test, fix, test) asks again within seconds."""
        try:
            return time.time() - (self.root / "targeted.last").stat().st_mtime < grace_s
        except OSError:
            return False

    # ---- the console's view

    def snapshot(self) -> dict:
        """Depth, the run in the slot with its checks, the waits, the last HISTORY answers of
        each mode (newest first) and, over the ci-fast ones, the red rate and the top failing
        check; for `bin/verify status` and the console."""
        now = self._clock()
        v = self.root
        who: dict = {}
        waiting = [{**r, "waiting_s": secs_since(r.get("requested_at"), now), **requester_of(self.runtime, r.get("requester"), who)}
                   for r in self.waiting()]
        cur = self.current()
        if cur:
            cur = {**cur, "running_s": secs_since(cur.get("started_at"), now),
                   "checks": log_checks(v / "logs" / f"{cur.get('id')}.log"), **requester_of(self.runtime, cur.get("requester"), who)}
        files: dict[str, list] = {m: [] for m in MODES}
        for p in (v / "results").glob("*.json"):
            try:
                files[mode_of(p.name)].append((p.stat().st_mtime, p))
            except OSError:
                continue   # purged meanwhile
        done = sorted(((t, r) for m in MODES for t, p in sorted(files[m])[-HISTORY:] if (r := read_json(p))),
                      key=lambda x: x[0], reverse=True)
        rows = [{**result_row(r), **requester_of(self.runtime, r.get("requester"), who)} for _, r in done]
        waits, recent = history_stats(rows)
        return {"depth": len(waiting) + (1 if cur else 0), "queued": waiting, "current": cur,
                "worker_pid": self.worker_pid(), **waits,
                "recent": {"results": rows, "history": HISTORY, **recent}}


# ---- the module's names for what imports it as `verify_queue`: thin delegates to VerifyQueue ------

def worker_pid(runtime: Path) -> int | None:
    return VerifyQueue(runtime).worker_pid()


def front(runtime: Path, rid: str) -> list[dict]:
    return VerifyQueue(runtime).front(rid)


def queued(runtime: Path) -> list[dict]:
    return VerifyQueue(runtime).waiting()


def waiting_dir(runtime: Path) -> Path:
    return VerifyQueue(runtime).waiting_dir()


def targeted_waiting(runtime: Path) -> list[int]:
    return VerifyQueue(runtime).targeted_waiting()


def mark_targeted_done(runtime: Path) -> None:
    VerifyQueue(runtime).mark_targeted_done()


def targeted_recent(runtime: Path, grace_s: float) -> bool:
    return VerifyQueue(runtime).targeted_recent(grace_s)


def snapshot(runtime: Path) -> dict:
    return VerifyQueue(runtime).snapshot()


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
