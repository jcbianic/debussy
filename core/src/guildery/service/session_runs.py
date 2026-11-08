"""session_runs — the runner's reports (ADR 0013 D8): what the process that runs a session's run tells the ledger. Not agent-facing:
reached through `bin/lib/session-runs` (`api/cli/session_runs.py`, a plain entry: a run's start and end do not pay for typer).

  SessionRuns.open(home, environ=None)   on the real adapters of the tree `home` (the caller `engine("session-runs")`)
  started(run, pid) -> Run               the run's process is up: `starting` becomes `running` with its pid (once)
  ended(run, rc, runner_pid) -> Run      claude exited with `rc`: the run is settled (cost, turns, result read through the
                                         agent; then the reactions of `_aftermath`, what waits delivered, a one-shot closed).
                                         Idempotent: a run already ended (done, failed, lost, a `stop`ped one) is never settled
                                         again. Reaps nothing: what the run left running is stopped by its runner (ClaudeLocal)
  cloud_watch(run) -> Run                the watcher of a cloud run, until its end (run detached by `ClaudeCloud`):
                                         - a builder: `ClaudeCloud.watch` reads GitHub (the branch's PR labelled
                                           pr:ready-for-review, or a BLOCKED comment on its issue); the PR and the branch are
                                           written on the session, then the run is settled (0 done, 1 failed) and the
                                           aftermath follows (its worktree follows origin, the review);
                                         - an improve-* (no issue, no PR, landed from the machine): the report it pushes as
                                           `report/improve-<id>` on origin is read with git, its proof copied to
                                           bridge/review/, its worktree brought to origin/improve-<id>; `done`, or `failed`
                                           with its words (BLOCKED, a branch that cannot follow);
                                         neither before CLOUD_TIMEOUT_S: `failed`, and the governor gets the URL to archive (the
                                         cloud session may live on). A run stopped meanwhile is left as it is.

It shares the session core (`service/_session_core.Core`) with `Sessions` and `Tick`: one settle code, one ledger.
"""
from __future__ import annotations

import os
import re
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping, Optional

from guildery.domain.session_ledger import Event, Run, SessionEntry, engine
from guildery.repository.git import Git, GitError
from guildery.repository.session_store import SqliteSessionStore
from guildery.repository.state_store import PARIS
from guildery.service._session_core import RESULT_MAX, Core

__all__ = ["SessionRuns"]

_ISSUE = re.compile(r"issue-([0-9]+)")


class SessionRuns:
    """The reports of one ledger. `core`/`ledger`: the session core and the store it writes (a writer's `Sessions` hands them);
    `cloud`: what watches a cloud builder's run (`watch(run, issue=…) -> CloudEnd`, agent_cloud.ClaudeCloud); `git(cwd)`: a
    checkout; `home`: the Guildery's home (its origin carries the improve-* reports, its bridge/review/ their proofs);
    `poll_s`/`timeout_s`: CLOUD_POLL_S and CLOUD_TIMEOUT_S; `clock` an aware datetime; `sleep`; `warn`: the runner's stderr."""

    def __init__(self, core: Core, ledger: SqliteSessionStore, *, cloud=None, git: Callable = Git, home: Path | str,
                 poll_s: float = 120, timeout_s: float = 21600, clock: Optional[Callable[[], datetime]] = None,
                 sleep: Optional[Callable[[float], None]] = None, warn: Callable[[str], None] = lambda text: None):
        self._core, self._db, self._cloud, self._git, self._home = core, ledger, cloud, git, Path(home)
        self._poll, self._timeout = poll_s, timeout_s
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._sleep, self._warn = sleep or time.sleep, warn

    @classmethod
    def open(cls, home: Path | str, environ: Optional[Mapping[str, str]] = None) -> "SessionRuns":
        from guildery.repository.agent_cloud import ClaudeCloud
        from guildery.repository.github import GhCli
        from guildery.repository.settings import Settings
        from guildery.service.session_tick import parts_of
        from guildery.service.sessions import Sessions
        env = dict(os.environ if environ is None else environ)

        def warn(text: str) -> None:
            print(text, file=sys.stderr)
        sessions = Sessions.for_tree(home, env, caller=engine("session-runs"), warn=warn)
        core, ledger = parts_of(sessions)
        settings = Settings.load(Path(home), env)
        state = Path(settings.get("GUILDERY_HOME") or home)
        logs = Path(settings.get("LOGS") or Path(settings.get("RUNTIME") or state / "runtime") / "logs")
        repo = settings.get("PRODUCT_REPO")
        poll, timeout = settings.number("CLOUD_POLL_S", 120), settings.number("CLOUD_TIMEOUT_S", 21600)
        cloud = ClaudeCloud(logs, GhCli(repo, ttl=0), repo, poll_s=poll, timeout_s=timeout)
        return cls(core, ledger, cloud=cloud, home=state, poll_s=poll, timeout_s=timeout, warn=warn)

    # ------------------------------------------------------------------ the reports

    def started(self, run: str, pid: int) -> Run:
        return self._core.started(run, pid)

    def ended(self, run: str, rc: int, runner_pid: int) -> Run:
        return self._core.settle(run, rc, runner_pid)

    def cloud_watch(self, run: str) -> Run:
        core = self._core
        cur = core.run(run)
        if not core.going(cur):
            return cur
        entry = self._entry(cur.session)
        if entry.role.startswith("improve-"):
            outcome = self._improve(entry, cur)
            if outcome is None:
                return core.run(run)   # stopped meanwhile
            status, result, timed_out = outcome
        else:
            issue = next((m[1] for i in entry.items if (m := _ISSUE.fullmatch(i))), "")
            end = self._cloud.watch(run, issue=issue)
            self._facts(entry, end.branch, end.pr)
            status, result, timed_out = end.status, end.result, end.status == "failed"
        if not core.going(core.run(run)):
            return core.run(run)   # stopped while it was watched
        if timed_out:   # before the settle: a one-shot is closed by it, and its cloud session may live on all the same
            core.notice(self._entry(entry.id), f"délai de {int(self._timeout // 60)} min sans fin lue")
        ended = core.settle(run, 0 if status == "done" else 1)
        if result and ended.result != result[:RESULT_MAX]:
            ended = self._result(ended, result)
        return ended

    # ------------------------------------------------------------------ internal

    def _entry(self, session: str) -> SessionEntry:
        entry = self._db.session(session)
        if entry is None:
            raise LookupError(f"no such session: {session}")
        return entry

    def _facts(self, entry: SessionEntry, branch: str, pr: str) -> None:
        """What the watch read of GitHub, on the session: its branch, its PR as an item (the review and the reads find it)."""
        items = tuple(sorted({*entry.items, f"pr-{pr}"})) if pr else entry.items
        if (branch and not entry.branch) or items != entry.items:
            with self._db.transaction():
                cur = self._entry(entry.id)
                self._db.save_session(replace(cur, branch=cur.branch or branch, items=tuple(sorted({*cur.items, *items}))))
                self._db.log(Event(self._now(), engine("session-runs"), "session.facts", entry.id, "", "ok",
                                   f"branch {branch or cur.branch}" + (f", pr-{pr}" if pr else "")))

    def _result(self, run: Run, result: str) -> Run:
        """The end as the watcher read it, kept as the run's result (an improve-*'s report is not in the agent's reading)."""
        with self._db.transaction():
            cur = self._core.run(run.id)
            cur = replace(cur, result=result[:RESULT_MAX])
            self._db.save_run(cur)
        return cur

    def _improve(self, entry: SessionEntry, run: Run) -> "Optional[tuple[str, str, bool]]":
        """Until the session's report is on origin (a git error waits for the next poll): (done|failed, its words, timed out);
        None when the run was stopped meanwhile. A report already there when the watch starts is an earlier one."""
        slug = entry.role
        ref = f"report/{slug}"
        g = self._git(str(self._home))
        t0 = _epoch(run.started_at)
        seen = self._report_sha(g, ref)
        while True:
            if not self._core.going(self._core.run(run.id)):
                return None
            sha = self._report_sha(g, ref)
            if sha and sha != seen:
                status, text = self._report(entry, g, ref)
                return status, text, False
            if self._clock().timestamp() - t0 >= self._timeout:
                return ("failed", f"Aucun rapport {ref} après {int(self._timeout // 60)} min : la session cloud continue "
                                  f"peut-être, {entry.cloud_url}", True)
            self._sleep(self._poll)

    @staticmethod
    def _report_sha(g, ref: str) -> str:
        try:
            words = g.read("ls-remote", "origin", f"refs/heads/{ref}").split()
        except GitError:
            words = []
        return words[0] if words else ""

    def _report(self, entry: SessionEntry, g, ref: str) -> "tuple[str, str]":
        """The report read, its proof copied home, the worktree brought to what the session pushed: (done|failed, its words)."""
        slug = entry.role
        try:
            g.fetch(f"+refs/heads/{ref}:refs/remotes/origin/{ref}")
            text = g.blob(f"origin/{ref}", "report.md").decode("utf-8", "replace").strip()
            names = g.read("ls-tree", "--name-only", f"origin/{ref}").splitlines()
        except GitError as e:
            return "failed", f"rapport {ref} illisible : {e}"
        first = next((line for line in text.splitlines() if line.strip()), "")
        if first.upper().startswith("BLOCKED"):
            _drop(g, ref)
            return "failed", text
        proof = re.compile(re.escape(slug) + r"(-[A-Za-z0-9._-]+)?\.[A-Za-z0-9]+")
        review = self._home / "bridge/review"
        try:
            for name in names:
                if proof.fullmatch(name):
                    review.mkdir(parents=True, exist_ok=True)
                    (review / name).write_bytes(g.blob(f"origin/{ref}", name))
        except (GitError, OSError) as e:
            return "failed", f"preuve du rapport {ref} non copiée : {e}"
        err = self._git(entry.cwd).follow(slug)
        if err:
            return "failed", f"{err}: la branche cloud n'est pas rejointe ici, rien n'est atterri. Rapport : {text[:600]}"
        _drop(g, ref)
        return "done", text

    def _now(self) -> str:
        return self._clock().isoformat(timespec="seconds")


def _drop(g, ref: str) -> None:
    """The report branch deleted on origin, best effort: the next report is a new branch, not a forced one."""
    try:
        g.push("", ref, expect=None)
    except GitError:
        pass


def _epoch(text: str) -> float:
    try:
        when = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    return (when if when.tzinfo else when.replace(tzinfo=PARIS)).timestamp()
