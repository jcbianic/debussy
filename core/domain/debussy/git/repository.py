"""repository: what is asked of a repository as git keeps it, for Debussy's own versions and for the steps `debussy test` runs: the
tags a remote repository publishes, and the root of the
tree a folder is in (a look at the folders, no process).

    tags(url)              the names of the tags `url` publishes (`git ls-remote --tags --refs`, nothing fetched); NOT_FOUND
                           (UPSTREAM) with why when it does not answer
    head(repo, ref)        the short id of the commit `ref` (HEAD) is at; None when git cannot say, never raises
    clone(url, folder)     a shallow copy of `url` in `folder`; NOT_FOUND (UPSTREAM) with why when it fails (a library of skills); `whole=True`:
                           every branch and no working tree, made aside then renamed, so that a folder is there whole or not at all
    refresh(folder, prune, remote)   that copy's `origin` (`remote=None`: the remote its branch follows) fetched, deleted branches pruned, in 30 s
                           at most, under the repository's lock; whether it worked, never raises (cards 226, 343)
    update(folder)         that copy put at its remote's HEAD, detached, whatever happened to the branch (a force-push, a rename)
    root(folder)           the root of the tree `folder` is in, or None when it is in none
    tagged(repo)           each commit a tag brings and the first tag that holds it (tags in the order of their date, one `rev-list` a tag), as
                           `{full commit id: tag}`; a commit in none is absent; empty when git cannot say
    revision(repo, ref)    the full id `ref` names in a copy (a commit, or `<commit>:<path>`: a folder's tree at that commit), or None
    fetch(repo, commit)    that commit had in a shallow copy, fetched from its remote when it is not there; False when it cannot be
    export(repo, commit, path, folder)    a folder of the copy as it is at a commit, written in `folder` (a skill pulled, ADR 0077)
    changes(repo, old, new, path)         the diff of a folder between two commits, line by line (a skill's update)
    file_at_tag(url, tag, path, cache, limit)   a file of a remote repository at one of its tags, through a partial copy kept in `cache`; None
                                          when the tag has no such file; NOT_FOUND (UPSTREAM) when the remote or the tag does not answer
    blob(repo, commit, path, limit)       a file of the copy as it is at a commit, its bytes; None when it is no file there; INVALID (TOO_BIG)
                                          when it is over `limit` bytes, its size read before its content (an avatar pulled, ADR 0088)"""

from __future__ import annotations

import os
import re
import shutil
import tarfile
from contextlib import suppress
from pathlib import Path

from debussy.git._process import content, git, held
from debussy.kernel.errors import invalid, not_found

FILE_TIMEOUT = 30.0  # a file at a tag: a question of one blob, bounded
CLONE_TIMEOUT = 120.0  # a whole copy of a repository, not a question: longer than the launcher's default


def tags(url: str) -> list[str]:
    r = git("ls-remote", "--tags", "--refs", url)
    if not r.ok:
        raise not_found("UPSTREAM", f"{url}: {r.said or 'git ls-remote a échoué'}")
    return [parts[1].removeprefix("refs/tags/") for line in r.out.splitlines() if len(parts := line.split()) == 2]


def head(repo: Path, ref: str = "HEAD") -> str | None:
    """The short id of the commit `ref` is at in `repo`; None when git cannot say (no repository, no such ref). Raises nothing."""
    r = git("rev-parse", "--short", ref, folder=repo)
    return (r.out.strip() or None) if r.ok else None


def committed(repo: Path, path: str) -> str | None:
    """The short id of the last commit that touched `path` in `repo`, when the file holds nothing that is not committed (clean, in the
    index and in the tree); None when it is modified, staged, untracked or never committed, or when git cannot say. Raises nothing."""
    state = git("status", "--porcelain", "--", path, folder=repo)
    if not state.ok or state.out.strip():
        return None
    last = git("log", "-1", "--format=%h", "--", path, folder=repo)
    return (last.out.strip() or None) if last.ok else None


def clone(url: str, folder: Path, *, whole: bool = False) -> None:
    folder.parent.mkdir(parents=True, exist_ok=True)
    if not whole:
        r = git("clone", "--depth", "1", url, str(folder), timeout=CLONE_TIMEOUT)
        if not r.ok:
            raise not_found("UPSTREAM", f"{url}: {r.said or 'git clone a échoué'}")
        return
    building = folder.with_name(f".{folder.name}.tmp")
    shutil.rmtree(building, ignore_errors=True)
    r = git("clone", "--no-checkout", url, str(building), timeout=CLONE_TIMEOUT)
    if not r.ok:
        shutil.rmtree(building, ignore_errors=True)
        raise not_found("UPSTREAM", f"{url}: {r.said or 'git clone a échoué'}")
    # `clone` makes a local branch of the default one that no fetch moves: a copy keeps none, only `origin/*`, which `refresh` moves
    git("update-ref", "--no-deref", "HEAD", "HEAD", folder=building)  # detached first: a checked-out branch cannot be deleted
    for ref in git("for-each-ref", "--format=%(refname)", "refs/heads", folder=building).out.split():
        git("update-ref", "-d", ref, folder=building)
    git("fetch", "origin", folder=building)  # so that the copy says when it was read: its FETCH_HEAD exists from its first minute
    building.replace(folder)


def refresh(folder: Path, prune: bool = True, remote: str | None = "origin") -> bool:
    """`folder`'s `remote` fetched (`None`: the one its branch follows), the branches it no longer has pruned unless `prune` is False (a clone
    keeps its `origin/card-*` once their branch is merged and deleted): whether it worked. Under the repository's lock, shared with the
    pin's push. Raises nothing; a copy or a clone is read as it is when not."""
    at = git("rev-parse", "--path-format=absolute", "--git-path", "FETCH_HEAD", folder=folder)
    path = Path(at.out.strip()) if at.ok and at.out.strip() else None
    before = _mtime(path)
    args = ["fetch", *(["--prune"] if prune else []), *([remote] if remote else ["--no-auto-maintenance"])]
    with held(folder):
        if git(*args, folder=folder).ok:  # the process's own 30 s
            return True
    if path is not None and before is not None:  # git empties FETCH_HEAD before it connects: a failed try must not pass for a fetch
        with suppress(OSError):
            os.utime(path, ns=(before, before))
    return False


def _mtime(path: Path | None) -> int | None:
    try:
        return path.stat().st_mtime_ns if path is not None else None
    except OSError:
        return None


def update(folder: Path) -> None:
    """That copy put at its remote's HEAD, detached: only the default branch is read, a force-push or a rename does not stop it."""
    for step, argv in (
        ("fetch", ("fetch", "--depth", "1", "origin", "HEAD")),
        ("checkout", ("checkout", "--detach", "--force", "FETCH_HEAD")),
    ):
        r = git(*argv, folder=folder, timeout=CLONE_TIMEOUT)  # at depth 1 a fetch is the size of a clone, not of a question
        if not r.ok:
            raise not_found("UPSTREAM", f"{folder}: {r.said or f'git {step} a échoué'}")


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
    still a valid commit). Library's copies are `clone --depth 1` of the default branch, then detached at the remote's HEAD by `update`, in the default format. Any other `ref` is asked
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


_TAGGED: dict[str, tuple[object, dict[str, str]]] = {}  # copy -> (what its tags were read under, what they said)


def tagged(repo: Path) -> dict[str, str]:
    """For each commit that a tag of `repo` holds, the first tag (by date) that holds it. Read by ranges, not commit by commit: the tags
    are sorted by date, and each brings the commits no earlier tag has (`rev-list <tag> ^<each earlier>`), so a copy of N tags costs N
    processes, whatever its history. Kept while `packed-refs` and `refs/tags` keep their mtime and inode (a tag made, fetched or deleted
    moves one of them); a commit that is in no tag is absent. Raises nothing: git that does not answer gives an empty answer, never kept."""
    git_dir = repo / ".git"
    under = _stamp(git_dir / "refs" / "tags", git_dir / "packed-refs")
    if under is None:
        return {}
    kept = _TAGGED.get(str(repo))
    if kept is not None and kept[0] == under:
        return kept[1]
    listed = git("for-each-ref", "--sort=creatordate", "--format=%(refname:short)", "refs/tags", folder=repo)
    if not listed.ok:
        return {}
    first: dict[str, str] = {}
    earlier: list[str] = []
    for name in listed.out.split():
        r = git("rev-list", f"refs/tags/{name}", *(f"^refs/tags/{e}" for e in earlier), folder=repo)
        if not r.ok:
            return {}
        first.update({c: name for c in r.out.split() if c not in first})
        earlier.append(name)
    if len(_TAGGED) >= _ANSWERS_MAX:
        _TAGGED.clear()
    _TAGGED[str(repo)] = (under, first)
    return first


def fetch(repo: Path, commit: str) -> bool:
    """The commit `commit` had in `repo`: a shallow copy keeps only what it fetched, so an older version is fetched from its remote,
    alone. False when it cannot be had (the remote no longer holds it, or does not answer)."""
    if revision(repo, f"{commit}^{{commit}}"):
        return True
    git("fetch", "--quiet", "--no-write-fetch-head", "--depth", "1", "origin", commit, folder=repo, timeout=CLONE_TIMEOUT)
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


def file_at_tag(url: str, tag: str, path: str, cache: Path, limit: int) -> bytes | None:
    """The file `path` of the repository at `url` as it is at its tag `tag`, read through a partial copy kept in `cache` (no working tree,
    no blob but the one asked for): made on the first call, then fetched at that tag alone. None when the tag holds no such file; NOT_FOUND
    (UPSTREAM) with why when the remote does not answer or has no such tag; INVALID (TOO_BIG) over `limit` bytes."""
    if not (cache / ".git").is_dir():
        shutil.rmtree(cache, ignore_errors=True)
        cache.parent.mkdir(parents=True, exist_ok=True)
        r = git("clone", "--no-checkout", "--depth", "1", "--filter=blob:none", url, str(cache), timeout=FILE_TIMEOUT)
        if not r.ok:
            shutil.rmtree(cache, ignore_errors=True)
            raise not_found("UPSTREAM", f"{url}: {r.said or 'git clone a échoué'}")
    r = git("fetch", "--quiet", "--depth", "1", "--filter=blob:none", "origin", "tag", tag, "--no-tags", folder=cache, timeout=FILE_TIMEOUT)
    if not r.ok:
        raise not_found("UPSTREAM", f"{url}: {r.said or f'le tag {tag} ne se lit pas'}")
    return blob(cache, f"refs/tags/{tag}", path, limit)
