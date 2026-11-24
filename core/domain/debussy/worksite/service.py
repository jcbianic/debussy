"""service: `Worksites`, where each owner works apart from every other (ADR 0083). It touches the disk and asks the module Git, the lock
of no ledger held: it has none.

    Worksites(root, pulls=)       `root`: where each owner has its folder (None: no folder is made); `pulls`: a pull request's state
    open(key, repositories)       the owner's folder and a work folder per repository, made now, empty; None when none can be made
    changes(branch, clones)       what the branch changed in each clone, `(prefix, path)`, read now
    tree(root)                    what git says of a tree now (`git.tree`); None when it says nothing
    pull(url, fresh)              the state of the pull request at `url`, as the module Git keeps it, anew if `fresh`; None when it cannot be said
    clear(key)                    the owner's folder gone, with all it holds"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Sequence
from pathlib import Path

from debussy import git
from debussy.git import Pull, Tree, branch_changes
from debussy.kernel.errors import DomainError
from debussy.worksite.model import Changes, Place, merged


class Worksites:
    def __init__(self, root: Path | None, pulls: Callable[[str, bool], Pull | None] = lambda url, fresh: None):
        self._root, self._pulls = root, pulls

    def open(self, key: str, repositories: Sequence[str]) -> Place | None:
        """The owner's folder, `<root>/<key>`, and in it a work folder per repository (its id, `work` for one that has none), made if
        they are not there, never emptied. None, and nothing said, when there is no root, no repository, or a folder cannot be made:
        its caller works where it worked before."""
        if self._root is None or not repositories:
            return None
        home = self._root / key
        works = tuple(home / (r or "work") for r in repositories)
        try:
            for work in works:
                work.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None
        return Place(home=str(home), works=tuple(map(str, works)))

    def changes(self, branch: str, clones: Sequence[tuple[str, Path]]) -> Changes:
        """What `branch` changed in each clone, by the prefix its files take (empty for the default repository's), read now by the module
        Git: a clone where git finds no such branch adds nothing; no branch anywhere, empty `Changes`."""
        return merged([(prefix, branch_changes(path, branch)) for prefix, path in clones])

    def tree(self, root: Path) -> Tree | None:
        """What git says now of the tree at `root` (its commit, whether it is dirty, its base, what it changed); None when it says nothing."""
        return git.tree(root)

    def pull(self, url: str, fresh: bool = False) -> Pull | None:
        """The state of the pull request at `url`, as the module Git keeps it a minute, read anew on GitHub if `fresh`: None when it
        cannot be said (not one of GitHub's, `gh` is not there or not logged in, the pull request is not visible to it)."""
        try:
            return self._pulls(url, fresh)
        except DomainError:
            return None

    def clear(self, key: str) -> None:
        """The owner's folder gone, with what it holds (its work folders and what was made in them): its owner is deleted. Nothing
        when it has none."""
        if self._root is not None:
            shutil.rmtree(self._root / key, ignore_errors=True)
