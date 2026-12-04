"""_process: the one place Debussy starts `git` (`gh` has its own, in github.py), private to the module Git. A file of the module asks
`git(...)` and reads a `Done`; what a failure means (an empty answer, NOT_FOUND, refused) is its caller's, said once there.

    git(*args, folder=None, timeout=TIMEOUT)   `git -C folder <args>` (`git <args>` with no folder), captured, never prompting; a git that
                                               cannot run or does not answer in time is a `Done` that failed, not an exception
    content(*args, folder)                     what `git -C folder <args>` prints as bytes (a file's content, not text); None when it fails
    DEFAULT_BRANCHES                           the names a remote's default branch is looked for under, in order (ADR 0105, D4)

The delay is 30 s: a read of a clone or a remote that takes longer is not answering, and what waits behind it (a page, a pass) must
not. A caller whose work is longer says so (`draft.publish`: a push is the network, 60 s; `clone`: a whole copy, 120 s)."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

TIMEOUT = 30.0
# Where a remote's default branch is looked for, in order: `origin/HEAD`, which a clone has and a repository pushed from where it was
# created has not, then the name a default branch goes by. The one found is the one named: nothing stands in for another (ADR 0105).
DEFAULT_BRANCHES = ("HEAD", "main")


@dataclass(frozen=True)
class Done:
    code: int  # git's exit code; -1 when it could not run or did not answer in time
    out: str
    err: str  # what it said on its errors, or why it could not run

    @property
    def ok(self) -> bool:
        return self.code == 0

    @property
    def said(self) -> str:
        """The last line git said (its errors first), or why it could not run; empty when it said nothing."""
        return (self.err.strip().splitlines() or self.out.strip().splitlines() or [""])[-1]


def _run[T: (str, bytes)](args: tuple[str, ...], folder: Path | None, timeout: float, text: type[T]) -> subprocess.CompletedProcess[T]:
    """`git`, started: the one `subprocess.run` of the module, its output captured as `text` (str) or as bytes."""
    argv = ["git", *(["-C", str(folder)] if folder is not None else []), *args]
    return subprocess.run(
        argv, capture_output=True, text=text is str, timeout=timeout, check=False, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    )


def git(*args: str, folder: Path | None = None, timeout: float = TIMEOUT) -> Done:
    try:
        r = _run(args, folder, timeout, str)
    except (OSError, subprocess.TimeoutExpired) as e:
        return Done(-1, "", f"git : {e}")
    return Done(r.returncode, r.stdout, r.stderr)


def content(*args: str, folder: Path) -> bytes | None:
    try:
        r = _run(args, folder, TIMEOUT, bytes)
    except OSError, subprocess.TimeoutExpired:
        return None
    return r.stdout if r.returncode == 0 else None
