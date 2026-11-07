"""_work: the chantiers' own jobs on a product PR, reached through `PullRequests.chantiers()`.

  review(pr, spawn_opts)   bin/pr-review: one reviewer session on a builder's PR, in its worktree (the worktree follows
                           origin first; a stack floor is marked in runtime/review-floor/pr<N>)
  build(argv)              bin/build: a worktree on a release branch and a builder session (see `_build.py`)

"""
from __future__ import annotations

import os
import re
import tempfile
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from guildery.domain import verdict as VD
from guildery.repository.git import Git, GitError
from guildery.repository.github import Github, GithubError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._pr_config import Config

_TLDR = re.compile(r"(^|\n)[ \t>*_#]*TL;?DR", re.I)
_STATE_LABELS = ("pr:ready-for-review", "pr:in-progress", "pr:planning")
_EQ = re.compile(r"^ *[0-9]+: +[0-9a-f]+ = +[0-9]+: +[0-9a-f]+( |$)")
_TIMELINE = """
query($owner:String!, $name:String!, $pr:Int!) { repository(owner:$owner, name:$name) { pullRequest(number:$pr) {
  timelineItems(itemTypes:[HEAD_REF_FORCE_PUSHED_EVENT, BASE_REF_FORCE_PUSHED_EVENT], last:100) { nodes {
    __typename ... on HeadRefForcePushedEvent { createdAt beforeCommit { oid committedDate } afterCommit { oid } }
    ... on BaseRefForcePushedEvent { beforeCommit { oid } afterCommit { oid } } } } } } }"""
_FEEDBACK = """
query($owner:String!, $name:String!) { repository(owner:$owner, name:$name) {
  pullRequests(states:OPEN, first:100) { nodes { number headRefName baseRefName
    reviews(last:30) { nodes { state submittedAt url body } }
    reviewThreads(last:50) { nodes { isResolved comments(last:20) { nodes { createdAt url path line originalLine body } } } }
    comments(last:50) { nodes { createdAt url body } } } } } }"""


class Chantiers:
    """The jobs. `call(argv) -> exit code` runs a command with the caller's own stdout and stderr (a spawn, the grill);
    `out` / `err` write a line to the caller's stdout / stderr; `run(argv) -> (exit code, stdout + stderr)` runs one and
    keeps what it says; `settings` is guildery.conf of the home."""

    def __init__(self, config: Config, *, github: Github, store: StateStore, shell: Callable, environ: Mapping[str, str],
                 clock: Callable[[], datetime], settings: Settings, call: Callable[[list], int], out: Callable[[str], None],
                 err: Callable[[str], None], run: Callable[[list], "tuple[int, str]"] | None = None):
        """`shell(argv, cwd, env, timeout) -> (exit code, output)` runs a command (the default of `run`, in the home with
        `environ`, 600 s); `clock` stamps tick.log and the sweep's marks."""
        self._s, self._call, self.out, self.err = settings, call, out, err
        self._cfg, self._gh, self._store, self._clock = config, github, store, clock
        self._run = run or (lambda argv: shell(argv, config.home, environ, 600))
        self.bin = self._cfg.home / "bin"
        self.runtime = self._cfg.runtime
        self.worktrees = self._cfg.inklyne / ".claude/worktrees"

    # ------------------------------------------------------------------ shared

    def prompt_path(self, name: str) -> Path:
        """core/prompts/<name>.md: the instance's own wins over the engine's (guildery.conf's prompt_path)."""
        instance = self._s.get("INSTANCE_DIR")
        if instance and (Path(instance) / "operating/prompts" / f"{name}.md").is_file():
            return Path(instance) / "operating/prompts" / f"{name}.md"
        return Path(self._s.get("GUILDERY_HOME") or self._cfg.state) / "core/prompts" / f"{name}.md"

    def with_prompt(self, text: str, spawn: Callable[[Path], int]) -> int:
        """`spawn(path)` with `text` in a temporary file, removed after."""
        fd, name = tempfile.mkstemp(prefix="guildery-prompt-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            return spawn(Path(name))
        finally:
            Path(name).unlink(missing_ok=True)

    def log(self, text: str) -> None:
        """One line of tick.log, as `date -Iseconds` stamps it."""
        self._cfg.logs.mkdir(parents=True, exist_ok=True)
        with open(self._cfg.logs / "tick.log", "a", encoding="utf-8") as f:
            f.write(f"{self._clock().astimezone().isoformat(timespec='seconds')} {text}\n")

    def build(self, argv: list) -> int:
        """bin/build (see `_build`)."""
        from guildery.service._build import build
        return build(self, argv)

    # ------------------------------------------------------------------ pr-review

    def review(self, pr: str, spawn_opts: list) -> int:
        """bin/pr-review. 0 started (the session id on stdout); 1 no worktree, or gh could not say; 2 the fetch failed,
        5 the worktree diverged from origin or cannot fast-forward (`<why>: not reviewed`), the worktree untouched;
        else `guildery spawn`'s own code. A stack floor (the base is the head of an open PR): runtime/review-floor/pr<N>
        holds the PR below, for the sweep, and the prompt says so; auto/* is no floor, nor is anything when gh fails."""
        cfg = self._cfg
        try:
            view = self._gh.pr(pr, "headRefName,baseRefName")
            branch, base = view["headRefName"], view["baseRefName"]
        except (GithubError, KeyError, TypeError) as e:
            self.err(str(e))
            return 1
        floor = ""
        if not base.startswith("auto/"):
            try:
                floor = str(next(iter(self._gh.prs(head=base, state="open", fields="number") or []), {}).get("number") or "")
            except GithubError:
                floor = ""
        marker = self.runtime / "review-floor" / f"pr{pr}"
        if floor:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(floor + "\n")
        else:
            marker.unlink(missing_ok=True)
        issue = branch.split("-")[0]
        wt = self.worktrees / branch
        if not wt.is_dir():
            self.err(f"no worktree for {branch} at {wt}")
            return 1
        git = Git(wt)
        try:
            git.fetch(base)
        except GitError as e:
            self.err((e.stderr or str(e)).strip())
            return e.returncode or 1
        why = git.follow(branch)
        if why:
            self.err(f"{why}: not reviewed")
            return 2 if why.endswith("cannot fetch it from origin") else 5
        home = self._s.get("GUILDERY_HOME") or str(cfg.state)
        text = f"Review inklyne PR #{pr} ({branch})\n\n" + self.prompt_path("reviewer").read_text(encoding="utf-8", errors="replace")
        text += (f"\n## This run\n- GUILDERY_HOME: {home}\n- PR: #{pr} ({cfg.repo})\n- Issue: #{issue}\n"
                 f"- Branch: {branch} (worktree: {wt})\n- Release branch: {base}\n")
        if floor:
            text += f"- Stack floor: base {base} is the head of open PR #{floor}\n"
        scope = ["--item", f"pr-{pr}", "--release", base, "--dept", "qa"]
        if issue.isdigit():
            scope += ["--item", f"issue-{issue}"]
        return self.with_prompt(text, lambda f: self._call(
            [str(self.bin / "guildery"), "spawn", f"review-{pr}", *scope, "--cwd", str(wt), "--prompt-file", str(f), *spawn_opts]))
