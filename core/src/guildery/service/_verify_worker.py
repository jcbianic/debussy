"""_verify_worker: the verification queue's worker (`Worker`): taking requests in priority order and running them in the one slot, and
starting a worker (the kick). What feeds the queue by itself (import-full, auto-scan, prefetch) is `Feeder` (`_verify_feed`).

The worker is handed what it needs: the queue's files (`VerifyQueue`), the git side (`Worktrees`), the paths of the two flags that stop it
(operating/NO_VERIFY, operating/RELEASE_OFF/<name>), the environment of its runs and the clock, the sleep and the runners it uses."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from guildery.domain.verification import FULL_KINDS, paused_version, priority
from guildery.service import _verify_queue as _vq
from guildery.service._pr_config import Config
from guildery.service._verify_prepare import Worktrees
from guildery.service._verify_queue import VerifyQueue


def _to_file(f) -> Callable[[str, str], None]:
    """A `say` writing to the run's log: ci-prep's progress, as bin/ci-prep wrote it to its stderr."""
    def say(tag: str, text: str) -> None:
        print(text if tag == "echo" else f"[{tag}] {text}", file=f, flush=True)
    return say


class Worker:
    """The queue's worker: `run` takes requests one at a time under the slot's flock, in priority order, and answers each; `kick` starts
    a worker unless one is alive.

    `cfg`: the paths and the `Tuning`; `queue`, `worktrees`: the queue's files and the git side; `environ`: the environment the runs get;
    `no_verify`, `release_off`: the flag file and the folder of flags (operating/NO_VERIFY, operating/RELEASE_OFF/<name>); `log(msg)`: the
    queue's log line; `clock()`: an aware datetime (the kick's log line); `sleep(s)`: waits while a ci-fast yields to a targeted run;
    `kick_hook`: starts a worker (default: a transient systemd unit, else a detached process); `take_lock(max_wait_s, path)`, `run(cmd, cwd,
    env, out, timeout, pass_fds=, kill_grace_s=)`: the test Postgres lock and the profiled make (default: `_verify_run`'s, looked up at
    each call)."""

    def __init__(self, cfg: Config, queue: VerifyQueue, worktrees: Worktrees, *, environ: dict, no_verify: Path, release_off: Path,
                 log: Callable[[str], None], clock: Callable[[], datetime], sleep: Callable[[float], None],
                 kick_hook: Callable[[], None] | None = None, take_lock: Callable | None = None, run: Callable | None = None):
        self._cfg, self._q, self._wt, self._environ = cfg, queue, worktrees, environ
        self._no_verify, self._release_off = no_verify, release_off
        self._log, self._clock, self._sleep, self._kick_hook = log, clock, sleep, kick_hook
        self._take_lock, self._run = take_lock, run

    def kick(self) -> None:
        (self._kick_hook or self._kick_worker)()

    def _kick_worker(self) -> None:
        """Start a worker unless one is alive. Races are harmless: the flock lets one win. The worker runs as a
        transient service of the user manager (guildery-verify-worker-<kicker pid>), whoever kicks it (bin/tick
        and the console through `verify kick`, a session's request): its environment is the Guildery's, never
        its kicker's: the drop-in core/ops/systemd/guildery-.service.d (PATH with the machine's Node, CI_CORES),
        GUILDERY_HOME (which Guildery) and guildery.conf's exports (its caches off /: TMPDIR, UV_CACHE_DIR,
        YARN_CACHE_FOLDER…), the unit sourcing it before it execs the worker. The session that asked for the run
        may end long before its make ci, and bin/lib/reap.py, at that session's end, spares what runs in a unit
        of its own. Its output goes to runtime/logs/verify.log. systemd-run failing starts nothing (said in
        verify.log): bin/tick kicks again within the minute. No systemd-run at all (macOS): the worker detached
        in a session of its own, with its kicker's environment. NO_VERIFY: none started (it would take nothing);
        the console kicks one when the Director turns the Répétitions back on."""
        cfg = self._cfg
        if self._q.worker_pid() or self._no_verify.exists():
            return
        out_path = cfg.logs / "verify.log"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        worker = [sys.executable, str(cfg.home / "bin/verify"), "worker"]
        with open(out_path, "a") as out:
            if not shutil.which("systemd-run"):
                subprocess.Popen(worker, stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
                return
            try:   # returns once the unit is started, without waiting for it
                rc = subprocess.run(["systemd-run", "--user", "--quiet", "--collect",
                                     f"--unit=guildery-verify-worker-{os.getpid()}",
                                     f"--setenv=GUILDERY_HOME={cfg.state}",
                                     "-p", f"StandardOutput=append:{out_path}", "-p", f"StandardError=append:{out_path}",
                                     "bash", "-c", '. "$0" >/dev/null; exec "$@"', str(cfg.home / "guildery.conf"), *worker],
                                    stdin=subprocess.DEVNULL, stdout=out, stderr=out, timeout=60).returncode
            except subprocess.TimeoutExpired:
                rc = "timed out"
            if rc:
                out.write(f"{self._clock().astimezone().isoformat(timespec='seconds')} [verify] kick: systemd-run started no "
                          f"worker ({rc}); bin/tick kicks again within the minute\n")

    def _dequeue(self) -> dict | None:
        """The next request in priority() order (the console's and `verify status`'s): the ones put in
        front, a release's make ci, a deps lot's, an auto lot's, then ci-fast. A request of a release en pause
        (_paused_release) stays in the queue."""
        return self._q.take_next(self._paused_release)

    def _paused_release(self, req: dict) -> str | None:
        """The name of a request's release when it is en pause (operating/RELEASE_OFF/<name>), else None (see `paused_version`)."""
        v = paused_version(req)
        return v if v and (self._release_off / v).is_file() else None

    def _yield_to_targeted(self, req: dict) -> bool:
        """Before a ci-fast: hold it back while a targeted run waits for the Postgres lock (a live pid's marker in
        runtime/verify/waiting/) or let it go less than targeted_grace_s ago (targeted_recent), yield_max_s
        at most per request, summed in req["yielded_s"]. A request of a higher priority (priority() lower)
        queued meanwhile goes first: a make ci, or one put in front; the request returns to the queue under its
        own id (False). A ci-fast put in front yields to none queued after it but one put in front after it.
        Nothing running is ever cut."""
        t, q = self._cfg.tuning, self._q
        t0, before = time.monotonic(), req.get("yielded_s", 0)
        held = lambda: before + round(time.monotonic() - t0)   # noqa: E731
        mine = priority(req)
        while held() < t.yield_max_s and (q.targeted_waiting() or q.targeted_recent(t.targeted_grace_s)):
            with q.locked():
                if any(priority(r) < mine for r in q.waiting()):
                    req["yielded_s"] = held()
                    q.put_back(req)
                    self._log(f"{req['id']}: back in the queue after {req['yielded_s']} s held back: a request of a higher priority goes first")
                    return False
            self._sleep(t.poll_s)
        req["yielded_s"] = held()
        return True

    @staticmethod
    def _save_check_logs(wt: Path, since: float, dst: Path) -> str | None:
        """A series run's per-check logs (logs/ci/*.log and failures.md written since it started) in one file,
        `==> logs/ci/<name> <==` before each: the next run of the series rewrites them in the worktree, and the
        brief reads each run's (vitest's `Errors`)."""
        d = wt / "logs/ci"
        parts = []
        for p in sorted(d.glob("*.log")) + [d / "failures.md"]:
            try:
                if p.stat().st_mtime >= since:
                    parts.append(f"==> logs/ci/{p.name} <==\n{p.read_text(errors='replace')}")
            except OSError:
                continue
        if not parts:
            return None
        dst.write_text("\n".join(parts))
        return str(dst)

    def _run_one(self, req: dict) -> None:
        """Run one request and answer it. current.json is released on every way out: an exception becomes an
        `error` answer and the worker goes on with the queue."""
        try:
            self._run_request(req)
        except Exception as e:
            self._log(f"{req.get('id')}: worker error: {e!r}")
            if not self._q.answered(req.get("id")):
                try:
                    self._q.answer({**req, "status": "error", "source": "run", "duration_s": 0,
                                    "finished_at": self._q.now_iso(), "failures_tail": None, "ledger": None,
                                    "reason": f"worker error: {e!r}: request again"})
                except Exception as e2:
                    self._log(f"{req.get('id')}: cannot write its error answer: {e2!r}")
        finally:
            self._q.clear_current()

    def _run_request(self, req: dict) -> None:
        t = self._cfg.tuning
        wt, sha = Path(req["worktree"]), req["sha"]
        if req["mode"] == "fast":
            if not self._yield_to_targeted(req):
                return
            if req["yielded_s"]:   # held back: the run starts now, the wait includes it
                req["started_at"] = self._q.now_iso()
                self._q.set_current(req)
        started = req["started_at"]
        full = req["mode"] == "full"
        res = {**{k: req[k] for k in ("id", "pr", "branch", "worktree", "sha", "mode", "requester", "requested_at")},
               "started_at": started, "source": "run",
               "wait_s": int((datetime.fromisoformat(started) - datetime.fromisoformat(req["requested_at"])).total_seconds()),
               "duration_s": 0, "ledger": None, "failures_tail": None, **({"repeat": req["repeat"]} if req.get("repeat") else {}),
               **{k: req[k] for k in FULL_KINDS if req.get(k)},
               **({"yielded_s": req["yielded_s"]} if "yielded_s" in req else {})}

        def done(status: str, **kw) -> None:
            res.update(status=status, finished_at=self._q.now_iso(), **kw)
            self._q.answer(res)
            self._q.clear_current()
            self._log(f"{req['id']}: {status} ({res['duration_s']} s, waited {res['wait_s']} s)")

        if req["mode"] not in ("fast", "full") or (full and not any(req.get(k) for k in FULL_KINDS)):
            return done("refused", reason=_vq.FULL_ONLY)
        if not wt.is_dir() or self._wt.head_of(wt) != sha:
            return done("stale", reason=f"{wt} is no longer at {sha[:8]}: request again")
        if self._wt.is_dirty(wt):
            return done("refused", reason=f"{wt} is dirty: commit or stash, then request again")
        if full:   # a PR merged or a push while this waited: the run would not be the branch's head
            branch = req["branch"]
            if req.get("release"):
                prs = self._wt.open_prs_onto(branch)
                if prs is None:
                    return done("error", reason=f"cannot list the PRs open onto {branch} (gh): request again")
                if prs:
                    return done("refused", reason=f"PR open onto {branch}: {', '.join(f'#{n}' for n in prs)}; request again once none is")
            if self._wt.origin_head(wt, branch) != sha:
                return done("stale", reason=f"origin/{branch} is no longer at {sha[:8]}: request again on its head")
        elif not req.get("repeat"):   # a series run is run even on a green commit: it exists to count runs
            green, note = self._wt.ledger_green(wt, sha)   # went green while this waited (another run, the Director)
            if green:
                return done("green", source="ledger", wait_s=res["wait_s"], ledger=_vq.ledger_path(wt, sha), ledger_note=note)

        free = (t.root_free_gib or _vq.root_free_gib)()   # `error`, never `red`: no test said anything, so no fix round opens on it
        if free < t.min_free_gib:
            return done("error", reason=f"disque : / {free:.1f} Gio libres (< {t.min_free_gib:g}): run not started, "
                                        "a purge is the Director's call; request again once there is room")

        t0, since = time.monotonic(), time.time()
        out = self._q.logs_dir / f"{req['id']}.log"
        # Same wrapper the builder brief prescribes: the test Postgres is shared with agents' targeted runs.
        env = {**self._environ, "NODE_OPTIONS": "--max-old-space-size=8192"}
        with open(out, "w") as f:
            if full:   # the queue's worktree may be new, without node_modules (backend deps: `uv run` syncs)
                prep = self._wt.prep(wt, _to_file(f))
                if prep["failed"]:   # make ci not started: no ledger, so no red round opens on it
                    return done("error", reason=f"préparation : {prep['failed']}"
                                                + (f" — {prep['detail']}" if prep.get("detail") else ""),
                                prep=prep["prep"], duration_s=round(time.monotonic() - t0), output_log=str(out))
                f.flush()
            # The lock first, then make under run_timeout_s: make and its children inherit the lock's fd
            # (pass_fds) and hold it as under flock(1), a make that outlives the worker included.
            t1 = time.monotonic()
            lock = (self._take_lock or _vq.take_pg_lock)(t.lock_wait_max_s, t.pg_lock or None)
            extra = {"lock_wait_s": round(time.monotonic() - t1), "output_log": str(out),
                     **({"prep": prep["prep"]} if full else {})}
            if lock is None:   # `error`, never `red`: no test said anything
                return done("error", reason=f"verrou Postgres non pris en {t.lock_wait_max_s:g} s : make n'a pas démarré, redemander",
                            duration_s=round(time.monotonic() - t0), **extra)
            try:
                rc, profile = (self._run or _vq.run_profiled)(["make", "ci" if full else "ci-fast"], wt, env, f,
                                               t.run_timeout_s[req["mode"]], pass_fds=[lock.fileno()], kill_grace_s=t.kill_grace_s)
            finally:
                lock.close()
        extra.update(duration_s=round(time.monotonic() - t0), profile=profile)
        if req.get("repeat") or full:
            extra["checks_log"] = self._save_check_logs(wt, since, self._q.logs_dir / f"{req['id']}.checks.log")
        if rc is None:
            return done("error", reason=f"timed out after {t.run_timeout_s[req['mode']]} s", **extra)
        extra.update(exit_code=rc, ledger=_vq.ledger_path(wt, sha, req["mode"]))
        if full:
            led = self._wt.fresh_ledger(wt, sha, since)
            if rc == 0 and led and led.get("result") == "green" and led.get("dirty") == "false":
                return done("green", **extra, **(self._wt.commit_ledger(req) if req.get("release") else {}))
            if rc != 0 and led and led.get("result") == "red":
                return done("red", failures_tail=_vq.tail_of(wt / "logs/ci/failures.md") or _vq.tail_of(out), **extra)
            # Out of space, no database mid-run: no test said red, so no fix round opens on it.
            return done("error", reason=f"make ci exited {rc} without a clean-tree ledger of this run saying "
                                        f"{'green' if rc == 0 else 'red'}: not a test failure, see output_log", **extra)
        if rc == 0:
            done("green", **extra)
        else:
            done("red", failures_tail=_vq.tail_of(wt / "logs/ci/failures.md") or _vq.tail_of(out), **extra)

    def run(self) -> None:
        """Drain the queue under the slot's flock: any number of starts is harmless (a worker running drains it). None taken while
        operating/NO_VERIFY exists (the run in the slot finishes), nor a request of a release en pause."""
        self._q.ensure_dirs(self._cfg.logs)
        while True:
            with self._q.slot() as held:
                if not held:
                    return   # a worker is running; it drains the queue
                ran = False
                self._q.recover_dead_run()
                # NO_VERIFY read before each request: the run in the slot is never cut, the next waits.
                while not self._no_verify.exists() and (req := self._dequeue()):
                    self._run_one(req)
                    ran = True
            if self._no_verify.exists():
                if ran and self._q.has_files():
                    self._log("operating/NO_VERIFY: Répétitions à l'arrêt, the queue waits")
                return
            # A request enqueued while we held the slot saw a live worker and left it to us; a release en pause's waits.
            if not [r for r in self._q.waiting() if not self._paused_release(r)]:
                return
