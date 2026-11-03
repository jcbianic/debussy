"""_pr_testrun: the targeted test runs of `PullRequests.run_tests` (private helper): which commands take the test Postgres lock,
the run itself (cut past its hold, signals relayed), and its record for the Labo."""
from __future__ import annotations

import fcntl
import os
import re
import shlex
import signal
import subprocess
import threading
import time
from pathlib import Path

from guildery.repository.github import Github, GithubError
from guildery.service import _verify_queue as _vq


_CMD_CHARS = 200
_NODE_HEAP = "--max-old-space-size=8192"
_SHELL_OPS = {"&&", "||", ";", "|", "&"}
_VITEST_SCRIPTS = {"test", "test:coverage"}   # inklyne frontend/package.json: `vitest run …`
_PACKAGE_RUNNERS = {"yarn", "npm", "pnpm", "run"}
# An argument that picks test files: a path, or a file name (`Foo.spec.ts`, `bar.test.js`, `x.vue`).
_FILE_ARG = re.compile(r"/|\.(spec|test)\.|\.(m?[jt]sx?|vue)$")


class _Interrupted(Exception):
    def __init__(self, signum: int):
        super().__init__(signal.Signals(signum).name)
        self.signum = signum


class _Lookup:
    """The PR of a branch, asked of GitHub in a thread while the command runs: no added latency."""

    def __init__(self, github: Github, branch: str):
        self._found: int | None = None
        self._thread = threading.Thread(target=self._ask, args=(github, branch), daemon=True)
        self._thread.start()

    def _ask(self, github: Github, branch: str) -> None:
        try:
            n = github.pr(branch, "number").get("number")
            self._found = int(n) if n is not None else None
        except (GithubError, ValueError, AttributeError):
            self._found = None

    def number(self, wait_s: float) -> int | None:
        self._thread.join(wait_s)
        return self._found


def _words(argv: list[str]) -> list[str]:
    """The command's words; an argument holding a shell script (`bash -c '…'`) is split too."""
    out: list[str] = []
    for a in argv:
        if any(c.isspace() for c in a):
            try:
                out += shlex.split(a)
            except ValueError:
                out += a.split()
        else:
            out.append(a)
    return out


def _full_vitest(ws: list[str]) -> bool:
    """vitest (or the frontend's `test` script) with no argument naming test files."""
    for i, w in enumerate(ws):
        if not (os.path.basename(w) == "vitest" or (w in _VITEST_SCRIPTS and i and ws[i - 1] in _PACKAGE_RUNNERS)):
            continue
        args = []
        for a in ws[i + 1:]:
            if a in _SHELL_OPS:
                break
            args.append(a)
        if not any(not a.startswith("-") and _FILE_ARG.search(a) for a in args):
            return True
    return False


def _heavy(argv: list[str]) -> bool:
    """Needs the Postgres lock and the large Node heap: any pytest, the whole vitest suite."""
    ws = _words(argv)
    return any(re.search(r"\bpytest\b", w) for w in ws) or _full_vitest(ws)


class _TestRuns:
    """A targeted run, its Postgres lock and its record. A mixin of `PullRequests` (service/pull_requests.py): it reads the attributes its `__init__` sets."""

    def _targeted_run(self, argv: list[str], env: dict, take: bool, cwd: Path, runtime: Path | None, log: str, run: dict,
                      pg_lock: str) -> int:
        """Run the command (after the lock if `take`); fill `run`; return testrun's exit code. A run that
        went for the lock marks it let go (mark_targeted_done), whatever its end."""
        t = self._cfg.tuning

        def interrupt(signum, _frame):
            raise _Interrupted(signum)
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(sig, interrupt)
        lock_fd = tee = None
        try:
            t0 = time.monotonic()
            if take:
                lock_fd = self._take_targeted_lock(_vq.waiting_dir(runtime) if runtime else None, pg_lock)
            run["wait_s"], run["started_at"] = round(time.monotonic() - t0), _vq.now_iso()
            # tee -i: the output reaches the caller as it comes, whole even on Ctrl-C.
            tee = subprocess.Popen(["tee", "-i", log], stdin=subprocess.PIPE)
            t1 = time.monotonic()
            try:
                rc, run["profile"] = _vq.run_profiled(argv, str(cwd), env, tee.stdin, timeout=t.hold_max_s if take else None,
                                                      new_session=False, kill_grace_s=t.kill_grace_s)
            except FileNotFoundError:
                self._say("testrun", f"{argv[0]}: command not found")
                run["skip"] = True
                return 127
            except PermissionError:
                self._say("testrun", f"{argv[0]}: permission denied")
                run["skip"] = True
                return 126
            run["duration_s"], run["exit_code"] = round(time.monotonic() - t1), rc
            run["status"] = "green" if rc == 0 else "red"
            if rc is None:
                run["reason"] = f"verrou tenu plus de {t.hold_max_s:g} s, commande coupée : un testrun par run"
                self._say("testrun", run["reason"])
                return 124
            if rc < 0:
                run["reason"] = f"killed by {signal.Signals(-rc).name}"
                return 128 - rc
            return rc
        except _Interrupted as e:
            run["reason"] = f"testrun interrupted by {e}"
            return 128 + e.signum
        finally:
            for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
                signal.signal(sig, signal.SIG_IGN)   # clean up and record, whatever comes now
            if lock_fd:
                lock_fd.close()
            if take and runtime:
                try:
                    _vq.mark_targeted_done(runtime)
                except OSError as e:
                    self._say("testrun", f"cannot mark this run done ({e}): the queue won't hold its next ci-fast for a follow-up")
            if tee:
                try:
                    tee.stdin.close()
                    tee.wait(timeout=5)
                except OSError:
                    pass
                except subprocess.TimeoutExpired:
                    tee.kill()   # a process the command left behind still holds the pipe

    def _take_targeted_lock(self, waiting: Path | None, pg_lock: str):
        """The Postgres lock, held when this returns (its file object). Not free at once: the marker
        waiting/<pid> says so to the queue's worker until it is, whatever happens."""
        fd = open(pg_lock, "a")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except BlockingIOError:
            pass
        marker = None
        if waiting:
            try:
                waiting.mkdir(parents=True, exist_ok=True)
                marker = waiting / str(os.getpid())
                marker.write_text(_vq.now_iso() + "\n")
            except OSError as e:
                self._say("testrun", f"cannot leave the waiting marker ({e}): the queue won't hold its ci-fast for this run")
                marker = None
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
        except BaseException:
            fd.close()
            raise
        finally:
            if marker:
                marker.unlink(missing_ok=True)
        return fd

    def _record_targeted(self, argv: list[str], cwd: Path, ctx: dict, run: dict, log: str, pr: "_Lookup | None") -> None:
        number = pr.number(0 if run.get("reason") else 10) if pr else None
        sha = ctx["sha"]
        rid = f"{time.time_ns()}-targeted-{sha[:8] or 'nosha'}"
        results = _vq.vdir(self._cfg.runtime) / "results"
        results.mkdir(parents=True, exist_ok=True)
        _vq.write_json(results / f"{rid}.json", {
            "id": rid, "mode": "targeted", "source": "run", "status": run["status"], "reason": run["reason"],
            "requester": self._environ.get("GUILDERY_SESSION_ID") or "manual", "requested_at": ctx["requested_at"],
            "started_at": run["started_at"], "finished_at": _vq.now_iso(),
            "pr": number, "branch": ctx["branch"] or None, "sha": sha or None, "worktree": str(cwd),
            "command": shlex.join(argv)[:_CMD_CHARS], "locked": ctx["locked"], "exit_code": run["exit_code"],
            "wait_s": run["wait_s"], "duration_s": run["duration_s"], "profile": run["profile"],
            "failures_tail": _vq.tail_of(Path(log)) if run["status"] != "green" else None})
