"""_work: the chantiers' own jobs on a product PR, reached through `PullRequests.chantiers()`.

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
