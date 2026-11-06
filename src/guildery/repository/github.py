"""github: the Guildery's one door to GitHub.

`Github` is the port (seven verbs); `GhCli` is the production adapter (the `gh`
CLI, with three more: `graphql`, `edit`, `comment`), `repository.github_fake.FakeGithub` the in-memory one. Every caller used to
carry its own `subprocess.run(["gh", ...])` wrapper and its own listing of the
open PRs; they all go through here, so a timeout, a lock, a failure message and
a short cache are decided once.

    gh = GhCli("owner/repo")
    for pr in gh.prs(base="release/1.2.3", fields="number,headRefName"): ...
    gh.merge(42, sha=head)          # squash, refused by GitHub if the head moved

Every failure (gh missing, non-zero exit, timeout, unreadable answer) is a
`GithubError`, a RuntimeError.
"""
from __future__ import annotations

import json
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any, Protocol

GH_LOCK = threading.RLock()   # one gh call at a time per process: they share one rate limit and one token


class GithubError(RuntimeError):
    """A GitHub call that failed, timed out or answered something unreadable."""


class Github(Protocol):
    def prs(self, *, base: str | None = None, head: str | None = None, state: str = "open",
            label: str | None = None, fields: str, limit: int = 100, author: str | None = None) -> list[dict]:
        """PRs, newest first; `state` open|closed|merged|all; `fields` gh's --json list."""

    def pr(self, ref: int | str, fields: str) -> dict:
        """One PR by number or head branch."""

    def issues(self, *, milestone: str | None = None, state: str = "open", label: str | None = None, search: str | None = None,
               fields: str, limit: int = 100) -> list[dict]:
        """Issues, newest first: those of a milestone (its title), of a label, or matching a GitHub `search` (`sort:updated-desc`)."""

    def api(self, path: str, *, paginate: bool = False, method: str = "GET", fields: dict[str, str] | None = None) -> Any:
        """A REST call (`repos/o/r/milestones?state=open`); paginated: one flat list. A write (`method` POST or
        PATCH, `fields` its form fields) is for what no other verb says (a milestone's title, a branch's name)."""

    def merge(self, n: int, *, sha: str) -> None:
        """Squash-merge PR `n` if its head is still `sha`."""

    def edit_body(self, n: int, body: str) -> None:
        """Replace PR `n`'s description."""

    def ready(self, n: int) -> None:
        """Take PR `n` out of draft."""


class GhCli:
    """The `gh` CLI as a Github. `gh` is looked up in PATH unless `exe` says otherwise; reads are
    answered from a `ttl`-second cache (any write empties it)."""

    def __init__(self, repo: str, *, exe: str = "gh", timeout: float = 60, ttl: float = 5.0,
                 clock: Callable[[], float] = time.monotonic):
        self.repo, self.exe, self.timeout, self.ttl, self._clock = repo, exe, timeout, ttl, clock
        self._cache: dict[tuple, tuple[float, Any]] = {}

    # -- reads
    def prs(self, *, base=None, head=None, state="open", label=None, fields, limit=100, author=None):
        args = ["pr", "list", "-R", self.repo]
        for flag, value in (("--base", base), ("--head", head), ("--label", label), ("--author", author)):
            if value:
                args += [flag, value]
        return self._json([*args, "--state", state, "--limit", str(limit), "--json", fields])

    def pr(self, ref, fields):
        return self._json(["pr", "view", str(ref), "-R", self.repo, "--json", fields])

    def issues(self, *, milestone=None, state="open", label=None, search=None, fields, limit=100):
        args = ["issue", "list", "-R", self.repo]
        for flag, value in (("--milestone", milestone), ("--label", label)):
            if value:
                args += [flag, value]
        args += ["--state", state, "--limit", str(limit)]
        if search:
            args += ["--search", search]
        return self._json([*args, "--json", fields])

    def api(self, path, *, paginate=False, method="GET", fields=None):
        if method != "GET":
            typed = [a for k, v in (fields or {}).items()   # a boolean goes typed (-F true/false), the rest as a string (-f)
                     for a in (("-F", f"{k}={str(v).lower()}") if isinstance(v, bool) else ("-f", f"{k}={v}"))]
            out = self._run(["api", "-X", method, path, *typed], cache=False)
            try:
                return json.loads(out or "null")
            except ValueError:
                return None
        if not paginate:
            return self._json(["api", path])
        out = self._run(["api", path, "--paginate", "--jq", ".[]"], cache=True)   # one JSON value per line
        try:
            return [json.loads(line) for line in out.splitlines() if line.strip()]
        except ValueError as e:
            raise GithubError(f"gh api {path}: unreadable answer ({e})") from e

    def graphql(self, query, **variables):
        """`gh api graphql`: an int variable goes typed (-F), any other as a string (-f)."""
        args = ["api", "graphql"]
        for k, v in variables.items():
            args += ["-F" if isinstance(v, int) else "-f", f"{k}={v}"]
        return self._json([*args, "-f", f"query={query}"])

    # -- writes
    def merge(self, n, *, sha):
        self._run(["pr", "merge", str(n), "-R", self.repo, "--squash", "--match-head-commit", sha], cache=False)

    def edit_body(self, n, body):
        self._run(["pr", "edit", str(n), "-R", self.repo, "--body-file", "-"], cache=False, stdin=body)

    def ready(self, n):
        self._run(["pr", "ready", str(n), "-R", self.repo], cache=False)

    def edit(self, n, *, milestone=None, add_labels=(), remove_labels=()):
        args = ["pr", "edit", str(n), "-R", self.repo]
        for flag, values in (("--add-label", add_labels), ("--remove-label", remove_labels)):
            for v in values:
                args += [flag, v]
        if milestone:
            args += ["--milestone", milestone]
        self._run(args, cache=False)

    def comment(self, n, body):
        self._run(["pr", "comment", str(n), "-R", self.repo, "--body-file", "-"], cache=False, stdin=body)

    # -- inside
    def _json(self, args: list[str]):
        out = self._run(args, cache=True)
        try:
            return json.loads(out or "null")
        except ValueError as e:
            raise GithubError(f"gh {' '.join(args[:2])}: unreadable answer ({e})") from e

    def _run(self, args: list[str], *, cache: bool, stdin: str | None = None) -> str:
        key = tuple(args)
        with GH_LOCK:
            if cache and self.ttl > 0 and (hit := self._cache.get(key)) and self._clock() - hit[0] < self.ttl:
                return hit[1]
            try:
                feed = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
                p = subprocess.run([self.exe, *args], capture_output=True, text=True, timeout=self.timeout, **feed)
            except subprocess.TimeoutExpired as e:
                raise GithubError(f"gh {' '.join(args[:2])}: timed out after {self.timeout:g}s") from e
            except OSError as e:
                raise GithubError(f"gh {' '.join(args[:2])}: {e}") from e
            if p.returncode:
                raise GithubError(f"gh {' '.join(args[:3])}: {(p.stderr or p.stdout).strip()[:300]}")
            if cache:
                self._cache[key] = (self._clock(), p.stdout)
            else:
                self._cache.clear()
            return p.stdout
