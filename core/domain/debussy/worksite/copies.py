"""copies: the seat's copies of the repositories it reads (ADR 0103 D6, amended), one per `owner/name` under `<root>`, whole (every
branch, no working tree), shared by every owner that names the repository, and never an owner's clone. An adapter: a folder, a lock, a
thread, and the module Git, which alone runs `git`.

    Copies(root, url_of).fresh(clone)   the clone's `origin` fetched at most once a minute, with no prune (ADR 0103 D6); whether the last fetch that
                                    worked is under a minute old. Its marks are `<root>/.clones/<fingerprint of the path>.{fetched,failed,lock}`
    Copies(root, url_of).of(name)   the folder of the copy of `owner/name`, fetched at most once a minute; None while there is none (its
                                    first clone runs in a thread of its own), when it cannot be made (tried again after a minute), or when
                                    `name` is no `owner/name`

A copy has a `flock` (`.<owner>.<name>.lock`) that whoever clones or fetches holds: a process that loses it reads what is there and fetches
nothing. When a copy was last fetched is the mtime of its `.fetched` file, which every process shares; a failure leaves a `.failed` file
whose mtime bounds the tries to one a minute."""

from __future__ import annotations

import fcntl
import hashlib
import re
import shutil
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import IO

from debussy import git
from debussy.kernel.errors import DomainError

EVERY = 60.0
_NAME = re.compile(r"[a-z0-9._-]+/[a-z0-9._-]+")


def github(name: str) -> str:
    return f"https://github.com/{name}.git"


class Copies:
    def __init__(self, root: Path, url_of: Callable[[str], str] = github):
        self._root, self._url_of = root, url_of

    def of(self, name: str) -> Path | None:
        name = name.lower()  # GitHub names are case-insensitive: one folder for any spelling
        if not _NAME.fullmatch(name) or {".", ".."} & set(name.split("/")):
            return None
        owner, repo = name.split("/")
        folder = self._root / owner / repo
        hidden = f".{owner}.{repo}"
        failed, fetched = self._root / f"{hidden}.failed", self._root / f"{hidden}.fetched"
        if folder.is_dir():
            if (
                not fetched.exists() and self._lock(hidden) is None
            ):  # the first clone holds the lock and the folder is half there: not a copy yet
                return None
            self._fetch(folder, hidden, prune=True)
            return folder
        if _age(failed) >= EVERY and (held := self._lock(hidden)):
            threading.Thread(target=self._make, args=(name, folder, fetched, failed, held), daemon=True).start()
        return None

    def fresh(self, clone: Path) -> bool:
        """The clone fetched now if its last fetch and its last failed try are a minute old or more; whether its last fetch that worked is under
        a minute old. No prune: the `origin/…` of a merged branch stays, and so does the diff it made. The marks are ours, under
        `.clones/`: the clone gets what `git fetch` writes there and nothing else."""
        hidden = f".clones/{hashlib.sha1(str(clone).encode()).hexdigest()[:16]}"
        self._fetch(clone, hidden, prune=False)
        return _age(self._root / f"{hidden}.fetched") < EVERY

    def _fetch(self, folder: Path, hidden: str, prune: bool) -> None:
        """`folder` fetched under its lock if it was last fetched, and last tried in vain, a minute ago or more; marked either way. A process
        that loses the lock fetches nothing."""
        fetched, failed = self._root / f"{hidden}.fetched", self._root / f"{hidden}.failed"
        if _age(fetched) >= EVERY and _age(failed) >= EVERY and (held := self._lock(hidden)):
            with held:
                (fetched if git.refresh(folder, prune) else failed).touch()

    def _lock(self, hidden: str) -> IO[str] | None:
        """The copy's lock, taken now; None when another process or thread holds it."""
        (self._root / f"{hidden}.lock").parent.mkdir(parents=True, exist_ok=True)
        f = (self._root / f"{hidden}.lock").open("a")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            return None
        return f

    def _make(self, name: str, folder: Path, fetched: Path, failed: Path, held: IO[str]) -> None:
        """The first clone (which says when it was read: it has fetched); the lock released at the end, a failure marked."""
        with held:
            if folder.is_dir():  # made between `of`'s look and its lock: a second clone would fail onto it, then erase it
                return
            try:
                shutil.rmtree(folder.with_name(f".{folder.name}.tmp"), ignore_errors=True)  # an orphan: its lock is ours
                git.clone(self._url_of(name), folder, whole=True)
                fetched.touch()
            except DomainError, OSError:
                failed.touch()
                with suppress(OSError):
                    shutil.rmtree(folder, ignore_errors=True)


def _age(path: Path) -> float:
    """The seconds since `path` was written; infinite when it is not there."""
    try:
        return time.time() - path.stat().st_mtime
    except OSError:
        return float("inf")
