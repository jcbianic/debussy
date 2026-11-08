"""pull_requests: what is specific to a product PR: its size box, its merge, its chantiers and its targeted test runs.

One service for what bin/pr-size, bin/auto-merge, bin/release-merge and bin/testrun each carried on their own (the scripts are
thin launchers now, through `guildery.api.cli`). The verification queue (bin/verify, bin/ci-prep) is `service/verification.py`.
Each verb is one collaborator built from the ports it needs (`Sizer`, `Merger`, `TargetedRuns`: private modules, no shared
state); the pure rules are the domain's (`pr_size`, `pr_merge`, `testrun`). Five verbs:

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
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from guildery.repository.git import Git
from guildery.repository.github import Github
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service import _verify_queue as _vq
from guildery.service._pr_config import Config, Refused, Tuning   # noqa: F401  (Refused, Tuning: what callers import from here)
from guildery.service._pr_merge import MergeResult, Merger
from guildery.service._pr_size import SizeReport, Sizer
from guildery.service._pr_testrun import TargetedRuns


class PullRequests:
    """Public verbs: size, merge, run_tests, chantiers (and the `open` factory)."""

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
        self._environ = dict(environ or {})
        self._shell = shell or _vq.run_shell   # the chantiers' commands (service/_work.py)
        self._sizer = Sizer(github=github, git=git, product=config.product, release_branch=config.release_branch,
                            max_app_loc=config.max_app_loc, max_total_loc=config.max_total_loc, max_files=config.max_files,
                            loc_tools=loc_tools)
        self._merger = Merger(config, github=github, store=store, clock=self._clock)
        self._runs = TargetedRuns(config, github=github, git=git, environ=self._environ, say=say, conf_error=conf_error)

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
            cfg = Config(home=Path(home), state=Path(home), product=blank, repo="", release_branch="", runtime=blank, logs=blank,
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
        return Chantiers(self._cfg, github=self._github, store=self._store, shell=self._shell, environ=self._environ, clock=self._clock,
                         settings=settings or Settings.load(self._cfg.home, self._environ), call=call, out=out, err=err, run=run)

    def size(self, pr: int | str | None = None, *, update: bool = False, base: str | None = None,
             repo: Path | str | None = None) -> SizeReport:
        """How much product code PR `pr` really adds (the product's own categories and comment detection,
        caps from PR_MAX_*), as a box. `update`: upsert the box into the PR's body, under its TL;DR.
        `pr` None: the checkout `repo`'s HEAD against origin/<base> (default RELEASE_BRANCH), for a builder
        checking before pushing. GitError when git fails."""
        return self._sizer.size(pr, update=update, base=base, repo=repo)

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
        return self._runs.run(argv, cwd=cwd)

    def merge(self, pr: int | str, *, into: str, check: bool = False) -> MergeResult:
        """Squash-merge PR `pr` when every mechanical rule holds; every broken rule is listed otherwise.
        into="auto": an auto/<date> lot (norms/L5-quality.md § Branches auto/<date>): base, paths, protected
        paths, size, a green ci-fast, the Guildery review. into="release": a release/<x.y.z> branch after the
        Director's approve (his latest approve stands: guildery.domain.verdict.may_merge, Security's latest
        verdict not a blocker, a green ci-fast). `check`: decide only, write nothing. The head the rules read
        is the one merged (GitHub refuses the merge if it moved)."""
        return self._merger.merge(pr, into=into, check=check)
