"""pull_requests: the life of a product PR, from its size box to its merge and its verification.

One service for what bin/pr-size, bin/auto-merge, bin/release-merge, bin/verify, bin/testrun and
bin/ci-prep each carried on their own (the scripts are thin launchers now, through
`guildery.api.cli`). Six verbs:

    size(pr)                the PR's real size, as a box for its body (and the body updated)
    merge(pr, into=...)     decide, then squash-merge into an auto lot or a release: every rule is
                            listed when one fails
    verify(kind, key)       ask the single-slot queue for a ci-fast of a PR, or the make ci of a
                            release, a deps lot or an auto lot; prep: bin/ci-prep on a worktree
    work(task)              the queue's own jobs: the worker, its kick, import-full, auto-scan
    status()                the queue's depth, the run in the slot, the waits
    run_tests(argv)         a targeted test run, recorded for the Labo (bin/testrun)

Ports it is given: the `Github` and `Git` ports, the `StateStore` (events) and a `Config` read from
`Settings`. A refusal that stops a command is a `Refused`; the caller (api.cli) turns results and
refusals into messages and exit codes. The mechanics of running `make`, taking the test Postgres lock
and starting the worker as a systemd unit are host effects with no second adapter: they stay in
`guildery.service._verify_queue` (the queue's state and its runs) and in this module, as subprocess
calls; so do the git writes `Git` deliberately has no verb for (heal, ledger commit).
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from guildery.domain import release_model as RM
from guildery.domain import verdict as VD
from guildery.repository.git import Git, GitError
from guildery.repository.github import Github, GithubError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service import _verify_queue as _vq


class Refused(Exception):
    """A command that stops with a reason (a dirty worktree, a bad version, a missing PR...)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Tuning:
    """The queue's timings and thresholds (the values bin/verify, bin/testrun and bin/ci-prep always had);
    a test gives smaller ones."""
    run_timeout_s: dict = field(default_factory=lambda: {"fast": 3600, "full": 7200})   # the make alone, from the Postgres lock on
    lock_wait_max_s: float = 7200      # the wait for the test Postgres lock before a make, at most
    poll_s: float = 3
    yield_max_s: float = 300           # a ci-fast held back for a targeted run, at most
    targeted_grace_s: float = 60       # ...and this long after one let the lock go
    kick_every_s: float = 30
    hold_max_s: float = 600            # the longest a targeted run holds the Postgres lock
    kill_grace_s: float = 5
    min_free_gib: float = 8            # free on / for a run to start
    keep_days: int = 30                # import-full does not bring back a ledger older than bin/compact keeps
    auto_full_retry_min: int = 60      # auto-scan: a lot's make ci not verified on a head is asked again after this
    pg_lock: str = ""                  # the test Postgres lock file; "" = _verify_queue.PG_LOCK


@dataclass(frozen=True)
class Config:
    """The paths, names and limits the service works with; `Config.read` takes them from guildery.conf.

    home: the Guildery's checkout the scripts sit in (events, bin/, guildery.conf); state: GUILDERY_HOME
    (the flag files operating/NO_VERIFY, operating/RELEASE_OFF/<v>)."""
    home: Path
    state: Path
    inklyne: Path
    repo: str
    release_branch: str
    runtime: Path
    logs: Path
    inbox: Path
    outbox: Path
    auto_paths: tuple[str, ...]
    max_app_loc: int
    max_total_loc: int
    max_files: int
    catalogue: Path        # operating/routines.json (the Director's objectives)
    routine_runs: Path     # memory/log/routines.jsonl (one line per auto run)
    tuning: Tuning = field(default_factory=Tuning)

    @classmethod
    def read(cls, settings: Settings, home: Path | str) -> "Config":
        home = Path(home)
        get = settings.get
        instance = home / "instance" if (home / "instance/instance.conf").exists() else home
        return cls(
            home=home, state=Path(get("GUILDERY_HOME") or home), inklyne=Path(get("INKLYNE_DIR")),
            repo=get("INKLYNE_REPO"), release_branch=get("RELEASE_BRANCH"),
            runtime=Path(get("RUNTIME")), logs=Path(get("LOGS")), inbox=Path(get("INBOX")), outbox=Path(get("OUTBOX")),
            auto_paths=tuple(get("AUTO_PATHS").split()),
            max_app_loc=int(settings.number("PR_MAX_APP_LOC", 0)), max_total_loc=int(settings.number("PR_MAX_TOTAL_LOC", 0)),
            max_files=int(settings.number("PR_MAX_FILES", 0)),
            catalogue=instance / "operating/routines.json", routine_runs=home / "memory/log/routines.jsonl")


# ---- results -------------------------------------------------------------------------

@dataclass(frozen=True)
class Verification:
    """What `verify` answers. `queued`: the receipt of a request left in the queue ({id, status: queued, depth,
    sha, result} or, for a series, {ids, status, repeat, depth, sha, results}); `answers`: the final answers
    (the queue's result files; one per run of a series; a ledger answer when inklyne already had the commit
    green; for kind prep the summary {prep, failed, detail}). Both empty never happens."""
    kind: str
    queued: dict | None = None
    answers: tuple[dict, ...] = ()

    @property
    def exit_code(self) -> int:
        """0 green · 1 red · 3 not verified (a prep: 0 ready, 1 a step failed); a queued request is 0."""
        if self.kind == "prep":
            return 1 if self.answers[0]["failed"] else 0
        if not self.answers:
            return 0
        statuses = [a["status"] for a in self.answers]
        if len(statuses) > 1 or (self.queued or {}).get("repeat"):
            return 1 if "red" in statuses else 0 if all(x == "green" for x in statuses) else 3
        return {"green": 0, "red": 1}.get(statuses[0], 3)


@dataclass(frozen=True)
class SizeReport:
    """`box`: the markdown box; `measured`: {rows, app, total, files}; `updated`: the PR's body was rewritten."""
    box: str
    measured: dict
    updated: bool = False


@dataclass(frozen=True)
class MergeResult:
    """status: merged | holds (--check: every rule holds) | refused (the PR stays open, `reasons` says why) |
    error (a read or the merge failed: `error`). `base`: the PR's base; `sha`: what was merged (the squash
    commit, else the head)."""
    status: str
    pr: int
    base: str | None = None
    reasons: tuple[str, ...] = ()
    sha: str = ""
    head: str = ""
    error: str = ""


# ---- the service ---------------------------------------------------------------------

class PullRequests:
    """Public verbs: size, merge, verify, work, status, run_tests."""

    def __init__(self, config: Config, *, github: Github, git: Callable[[Path | str], Git], store: StateStore,
                 clock: Callable[[], datetime] | None = None, environ: Mapping[str, str] | None = None,
                 cache_env: Mapping[str, str] | None = None, shell: Callable | None = None,
                 say: Callable[[str, str], None] | None = None, conf_error: str = "",
                 loc_tools: tuple[Callable, Callable] | None = None):
        """`environ`: the environment the runs get (default: none); `cache_env`: what guildery.conf exports on top
        of it for the queue's own runs (caches off /); `conf_error`: why guildery.conf could not be read; `shell`:
        runs a command (argv, cwd, env, timeout) -> (exit code, output), TimeoutError when it ran too long
        (default: subprocess); `say(tag, text)`: where progress goes (tags verify, ci-prep, echo, testrun:
        the caller formats them; default: nowhere)."""
        self._cfg, self._github, self._git_for, self._store = config, github, git, store
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._environ, self._cache_env, self._conf_error = dict(environ or {}), dict(cache_env or {}), conf_error
        self._shell = shell or _run_shell
        self._say = say or (lambda tag, text: None)
        self._loc_tools = loc_tools   # (classify, comment_counter) of inklyne's scripts/loc-history, loaded on first use

    @classmethod
    def open(cls, home: Path | str, environ: dict | None = None, say: Callable[[str, str], None] | None = None,
             lenient: bool = False) -> "PullRequests":
        """The service on the real adapters: guildery.conf of `home`, the `gh` CLI, git, the home's files.
        `lenient`: a guildery.conf that cannot be read (ValueError, OSError) gives a service with empty paths,
        for run_tests, which then runs the command without recording it."""
        from guildery.repository.github import GhCli
        env = dict(os.environ if environ is None else environ)
        try:
            settings = Settings.load(home, env)
            cfg = Config.read(settings, home)
        except (ValueError, OSError) as e:
            if not lenient:
                raise
            blank = Path("")
            cfg = Config(home=Path(home), state=Path(home), inklyne=blank, repo="", release_branch="", runtime=blank, logs=blank,
                         inbox=blank, outbox=blank, auto_paths=(), max_app_loc=0, max_total_loc=0, max_files=0,
                         catalogue=blank, routine_runs=blank)
            return cls(cfg, github=GhCli(""), git=Git, store=StateStore(cfg.home), environ=env, say=say, conf_error=str(e))
        return cls(cfg, github=GhCli(cfg.repo), git=Git, store=StateStore(cfg.home), environ=env, cache_env=settings.cache_env(),
                   say=say)

    # ------------------------------------------------------------------ size

    def size(self, pr: int | str | None = None, *, update: bool = False, base: str | None = None,
             repo: Path | str | None = None) -> SizeReport:
        """How much product code PR `pr` really adds (inklyne's own categories and comment detection,
        caps from PR_MAX_*), as a box. `update`: upsert the box into the PR's body, under its TL;DR.
        `pr` None: the checkout `repo`'s HEAD against origin/<base> (default RELEASE_BRANCH), for a builder
        checking before pushing. GitError when git fails."""
        if pr is None:
            git = self._git_for(repo or Path.cwd())
            base_branch = base or self._cfg.release_branch
            git.fetch(base_branch)
            merge_base = git.read("merge-base", f"origin/{base_branch}", "HEAD")
            m = self._measure(git, merge_base, "HEAD")
            return SizeReport(self._box(m), m)
        info = self._github.pr(pr, "baseRefName,headRefOid,body")
        git = self._git_for(self._cfg.inklyne)
        git.fetch(info["baseRefName"], f"pull/{pr}/head")
        merge_base = git.read("merge-base", f"origin/{info['baseRefName']}", info["headRefOid"])
        m = self._measure(git, merge_base, info["headRefOid"])
        block = self._box(m)
        done = False
        if update:
            new = _upsert(info["body"] or "", block)
            if new != info["body"]:
                self._github.edit_body(int(pr), new)
                done = True
        return SizeReport(block, m, done)

    # ------------------------------------------------------------------ verify

    def verify(self, kind: str, key: str, *, wait: bool = False, repeat: int | None = None) -> Verification:
        """Ask for a verification. kind prep: bin/ci-prep on the worktree `key` (a path): disk, yarn, the test
        Postgres, Playwright's browsers, :3100 free; the summary is the answer. Refused (an exception) when
        `key` is no inklyne worktree."""
        if kind == "prep":
            return Verification("prep", answers=(self._prep(Path(key).resolve(), self._say),))
        raise ValueError(f"verify {kind!r}: prep")

    def _prep(self, wt: Path, say: Callable[[str, str], None]) -> dict:
        if not (wt / "frontend/package.json").is_file() or not (wt / "scripts/ci.sh").is_file():
            raise Refused(f"{wt} is not an inklyne worktree")
        return _Prep(wt, {**self._environ, **self._cache_env}, self._shell, say, self._cfg.tuning.min_free_gib).run()

    # ------------------------------------------------------------------ run_tests

    def run_tests(self, argv: list[str], *, cwd: Path | str | None = None) -> int:
        """Run a targeted test command in `cwd` (default: the current directory), its output shown as it comes,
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
        big = _heavy(argv)
        env = dict(self._environ)
        if big and "--max-old-space-size" not in env.get("NODE_OPTIONS", ""):
            env["NODE_OPTIONS"] = f"{env.get('NODE_OPTIONS', '')} {_NODE_HEAP}".strip()
        pg_lock = t.pg_lock or _vq.PG_LOCK
        ctx["locked"] = big and pg_lock not in " ".join(argv)   # a command naming the lock takes it itself
        fd, log = tempfile.mkstemp(prefix="testrun-", suffix=".log")
        os.close(fd)
        run = {"status": "error", "reason": None, "exit_code": None, "profile": None, "wait_s": 0, "duration_s": 0, "started_at": None}
        try:
            code = self._targeted_run(argv, env, ctx["locked"], cwd, cfg.runtime if recording else None, log, run, pg_lock)
            if recording and not run.get("skip"):
                try:
                    self._record_targeted(argv, cwd, ctx, run, log, pr)
                except Exception as e:   # the record never changes the run's outcome
                    self._say("testrun", f"cannot record this run: {e!r}")
            return code
        finally:
            Path(log).unlink(missing_ok=True)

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
            "failures_tail": _tail_of(Path(log)) if run["status"] != "green" else None})

    # ------------------------------------------------------------------ merge

    def merge(self, pr: int | str, *, into: str, check: bool = False) -> MergeResult:
        """Squash-merge PR `pr` when every mechanical rule holds; every broken rule is listed otherwise.
        into="auto": an auto/<date> lot (norms/L5-quality.md § Branches auto/<date>): base, paths, protected
        paths, size, a green ci-fast, the Guildery review. into="release": a release/<x.y.z> branch after the
        Director's approve (his latest approve stands: guildery.domain.verdict.may_merge, Security's latest
        verdict not a blocker, a green ci-fast). `check`: decide only, write nothing. The head the rules read
        is the one merged (GitHub refuses the merge if it moved)."""
        if into not in ("auto", "release"):
            raise ValueError(f"merge into {into!r}: auto or release")
        return (self._merge_release if into == "release" else self._merge_auto)(int(pr), check)

    def _merge_release(self, pr: int, check: bool) -> MergeResult:
        base = None

        def report(line: str, reasons: list[str]) -> None:
            if not check:
                self._log("release-merge.log", line)
                self._store.log("release.merge.refused", pr=pr, base=base, reasons=reasons)

        try:
            view = self._github.pr(pr, "number,state,isDraft,mergeable,baseRefName,headRefOid")
            base, sha = view.get("baseRefName"), view.get("headRefOid") or ""
        except (RuntimeError, ValueError) as e:
            report(f"error #{pr} → {base}: {e}", [f"error: {e}"])
            return MergeResult("error", pr, base, error=str(e))
        why = self._release_refusals(pr, view, self._verdicts(pr), self._security(pr), bool(sha) and self._ci_green(pr, sha))
        if why:
            line = f"refused #{pr} → {base}: " + "; ".join(why)
            report(line, why)
            return MergeResult("refused", pr, base, tuple(why), head=sha)
        if check:
            return MergeResult("holds", pr, base, head=sha)
        if not RM.release_of_branch(base or ""):   # _release_refusals refused it already: never reach gh pr merge without it
            return MergeResult("error", pr, base, head=sha)
        try:
            self._github.merge(pr, sha=sha)
        except RuntimeError as e:
            self._log("release-merge.log", f"error #{pr} → {base}: merge failed: {e}")
            self._store.log("release.merge.refused", pr=pr, base=base, reasons=[f"merge failed: {e}"])
            return MergeResult("error", pr, base, error=str(e), head=sha)
        try:   # the squash commit on the release branch; the head's sha if GitHub doesn't say yet
            merged = (self._github.pr(pr, "mergeCommit").get("mergeCommit") or {}).get("oid") or sha
        except RuntimeError:
            merged = sha
        self._log("release-merge.log", f"merged #{pr} → {base} ({merged[:8]}, head {sha[:8]})")
        self._store.log("release.merge.ok", pr=pr, base=base, sha=merged, head=sha)
        return MergeResult("merged", pr, base, sha=merged, head=sha)

    def _merge_auto(self, pr: int, check: bool) -> MergeResult:
        cfg = self._cfg
        try:
            view = self._github.pr(pr, "number,state,isDraft,baseRefName,headRefName,headRefOid,changedFiles,commits,comments,body,closingIssuesReferences")
            files = self._github.api(f"repos/{cfg.repo}/pulls/{pr}/files", paginate=True)
        except (RuntimeError, ValueError) as e:
            return MergeResult("error", pr, error=str(e))
        why = self._auto_refusals(pr, view, files)
        base = view.get("baseRefName")
        if why:
            if not check:
                self._log("auto-merge.log", f"refused #{pr} → {base}: " + "; ".join(why))
            return MergeResult("refused", pr, base, tuple(why), head=view.get("headRefOid") or "")
        if check:
            return MergeResult("holds", pr, base, head=view.get("headRefOid") or "")
        if not _AUTO_BASE.fullmatch(base or ""):   # _auto_refusals refused it already: never reach gh pr merge without it
            return MergeResult("error", pr, base)
        head = view["headRefOid"]
        try:
            self._github.merge(pr, sha=head)
        except RuntimeError as e:
            self._log("auto-merge.log", f"merge failed #{pr} → {base}: {e}")
            return MergeResult("error", pr, base, error=str(e), head=head)
        self._log("auto-merge.log", f"merged #{pr} → {base} ({head[:8]})")
        return MergeResult("merged", pr, base, sha=head, head=head)

    def _auto_refusals(self, pr: int, view: dict, files: list[dict]) -> list[str]:
        """Every rule the PR breaks; empty = it may be merged."""
        cfg, why = self._cfg, []
        base = view.get("baseRefName") or ""
        if not _AUTO_BASE.fullmatch(base):
            why.append(f"base {base or '?'} is not auto/<YYYY-MM-DD>[-<n>] (main is the Director's; release/* merges follow his approve)")
        if view.get("state") != "OPEN":
            why.append(f"PR is {str(view.get('state')).lower()}")
        if view.get("isDraft"):
            why.append("PR is a draft")

        paths = sorted({p for f in files for p in (f.get("filename"), f.get("previous_filename")) if p})
        if len(files) != view.get("changedFiles", len(files)):
            why.append(f"diff incomplete ({len(files)} of {view.get('changedFiles')} files read)")
        if not files:
            why.append("empty diff")
        entries, scope = _allowed(cfg.catalogue, cfg.routine_runs, pr, _linked_issues(view), list(cfg.auto_paths))
        outside = [p for p in paths if not _under(p, entries)]
        if outside:
            why.append(f"{len(outside)} file(s) outside {scope}: {', '.join(outside[:5])}")
        protected = [p for p in paths if PROTECTED.search(p)]
        if protected:
            why.append(f"protected path (L5): {', '.join(protected[:5])}")

        added = sum(int(f.get("additions") or 0) for f in files)
        if len(files) > cfg.max_files:
            why.append(f"{len(files)} files > {cfg.max_files}")
        if added > cfg.max_total_loc:
            why.append(f"{added} added lines > {cfg.max_total_loc}")

        sha = view.get("headRefOid") or ""
        if not sha or not self._ci_green(pr, sha):
            why.append(f"no green ci-fast on {sha[:8] or '?'} (bin/verify request {pr})")

        commits = view.get("commits") or []
        last_commit = _ts(commits[-1]["committedDate"]) if commits else None
        v = VD.read_verdict(view.get("comments"))
        if not v.posted:
            why.append("no Guildery review")
        else:
            if last_commit is not None and _ts(v.at) < last_commit:
                why.append("Guildery review older than the last commit")
            # « blocked by base » is not ready either (bin/verify's reading; the stricter of the two copies).
            if v.state != "ready":
                why.append("Guildery review verdict is not « ready for Director »")
            if v.blockers:
                why.append(f"Guildery review names {v.blockers} blocker line(s)")
        return why

    def _release_refusals(self, pr: int, view: dict, said: list[dict], sec: list[dict], ci: bool) -> list[str]:
        """Every rule the PR breaks; empty = it may be merged. `said`: his verdicts; `sec`: Security's;
        `ci`: a green ci-fast on the head."""
        why: list[str] = []
        base = view.get("baseRefName") or ""
        sha = view.get("headRefOid") or ""
        if not RM.release_of_branch(base):
            why.append(f"base {base or '?'} is not release/<x.y.z> nor release/<nature>-<word> "
                       "(main is the Director's, auto/* is bin/auto-merge's)")
        if view.get("state") != "OPEN":
            why.append(f"PR is {str(view.get('state')).lower()}")
        if view.get("isDraft"):
            why.append("PR is a draft")
        if view.get("mergeable") == "CONFLICTING":
            why.append(f"conflicts with {base or '?'} (rebase it)")
        if not sha or not ci:
            why.append(f"no green ci-fast on {sha[:8] or '?'} (bin/verify request {pr})")
        if sec and sec[-1]["verdict"] == "blocker":
            b = sec[-1]
            why.append(f"Sécurité : bloquant de {_iso(b['at'])} sur #{pr} @{b['sha']} toujours ouvert "
                       f"(tête {sha[:8] or '?'}) : son OK dans une réponse plus récente le lève")
        return why + VD.merge_refusals(said, pr=pr)

    def _verdicts(self, pr: int) -> list[dict]:
        """His verdicts on the PR (console /api/pr), oldest first: {verdict, at, file, body}; `at` from
        the message (its mtime without one)."""
        inbox, out = self._cfg.inbox, []
        for f in [*inbox.glob("*.md"), *inbox.glob("to-*/*.md"), *(inbox / "processed").glob("*.md")]:
            text = self._store.read(f)
            if f"\npr: {pr}\n" not in text:
                continue
            meta, body = StateStore.frontmatter(text)
            if meta.get("pr") != str(pr) or not meta.get("verdict"):
                continue
            try:
                at = _ts(meta["at"])
            except (KeyError, ValueError):
                try:
                    at = f.stat().st_mtime
                except OSError:
                    continue
            out.append({"verdict": meta["verdict"], "at": at, "file": f.name, "body": body})
        return sorted(out, key=lambda v: v["at"])

    def _security(self, pr: int) -> list[dict]:
        """Security's verdicts on the PR, oldest first: {verdict, sha, at, file}, one per
        `security-<pr>: ok|blocker <sha8>` header line of its answers; `at` is the answer's mtime."""
        key, out, outbox = f"security-{pr}", [], self._cfg.outbox
        for f in [*outbox.glob("*.md"), *(outbox / "sent").glob("*.md")]:
            try:
                at = f.stat().st_mtime
            except OSError:
                continue
            text = self._store.read(f)
            if f"\n{key}:" not in text:
                continue
            meta, _ = StateStore.frontmatter(text)
            words = meta.get(key, "").split()
            if meta.get("from") != "security" or not words or words[0] not in ("ok", "blocker"):
                continue
            out.append({"verdict": words[0], "sha": words[1][:8] if len(words) > 1 else "?", "at": at, "file": f.name})
        return sorted(out, key=lambda v: v["at"])

    def _ci_green(self, pr: int, sha: str) -> bool:
        """A green `make ci-fast` of `pr` on exactly `sha` in the verification queue's results."""
        for f in (self._cfg.runtime / "verify" / "results").glob(f"*-pr{pr}-{sha[:8]}.json"):
            r = self._store.read(f)
            if isinstance(r, dict) and r.get("pr") == pr and r.get("sha") == sha and r.get("mode") == "fast" and r.get("status") == "green":
                return True
        return False

    def _log(self, name: str, line: str) -> None:
        logs = self._cfg.logs
        logs.mkdir(parents=True, exist_ok=True)
        with open(logs / name, "a") as f:
            f.write(f"{self._clock().astimezone().isoformat(timespec='seconds')} {line}\n")

    def _tools(self) -> tuple[Callable, Callable]:
        if self._loc_tools is None:
            sys.path.insert(0, str(self._cfg.inklyne / "scripts" / "loc-history"))
            from collect_loc_history import classify   # inklyne's own, so the numbers match its report
            from pr_metrics import _comment_counter
            self._loc_tools = (classify, _comment_counter)
        return self._loc_tools

    def _measure(self, git: Git, base: str, head: str) -> dict:
        classify, _ = self._tools()
        rows = {k: [0, 0] for k in ("backend", "frontend", "mcp", "app_other", "tests", "docs", "tooling")}
        files = 0
        for line in git.read("diff", "--numstat", "--no-renames", base, head).splitlines():
            a, d, path = line.split("\t", 2)
            cat = classify(path)
            if cat == "lockfiles":
                continue
            files += 1
            if a == "-":  # binary
                continue
            a, d = int(a), int(d)
            if cat in _APP:
                removed, added = _changed_numbers(git, base, head, path)
                code_a = self._code_lines(_show(git, head, path), path, added)
                code_d = self._code_lines(_show(git, base, path), path, removed)
                rows[_APP[cat]][0] += code_a
                rows[_APP[cat]][1] += code_d
                rows["app_other"][0] += a - code_a
                rows["app_other"][1] += d - code_d
            else:
                key = "tests" if cat in _TESTS else "docs" if cat == "docs" else "tooling"
                rows[key][0] += a
                rows[key][1] += d
        app = [sum(rows[k][i] for k in _APP.values()) for i in (0, 1)]
        total = [sum(r[i] for r in rows.values()) for i in (0, 1)]
        return {"rows": rows, "app": app, "total": total, "files": files}

    def _code_lines(self, text: str, path: str, numbers: set[int]) -> int:
        """How many of these line numbers are code: non-blank and not a comment."""
        lines = text.splitlines()
        counter = self._tools()[1](path)
        comments = counter(text)[1] if counter else set()
        return sum(1 for n in numbers if n <= len(lines) and lines[n - 1].strip() and n not in comments)

    def _box(self, m: dict) -> str:
        cfg = self._cfg
        over = []
        if m["app"][0] > cfg.max_app_loc:
            over.append(f"app code +{m['app'][0]} > {cfg.max_app_loc}")
        if m["total"][0] > cfg.max_total_loc:
            over.append(f"total +{m['total'][0]} > {cfg.max_total_loc}")
        if m["files"] > cfg.max_files:
            over.append(f"{m['files']} files > {cfg.max_files}")
        r = m["rows"]
        table = [
            ("App code — backend", r["backend"]), ("App code — frontend", r["frontend"]), ("App code — MCP", r["mcp"]),
            ("App files — comments, blank lines", r["app_other"]), ("Tests", r["tests"]), ("Docs", r["docs"]),
            ("Tooling (scripts, config, CI)", r["tooling"]),
        ]
        lines = [_BEGIN, "> [!WARNING]" if over else "> [!NOTE]",
                 f"> **App code: +{m['app'][0]} / −{m['app'][1]} lines** — product code only, without tests, docs, "
                 f"tooling, comments or blank lines (cap {cfg.max_app_loc}).", ">",
                 "> | | added | removed |", "> |---|---:|---:|"]
        lines += [f"> | {name} | {a} | {d} |" for name, (a, d) in table if a or d]
        lines.append(f"> | **Whole diff** ({m['files']} files, lockfiles excluded) | **{m['total'][0]}** | **{m['total'][1]}** |")
        if over:
            lines += [">", f"> ⚠ Over the review cap ({', '.join(over)}). Split it, or cut tests down to what "
                           "the acceptance criteria need (norms/L5-quality.md)."]
        lines.append(_END)
        return "\n".join(lines)


_AUTO_BASE = re.compile(r"auto/\d{4}-\d{2}-\d{2}(-\d+)?")
# L5 « Protected paths »: auth, billing, migrations, infra, AI prompts. Matched anywhere in the path,
# case-insensitive; `author` is not auth. The one definition: bin/lib/auto_scope (the console's scope
# check) reads it from here.
PROTECTED = re.compile(r"auth(?!or)|billing|stripe|payment|subscription|migration|alembic"
                       r"|infra|terraform|docker|(^|/)\.github/|prompt", re.I)


def _under(path: str, entries: list[str]) -> bool:
    """`path` is one of the exact files or under one of the prefixes (`…/`)."""
    return any(path.startswith(p) if p.endswith("/") else path == p for p in entries)


def _objective(catalogue: Path, oid: str) -> dict | None:
    """The objective `oid` of operating/routines.json, None when unknown or the catalogue is unreadable."""
    try:
        cat = json.loads(catalogue.read_text()).get("routines")
    except (OSError, ValueError, AttributeError):
        return None
    return next((o for o in cat if isinstance(o, dict) and o.get("id") == oid), None) if isinstance(cat, list) else None


def _scope(o: dict) -> list[str]:
    """The objective's scope as the rules apply it: its string entries, the protected ones dropped
    (the console never saves one; a hand edit might)."""
    paths = o.get("paths")
    return [p for p in paths if isinstance(p, str) and p and not PROTECTED.search(p)] if isinstance(paths, list) else []


def _routine_of(runs: Path, pr: int, issues: list[int]) -> str | None:
    """The objective a PR serves, from memory/log/routines.jsonl: the latest line naming this PR, else the
    latest naming one of its issues; None when no line does."""
    by_pr = by_issue = None
    try:
        lines = runs.read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict) or not r.get("routine"):
            continue
        if r.get("pr") == pr:
            by_pr = str(r["routine"])
        elif r.get("issue") in issues:
            by_issue = str(r["routine"])
    return by_pr or by_issue


def _allowed(catalogue: Path, runs: Path, pr: int, issues: list[int], auto_paths: list[str]) -> tuple[list[str], str]:
    """The entries a PR's files must fall under (AUTO_PATHS + its objective's scope) and the words naming them
    in a refusal."""
    oid = _routine_of(runs, pr, issues)
    if oid is None:
        return auto_paths, f"AUTO_PATHS (no routines.jsonl line for #{pr} or its issues)"
    o = _objective(catalogue, oid)
    if o is None:
        return auto_paths, f"AUTO_PATHS (objective `{oid}` unknown to operating/routines.json)"
    s = _scope(o)
    if not s:
        return auto_paths, f"AUTO_PATHS (objective `{oid}` has no file scope)"
    return auto_paths + s, f"AUTO_PATHS + the scope of objective `{oid}` ({' '.join(s)})"


def _linked_issues(p: dict) -> list[int]:
    """Issues a PR works on. closingIssuesReferences is only filled for PRs onto the default branch, so also
    read `Closes #N` in the body and the issue number bin/build puts at the head of the branch name."""
    nums = {i["number"] for i in p.get("closingIssuesReferences") or []}
    nums |= {int(n) for n in re.findall(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|part of)\s+#(\d+)",
                                         p.get("body") or "")}
    if m := re.match(r"(\d{3,5})-", p.get("headRefName") or ""):
        nums.add(int(m.group(1)))
    return sorted(nums - {p.get("number")})


def _ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def _iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_GIB = 1024 ** 3
_BEGIN, _END = "<!-- guildery:size -->", "<!-- /guildery:size -->"
_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_APP = {"backend_app": "backend", "frontend_app": "frontend", "mcp_app": "mcp"}
_TESTS = {"backend_test", "frontend_test", "mcp_test"}
_TLDR = re.compile(r"^\s*(?:[>*_#\s]*)TL;?DR", re.I | re.M)


def _run_shell(cmd: list[str], cwd: Path, env: dict, timeout: float) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise TimeoutError(str(e)) from e
    return p.returncode, p.stdout + p.stderr


def _show(git: Git, rev: str, path: str) -> str:
    try:
        return git.read("show", f"{rev}:{path}", strip=False)
    except GitError:
        return ""   # a file the revision does not have


def _changed_numbers(git: Git, base: str, head: str, path: str) -> tuple[set[int], set[int]]:
    """(removed line numbers in base, added line numbers in head) for one file."""
    removed: set[int] = set()
    added: set[int] = set()
    for line in git.read("diff", "-U0", "--no-renames", base, head, "--", path).splitlines():
        m = _HUNK.match(line)
        if m:
            o, oc = int(m[1]), 1 if m[2] is None else int(m[2])
            n, nc = int(m[3]), 1 if m[4] is None else int(m[4])
            removed.update(range(o, o + oc))
            added.update(range(n, n + nc))
    return removed, added


def _upsert(body: str, block: str) -> str:
    """Body with the size box in place: TL;DR paragraph first (moved up if
    something else got above it), then the box, then the rest."""
    if _BEGIN in body and _END in body:
        start, end = body.index(_BEGIN), body.index(_END) + len(_END)
        body = body[:start].rstrip("\n") + ("\n\n" if body[:start].strip() else "") + body[end:].lstrip("\n")
    m = _TLDR.search(body)
    if not m:
        return block + "\n\n" + body
    para_end = body.find("\n\n", m.start())
    para_end = len(body) if para_end < 0 else para_end
    tldr = body[m.start():para_end].strip("\n")
    rest = (body[:m.start()].rstrip("\n") + "\n\n" + body[para_end:].lstrip("\n")).strip("\n")
    return tldr + "\n\n" + block + ("\n\n" + rest if rest else "") + "\n"


# ---- run_tests: which commands take the Postgres lock -------------------------------------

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


def _tail_of(p: Path, lines: int = 80, chars: int = 8000) -> str | None:
    try:
        text = "\n".join(p.read_text(errors="replace").splitlines()[-lines:])
    except OSError:
        return None
    return text[-chars:] or None


# ---- ci-prep: a worktree ready for make ci -----------------------------------------------

class _PrepFailed(Exception):
    pass


_CORRUPT_LINE = re.compile(r"^error .*(corrupt|Extracting tar content|[Ii]ntegrity|EINTEGRITY)")
_URL_PKG = re.compile(r"https?://\S+?/((?:@[^/\s]+/)?[^/\s@]+)/-/")
_QUOTED_PKG = re.compile(r'[Ii]ntegrity check failed for "((?:@[^/"]+/)?[^"@]+)')
_PORT = 3100
_PW_OVERRIDE = "/opt/pw-browsers/chromium"


class _Prep:
    """bin/ci-prep's steps, in order, stopping at the first failure: disque (MIN_FREE_GIB free on /, on the
    worktree's volume and on the cache's), yarn (install; a corrupt archive of the shared cache cleaned and
    retried once: réparé), postgres (the test database answers), playwright (the browsers it needs), port 3100
    (nothing listens). Nothing scripts/ci.sh does itself is redone here."""

    def __init__(self, wt: Path, env: dict, shell: Callable, say: Callable[[str, str], None], min_free_gib: float):
        self.wt, self.env, self.shell, self._say, self.min_free = wt, env, shell, say, min_free_gib

    def run(self) -> dict:
        steps = [("disque", self._disk), ("yarn", self._yarn), ("postgres", self._postgres),
                 ("playwright", self._playwright), (f"port {_PORT}", self._port)]
        prep: dict[str, str] = {}
        failed = detail = None
        for name, fn in steps:
            self.say(f"{name}…")
            try:
                prep[name] = fn()
            except _PrepFailed as e:
                prep[name], failed, detail = "échec", name, str(e)
                self.say(f"{name} : échec : {detail}")
                break
            self.say(f"{name} : {prep[name]}")
        return {"prep": prep, "failed": failed, "detail": detail}

    def say(self, msg: str) -> None:
        self._say("ci-prep", msg)

    def _sh(self, cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
        """Run, echo its output (the run's log), return (exit code, output)."""
        try:
            rc, text = self.shell(cmd, cwd, self.env, timeout)
        except TimeoutError:
            raise _PrepFailed(f"`{' '.join(cmd[:3])}` still running after {timeout} s")
        except OSError as e:
            raise _PrepFailed(f"`{cmd[0]}`: {e}")
        if text.strip():
            self._say("echo", text.rstrip())
        return rc, text

    def _disk(self) -> str:
        seen, low = set(), []
        for path in ("/", str(self.wt), self.env.get("GUILDERY_CACHE") or ""):
            if not path or not os.path.isdir(path):
                continue
            st = os.stat(path)
            if st.st_dev in seen:
                continue
            seen.add(st.st_dev)
            vfs = os.statvfs(path)
            free = vfs.f_bavail * vfs.f_frsize / _GIB
            self.say(f"disque : {path} {free:.1f} Gio libres")
            if free < self.min_free:
                low.append(f"{path} {free:.1f} Gio libres")
        if low:
            raise _PrepFailed(f"{', '.join(low)} (< {self.min_free:g} Gio) : la purge reste ta décision")
        return "ok"

    @staticmethod
    def _corrupt_packages(output: str) -> list[str]:
        pkgs = []
        for line in output.splitlines():
            if _CORRUPT_LINE.search(line) and (m := _URL_PKG.search(line) or _QUOTED_PKG.search(line)) and m[1] not in pkgs:
                pkgs.append(m[1])
        return pkgs

    def _yarn(self) -> str:
        fe = self.wt / "frontend"
        cache = self.env.get("YARN_CACHE_FOLDER")
        mutex = ["--mutex", f"file:{cache}/.mutex"] if cache else []
        # --ignore-engines as bin/stack: jsdoc-type-pratt-parser 9.2.1 wants node >=24.15, host 24.12; yarn 1 refuses it.
        install = ["yarn", "install", "--frozen-lockfile", "--ignore-engines", *mutex]
        rc, out = self._sh(install, fe, 1800)
        if rc == 0:
            return "ok"
        pkgs = self._corrupt_packages(out)
        if not pkgs:
            raise _PrepFailed(f"yarn install exited {rc}: {(out.strip().splitlines() or ['?'])[-1][:300]}")
        self.say(f"yarn : archive corrompue dans le cache ({', '.join(pkgs)}) : yarn cache clean, puis un nouvel essai")
        rc, out = self._sh(["yarn", "cache", "clean", *pkgs, *mutex], fe, 300)
        if rc:
            raise _PrepFailed(f"yarn cache clean {' '.join(pkgs)} exited {rc}")
        rc, out = self._sh(install, fe, 1800)
        if rc:
            raise _PrepFailed(f"yarn install exited {rc} after cleaning {', '.join(pkgs)}: "
                              f"{(out.strip().splitlines() or ['?'])[-1][:300]}")
        return "réparé"

    def _postgres(self) -> str:
        rc, out = self._sh(["bash", "scripts/ensure-db.sh"], self.wt, 180)
        if rc:
            raise _PrepFailed(f"scripts/ensure-db.sh exited {rc}: {(out.strip().splitlines() or ['?'])[-1][:300]}")
        return "ok"

    def _playwright(self) -> str:
        exe = self.env.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH") or (_PW_OVERRIDE if os.path.exists(_PW_OVERRIDE) else "")
        if exe:   # scripts/ci.sh points Playwright at it: nothing else is used
            if not os.path.exists(exe):
                raise _PrepFailed(f"PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH={exe} n'existe pas")
            return "ok"
        pw = self.wt / "frontend/node_modules/.bin/playwright"
        if not pw.exists():
            raise _PrepFailed(f"{pw} absent (yarn install incomplet ?)")
        rc, out = self._sh([str(pw), "install", "--dry-run", "chromium"], self.wt / "frontend", 120)
        places = sorted(set(re.findall(r"Install location:\s+(\S+)", out)))
        if rc or not places:
            raise _PrepFailed(f"`playwright install --dry-run chromium` exited {rc} without install locations")
        missing = [p for p in places if not os.path.exists(os.path.join(p, "INSTALLATION_COMPLETE"))]
        if missing:
            raise _PrepFailed(f"navigateurs absents : {', '.join(missing)} (`npx playwright install chromium` dans frontend/)")
        return "ok"

    def _port(self) -> str:
        """Read-only: a LISTEN socket (state 0A) on the port in /proc/net/tcp{,6}."""
        for table in ("/proc/net/tcp", "/proc/net/tcp6"):
            try:
                rows = Path(table).read_text().splitlines()[1:]
            except OSError:
                continue
            for row in rows:
                f = row.split()
                if len(f) > 3 and f[3] == "0A" and int(f[1].rsplit(":", 1)[1], 16) == _PORT:
                    raise _PrepFailed(f"un processus écoute déjà sur :{_PORT} (un autre make ci ? `ss -ltnp 'sport = :{_PORT}'`)")
        return "ok"
