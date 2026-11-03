"""checkout: the one door to git for a landing (bin/land): every git command of the home and of the worktrees it lands,
and only those that cannot destroy work.

A `Checkout` is bound to one folder. `run` answers any git command as an `Answer` (code, out, err), never an exception,
as a shell would; but it REFUSES (ValueError) `reset`, `push`, `clean` and every `--force`, `-f`, `--hard`: a landing never
resets, never forces, never reaches the remote. The one forced removal is `drop_throwaway`, for the detached worktree a
landing made itself to run the whole suite.

    g = Checkout(home)
    g.out("rev-parse", "main")                  # stdout without its trailing newline, "" on a failure
    g.ok("merge-base", "--is-ancestor", a, b)   # exit code 0?
    g.show(rev, path)                           # the file's bytes at rev, None when it is not there
    g.merges(current, base, other)              # would `current` merge with the change base -> other? (git merge-file)
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from guildery.repository.command import Answer, run

_FORBIDDEN_COMMANDS = frozenset({"reset", "push", "clean"})
_FORBIDDEN_FLAGS = frozenset({"--force", "-f", "--hard", "--force-with-lease"})


class Checkout:
    def __init__(self, path: "str | Path", *, exe: str = "git"):
        self.path, self.exe = Path(path), exe

    def run(self, *args: str) -> Answer:
        """`git -C <path> <args>` with its stdin closed. ValueError for a command or a flag that could destroy work."""
        flags = args[:args.index("--")] if "--" in args else args
        if (args and args[0] in _FORBIDDEN_COMMANDS) or any(a in _FORBIDDEN_FLAGS for a in flags):
            raise ValueError(f"git {' '.join(args[:2])}: a landing never resets, forces or pushes")
        return run([self.exe, "-C", str(self.path), *args])

    def out(self, *args: str) -> str:
        """stdout without its trailing newlines; "" when the command failed."""
        a = self.run(*args)
        return a.out.rstrip("\n") if a.code == 0 else ""

    def ok(self, *args: str) -> bool:
        return self.run(*args).code == 0

    def show(self, rev: str, path: str) -> "bytes | None":
        """The bytes of `path` at `rev`, None when it is not in that revision."""
        p = subprocess.run([self.exe, "-C", str(self.path), "show", f"{rev}:{path}"], capture_output=True,
                           stdin=subprocess.DEVNULL)
        return p.stdout if p.returncode == 0 else None

    def merges(self, current: "str | Path", base: bytes, other: bytes) -> bool:
        """Would the file `current` merge cleanly with the change base -> other (the 3-way merge a stash pop does)?"""
        with tempfile.TemporaryDirectory(prefix="land-merge-") as d:
            (Path(d) / "base").write_bytes(base)
            (Path(d) / "other").write_bytes(other)
            p = subprocess.run([self.exe, "merge-file", "-p", "--quiet", str(current), str(Path(d) / "base"),
                                str(Path(d) / "other")], capture_output=True, stdin=subprocess.DEVNULL)
        return p.returncode == 0

    def drop_throwaway(self, path: "str | Path") -> None:
        """Remove a worktree this landing made for itself and whatever its tests left in it (forced: nobody's work is there)."""
        a = run([self.exe, "-C", str(self.path), "worktree", "remove", "--force", str(path)])
        if a.code:
            import shutil
            shutil.rmtree(path, ignore_errors=True)
            run([self.exe, "-C", str(self.path), "worktree", "prune"])
