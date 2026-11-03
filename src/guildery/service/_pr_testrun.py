"""_pr_testrun: `TargetedRuns`, the targeted test runs of `PullRequests.run_tests` (private helper): the run itself (the
command run behind the test Postgres lock when it is heavy, cut past its hold, signals relayed) and its record for the Labo.
Which commands are heavy is the domain's rule (guildery.domain.testrun). Takes the `Github` and `Git` ports, the `Config`
(runtime, tuning), the environment the command gets and where progress goes; reads nothing of `PullRequests`. The lock and the
runtime files are the verification queue's (`_verify_queue`)."""
from __future__ import annotations

import fcntl
import os
import shlex
import signal
import subprocess
import tempfile
import threading
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Callable

from guildery.domain import testrun as rules
from guildery.repository.git import Git, GitError
from guildery.repository.github import Github, GithubError
from guildery.service import _verify_queue as _vq
from guildery.service._pr_config import Config


_CMD_CHARS = 200
_NODE_HEAP = "--max-old-space-size=8192"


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


class TargetedRuns:
    """A targeted run, its Postgres lock and its record. One verb: `run`."""

    def __init__(self, config: Config, *, github: Github, git: Callable[[Path | str], Git], environ: Mapping[str, str] | None = None,
                 say: Callable[[str, str], None] | None = None, conf_error: str = ""):
        """`environ`: the environment the command gets; `say(tag, text)`: where progress goes (default: nowhere);
        `conf_error`: why guildery.conf could not be read (the run is then not recorded, and says so)."""
        self._cfg, self._github, self._git_for = config, github, git
        self._environ, self._conf_error = dict(environ or {}), conf_error
        self._say = say or (lambda tag, text: None)

    def run(self, argv: list[str], *, cwd: Path | str | None = None) -> int:
        """Run a targeted command in `cwd` (default: the current directory), its output shown as it comes,
        and record it for the Labo (runtime/verify/results/<ns>-targeted-<sha8>.json: mode targeted, requester,
        branch, sha, PR (best effort), command, exit_code, wait_s, duration_s, profile, the tail when red).
        Returns the command's exit code (128+N if a signal N killed it, 124 when it held the Postgres lock past
        `hold_max_s` and was cut, 127/126 not found/not executable: nothing recorded then). A command running
        pytest or the whole vitest suite first takes the shared test Postgres lock (and a large Node heap);
        while it waits it leaves runtime/verify/waiting/<pid>, and once it lets go it touches
        targeted.last: the queue's worker holds a ci-fast back meanwhile (see yield_to_targeted).
        Recording never changes the exit code: a failure to record is only a warning (tag testrun)."""
        cwd = Path(cwd) if cwd else Path.cwd()
        cfg, t = self._cfg, self._cfg.tuning
        git = self._git_for(cwd)

        def head(*args: str) -> str:
            try:
                return git.read(*args)
            except GitError:
                return ""
        ctx = {"requested_at": _vq.now_iso(), "branch": head("rev-parse", "--abbrev-ref", "HEAD"), "sha": head("rev-parse", "HEAD")}
        recording = str(cfg.runtime) not in ("", ".")
        if self._conf_error:
            self._say("testrun", f"cannot read guildery.conf ({self._conf_error}): this run is not recorded")
        pr = _Lookup(self._github, ctx["branch"]) if cfg.repo and ctx["branch"] not in ("", "HEAD") else None
        big = rules.heavy(argv)
        env = dict(self._environ)
        if big and "--max-old-space-size" not in env.get("NODE_OPTIONS", ""):
            env["NODE_OPTIONS"] = f"{env.get('NODE_OPTIONS', '')} {_NODE_HEAP}".strip()
        pg_lock = t.pg_lock or _vq.PG_LOCK
        ctx["locked"] = big and pg_lock not in " ".join(argv)   # a command naming the lock takes it itself
        fd, log = tempfile.mkstemp(prefix="testrun-", suffix=".log")
        os.close(fd)
        run = {"status": "error", "reason": None, "exit_code": None, "profile": None, "wait_s": 0, "duration_s": 0, "started_at": None}
        try:
            code = self._execute(argv, env, ctx["locked"], cwd, cfg.runtime if recording else None, log, run, pg_lock)
            if recording and not run.get("skip"):
                try:
                    self._record(argv, cwd, ctx, run, log, pr)
                except Exception as e:   # the record never changes the run's outcome
                    self._say("testrun", f"cannot record this run: {e!r}")
            return code
        finally:
            Path(log).unlink(missing_ok=True)

    def _execute(self, argv: list[str], env: dict, take: bool, cwd: Path, runtime: Path | None, log: str, run: dict,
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
                lock_fd = self._take_lock(_vq.waiting_dir(runtime) if runtime else None, pg_lock)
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

    def _take_lock(self, waiting: Path | None, pg_lock: str):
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

    def _record(self, argv: list[str], cwd: Path, ctx: dict, run: dict, log: str, pr: "_Lookup | None") -> None:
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
