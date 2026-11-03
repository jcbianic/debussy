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
import shutil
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
    root_free_gib: Callable[[], float] | None = None   # free GiB on / (a test double); None: statvfs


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
    """Public verbs: size, merge, verify, work, status, run_tests, chantiers."""

    def __init__(self, config: Config, *, github: Github, git: Callable[[Path | str], Git], store: StateStore,
                 clock: Callable[[], datetime] | None = None, environ: Mapping[str, str] | None = None,
                 cache_env: Mapping[str, str] | None = None, shell: Callable | None = None,
                 say: Callable[[str, str], None] | None = None, conf_error: str = "",
                 sleep: Callable[[float], None] | None = None, kick: Callable[[], None] | None = None,
                 loc_tools: tuple[Callable, Callable] | None = None):
        """`environ`: the environment the runs get (default: none); `cache_env`: what guildery.conf exports on top
        of it for the queue's own runs (caches off /); `conf_error`: why guildery.conf could not be read; `shell`:
        runs a command (argv, cwd, env, timeout) -> (exit code, output), TimeoutError when it ran too long
        (default: subprocess); `sleep`: waits (default time.sleep); `kick`: starts a queue worker (default: a
        transient systemd unit, else a detached process); `say(tag, text)`: where progress goes (tags verify, ci-prep, echo, testrun:
        the caller formats them; default: nowhere)."""
        self._cfg, self._github, self._git_for, self._store = config, github, git, store
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._environ, self._cache_env, self._conf_error = dict(environ or {}), dict(cache_env or {}), conf_error
        self._shell = shell or _run_shell
        self._say = say or (lambda tag, text: None)
        self._sleep, self._kick_hook = sleep or time.sleep, kick   # kick: starts a worker (default: _kick_worker)
        v = _vq.vdir(config.runtime)
        self._queue, self._results, self._runlogs = v / "queue", v / "results", v / "logs"
        self._slot, self._qlock, self._current = v / "slot.lock", v / "queue.lock", v / "current.json"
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

    # ------------------------------------------------------------------ the chantiers' jobs

    def chantiers(self, settings: Settings | None = None, *, call: Callable[[list], int], out: Callable[[str], None],
                  err: Callable[[str], None], run: Callable[[list], "tuple[int, str]"] | None = None):
        """The jobs of bin/pr-review, bin/sweep and bin/build (service/_work.py): `.review(pr, spawn_opts)`, `.sweep()`,
        `.build(argv)`, each returning its exit code. `call(argv)`: runs a command with the caller's own stdout and stderr (a
        spawn, the grill gate) and gives its exit code; `run(argv)`: one whose words are kept (default: the service's shell);
        `out` / `err`: a line for the caller's stdout / stderr. `settings`: guildery.conf of the home (default: read it)."""
        from guildery.service._work import Chantiers
        return Chantiers(self, settings or Settings.load(self._cfg.home, self._environ), call=call, out=out, err=err, run=run)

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

    def verify(self, kind: str, key: str, *, wait: bool = False, repeat: int | None = None, mode: str = "fast") -> Verification:
        """Ask for a verification, queued in the single-slot queue (one run at a time on the machine, the same
        commit queued twice is one run, a commit already green in inklyne's ledger is answered from it).
        kind request: the ci-fast of PR `key` (its worktree's HEAD; `repeat` N: N runs of that commit in a row,
        never answered from the ledger nor merged with another request; a `mode` other than fast is refused).
        kind release: the final make ci of release `key` (x.y.z) once no PR is open onto release/<key>, in its
        own clean worktree, and on green the ledger row pushed to release/<key>. kind deps: a dependency lot's
        make ci, `key` YYYY-MM. kind auto: an auto lot's make ci, `key` YYYY-MM-DD[-<n>]. kind prep: bin/ci-prep
        on the worktree `key` (a path), answered at once. `wait`: block until the answer (the worker is kicked
        again every kick_every_s while waiting). Raises Refused at once (dirty or no worktree, bad version, PR
        open on the release, diverged or unpushed branch...); the answers are the queue's result files."""
        if kind == "prep":
            return Verification("prep", answers=(self._prep(Path(key).resolve(), self._say),))
        if kind == "request":
            return self._request(key, wait, repeat, mode)
        if kind == "release":
            if not ((r := RM.parse_name(key)) and r.kind == "version"):
                self._refuse(f"{key}: a release is x.y.z")
            self._ensure_dirs()
            branch, _ = self._release_paths(key)
            prs = self._open_prs_onto(branch)
            if prs is None:
                self._refuse(f"cannot list the PRs open onto {branch} (gh)")
            if prs:
                self._refuse(f"PR open onto {branch}: {', '.join(f'#{n}' for n in prs)}; the final make ci runs once none is")
            return self._answer_full("release", wait, *self._queue_full("release", key, self._prepare_release))
        if kind == "deps":
            if not _DEPS_RE.fullmatch(key):
                self._refuse(f"{key}: a deps lot is YYYY-MM")
            self._ensure_dirs()
            return self._answer_full("deps", wait, *self._queue_full("deps", key, self._prepare_deps))
        if kind == "auto":
            if not _AUTO_RE.fullmatch(key):
                self._refuse(f"{key}: an auto lot is YYYY-MM-DD[-<n>]")
            self._ensure_dirs()
            return self._answer_full("auto", wait, *self._queue_full("auto", key, self._prepare_auto))
        raise ValueError(f"verify {kind!r}: request, release, deps, auto or prep")

    def work(self, task: str) -> int:
        """The queue's own jobs. worker: take requests in priority order (the ones the Director put in front,
        then a release's make ci, a deps lot's, an auto lot's, then ci-fast, FIFO in each) and run them; the
        flock on slot.lock makes any number of starts harmless; none taken while operating/NO_VERIFY exists
        (the run in the slot finishes), nor a request of a release en pause. kick: start a worker unless one
        is alive, as a transient service of the user manager (see _kick_worker). import-full: copy each new
        make ci ledger of any inklyne worktree into the results. auto-scan: queue the make ci of each open
        auto/<lot> PR to main that needs one, then, the lane idle, the ci-fast of one release PR whose review is
        ready (prefetch). Returns 0, or 1 when GitHub or git could not be read (said through `say`)."""
        if task == "worker":
            self._worker()
        elif task == "kick":
            self._kick()
        elif task == "import-full":
            self._import_full()
        elif task == "auto-scan":
            self._ensure_dirs()
            return max(self._scan_auto_lots(), self._prefetch())
        else:
            raise ValueError(f"work {task!r}: worker, kick, import-full or auto-scan")
        return 0

    def status(self) -> dict:
        """Queue depth, the request in the slot with its checks, the waits, the last answers (queue order: the
        worker's and the console's), and `off`: operating/NO_VERIFY (Répétitions à l'arrêt) exists."""
        s = _vq.snapshot(self._cfg.runtime)
        s["off"] = self._no_verify().exists()
        return s

    def _prep(self, wt: Path, say: Callable[[str, str], None]) -> dict:
        if not (wt / "frontend/package.json").is_file() or not (wt / "scripts/ci.sh").is_file():
            raise Refused(f"{wt} is not an inklyne worktree")
        return _Prep(wt, {**self._environ, **self._cache_env}, self._shell, say, self._cfg.tuning.min_free_gib).run()

    # -- request

    def _log(self, msg: str) -> None:   # noqa: F811  (the queue's log line; the merge log is _append_log)
        self._say("verify", msg)

    def _refuse(self, msg: str) -> None:
        self._say("refused", msg)
        raise Refused(msg)

    def _no_verify(self) -> Path:
        return self._cfg.state / "operating/NO_VERIFY"

    def _release_off(self) -> Path:
        return self._cfg.state / "operating/RELEASE_OFF"

    def _ensure_dirs(self) -> None:
        for d in (self._queue, self._results, self._runlogs, self._cfg.logs):
            d.mkdir(parents=True, exist_ok=True)

    def _worktree_of(self, branch: str) -> Path:
        return self._cfg.inklyne / ".claude/worktrees" / branch

    def _request(self, pr: str, wait: bool, repeat: int | None, mode: str) -> Verification:
        if mode != "fast":
            self._refuse(f"mode {mode} is refused: {_FULL_ONLY} (operating/verify-queue.md)")
        self._ensure_dirs()
        branch, wt = self._resolve_pr(pr)
        if self._is_dirty(wt):
            self._refuse(f"worktree {wt} is dirty: commit or stash, then request again (a run must describe a commit)")
        sha = self._out(wt, "rev-parse", "HEAD")
        if not sha:
            self._refuse(f"cannot read HEAD of {wt}")
        base = {"pr": int(pr), "branch": branch, "worktree": str(wt), "sha": sha, "mode": mode,
                "requester": self._environ.get("GUILDERY_SESSION_ID", "manual"), "requested_at": _vq.now_iso()}
        if repeat is not None:
            return self._request_series(pr, repeat, wait, base, sha)
        rid, res = self._queue_fast(base, wt)
        if res:
            return Verification("request", answers=(res,))
        self._kick()
        if not wait:
            return Verification("request", {"id": rid, "status": "queued", "depth": _vq.snapshot(self._cfg.runtime)["depth"], "sha": sha,
                                            "result": str(self._results / f"{rid}.json")})
        return Verification("request", answers=(self._wait_for(rid),))

    def _resolve_pr(self, pr: str) -> tuple[str, Path]:
        try:
            branch = (self._github.pr(pr, "headRefName").get("headRefName") or "").strip()
        except GithubError as e:
            self._refuse(f"cannot resolve PR #{pr}: {e}")
        if not branch:
            self._refuse(f"cannot resolve PR #{pr}: no head branch")
        wt = self._worktree_of(branch)
        if not wt.is_dir():
            self._refuse(f"no worktree for {branch} at {wt}")
        return branch, wt

    def _queue_fast(self, base: dict, wt: Path) -> tuple[str, dict | None]:
        """One ci-fast of base["sha"] in `wt` (base: the request's pr, branch, worktree, sha, mode, requester,
        requested_at): (id, None) once queued, or merged into the request of the same commit already queued or
        running (its id); (id, its answer) when inklyne's ledger has the commit green already: a `ledger` result
        written, nothing queued. Kicks no worker."""
        pr, sha = base["pr"], base["sha"]
        rid = f"{time.time_ns()}-pr{pr}-{sha[:8]}"
        green, note = self._ledger_green(wt, sha)
        if green:
            res = {**base, "id": rid, "status": "green", "source": "ledger", "wait_s": 0, "duration_s": 0,
                   "started_at": None, "finished_at": _vq.now_iso(), "ledger": _ledger_path(wt, sha),
                   "ledger_note": note, "failures_tail": None}
            _vq.write_json(self._results / f"{rid}.json", res)
            return rid, res
        with self._store.lock(self._qlock):
            same = [r for r in _vq.queued(self._cfg.runtime) + [_vq.read_json(self._current)]
                    if r and r["sha"] == sha and r["mode"] == base["mode"]]
            if same:
                rid = same[0]["id"]
                self._log(f"#{pr} {sha[:8]}: already queued as {rid}, one run")
            else:
                _vq.write_json(self._queue / f"{rid}.json", {**base, "id": rid})
                self._log(f"#{pr} {sha[:8]}: queued as {rid}")
        return rid, None

    def _request_series(self, pr: str, repeat: int, wait: bool, base: dict, sha: str) -> Verification:
        """--repeat N: N requests of one commit, queued together so they run in a row (consecutive ids; only a
        make ci or a request put in front, ahead in the queue, can come between two of them), each answered by
        its own run: no ledger answer, no merge with a request already queued. Proof that a flake is fixed
        needs runs, not the ledger's « déjà vert »."""
        with self._store.lock(self._qlock):
            t = time.time_ns()
            rids = [f"{t + i}-pr{pr}-{sha[:8]}" for i in range(repeat)]
            for i, rid in enumerate(rids, 1):
                _vq.write_json(self._queue / f"{rid}.json", {**base, "id": rid, "repeat": {"run": i, "of": repeat, "series": rids[0]}})
            self._log(f"#{pr} {sha[:8]}: {repeat} runs queued as {rids[0]} (series)")
        self._kick()
        if not wait:
            return Verification("request", {"ids": rids, "status": "queued", "repeat": repeat, "depth": _vq.snapshot(self._cfg.runtime)["depth"],
                                            "sha": sha, "results": [str(self._results / f"{rid}.json") for rid in rids]})
        return Verification("request", {"repeat": repeat}, tuple(self._wait_for(rid) for rid in rids))

    def _wait_for(self, rid: str) -> dict:
        path, last_kick = self._results / f"{rid}.json", time.monotonic()
        while not (res := _vq.read_json(path)):
            self._sleep(self._cfg.tuning.poll_s)
            if time.monotonic() - last_kick > self._cfg.tuning.kick_every_s:   # the worker died or was never started
                self._kick()
                last_kick = time.monotonic()
        return res

    def _answer_full(self, kind: str, wait: bool, rid: str, sha: str) -> Verification:
        self._kick()
        if not wait:
            return Verification(kind, {"id": rid, "status": "queued", "depth": _vq.snapshot(self._cfg.runtime)["depth"], "sha": sha,
                                       "result": str(self._results / f"{rid}.json")})
        return Verification(kind, answers=(self._wait_for(rid),))

    # -- git, as the queue needs it (reads through the Git port; the writes it has no verb for stay local)

    def _out(self, wt: Path, *args: str) -> str:
        """stdout of a read-only git command in `wt`; "" when git fails."""
        try:
            return self._git_for(wt).read(*args)
        except GitError:
            return ""

    def _ok(self, wt: Path, *args: str) -> bool:
        try:
            self._git_for(wt).read(*args)
            return True
        except GitError:
            return False

    @staticmethod
    def _write_git(wt: Path, *args: str) -> subprocess.CompletedProcess:
        """A git write `Git` has no verb for (worktree add/remove, branch -D, checkout --, merge --ff-only,
        commit, a plain push, reset --keep)."""
        return subprocess.run(["git", "-C", str(wt), *args], capture_output=True, text=True)

    def _is_dirty(self, wt: Path) -> bool:
        return bool(self._out(wt, "status", "--porcelain", *_DIRTY_PATHSPEC))

    def _ledger_green(self, wt: Path, sha: str) -> tuple[bool, str]:
        """`make ci-status` in the worktree: exit 0 = a green, clean-tree fast run covers this commit."""
        try:
            rc, text = self._shell(["make", "-s", "ci-status", "MODE=fast", f"COMMIT={sha}"], wt, self._environ, None)
        except OSError as e:
            return False, str(e)
        return rc == 0, text.strip()

    def _fresh_ledger(self, wt: Path, sha: str, since: float) -> dict | None:
        """The make ci ledger of this commit if this run wrote it (not one left by an earlier run)."""
        p = wt / "logs/ci/runs" / f"{sha}.full"
        try:
            if p.stat().st_mtime < since:
                return None
        except OSError:
            return None
        return _vq.read_ledger(str(p))

    # -- release, deps and auto lots

    def _release_paths(self, v: str) -> tuple[str, Path]:
        return f"release/{v}", self._worktree_of(f"release-{v}")

    def _open_prs_onto(self, branch: str) -> list[int] | None:
        """PRs open onto the release branch (its own PR to main has it as head, not base); None: gh failed."""
        try:
            return [int(p["number"]) for p in self._github.prs(base=branch, fields="number", limit=1000)]
        except GithubError:
            return None

    def _origin_head(self, wt: Path, branch: str) -> str | None:
        try:
            self._git_for(wt).fetch(branch)
        except GitError:
            return None
        return self._out(wt, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}") or None

    def _holder_of(self, branch: str) -> Path | None:
        """The worktree that has `branch` checked out, if any."""
        wt = None
        for line in self._out(self._cfg.inklyne, "worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                wt = Path(line[9:])
            elif line == f"branch refs/heads/{branch}":
                return wt
        return None

    def _holds_nothing(self, wt: Path, branch: str) -> bool:
        """The worktree has no local commit missing from origin: `git cherry origin/<branch>` succeeds and
        lists no `+`. False when git can't say."""
        try:
            out = self._git_for(wt).read("cherry", f"origin/{branch}")
        except GitError:
            return False
        return not any(line.startswith("+") for line in out.splitlines())

    def _heal_own(self, v: str, branch: str, wt: Path, why: str) -> bool:
        """The queue's own worktree, dirty or diverged, holds nothing of anyone's when `git cherry
        origin/<branch>` lists no `+` (no local commit missing from origin): removed with its local branch, so
        it is made again from origin. False, nothing touched, when a commit is there or git can't say."""
        if not self._holds_nothing(wt, branch):
            return False
        for args in (("worktree", "remove", "--force", str(wt)), ("branch", "-D", branch)):
            q = self._write_git(self._cfg.inklyne, *args)
            if q.returncode:
                self._refuse(f"cannot heal {wt}: git {' '.join(args[:2])}: {q.stderr.strip()}")
        self._log(f"release {v}: worktree {wt} {why}, no local commit (git cherry): removed with {branch}, made again from origin")
        self._store.log("verify.healed", version=v, what=f"worktree {wt} and branch {branch} removed, made again from origin/{branch}",
                        why=f"{why}, git cherry origin/{branch} lists no local commit")
        return True

    def _free_branch(self, v: str, branch: str, wt: Path) -> None:
        """The release branch checked out by another worktree, clean and with no commit missing from origin
        (_holds_nothing: at origin's head, behind it after a push, or diverged by a rewrite of the same
        patches): detached there (nothing of it changes, its commits stay reachable), so the queue's worktree
        can take the branch. Dirty, or a local commit, or git can't say: left, the add then refuses."""
        other = self._holder_of(branch)
        if other is None or other == wt:
            return
        clean = not self._out(other, "status", "--porcelain")
        if not clean or not self._holds_nothing(other, branch):
            return
        at = self._out(other, "rev-parse", "HEAD")
        try:
            self._git_for(other).worktree(other, "HEAD")
        except GitError:
            return
        self._log(f"release {v}: {branch} held by {other} (clean, nothing missing from origin): detached there at {at[:8]}")
        self._store.log("verify.healed", version=v, what=f"worktree {other} detached at {at[:8]}",
                        why=f"it held {branch}, clean, git cherry origin/{branch} lists no local commit, "
                            "and the final make ci's worktree needs the branch")

    def _prepare_release(self, v: str) -> tuple[str, Path, str]:
        """The release's own worktree, on release/<v>, created or fast-forwarded to origin. Dirty or diverged
        with no local commit missing from origin (git cherry): healed, made again from origin (_heal_own); with
        one, refused: the queue never resets nor forces a branch. The branch held by another worktree, clean
        with no commit missing from origin (git cherry): detached there first (_free_branch). A metrics row a
        previous run wrote and nobody committed (red, push refused) is dropped first: the next run rewrites it.
        Each heal is an event verify.healed."""
        inklyne = self._cfg.inklyne
        branch, wt = self._release_paths(v)
        if not self._origin_head(inklyne, branch):
            self._refuse(f"cannot fetch {branch} from origin")
        healed = False
        while True:
            if not wt.is_dir():
                local = self._ok(inklyne, "rev-parse", "--verify", "-q", f"refs/heads/{branch}")
                if local:
                    self._free_branch(v, branch, wt)
                p = (self._write_git(inklyne, "worktree", "add", "-q", str(wt), branch) if local
                     else self._write_git(inklyne, "worktree", "add", "-q", "--track", "-b", branch, str(wt), f"origin/{branch}"))
                if p.returncode:
                    self._refuse(f"cannot create {wt} on {branch}: {p.stderr.strip()}")
                self._log(f"release {v}: worktree {wt} created on {branch}")
            if self._out(wt, "rev-parse", "--abbrev-ref", "HEAD") != branch:
                self._refuse(f"{wt} is not on {branch}")
            self._write_git(wt, "checkout", "-q", "--", _METRICS)
            dirty = self._is_dirty(wt)
            diverged = not self._ok(wt, "merge-base", "--is-ancestor", "HEAD", f"origin/{branch}")
            if not (dirty or diverged):
                break
            why = "dirty" if dirty else "diverged from origin"
            if healed or not self._heal_own(v, branch, wt, why):
                if dirty:
                    self._refuse(f"worktree {wt} is dirty: the final make ci runs on a clean tree only"
                                 + ("" if healed else f"; `git -C {wt} cherry origin/{branch}` lists a local commit: not healed"))
                self._refuse(f"{branch} in {wt} has diverged from origin/{branch} (rebased since?): "
                             f"`git -C {wt} cherry origin/{branch}` lists the local commits missing from origin")
            healed = True
        p = self._write_git(wt, "merge", "-q", "--ff-only", f"origin/{branch}")
        if p.returncode:
            self._refuse(f"cannot fast-forward {wt} to origin/{branch}: {p.stderr.strip()}")
        return branch, wt, self._out(wt, "rev-parse", "HEAD")

    def _prepare_detached(self, kind: str, key: str, branch: str, wt: Path) -> tuple[str, Path, str]:
        """A deps or auto lot's own worktree, detached at origin/<branch> (its builders' worktree holds the
        branch), created or moved to origin's head. Refused when dirty. A run commits nothing there: the metrics
        row the last one wrote is dropped first."""
        inklyne = self._cfg.inklyne
        head = self._origin_head(inklyne, branch)
        if not head:
            self._refuse(f"cannot fetch {branch} from origin: push it first")
        if not wt.is_dir():
            p = self._write_git(inklyne, "worktree", "add", "-q", "--detach", str(wt), head)
            if p.returncode:
                self._refuse(f"cannot create {wt} at {branch}: {p.stderr.strip()}")
            self._log(f"{kind} {key}: worktree {wt} created at {head[:8]}")
        self._write_git(wt, "checkout", "-q", "--", _METRICS)
        if self._is_dirty(wt):
            self._refuse(f"worktree {wt} is dirty: the {kind} make ci runs on a clean tree only")
        p = self._write_git(wt, "checkout", "-q", "--detach", head)
        if p.returncode:
            self._refuse(f"cannot move {wt} to origin/{branch}: {p.stderr.strip()}")
        return branch, wt, self._out(wt, "rev-parse", "HEAD")

    def _prepare_deps(self, m: str) -> tuple[str, Path, str]:
        return self._prepare_detached("deps", m, f"deps/{m}", self._worktree_of(f"deps-{m}"))

    @staticmethod
    def _auto_paths(d: str) -> tuple[str, str]:
        """auto-full-<d>, never auto/<d>: that one is the lot's builders' and its ci-fast requests'."""
        return f"auto/{d}", f"auto-full-{d}"

    def _prepare_auto(self, d: str) -> tuple[str, Path, str]:
        branch, name = self._auto_paths(d)
        return self._prepare_detached("auto", d, branch, self._worktree_of(name))

    def _queue_full(self, kind: str, key: str, prepare, requester: str | None = None) -> tuple[str, str]:
        """Queue a make ci (mode full) of a release, a deps lot or an auto lot: (id, sha). Under the queue lock:
        a run of the same one in the slot or waiting owns its worktree, and answers instead. `requester`: the
        session's id by default (GUILDERY_SESSION_ID, else manual)."""
        with self._store.lock(self._qlock):
            same = [r for r in _vq.queued(self._cfg.runtime) + [_vq.read_json(self._current)] if r and r.get(kind) == key]
            if same:
                rid, sha = same[0]["id"], same[0]["sha"]
                self._log(f"{kind} {key}: a run is already queued or running as {rid} ({sha[:8]})")
                return rid, sha
            branch, wt, sha = prepare(key)
            rid = f"{time.time_ns()}-{kind}-{key}-{sha[:8]}"
            _vq.write_json(self._queue / f"{rid}.json", {
                "pr": None, kind: key, "branch": branch, "worktree": str(wt), "sha": sha, "mode": "full",
                "requester": requester or self._environ.get("GUILDERY_SESSION_ID", "manual"), "requested_at": _vq.now_iso(), "id": rid})
            self._log(f"{kind} {key} {sha[:8]}: queued as {rid}")
            return rid, sha

    def _commit_ledger(self, req: dict) -> dict:
        """A green make ci on a clean tree: commit the metrics row it wrote, alone, and push it to the release
        branch (never main). Livraison wants it as the head, on a parent with a green full run. Push refused
        (the release moved): the commit is undone, the run stays green."""
        wt, sha, branch = Path(req["worktree"]), req["sha"], req["branch"]
        if not branch.startswith("release/"):
            return {"ledger_commit": None, "reason": f"{branch} is not a release branch: no ledger commit"}
        if self._out(wt, "rev-parse", "HEAD") != sha or self._is_dirty(wt):
            return {"ledger_commit": None, "reason": f"{wt} moved or changed during the run: request again"}
        if not self._out(wt, "status", "--porcelain", "--", _METRICS):
            return {"ledger_commit": None, "reason": f"make ci left {_METRICS} unchanged (no row written, see output_log)"}
        p = self._write_git(wt, "commit", "-q", "-m", f"chore(metrics): make ci {sha[:8]} green, ledger row for {req['release']}", "--", _METRICS)
        if p.returncode:
            return {"ledger_commit": None, "reason": f"ledger commit failed: {(p.stdout + p.stderr).strip()[-800:]}"}
        new = self._out(wt, "rev-parse", "HEAD")
        p = self._write_git(wt, "push", "-q", "origin", f"HEAD:refs/heads/{branch}")
        if p.returncode:
            self._write_git(wt, "reset", "-q", "--keep", sha)
            return {"ledger_commit": None, "reason": f"push to {branch} refused ({p.stderr.strip()[-400:]}): "
                                                     "ledger commit undone; request again on the new head"}
        self._log(f"{req['id']}: ledger row {new[:8]} pushed to {branch}")
        return {"ledger_commit": new}

    # -- the worker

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
            return done("refused", reason=_FULL_ONLY)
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
                return done("green", source="ledger", wait_s=res["wait_s"], ledger=_ledger_path(wt, sha), ledger_note=note)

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
        extra.update(exit_code=rc, ledger=_ledger_path(wt, sha, req["mode"]))
        if full:
            led = self._fresh_ledger(wt, sha, since)
            if rc == 0 and led and led.get("result") == "green" and led.get("dirty") == "false":
                return done("green", **extra, **(self._commit_ledger(req) if req.get("release") else {}))
            if rc != 0 and led and led.get("result") == "red":
                return done("red", failures_tail=_tail_of(wt / "logs/ci/failures.md") or _tail_of(out), **extra)
            # Out of space, no database mid-run: no test said red, so no fix round opens on it.
            return done("error", reason=f"make ci exited {rc} without a clean-tree ledger of this run saying "
                                        f"{'green' if rc == 0 else 'red'}: not a test failure, see output_log", **extra)
        if rc == 0:
            done("green", **extra)
        else:
            done("red", failures_tail=_tail_of(wt / "logs/ci/failures.md") or _tail_of(out), **extra)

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

    # -- import-full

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

    # -- auto-scan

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

    # -- prefetch (auto-scan)
    # A release PR reviewed « ready » (or its review carried over a rebase by bin/sweep) whose head has no
    # ci-fast: its approve would be refused by bin/release-merge (« no green ci-fast »), its merge left waiting
    # on a run, while the lane sits empty (improve-2026-10-29-p1-1).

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
                self._append_log("release-merge.log", line)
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
            self._append_log("release-merge.log", f"error #{pr} → {base}: merge failed: {e}")
            self._store.log("release.merge.refused", pr=pr, base=base, reasons=[f"merge failed: {e}"])
            return MergeResult("error", pr, base, error=str(e), head=sha)
        try:   # the squash commit on the release branch; the head's sha if GitHub doesn't say yet
            merged = (self._github.pr(pr, "mergeCommit").get("mergeCommit") or {}).get("oid") or sha
        except RuntimeError:
            merged = sha
        self._append_log("release-merge.log", f"merged #{pr} → {base} ({merged[:8]}, head {sha[:8]})")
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
                self._append_log("auto-merge.log", f"refused #{pr} → {base}: " + "; ".join(why))
            return MergeResult("refused", pr, base, tuple(why), head=view.get("headRefOid") or "")
        if check:
            return MergeResult("holds", pr, base, head=view.get("headRefOid") or "")
        if not _AUTO_BASE.fullmatch(base or ""):   # _auto_refusals refused it already: never reach gh pr merge without it
            return MergeResult("error", pr, base)
        head = view["headRefOid"]
        try:
            self._github.merge(pr, sha=head)
        except RuntimeError as e:
            self._append_log("auto-merge.log", f"merge failed #{pr} → {base}: {e}")
            return MergeResult("error", pr, base, error=str(e), head=head)
        self._append_log("auto-merge.log", f"merged #{pr} → {base} ({head[:8]})")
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

    def _append_log(self, name: str, line: str) -> None:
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


# ---- verify: constants and pure rules -------------------------------------------------------

_METRICS = "docs/architecture/metrics-history.md"
# Same dirtiness as inklyne's scripts/ci.sh git_dirty(): the metrics ledger a run rewrites is not a change.
_DIRTY_PATHSPEC = ("--", ".", f":!{_METRICS}")
_DEPS_RE = re.compile(r"\d{4}-(0[1-9]|1[0-2])")
# An auto lot's name: its date, `-<n>` for the next lots of the week (bin/build, bin/auto-merge).
_AUTO_RE = re.compile(r"\d{4}-\d{2}-\d{2}(-\d+)?")
_AUTO_BRANCH = re.compile(r"auto/(\d{4}-\d{2}-\d{2}(?:-\d+)?)")
_FULL_ONLY = ("mode full runs only as `verify release <x.y.z>`, `verify deps <YYYY-MM>` or "
              "`verify auto <YYYY-MM-DD>`")


def _ledger_path(wt: Path, sha: str, mode: str = "fast") -> str | None:
    p = wt / "logs/ci/runs" / f"{sha}.{mode}"
    return str(p) if p.exists() else None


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
