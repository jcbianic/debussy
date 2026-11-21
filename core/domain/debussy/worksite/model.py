"""model: what a worksite is, pure (ADR 0083): its place on the disk, and what its branch changed, read in every clone it works from.

Place      the owner's folder and its work folder for each repository, in the order the repositories were given
Changes    what a branch changed across the clones: the branch found, its files (those of a connected repository named by its id), its commit
merged(reads)   the `Changes` of the branch read in each clone, the first clone's files unprefixed, the first branch and commit found"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from debussy.git import BranchChanges, FilePatch


@dataclass(frozen=True)
class Place:
    home: str  # the owner's folder, out of any repository
    works: tuple[str, ...]  # a work folder per repository, in the order they were given, empty at its birth


@dataclass(frozen=True)
class Changes:
    branch: str = ""  # the branch found, empty: none in any clone
    files: tuple[FilePatch, ...] = ()
    commit: str = ""  # the branch's last commit, the short id, of the first clone that has it


def merged(reads: Sequence[tuple[str, BranchChanges | None]]) -> Changes:
    """The branch read in each clone, by the prefix of its files (empty for the default repository, else the repository's id): its files
    together, a connected repository's prefixed (`api/src/x.py`), and the branch and the commit of the first clone that has one."""
    branch, files, commit = "", list[FilePatch](), ""
    for prefix, changes in reads:
        if changes is None:
            continue
        files += [replace(f, path=f"{prefix}/{f.path}") if prefix else f for f in changes.files]
        branch, commit = branch or changes.branch, commit or changes.commit
    return Changes(branch=branch, files=tuple(files), commit=commit)
