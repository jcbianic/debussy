"""pull_requests: what is specific to a product PR: its size box, its merge, its chantiers and its targeted test runs.

One service for what bin/pr-size, bin/auto-merge, bin/release-merge and bin/testrun each carried on their own (the scripts are
thin launchers now, through `guildery.api.cli`). The verification queue (bin/verify, bin/ci-prep) is `service/verification.py`.
Four verbs:

    size(pr)                the PR's real size, as a box for its body (and the body updated)
    merge(pr, into=...)     decide, then squash-merge into an auto lot or a release: every rule is
                            listed when one fails
    chantiers()             the jobs of bin/pr-review, bin/sweep and bin/build (`_work.py`)
    run_tests(argv)         a targeted test run, recorded for the Labo (bin/testrun)

Ports it is given: the `Github` and `Git` ports, the `StateStore` (events) and a `Config` read from `Settings`. A refusal that
stops a command is a `Refused`; the caller (api.cli) turns results and refusals into messages and exit codes. A targeted run takes
the test Postgres lock the verification queue's worker takes (`_verify_queue`).
"""
from __future__ import annotations

import os
import tempfile
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from guildery.repository.git import Git, GitError
from guildery.repository.github import Github
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service import _verify_queue as _vq
from guildery.service._pr_config import Config, Refused, Tuning   # noqa: F401  (Refused, Tuning: what callers import from here)
from guildery.service._pr_merge import MergeResult, _Merging
from guildery.service._pr_size import SizeReport, _Sizing, _upsert
from guildery.service._pr_testrun import _TestRuns, _Lookup, _NODE_HEAP, _heavy


class PullRequests(_Merging, _Sizing, _TestRuns):
    """Public verbs: size, merge, run_tests, chantiers."""

    def __init__(self, config: Config, *, github: Github, git: Callable[[Path | str], Git], store: StateStore,
                 clock: Callable[[], datetime] | None = None, environ: Mapping[str, str] | None = None,
                 shell: Callable | None = None, say: Callable[[str, str], None] | None = None, conf_error: str = "",
                 loc_tools: tuple[Callable, Callable] | None = None):
        """`environ`: the environment the commands get (default: none); `conf_error`: why guildery.conf could not be
        read; `shell`: runs a command (argv, cwd, env, timeout) -> (exit code, output), TimeoutError when it ran too long
        (default: subprocess); `say(tag, text)`: where progress goes (tag testrun: the caller formats them; default:
        nowhere)."""
        self._cfg, self._github, self._git_for, self._store = config, github, git, store
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._environ, self._conf_error = dict(environ or {}), conf_error
        self._shell = shell or _vq.run_shell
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
        return cls(cfg, github=GhCli(cfg.repo), git=Git, store=StateStore(cfg.home), environ=env, say=say)

    # ------------------------------------------------------------------ the chantiers' jobs

    def chantiers(self, settings: Settings | None = None, *, call: Callable[[list], int], out: Callable[[str], None],
                  err: Callable[[str], None], run: Callable[[list], "tuple[int, str]"] | None = None):
        """The jobs of bin/pr-review, bin/sweep and bin/build (service/_work.py): `.review(pr, spawn_opts)`, `.sweep()`,
        `.build(argv)`, each returning its exit code. `call(argv)`: runs a command with the caller's own stdout and stderr (a
        spawn, the grill gate) and gives its exit code; `run(argv)`: one whose words are kept (default: the service's shell);
        `out` / `err`: a line for the caller's stdout / stderr. `settings`: guildery.conf of the home (default: read it)."""
        from guildery.service._work import Chantiers
        return Chantiers(self, settings or Settings.load(self._cfg.home, self._environ), call=call, out=out, err=err, run=run)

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

    # -- request

    # -- git, as the queue needs it (reads through the Git port; the writes it has no verb for stay local)

    # -- release, deps and auto lots

    # -- the worker

    # -- import-full

    # -- auto-scan

    # -- prefetch (auto-scan)
    # A release PR reviewed « ready » (or its review carried over a rebase by bin/sweep) whose head has no
    # ci-fast: its approve would be refused by bin/release-merge (« no green ci-fast »), its merge left waiting
    # on a run, while the lane sits empty (improve-2026-10-29-p1-1).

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
