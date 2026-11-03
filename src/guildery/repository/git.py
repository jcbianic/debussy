"""git: the Guildery's one door to git, for the scripts that rebase and push release branches.

A `Git` is bound to one checkout (or worktree); seven verbs. Reads go through `read`, which
only runs the read-only subcommands below (and two named forms, `branch --show-current` and `patch-id <range>`); every
other command is a named verb that cannot do harm by construction: `push` only ever pushes with an explicit
`--force-with-lease=<branch>:<expected>` (never a bare force, never to a ref the caller
did not read first), `rebase` aborts itself on a conflict, `worktree` only creates, moves
detached heads or removes a throwaway. Nothing here runs `reset --hard`. Every failure is a `GitError`.

    g = Git("/path/to/checkout")
    wt = Git(g.worktree(path, "origin/release/1.2.3"))
    wt.fetch("main")
    if (stop := wt.rebase("origin/main")):
        ...stop.files, stop.error
    err = wt.push("HEAD", "release/1.2.3", expect=old)
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

READ_ONLY = frozenset({
    "rev-parse", "rev-list", "diff", "diff-tree", "show", "log", "ls-tree", "ls-remote", "ls-files", "merge-base",
    "cherry", "range-diff", "status", "show-ref", "for-each-ref", "cat-file", "commit-tree", "remote",
})


class GitError(RuntimeError):
    """A git command that failed; `returncode` and `stderr` are git's."""

    def __init__(self, message: str, returncode: int = 1, stderr: str = ""):
        super().__init__(message)
        self.returncode, self.stderr = returncode, stderr


class Refusal(str):
    """What `Git.push` says when git refused: its message, and its exit code as `returncode`."""
    returncode: int

    def __new__(cls, text: str, returncode: int = 1):
        self = super().__new__(cls, text)
        self.returncode = returncode
        return self


@dataclass(frozen=True)
class Conflict:
    """A rebase that stopped (and was aborted): the files in conflict, git's error."""
    files: list[str]
    error: str


class Git:
    def __init__(self, cwd: str | Path, *, exe: str = "git", timeout: float = 120):
        self.cwd, self.exe, self.timeout = Path(cwd), exe, timeout

    def read(self, *args: str, strip: bool = True) -> str:
        """stdout of a read-only subcommand (`worktree list` included); GitError on failure or on any other subcommand.
        `read("branch", "--show-current")` is the branch checked out here: "" when detached or not a repository, never an
        error (no other form of `branch` is readable: git branch can delete). `read("patch-id", "main...feat")` is the stable
        patch id of `git diff <range>` (`| git patch-id --stable`), what bin/tick compares a validated branch with: "" when
        there is no change or git fails, never an error."""
        sub = args[0] if args else ""
        if sub == "patch-id" and len(args) == 2:
            return self._patch_id(args[1])
        if args == ("branch", "--show-current"):
            p = self._run(*args, check=False)
            return p.stdout.strip() if p.returncode == 0 else ""
        if sub not in READ_ONLY and args[:2] != ("worktree", "list"):
            raise GitError(f"git {sub}: not a read-only command (use a verb of Git)")
        out = self._run(*args).stdout
        return out.strip() if strip else out

    def fetch(self, *refspecs: str, prune: bool = False) -> None:
        """`git fetch -q origin <refspecs>` (`--prune`: the remote-tracking refs of branches gone from origin go too)."""
        self._run("fetch", "-q", *(("--prune",) if prune else ()), "origin", *refspecs)

    def follow(self, branch: str) -> str:
        """Bring this checkout to what was pushed on origin's `branch`, fast-forward only (bin/lib/follow-origin.sh):
        "" when it is at origin/<branch> or ahead of it, else why not (the fetch failed; the two have diverged; the
        fast-forward was refused), the checkout untouched. Never resets, never forces."""
        if self._run("fetch", "-q", "origin", branch, check=False).returncode:
            return f"{branch}: cannot fetch it from origin"
        if self._run("merge-base", "--is-ancestor", f"origin/{branch}", "HEAD", check=False).returncode == 0:
            return ""
        if self._run("merge-base", "--is-ancestor", "HEAD", f"origin/{branch}", check=False).returncode:
            return f"{branch}: the worktree and origin/{branch} have diverged"
        p = self._run("merge", "-q", "--ff-only", f"origin/{branch}", check=False)
        if p.returncode:
            text = " ".join((p.stderr or p.stdout).split())[:300]
            return f"{branch}: fast-forward to origin/{branch} refused ({text})"
        return ""

    def worktree(self, path: str | Path, rev: str | None, *, branch: bool = False, scrub: bool = False) -> Path:
        """A worktree of this checkout at `path`, detached at `rev` (on the branch `rev` with `branch=True`):
        created, or if it exists moved to `rev` (detached: `worktree(path, "HEAD")` detaches a worktree where it is). A stale registration of a deleted folder is pruned.
        `scrub` (a deploy's throwaway worktree, never a developer's): an existing one is forced to `rev` and cleaned of
        what git does not track (`checkout -f`, `clean -fdq`); a folder without a `.git` of its own is not a worktree
        (git would reach the checkout around it): it is dropped and made again. Returns `path`.
        `rev=None` removes the worktree instead (`git worktree remove --force <path>`: it and what is in it, gone; a
        deploy's, which holds nothing of anyone's)."""
        path = Path(path)
        if rev is None:
            self._run("worktree", "remove", "--force", str(path))
            return path
        if scrub and path.is_dir() and not (path / ".git").exists():
            shutil.rmtree(path)
        if path.is_dir():
            if scrub:
                inner = Git(path, exe=self.exe, timeout=self.timeout)
                inner._run("checkout", "-q", "--detach", "-f", rev)
                inner._run("clean", "-fdq")
            elif not branch:
                Git(path, exe=self.exe, timeout=self.timeout)._run("checkout", "-q", "--detach", rev)
            return path
        add = ["worktree", "add", "-q", *(() if branch else ("--detach",)), str(path), rev]
        try:
            self._run(*add)
        except GitError:
            self._run("worktree", "prune")   # a registration whose folder was deleted
            self._run(*add)
        return path

    def branch_worktree(self, path: str | Path, branch: str, base: str) -> Path:
        """A worktree of this checkout at `path` on `branch`: the branch made from `base` when it does not exist yet,
        taken up as it is when it does (an improvement started again). A worktree already at `path` is left alone.
        Never moves an existing branch, never forces. Returns `path`."""
        path = Path(path)
        if path.is_dir() and (path / ".git").exists():
            return path
        exists = self._run("rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).returncode == 0
        add = ["worktree", "add", "-q", *(() if exists else ("-b", branch)), str(path), *((branch,) if exists else (base,))]
        try:
            self._run(*add)
        except GitError:
            self._run("worktree", "prune")   # a registration whose folder was deleted
            self._run(*add)
        return path

    def blob(self, rev: str, path: str) -> bytes:
        """The bytes of `path` as `rev` has it (`git show rev:path`, binary-safe: a screenshot is not text)."""
        try:
            p = subprocess.run([self.exe, "-C", str(self.cwd), "show", f"{rev}:{path}"], capture_output=True,
                               timeout=self.timeout, stdin=subprocess.DEVNULL)
        except (subprocess.TimeoutExpired, OSError) as e:
            raise GitError(f"git show {rev}:{path}: {e}", 124) from e
        if p.returncode:
            raise GitError(f"git show {rev}:{path}: {p.stderr.decode(errors='replace').strip()[:300]}", p.returncode)
        return p.stdout

    def drop_remote(self, branch: str) -> bool:
        """Delete a `report/*` branch from origin (what an improvement's cloud session pushed to say it was done, once
        read). Refused for any other branch: this is not a way to delete one. True when it is gone."""
        if not branch.startswith("report/") or ".." in branch:
            raise GitError(f"drop_remote: {branch} is not a report/* branch, refused")
        return self._run("push", "-q", "origin", "--delete", branch, check=False).returncode == 0

    def rebase(self, onto: str, *, base: str | None = None) -> Conflict | None:
        """`git rebase <onto>` (`--onto <onto> <base>` with a base). None when it went through; else the rebase is
        aborted and the files in conflict and git's error come back."""
        p = self._run("rebase", *(("--onto", onto, base) if base else (onto,)), check=False)
        if p.returncode == 0:
            return None
        files = self._run("diff", "--name-only", "--diff-filter=U", check=False).stdout.split()
        self._run("rebase", "--abort", check=False)
        return Conflict(files, (p.stderr or p.stdout).strip()[:300])

    def push(self, src: str, branch: str, *, expect: str | None) -> str | None:
        """Push `src` to origin's `branch` iff the branch is still at `expect` (--force-with-lease, never a bare
        force); `expect=None` is the plain push of bin/sync, which a non-fast-forward refuses (never forced either).
        None when pushed, else git's refusal (a `Refusal`: a str with git's exit code as `returncode`)."""
        if expect is not None and not expect:
            raise GitError("push: no expected sha for the lease, refused")
        lease = [] if expect is None else [f"--force-with-lease={branch}:{expect}"]
        p = self._run("push", "-q", *lease, "origin", f"{src}:refs/heads/{branch}", check=False)
        return None if p.returncode == 0 else Refusal((p.stderr or p.stdout).strip()[:300], p.returncode)

    def _patch_id(self, rev_range: str) -> str:
        try:
            diff = subprocess.run([self.exe, "-C", str(self.cwd), "diff", rev_range], capture_output=True,
                                  timeout=self.timeout, stdin=subprocess.DEVNULL)
            if diff.returncode or not diff.stdout:
                return ""
            out = subprocess.run([self.exe, "-C", str(self.cwd), "patch-id", "--stable"], input=diff.stdout,
                                 capture_output=True, timeout=self.timeout)
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return out.stdout.decode(errors="replace").split(" ")[0].strip() if out.returncode == 0 else ""

    def _run(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        try:
            p = subprocess.run([self.exe, "-C", str(self.cwd), *args], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=self.timeout, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as e:
            raise GitError(f"git {args[0]}: timed out after {self.timeout:g}s", 124) from e
        except OSError as e:
            raise GitError(f"git {args[0]}: {e}", 127) from e
        if check and p.returncode:
            raise GitError(f"git {' '.join(args)}: {p.stderr.strip()[:300]}", p.returncode, p.stderr)
        return p
