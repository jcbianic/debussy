"""draft: the instance's draft, a worktree of its repository where what Debussy writes of the definition waits, then is published (ADR 0063
D3 amended, card 331). Debussy's own gesture, not an agent's; its callers are `debussy.instance` alone
(`test_debussy_writes_git_in_the_instance_repository_alone`).

    drafted(root, folder, branch)        the worktree at `folder` on `branch`: made from `origin/<default>` when there is none, put back
                                         there when nothing waits in it, left as it is when something does
    record(folder, paths, message)       one commit of `paths` alone (a path gone is a deletion); nothing when they did not change
    armed(root)                          whether `root` is a repository's root with a remote whose default branch is known
    pending(folder, branch)              the messages, whole, of the commits that wait, oldest first
    published(folder, path)              the short id of the last commit of `path` when nothing of it waits in the worktree; '' when something does
                                         (written, or recorded and not published yet); None when git cannot say or never knew the file
    dirty(folder)                        the files written and not yet recorded: a gesture is under way, and a publication would erase them
    removed(folder)                      the paths the worktree deletes from where it was made, committed or not
    busy(folder)                         whether a rebase or a merge is under way in the worktree (an agent resolves it there)
    stamp(folder)                        where the worktree stands, by `stat` alone, no process: what moves the gateway's mark (ADR 0087)
    publish(folder, branch, title, body, gh)
                                         the branch pushed (it is Debussy's alone: `--force-with-lease`), its pull request opened or the open
                                         one taken up, merged as a squash whose commit says `body`, the worktree put back on `origin/<default>`: `Published`. It
                                         never rebases: a branch GitHub cannot merge is REFUSED `CONFLICT` and stays as it was"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from debussy.git._process import git
from debussy.git.github import Gh, merge_pull, open_pull
from debussy.git.repository import kept, text
from debussy.git.tree import operation
from debussy.kernel.errors import refused
from debussy.kernel.stamp import stat_stamp

PUSH = 60.0


@dataclass(frozen=True)
class Published:
    url: str
    title: str


def _default(root: Path) -> str:
    """The remote's default branch as git says it for short: `origin/main`, but `remotes/origin/main` when a local branch or a tag is named so."""
    r = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", folder=root)
    if not r.ok:
        raise refused("DRAFT_UNREAD", f"git ne répond pas sur la racine de l'instance : {r.said or 'sans un mot'}")
    return r.out.strip()


def _must(folder: Path, *args: str, timeout: float = 30.0) -> str:
    r = git(*args, folder=folder, timeout=timeout)
    if not r.ok:
        raise refused("DRAFT_UNREAD", f"git ne répond pas sur le brouillon : {r.said or 'sans un mot'}")
    return r.out


def armed(root: Path) -> bool:
    """Whether `root` is the root of a repository that has a remote and its default branch: what a draft can be made of."""
    return (root / ".git").exists() and git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", folder=root).ok


def pending(folder: Path, branch: str) -> list[str]:
    if not folder.is_dir():
        return []
    base = _default(folder)
    r = git("log", "--reverse", "--format=%B%x00", f"{base}..HEAD", folder=folder)  # no message holds a NUL
    return [m for said in r.out.split("\0") if (m := said.strip())] if r.ok else []


def published(folder: Path, path: str) -> str | None:
    if not folder.is_dir():
        return None
    base = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", folder=folder)
    state = git("status", "--porcelain", "--", path, folder=folder)
    ahead = git("log", "-1", "--format=%h", f"{base.out.strip()}..HEAD", "--", path, folder=folder) if base.ok else base
    if not (state.ok and ahead.ok):
        return None
    if state.out.strip() or ahead.out.strip():
        return ""
    last = git("log", "-1", "--format=%h", "--", path, folder=folder)
    return (last.out.strip() or None) if last.ok else None


def busy(folder: Path) -> bool:
    return bool(operation(folder))


def stamp(folder: Path) -> str:
    """Where a worktree stands, read without a process: its HEAD, its branch's ref, the ref of the remote's default branch (`pending`'s base,
    which `refs/remotes/origin/HEAD` names) and the packed refs, each by its inode, time and size (a ref's file, never its folder, which a
    lock moves). A commit, a reset that moves the branch, a checkout, a rebase's step, a fetch that moves the remote's default move it; a
    reset to where it already is, a `status`, a `log` or a fetch that brings nothing move nothing. '' when `folder` is no worktree."""
    own, repository = kept(folder)
    if (head := text(own / "HEAD")) is None:
        return ""
    refs = [own / "HEAD", repository / "packed-refs"]
    if head.startswith("ref:"):  # on a branch; detached (a rebase's steps), HEAD itself holds the commit
        refs.append(repository / head.removeprefix("ref:").strip())
    if (base := text(repository / "refs" / "remotes" / "origin" / "HEAD") or "").startswith("ref:"):
        refs.append(repository / base.removeprefix("ref:").strip())
    return stat_stamp(refs)


def dirty(folder: Path) -> list[str]:
    """The files written in the worktree and not yet recorded: a gesture is under way (a verb wrote its file and has not said so yet)."""
    if not folder.is_dir():
        return []
    return [line[3:] for line in _must(folder, "status", "--porcelain").splitlines()]


def removed(folder: Path) -> set[str]:
    """The paths the worktree deletes from where it was made (the merge-base with `origin/<default>`), committed or not."""
    if not folder.is_dir():
        return set()
    base = _must(folder, "merge-base", _default(folder), "HEAD").strip()
    return set(_must(folder, "diff", "--name-only", "--diff-filter=D", base).splitlines())


def drafted(root: Path, folder: Path, branch: str) -> None:
    base = _default(root)
    if not folder.is_dir():
        exists = git("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", folder=root).ok
        args = ["worktree", "add", "-q", str(folder), branch] if exists else ["worktree", "add", "-q", "-b", branch, str(folder), base]
        _must(root, *args)
        return
    if busy(folder) or pending(folder, branch) or git("status", "--porcelain", folder=folder).out.strip():
        return
    _must(folder, "reset", "-q", "--hard", base)


def record(folder: Path, paths: list[str], message: str) -> None:
    _must(folder, "add", "--all", "--", *paths)
    if git("diff", "--cached", "--quiet", "--", *paths, folder=folder).ok:
        return
    _must(folder, "-c", "commit.gpgsign=false", "commit", "-q", "-m", message, "--only", "--", *paths)


def publish(root: Path, folder: Path, branch: str, title: str, body: str, gh: Gh) -> Published:
    base = _default(root).removeprefix("origin/")
    _must(folder, "push", "-q", "--force-with-lease", "origin", f"HEAD:refs/heads/{branch}", timeout=PUSH)
    url = open_pull(gh, folder, branch, base, title, body)
    merge_pull(gh, folder, url, body)
    git("push", "-q", "origin", "--delete", branch, folder=folder, timeout=PUSH)
    git("fetch", "-q", "--prune", "origin", folder=root, timeout=PUSH)
    if not git("reset", "-q", "--keep", f"origin/{base}", folder=folder).ok:  # not --hard: a verb may have written while this merged
        raise refused(
            "DRAFT_WRITING",
            "un geste écrit dans le brouillon que la fusion vient de changer : la publication est faite, le brouillon n'est pas remis à la base",
        )
    return Published(url, title)
