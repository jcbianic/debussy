"""repository: what is asked of a repository as git keeps it, for Debussy's own versions and for the steps `debussy test` runs: the
tags a remote repository publishes, a git command in a checkout, the command that brings a checkout up to date, and the root of the
tree a folder is in (a look at the folders, no process).

    tags(url)              the names of the tags `url` publishes (`git ls-remote --tags --refs`, nothing fetched); NOT_FOUND
                           (UPSTREAM) with why when it does not answer
    head(repo, ref)        the short id of the commit `ref` (HEAD) is at; None when git cannot say, never raises
    run(checkout, *args)   what `git -C checkout <args>` prints; NOT_FOUND (UPSTREAM) with why when it fails or cannot run: a debt
                           of the dev mode (ADR 0064 D2), see its docstring
    PULL                   the command that brings a checkout up to date with the branch it follows, fast-forward only
    clone(url, folder)     a shallow copy of `url` in `folder`; NOT_FOUND (UPSTREAM) with why when it fails (a library of skills)
    update(folder)         that copy brought up to date with the branch it follows, fast-forward only
    root(folder)           the root of the tree `folder` is in, or None when it is in none
    revision(repo, ref)    the full id `ref` names in a copy (a commit, or `<commit>:<path>`: a folder's tree at that commit), or None
    fetch(repo, commit)    that commit had in a shallow copy, fetched from its remote when it is not there; False when it cannot be
    export(repo, commit, path, folder)    a folder of the copy as it is at a commit, written in `folder` (a skill pulled, ADR 0077)
    changes(repo, old, new, path)         the diff of a folder between two commits, line by line (a skill's update)
    blob(repo, commit, path, limit)       a file of the copy as it is at a commit, its bytes; None when it is no file there; INVALID (TOO_BIG)
                                          when it is over `limit` bytes, its size read before its content (an avatar pulled, ADR 0088)"""

from __future__ import annotations

import re
import tarfile
from pathlib import Path

from debussy.git._process import content, git
from debussy.kernel.errors import invalid, not_found

CLONE_TIMEOUT = 120.0  # a whole copy of a repository, not a question: longer than the launcher's default
PULL = ("git", "pull", "--ff-only")


def tags(url: str) -> list[str]:
    r = git("ls-remote", "--tags", "--refs", url)
    if not r.ok:
        raise not_found("UPSTREAM", f"{url}: {r.said or 'git ls-remote a échoué'}")
    return [parts[1].removeprefix("refs/tags/") for line in r.out.splitlines() if len(parts := line.split()) == 2]


def head(repo: Path, ref: str = "HEAD") -> str | None:
    """The short id of the commit `ref` is at in `repo`; None when git cannot say (no repository, no such ref). Raises nothing."""
    r = git("rev-parse", "--short", ref, folder=repo)
    return (r.out.strip() or None) if r.ok else None


def run(checkout: Path, *args: str) -> str:
    """DEBT, dated: the one caller left is `runtime.update.commits`, a dev instance's check, which composes git arguments of its own.
    It goes with the dev mode (ADR 0064 D2), and `run` with it; no new caller."""
    r = git(*args, folder=checkout)
    if not r.ok:
        raise not_found("UPSTREAM", f"{checkout}: {r.said or f'git {args[0]} a échoué'}")
    return r.out.strip()


def clone(url: str, folder: Path) -> None:
    folder.parent.mkdir(parents=True, exist_ok=True)
    r = git("clone", "--depth", "1", url, str(folder), timeout=CLONE_TIMEOUT)
    if not r.ok:
        raise not_found("UPSTREAM", f"{url}: {r.said or 'git clone a échoué'}")


def update(folder: Path) -> None:
    r = git(*PULL[1:], folder=folder)
    if not r.ok:
        raise not_found("UPSTREAM", f"{folder}: {r.said or 'git pull a échoué'}")


def root(folder: Path) -> Path | None:
    """The nearest folder, `folder` or above it, that holds a `.git` (a folder, or the file of a linked worktree)."""
    return next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)


_FULL_SHA = re.compile(r"[0-9a-f]{40}(?![0-9a-f])")
_ANSWERS: dict[tuple[str, str, object], str] = {}  # (copy, ref, what it was read under) -> the full id; never an empty answer
_ANSWERS_MAX = 1000


def _stamp(*paths: Path) -> tuple[tuple[int, int] | None, ...] | None:
    """What `stat` says of each path, `(mtime_ns, inode)`, None for one that is absent; None altogether when the first is."""
    out: list[tuple[int, int] | None] = []
    for p in paths:
        try:
            st = p.stat()
            out.append((st.st_mtime_ns, st.st_ino))
        except OSError:
            if p is paths[0]:
                return None
            out.append(None)
    return tuple(out)


def revision(repo: Path, ref: str = "HEAD") -> str | None:
    """The full id `ref` names in `repo`: a commit, or `<commit>:<path>`, the tree of a folder at that commit (what a folder is at a
    version: two equal trees, the same files). None when git cannot say (no such commit or folder). Raises nothing.

    Answers are kept in memory, so that a page reading many copies starts no git process once it has read them (card 153):
      - a `ref` that starts with a full commit id (`<sha>:<path>`, `<sha>^{commit}`) names what never changes: kept as long as the copy
        stays the same one (its `.git` folder, so a copy removed and cloned again is read again);
      - `HEAD` is kept while `.git/HEAD`, `.git/packed-refs` and `.git/refs/heads/` keep their mtime and inode: a pull, a commit or a
        checkout, by Debussy or by hand, from this process or another, moves one of them;
      - a copy that is gone answers None, as git would; an empty answer is never kept, a fetch may bring the object later.
    Limits: a default branch named with a slash (`refs/heads/a/b`) lives in a sub-folder whose mtime is not watched, and a copy in the
    `reftable` format has no such files, so either may keep a stale `HEAD` (the page's mark of an update late; a pin of the older commit is
    still a valid commit). Library's copies are `clone --depth 1` of the default branch, in the default format. Any other `ref` is asked
    of git each time."""
    git_dir = repo / ".git"
    if ref == "HEAD":
        under: object = _stamp(git_dir / "HEAD", git_dir / "packed-refs", git_dir / "refs" / "heads")
    elif _FULL_SHA.match(ref):
        under = _stamp(git_dir)
    else:
        under = ()
    if under is None:
        return None  # no copy there
    key = (str(repo), ref, under)
    if under != () and (known := _ANSWERS.get(key)):
        return known
    r = git("rev-parse", "--verify", "--quiet", ref, folder=repo)
    found = (r.out.strip() or None) if r.ok else None
    if found and under != ():
        if len(_ANSWERS) >= _ANSWERS_MAX:
            _ANSWERS.clear()
        _ANSWERS[key] = found
    return found


def fetch(repo: Path, commit: str) -> bool:
    """The commit `commit` had in `repo`: a shallow copy keeps only what it fetched, so an older version is fetched from its remote,
    alone. False when it cannot be had (the remote no longer holds it, or does not answer)."""
    if revision(repo, f"{commit}^{{commit}}"):
        return True
    git("fetch", "--quiet", "--depth", "1", "origin", commit, folder=repo, timeout=CLONE_TIMEOUT)
    return revision(repo, f"{commit}^{{commit}}") is not None


def export(repo: Path, commit: str, path: str, folder: Path) -> None:
    """The folder `path` of `repo` (empty: its root) as it is at `commit`, its files written under `folder`, which it creates. NOT_FOUND
    (UPSTREAM) with why when git cannot say it."""
    folder.mkdir(parents=True)
    archive = folder.parent / f".{folder.name}.tar"
    try:
        r = git("archive", "--format=tar", "-o", str(archive), f"{commit}:{path}" if path else commit, folder=repo)
        if not r.ok:
            raise not_found("UPSTREAM", f"{repo}: {r.said or 'git archive a échoué'}")
        with tarfile.open(archive) as tar:
            tar.extractall(folder, filter="data")
    finally:
        archive.unlink(missing_ok=True)


def changes(repo: Path, old: str, new: str, path: str) -> list[str]:
    """What changed in the folder `path` of `repo` from `old` to `new`, as the lines of a diff whose paths are the folder's own; empty
    when nothing did or git cannot say."""
    r = git("diff", "--no-color", f"--relative={path}" if path else "--relative", old, new, "--", path or ".", folder=repo)
    return r.out.splitlines() if r.ok else []


def blob(repo: Path, commit: str, path: str, limit: int) -> bytes | None:
    """The file `path` of `repo` at `commit`, as bytes. None when there is no such file (a folder is none); INVALID (TOO_BIG) when it is
    over `limit` bytes: its size is read first, so a huge file is never read."""
    spec = f"{commit}:{path}"
    kind = git("cat-file", "-t", spec, folder=repo)
    if not kind.ok or kind.out.strip() != "blob":
        return None
    size = git("cat-file", "-s", spec, folder=repo)
    if not size.ok:
        return None
    if int(size.out) > limit:
        raise invalid("TOO_BIG", f"{path} fait {int(size.out)} octets : {limit} au plus")
    return content("cat-file", "blob", spec, folder=repo)
