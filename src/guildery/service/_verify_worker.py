"""_verify_worker: the verification queue's worker (Verifier's private helper): taking requests in priority order and running them in
the one slot, kicking a worker, importing the make ci ledgers, queueing the auto lots' make ci and prefetching a release PR's ci-fast."""
from __future__ import annotations

import fcntl
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from guildery.domain import release_model as RM, verdict as VD
from guildery.repository.git import GitError
from guildery.repository.github import GithubError
from guildery.service import _verify_queue as _vq
from guildery.service._pr_config import Refused


_AUTO_BRANCH = re.compile(r"auto/(\d{4}-\d{2}-\d{2}(?:-\d+)?)")


def _to_file(f) -> Callable[[str, str], None]:
    """A `say` writing to the run's log: ci-prep's progress, as bin/ci-prep wrote it to its stderr."""
    def say(tag: str, text: str) -> None:
        print(text if tag == "echo" else f"[{tag}] {text}", file=f, flush=True)
    return say


def _iso_ts(s) -> float:
    """An ISO 8601 time as epoch seconds; 0 when absent or unreadable (as old as can be)."""
    try:
        return datetime.fromisoformat(str(s)).timestamp()
    except ValueError:
        return 0.0


def _auto_due(pr: dict, results: list[dict], queued: list[dict], now: float, retry_min: int = 60) -> tuple[bool, str]:
    """Whether auto-scan asks for the make ci of an open PR auto/<lot> → main: (due, why). pr: gh's isDraft,
    mergeable and headRefOid, plus `lot` and `has_main` (origin/main is an ancestor of its head); results: the
    queue's answers; queued: the requests waiting and the one running; now: epoch seconds."""
    lot, head = pr["lot"], pr["headRefOid"]
    if pr.get("isDraft"):
        return False, "draft"
    if pr.get("mergeable") == "CONFLICTING":
        return False, "conflicts with main"
    if not pr.get("has_main"):
        return False, "behind origin/main: the tick's sync rebases it first"
    if any(r.get("auto") == lot and r.get("sha") == head for r in queued):
        return False, f"its make ci on {head[:8]} is queued or running"
    mine = [r for r in results if r.get("auto") == lot and r.get("sha") == head]
    if done := next((r for r in mine if r.get("status") in ("green", "red")), None):
        return False, f"{done['status']} on {head[:8]} ({done.get('id')})"   # a red is an issue, never a retry
    last = max((_iso_ts(r.get("finished_at")) for r in mine if r.get("status") in ("refused", "error", "stale")), default=None)
    if last is not None and now - last < retry_min * 60:
        return False, f"not verified on {head[:8]} {int((now - last) // 60)} min ago: again after {retry_min} min"
    return True, f"no make ci on {head[:8]} yet" if last is None else f"again on {head[:8]} after {retry_min} min"


def _prefetch_due(pr: dict, results: list[dict], queued: list[dict]) -> tuple[bool, str]:
    """Whether prefetch may ask for the ci-fast of an open PR's head, before its review is read: (due, why).
    pr: gh's number, baseRefName, headRefOid, isDraft, mergeable, labels; results: the queue's answers; queued:
    the requests waiting and the one running."""
    n, head, base = pr["number"], pr.get("headRefOid") or "", pr.get("baseRefName") or ""
    if not RM.release_of_branch(base):
        return False, f"base {base or '?'} is not release/<v>"   # a stage waits for the PR under it
    if pr.get("isDraft"):
        return False, "draft"
    if "status:blocked" in {lab.get("name") for lab in pr.get("labels") or []}:
        return False, "status:blocked"
    if pr.get("mergeable") == "CONFLICTING":
        return False, f"conflicts with {base}"
    if not head:
        return False, "no head"
    mine = lambda r: r.get("pr") == n and r.get("sha") == head and r.get("mode") == "fast"   # noqa: E731
    if any(mine(r) for r in queued):
        return False, f"a ci-fast on {head[:8]} is queued or running"
    if done := next((r for r in results if mine(r)), None):
        return False, f"ci-fast {done.get('status')} on {head[:8]} ({done.get('id')})"
    return True, f"no ci-fast on {head[:8]}"


def _review_ready(view: dict) -> tuple[bool, str]:
    """Whether the PR's latest Guildery review (bin/pr-review's, or the one bin/sweep carried over a rebase)
    says ready for Director and is newer than its last commit: (ready, why). view: gh's comments and commits."""
    v = VD.read_verdict(view.get("comments"))
    if not v.posted:
        return False, "no Guildery review"
    commits = view.get("commits") or []
    if commits and _iso_ts(v.at) < _iso_ts(commits[-1].get("committedDate")):
        return False, "commits since its latest Guildery review"
    if v.state != "ready":
        return False, "latest Guildery review is not « ready for Director »"
    return True, "review carried over a rebase" if re.search(r"Guildery review \(reconduite\)", v.body, re.I) else "review ready"


class _Worker:
    """The queue's own jobs: the kick, the worker and what it runs, import-full, the auto-scan and the prefetch. A mixin of
    `Verifier` (service/verification.py): it reads the attributes `Verifier.__init__` sets and the helpers of `_Prepare`."""

    def _kick(self) -> None:
        (self._kick_hook or self._kick_worker)()

    def _kick_worker(self) -> None:
        """Start a worker unless one is alive. Races are harmless: the flock lets one win. The worker runs as a
        transient service of the user manager (guildery-verify-worker-<kicker pid>), whoever kicks it (bin/tick
        and the console through `verify kick`, a session's request): its environment is the Guildery's, never
        its kicker's: the drop-in ops/systemd/guildery-.service.d (PATH with the machine's Node, CI_CORES),
        GUILDERY_HOME (which Guildery) and guildery.conf's exports (its caches off /: TMPDIR, UV_CACHE_DIR,
        YARN_CACHE_FOLDER…), the unit sourcing it before it execs the worker. The session that asked for the run
        may end long before its make ci, and bin/lib/reap.py, at that session's end, spares what runs in a unit
        of its own. Its output goes to runtime/logs/verify.log. systemd-run failing starts nothing (said in
        verify.log): bin/tick kicks again within the minute. No systemd-run at all (macOS): the worker detached
        in a session of its own, with its kicker's environment. NO_VERIFY: none started (it would take nothing);
        the console kicks one when the Director turns the Répétitions back on."""
        cfg = self._cfg
        if _vq.worker_pid(cfg.runtime) or self._no_verify().exists():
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
        """The next request in _vq.priority() order (the console's and `verify status`'s): the ones put in
        front, a release's make ci, a deps lot's, an auto lot's, then ci-fast. A request of a release en pause
        (_paused_release) stays in the queue."""
        with self._store.lock(self._qlock):
            reqs = []
            for f in self._queue.glob("*.json"):
                req = _vq.read_json(f)
                if req is None:   # unreadable: drop, never wedge the queue
                    self._log(f"dropping unreadable {f.name}")
                    f.unlink(missing_ok=True)
                    continue
                if not self._paused_release(req):
                    reqs.append((_vq.priority(req), f, req))
            if not reqs:
                return None
            _, f, req = min(reqs, key=lambda x: x[0])
            req["started_at"] = _vq.now_iso()
            _vq.write_json(self._current, req)   # current.json exists before the queue file goes: dedup never sees a gap
            f.unlink()
            return req

    def _paused_release(self, req: dict) -> str | None:
        """The version of a request's release when it is en pause (operating/RELEASE_OFF/<v>), else None: a
        release's make ci (release), a lot's (auto-<d>, deps-<m>), a prefetch onto release/<v> (base)."""
        v = str(req.get("release") or (f"auto-{req['auto']}" if req.get("auto") else f"deps-{req['deps']}" if req.get("deps") else ""))
        if not v and RM.release_of_branch(base := str(req.get("base") or "")):
            v = base.removeprefix("release/")
        return v if re.fullmatch(r"[\w.-]{1,40}", v) and (self._release_off() / v).is_file() else None

    def _yield_to_targeted(self, req: dict) -> bool:
        """Before a ci-fast: hold it back while a targeted run waits for the Postgres lock (a live pid's marker in
        runtime/verify/waiting/) or let it go less than targeted_grace_s ago (_vq.targeted_recent), yield_max_s
        at most per request, summed in req["yielded_s"]. A request of a higher priority (_vq.priority() lower)
        queued meanwhile goes first: a make ci, or one put in front; the request returns to the queue under its
        own id (False). A ci-fast put in front yields to none queued after it but one put in front after it.
        Nothing running is ever cut."""
        t, rt = self._cfg.tuning, self._cfg.runtime
        t0, before = time.monotonic(), req.get("yielded_s", 0)
        held = lambda: before + round(time.monotonic() - t0)   # noqa: E731
        mine = _vq.priority(req)
        while held() < t.yield_max_s and (_vq.targeted_waiting(rt) or _vq.targeted_recent(rt, t.targeted_grace_s)):
            with self._store.lock(self._qlock):
                if any(_vq.priority(r) < mine for r in _vq.queued(rt)):
                    req["yielded_s"] = held()
                    _vq.write_json(self._queue / f"{req['id']}.json", {k: v for k, v in req.items() if k != "started_at"})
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
            if not (self._results / f"{req.get('id')}.json").exists():
                try:
                    _vq.write_json(self._results / f"{req['id']}.json", {**req, "status": "error", "source": "run", "duration_s": 0,
                                   "finished_at": _vq.now_iso(), "failures_tail": None, "ledger": None,
                                   "reason": f"worker error: {e!r}: request again"})
                except Exception as e2:
                    self._log(f"{req.get('id')}: cannot write its error answer: {e2!r}")
        finally:
            self._current.unlink(missing_ok=True)

    def _run_request(self, req: dict) -> None:
        t = self._cfg.tuning
        wt, sha = Path(req["worktree"]), req["sha"]
        if req["mode"] == "fast":
            if not self._yield_to_targeted(req):
                return
            if req["yielded_s"]:   # held back: the run starts now, the wait includes it
                req["started_at"] = _vq.now_iso()
                _vq.write_json(self._current, req)
        started = req["started_at"]
        full = req["mode"] == "full"
        res = {**{k: req[k] for k in ("id", "pr", "branch", "worktree", "sha", "mode", "requester", "requested_at")},
               "started_at": started, "source": "run",
               "wait_s": int((datetime.fromisoformat(started) - datetime.fromisoformat(req["requested_at"])).total_seconds()),
               "duration_s": 0, "ledger": None, "failures_tail": None, **({"repeat": req["repeat"]} if req.get("repeat") else {}),
               **{k: req[k] for k in _vq.FULL_KINDS if req.get(k)},
               **({"yielded_s": req["yielded_s"]} if "yielded_s" in req else {})}

        def done(status: str, **kw) -> None:
            res.update(status=status, finished_at=_vq.now_iso(), **kw)
            _vq.write_json(self._results / f"{req['id']}.json", res)
            self._current.unlink(missing_ok=True)
            self._log(f"{req['id']}: {status} ({res['duration_s']} s, waited {res['wait_s']} s)")

        if req["mode"] not in ("fast", "full") or (full and not any(req.get(k) for k in _vq.FULL_KINDS)):
            return done("refused", reason=_vq.FULL_ONLY)
        if not wt.is_dir() or self._out(wt, "rev-parse", "HEAD") != sha:
            return done("stale", reason=f"{wt} is no longer at {sha[:8]}: request again")
        if self._is_dirty(wt):
            return done("refused", reason=f"{wt} is dirty: commit or stash, then request again")
        if full:   # a PR merged or a push while this waited: the run would not be the branch's head
            branch = req["branch"]
            if req.get("release"):
                prs = self._open_prs_onto(branch)
                if prs is None:
                    return done("error", reason=f"cannot list the PRs open onto {branch} (gh): request again")
                if prs:
                    return done("refused", reason=f"PR open onto {branch}: {', '.join(f'#{n}' for n in prs)}; request again once none is")
            if self._origin_head(wt, branch) != sha:
                return done("stale", reason=f"origin/{branch} is no longer at {sha[:8]}: request again on its head")
        elif not req.get("repeat"):   # a series run is run even on a green commit: it exists to count runs
            green, note = self._ledger_green(wt, sha)   # went green while this waited (another run, the Director)
            if green:
                return done("green", source="ledger", wait_s=res["wait_s"], ledger=_vq.ledger_path(wt, sha), ledger_note=note)

        free = (t.root_free_gib or _vq.root_free_gib)()   # `error`, never `red`: no test said anything, so no fix round opens on it
        if free < t.min_free_gib:
            return done("error", reason=f"disque : / {free:.1f} Gio libres (< {t.min_free_gib:g}): run not started, "
                                        "a purge is the Director's call; request again once there is room")

        t0, since = time.monotonic(), time.time()
        out = self._runlogs / f"{req['id']}.log"
        # Same wrapper the builder brief prescribes: the test Postgres is shared with agents' targeted runs.
        env = {**self._environ, "NODE_OPTIONS": "--max-old-space-size=8192"}
        with open(out, "w") as f:
            if full:   # the queue's worktree may be new, without node_modules (backend deps: `uv run` syncs)
                prep = self._prep(wt, _to_file(f))
                if prep["failed"]:   # make ci not started: no ledger, so no red round opens on it
                    return done("error", reason=f"préparation : {prep['failed']}"
                                                + (f" — {prep['detail']}" if prep.get("detail") else ""),
                                prep=prep["prep"], duration_s=round(time.monotonic() - t0), output_log=str(out))
                f.flush()
            # The lock first, then make under run_timeout_s: make and its children inherit the lock's fd
            # (pass_fds) and hold it as under flock(1), a make that outlives the worker included.
            t1 = time.monotonic()
            lock = _vq.take_pg_lock(t.lock_wait_max_s, t.pg_lock or None)
            extra = {"lock_wait_s": round(time.monotonic() - t1), "output_log": str(out),
                     **({"prep": prep["prep"]} if full else {})}
            if lock is None:   # `error`, never `red`: no test said anything
                return done("error", reason=f"verrou Postgres non pris en {t.lock_wait_max_s:g} s : make n'a pas démarré, redemander",
                            duration_s=round(time.monotonic() - t0), **extra)
            try:
                rc, profile = _vq.run_profiled(["make", "ci" if full else "ci-fast"], wt, env, f,
                                               t.run_timeout_s[req["mode"]], pass_fds=[lock.fileno()], kill_grace_s=t.kill_grace_s)
            finally:
                lock.close()
        extra.update(duration_s=round(time.monotonic() - t0), profile=profile)
        if req.get("repeat") or full:
            extra["checks_log"] = self._save_check_logs(wt, since, self._runlogs / f"{req['id']}.checks.log")
        if rc is None:
            return done("error", reason=f"timed out after {t.run_timeout_s[req['mode']]} s", **extra)
        extra.update(exit_code=rc, ledger=_vq.ledger_path(wt, sha, req["mode"]))
        if full:
            led = self._fresh_ledger(wt, sha, since)
            if rc == 0 and led and led.get("result") == "green" and led.get("dirty") == "false":
                return done("green", **extra, **(self._commit_ledger(req) if req.get("release") else {}))
            if rc != 0 and led and led.get("result") == "red":
                return done("red", failures_tail=_vq.tail_of(wt / "logs/ci/failures.md") or _vq.tail_of(out), **extra)
            # Out of space, no database mid-run: no test said red, so no fix round opens on it.
            return done("error", reason=f"make ci exited {rc} without a clean-tree ledger of this run saying "
                                        f"{'green' if rc == 0 else 'red'}: not a test failure, see output_log", **extra)
        if rc == 0:
            done("green", **extra)
        else:
            done("red", failures_tail=_vq.tail_of(wt / "logs/ci/failures.md") or _vq.tail_of(out), **extra)

    def _recover_dead_run(self) -> None:
        """current.json left behind while we hold the slot = the previous worker died mid-run."""
        dead = _vq.read_json(self._current)
        if not dead:
            return
        if not (self._results / f"{dead['id']}.json").exists():
            _vq.write_json(self._results / f"{dead['id']}.json", {**dead, "status": "error", "source": "run", "duration_s": 0,
                           "finished_at": _vq.now_iso(), "failures_tail": None, "ledger": None,
                           "reason": "the worker died during this run: request again"})
        self._current.unlink(missing_ok=True)

    def _worker(self) -> None:
        self._ensure_dirs()
        while True:
            fd = open(self._slot, "a+")
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return   # a worker is running; it drains the queue
            ran = False
            try:
                fd.seek(0), fd.truncate(), fd.write(str(os.getpid())), fd.flush()
                self._recover_dead_run()
                # NO_VERIFY read before each request: the run in the slot is never cut, the next waits.
                while not self._no_verify().exists() and (req := self._dequeue()):
                    self._run_one(req)
                    ran = True
                fd.seek(0), fd.truncate()
            finally:
                fd.close()   # releases the slot
            if self._no_verify().exists():
                if ran and list(self._queue.glob("*.json")):
                    self._log("operating/NO_VERIFY: Répétitions à l'arrêt, the queue waits")
                return
            # A request enqueued while we held the slot saw a live worker and left it to us; a release en pause's waits.
            if not [r for r in _vq.queued(self._cfg.runtime) if not self._paused_release(r)]:
                return

    def _import_full(self) -> None:
        """Copy each new make ci ledger (logs/ci/runs/<sha>.full in any worktree of inklyne) into
        results/full-<sha>-<date>.json, so the Labo lists the Director's runs and they outlive the worktree. Its
        file's mtime is the run's end: the Labo's order, the purge's age."""
        self._results.mkdir(parents=True, exist_ok=True)
        wts = [Path(line[9:]) for line in self._out(self._cfg.inklyne, "worktree", "list", "--porcelain").splitlines()
               if line.startswith("worktree ")]
        oldest = time.time() - self._cfg.tuning.keep_days * 86400
        for wt in wts:
            for f in sorted((wt / "logs/ci/runs").glob("*.full")):
                led = _vq.read_ledger(str(f))
                try:
                    end = datetime.fromisoformat(led["date"].replace("Z", "+00:00"))
                except (TypeError, KeyError, ValueError):
                    self._log(f"import-full: {f}: no readable date, skipped")
                    continue
                sha = led.get("commit") or f.stem
                dst = self._results / f"full-{sha}-{end.strftime('%Y%m%dT%H%M%SZ')}.json"
                if end.timestamp() < oldest or dst.exists():
                    continue
                dur = int(led["duration"]) if str(led.get("duration", "")).isdigit() else None
                res = {"id": dst.stem, "mode": "full", "source": "ledger", "requester": "director",
                       "status": led.get("result") if led.get("result") in ("green", "red") else "error",
                       "pr": None, "branch": led.get("branch"), "worktree": str(wt), "sha": sha,
                       "requested_at": None,
                       "started_at": datetime.fromtimestamp(end.timestamp() - dur).astimezone().isoformat(timespec="seconds") if dur is not None else None,
                       "finished_at": end.astimezone().isoformat(timespec="seconds"), "wait_s": None, "duration_s": dur,
                       "dirty": led.get("dirty") == "true", "ledger": None, "ledger_copy_of": str(f),
                       "failed": [{"check": c, "seconds": x["seconds"]} for c, x in led["checks"].items() if x["state"] == "FAIL"],
                       "facts": led["facts"], "failures_tail": None,
                       "reason": "worktree dirty during the run: it does not describe the commit alone" if led.get("dirty") == "true" else None}
                _vq.write_json(dst, res)
                os.utime(dst, (end.timestamp(), end.timestamp()))
                self._log(f"import-full: {sha[:8]} {res['status']} ({led.get('branch')}, {end.isoformat()}) from {f}")

    def _scan_auto_lots(self) -> int:
        """Queue the make ci _auto_due() asks for, each PR auto/<lot> → main (label auto) open. A refusal at
        queue time becomes a `refused` result of that head."""
        inklyne = self._cfg.inklyne
        try:
            rows = self._github.prs(base="main", label="auto", limit=50, fields="number,headRefName,headRefOid,isDraft,mergeable")
        except GithubError as e:
            self._log(f"auto-scan: cannot list the auto PRs to main (gh): {e}")
            return 1
        prs = [pr | {"lot": m[1]} for pr in rows if (m := _AUTO_BRANCH.fullmatch(pr.get("headRefName") or ""))]
        if not prs:
            return 0
        try:
            self._git_for(inklyne).fetch("+refs/heads/main:refs/remotes/origin/main", "+refs/heads/auto/*:refs/remotes/origin/auto/*")
        except GitError as e:
            self._log(f"auto-scan: cannot fetch main and auto/* from origin: {(e.stderr or str(e)).strip()[:300]}")
            return 1
        results = [r for x in self._results.glob("*-auto-*.json") if isinstance(r := _vq.read_json(x), dict)]
        queued = [r for r in _vq.queued(self._cfg.runtime) + [_vq.read_json(self._current)] if isinstance(r, dict)]
        asked = False
        for pr in prs:
            pr["has_main"] = self._ok(inklyne, "merge-base", "--is-ancestor", "refs/remotes/origin/main", pr["headRefOid"])
            due, why = _auto_due(pr, results, queued, self._clock().timestamp(), self._cfg.tuning.auto_full_retry_min)
            if not due:
                continue
            lot, head = pr["lot"], pr["headRefOid"]
            self._log(f"auto-scan: #{pr['number']} auto/{lot}: {why}")
            try:
                self._queue_full("auto", lot, self._prepare_auto, requester="auto-scan")
                asked = True
            except Refused as e:
                branch, name = self._auto_paths(lot)
                rid, at = f"{time.time_ns()}-auto-{lot}-{head[:8]}", _vq.now_iso()
                _vq.write_json(self._results / f"{rid}.json", {
                    "id": rid, "pr": None, "auto": lot, "branch": branch, "worktree": str(self._worktree_of(name)), "sha": head, "mode": "full",
                    "requester": "auto-scan", "requested_at": at, "started_at": None, "finished_at": at, "status": "refused",
                    "source": "run", "wait_s": None, "duration_s": 0, "ledger": None, "failures_tail": None, "reason": e.reason})
        if asked:
            self._kick()
        return 0

    def _lane_busy(self) -> str | None:
        """Why the lane is not idle for a prefetch, None when it is: operating/NO_VERIFY, a request waiting or
        running, a live worker."""
        if self._no_verify().exists():
            return "operating/NO_VERIFY"
        if _vq.queued(self._cfg.runtime) or _vq.read_json(self._current):
            return "a request waits or runs"
        if _vq.worker_pid(self._cfg.runtime):
            return "a worker is alive"
        return None

    def _gh_read(self, read, *args, **kw):
        """A Github read's answer, None when GitHub fails (said in verify.log)."""
        try:
            return read(*args, **kw)
        except GithubError as e:
            self._log(f"prefetch: {e}")
            return None

    def _prefetch(self) -> int:
        """The lane idle (_lane_busy), the ci-fast of one open PR onto release/<v> (_prefetch_due), its worktree
        clean at the PR's head and its latest Guildery review ready (_review_ready), lowest number first, queued
        without waiting (_queue_fast: answered from the ledger when it has the commit green) and the worker
        kicked. One PR per pass; each request an event verify.prefetch."""
        if self._lane_busy():
            return 0
        prs = self._gh_read(self._github.prs, fields="number,baseRefName,headRefName,headRefOid,isDraft,mergeable,labels")
        if prs is None:
            return 1
        queued = [r for r in _vq.queued(self._cfg.runtime) + [_vq.read_json(self._current)] if isinstance(r, dict)]
        for pr in sorted(prs, key=lambda p: p["number"]):
            n, head = pr["number"], pr.get("headRefOid") or ""
            results = [r for x in self._results.glob(f"*-pr{n}-{head[:8]}.json") if isinstance(r := _vq.read_json(x), dict)]
            if not _prefetch_due(pr, results, queued)[0]:
                continue
            if (self._release_off() / (pr.get("baseRefName") or "").removeprefix("release/")).is_file():
                continue   # its release en pause: nothing asked onto it
            branch = pr.get("headRefName") or ""
            wt = self._worktree_of(branch)
            if not branch or not wt.is_dir() or self._out(wt, "rev-parse", "HEAD") != head or self._is_dirty(wt):
                continue   # `request` would run another commit, or refuse
            view = self._gh_read(self._github.pr, n, "comments,commits")
            if not isinstance(view, dict):
                continue
            ready, why = _review_ready(view)
            if not ready:
                continue
            rid, res = self._queue_fast({"pr": n, "branch": branch, "worktree": str(wt), "sha": head, "mode": "fast", "base": pr["baseRefName"],
                                         "requester": "prefetch", "requested_at": _vq.now_iso()}, wt)
            self._log(f"prefetch: #{n} → {pr['baseRefName']} {head[:8]}: {why}, no ci-fast: "
                      + (f"green in the ledger ({rid})" if res else f"queued as {rid}"))
            self._store.log("verify.prefetch", pr=n, base=pr["baseRefName"], sha=head, id=rid, review=why,
                            answer="ledger" if res else "queued")
            if not res:
                self._kick()
            return 0
        return 0
