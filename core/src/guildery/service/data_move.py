"""data_move: put an instance's data in its own folder, instance/<id>/data/ (git-ignored), once.

The Guildery's data (runtime/, the logs and journal of memory/, the mailboxes of bridge/, state/, the ledger) is not code and not
configuration. It belongs to one instance, so it lives under that instance: instance/<id>/data/<same path>. A folder is moved there and a
relative symbolic link is left at its old path, so nothing that reads `runtime/…` or `memory/log/…` changes. Only folders move: a file is
replaced, not rewritten, by the store (atomic rename), which would turn a link to a file into a plain file.

Dry by default: `plan()` says what it would do; `apply()` does it, and refuses while the tick holds runtime/tick.lock. Safe to repeat.
"""
from __future__ import annotations

import errno
import fcntl
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

DIRS = ("runtime", "state", "memory/log", "memory/journal", "operating/ledger", "operating/RELEASE_OFF", "operating/imagery",
        "bridge/inbox", "bridge/outbox", "bridge/briefs", "bridge/grills", "bridge/release-reviews", "bridge/straighten",
        "bridge/archives", "bridge/meetings", "bridge/conversations")


@dataclass(frozen=True)
class Step:
    rel: str
    action: str     # move | done | absent | conflict | foreign
    note: str = ""


@dataclass(frozen=True)
class Result:
    steps: tuple
    code: int       # 0 done or nothing to do, 1 refused


class DataMove:
    def __init__(self, home: Path | str, instance: Path | str):
        self.home, self.instance = Path(home), Path(instance)
        self.data = self.instance / "data"

    def _step(self, rel: str) -> Step:
        src, dst = self.home / rel, self.data / rel
        if src.is_symlink():
            return Step(rel, "done") if src.resolve() == dst.resolve() else Step(rel, "foreign", f"a link to {os.readlink(src)}")
        if not src.exists():
            return Step(rel, "absent")
        if not src.is_dir():
            return Step(rel, "foreign", "not a folder")
        if dst.exists() and any(dst.iterdir()):
            return Step(rel, "conflict", f"{dst} is not empty")
        return Step(rel, "move")

    def plan(self) -> tuple:
        return tuple(self._step(rel) for rel in DIRS)

    def apply(self) -> Result:
        steps = self.plan()
        bad = [s for s in steps if s.action in ("conflict", "foreign")]
        if bad:
            return Result(steps, 1)
        if any(s.action == "move" for s in steps) and self._tick_running():
            return Result(tuple(Step(s.rel, s.action, "the tick is running: stop it first") if s.action == "move" else s for s in steps), 1)
        for s in steps:
            if s.action != "move":
                continue
            src, dst = self.home / s.rel, self.data / s.rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                dst.rmdir()   # empty (checked by the plan)
            shutil.move(str(src), str(dst))
            os.symlink(os.path.relpath(dst, src.parent), src)
        return Result(self.plan(), 0)

    def _tick_running(self) -> bool:
        lock = self.home / "runtime/tick.lock"
        if not lock.exists():
            return False
        with open(lock, "a") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as e:
                return e.errno in (errno.EAGAIN, errno.EACCES)
            fcntl.flock(f, fcntl.LOCK_UN)
        return False
