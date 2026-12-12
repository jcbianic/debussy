"""branch: what a head changed against a base, read from a clone: `git diff <base>...<head>`, both found by the refs asked of it. The
text is read here and understood by `patch`. What a branch is the work of, and which refs to ask for, is its caller's (ADR 0103).

    Ref(name, prefix)                  a ref asked of a clone: empty `name`, the remote's default branch (`origin/HEAD`, else `origin/main`);
                                       `prefix`, the newest branch `name` or `name-…`, local then on `origin/`;
                                       else the exact name: a head's local then `origin/`, a base's `origin/` then local
    local(ref, branches)               the local branch `ref` finds among `branches`, by the same rule; empty for none
    claimed(refs, branches)            every local branch some ref finds, a prefix finding all of its branches (not the newest alone), by
                                       the same predicate as `local`
    branch_changes(repo, head, base)   the two refs found (or not, with where each was looked for), the head's files as numbered rows and
                                       its last commit. Raises nothing, returns no None: git that does not answer is `answered=False`

A clone's refs are listed once (`refs/heads` and `refs/remotes/origin`) and the refs are resolved here, in Python: a name received is
compared with the list and never passed to git, only a ref found in it is. The diff runs on full refs, with no fallback base: with
either ref missing, no file."""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from debussy.git._process import DEFAULT_BRANCHES, git
from debussy.git.patch import FilePatch, parse
from debussy.git.repository import head as commit_of
from debussy.kernel.clock import stamp

_HEADS, _ORIGIN = "refs/heads/", "refs/remotes/origin/"


@dataclass(frozen=True)
class Ref:
    """A ref asked of a clone. `name` empty: the remote's default branch (`origin/HEAD`, else `origin/main`). `prefix`: the newest branch named `name` or `name-…`, local first,
    then `refs/remotes/origin/` (the default of a head). Otherwise the exact name: for a head `refs/heads/<name>`, then
    `refs/remotes/origin/<name>`; for a base the other way round (ADR 0103, D4)."""

    name: str = ""
    prefix: bool = False


@dataclass(frozen=True)
class Found:
    name: str  # the ref found, as a short name (`card-7-work`, `origin/fix/4575`, `origin/HEAD`); empty: not found
    looked: tuple[str, ...]  # where it was looked for, in order (`refs/heads/card-7`, `refs/heads/card-7-*`)
    remote: bool = False  # found on `refs/remotes/origin/…` only: as fresh as the clone's last fetch


@dataclass(frozen=True)
class BranchChanges:
    head: Found
    base: Found
    files: tuple[FilePatch, ...]  # what the head changed against the base, three lines of context; empty if either ref is missing
    commit: str  # the head's last commit, the short id; empty if git cannot say
    answered: bool = True  # False: git does not answer in this folder (absent, not a repository): the clone is not reached
    fetched_at: str = ""  # the clone's last fetch (the stamp of its FETCH_HEAD); empty: unknown

    @property
    def branch(self) -> str:
        return self.head.name


def _short(ref: str) -> str:
    return ref.removeprefix(_HEADS) if ref.startswith(_HEADS) else ref.removeprefix("refs/remotes/")


def _named(ref: Ref, listed: str, where: str) -> bool:
    """Whether the full ref `listed` is the one of `where` that a prefix `ref` names: `name` itself or `name-…`. The one predicate of a prefix."""
    return listed == f"{where}{ref.name}" or listed.startswith(f"{where}{ref.name}-")


def _find(ref: Ref, listed: list[str], first: str = _HEADS) -> tuple[str, tuple[str, ...]]:
    """The full ref found in `listed` (newest first) and the places looked for, in order; the ref is empty when none is there. `first`: the place an
    exact name is looked for first (`_HEADS` for a head, `_ORIGIN` for a base: the local branch of a base is nobody's to keep up to date)."""
    places: tuple[str, ...]
    if not ref.name:
        places = tuple(f"{_ORIGIN}{name}" for name in DEFAULT_BRANCHES)
    elif ref.prefix:
        places = (f"{_HEADS}{ref.name}", f"{_HEADS}{ref.name}-*", f"{_ORIGIN}{ref.name}", f"{_ORIGIN}{ref.name}-*")
        for where in (_HEADS, _ORIGIN):  # the local branch first, then what was pushed; the newest of each (the list is newest first)
            found = next((r for r in listed if _named(ref, r, where)), "")
            if found:
                return found, places
        return "", places
    else:
        places = tuple(f"{where}{ref.name}" for where in ((_HEADS, _ORIGIN) if first == _HEADS else (_ORIGIN, _HEADS)))
    return next((p for p in places if p in listed), ""), places


def local(ref: Ref, branches: Sequence[str]) -> str:
    """The local branch `ref` finds among `branches` (names, newest first), by the rule a diff reads a head by: the exact name, or for a
    prefix the newest `name` or `name-…`. Empty for none: a head that is on `origin/` alone ties nothing."""
    found, _ = _find(ref, [f"{_HEADS}{b}" for b in branches])
    return found.removeprefix(_HEADS)


def claimed(refs: Sequence[Ref], branches: Sequence[str]) -> frozenset[str]:
    """Every local branch among `branches` that some ref of `refs` finds, by the rule of `local`, a prefix finding all of its branches and
    not only the newest: the branches a card's name owns (`card-7`, `card-7-t1`, never `card-70`)."""
    return frozenset(b for r in refs for b in (branches if r.prefix and r.name else ()) if _named(r, f"{_HEADS}{b}", _HEADS)) | frozenset(
        filter(None, (local(r, branches) for r in refs if not r.prefix))
    )


_DEFAULT = Ref()


def branch_changes(repo: Path, head: Ref, base: Ref = _DEFAULT) -> BranchChanges:
    listed = git("for-each-ref", "--sort=-committerdate", "--format=%(refname)", "refs/heads", "refs/remotes/origin", folder=repo)
    refs = listed.out.split() if listed.ok else []
    h, h_looked = _find(head, refs)
    b, b_looked = _find(base, refs, _ORIGIN)
    if not listed.ok:
        return BranchChanges(Found("", h_looked), Found("", b_looked), (), "", answered=False)
    files: tuple[FilePatch, ...] = ()
    if h and b:
        diff = git("diff", "--no-color", "-U3", f"{b}...{h}", folder=repo)
        files = tuple(parse(diff.out)) if diff.ok else ()
    commit = (commit_of(repo, h) or "") if h else ""
    return BranchChanges(
        Found(_short(h) if h else "", h_looked, h.startswith(_ORIGIN)),
        Found(_short(b) if b else "", b_looked, b.startswith(_ORIGIN)),
        files,
        commit,
        fetched_at=fetched(repo),
    )


def fetched(repo: Path) -> str:
    """The stamp of the clone's last fetch (the mtime of its FETCH_HEAD); empty when the file is not there or git cannot say."""
    at = git("--no-optional-locks", "rev-parse", "--path-format=absolute", "--git-path", "FETCH_HEAD", folder=repo)
    try:
        return stamp(os.stat(at.out.strip()).st_mtime) if at.ok and at.out.strip() else ""
    except OSError:
        return ""
