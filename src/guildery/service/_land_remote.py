"""A landing's delivery (service.land step 4): the squash commit goes to origin as a PR GitHub squash-merges, never to main by hand."""
from __future__ import annotations

from guildery.repository.git import Git, GitError
from guildery.repository.github import GhCli, GithubError
from guildery.service._land_ctx import Landing


def repo_of(url: str) -> str:
    """`owner/repo` of a remote URL (https or ssh): its last two segments, without `.git`."""
    tail = url.strip().removesuffix("/").removesuffix(".git").replace(":", "/").split("/")
    return "/".join(tail[-2:])


def ship(ld: Landing, sha: str, title: str) -> str:
    """Push `sha` to a new branch of origin, open its PR, squash-merge it on GitHub, delete the branch: GitHub's commit (it is
    not `sha`), fetched. Refused 1 "origin" with no origin, 1 "github" when GitHub or the push refuses (the PR closed, the branch
    gone), 4 "pull" when it merged but the answer could not be read."""
    git = Git(ld.home, exe=ld.git.exe)
    url = ld.git.out("remote", "get-url", "origin")
    if not url:
        raise ld.refuse(1, "origin", "this repository has no origin to land through; nothing merged")
    repo, branch = repo_of(url), f"land/{ld.slug}-{sha[:7]}"
    gh = GhCli(repo)
    if (why := git.push(sha, branch, expect=None)) is not None:
        raise ld.refuse(1, "github", f"could not push {branch} to origin, nothing merged: {why}")
    n = None
    try:
        n = gh.api(f"repos/{repo}/pulls", method="POST", fields={"title": title, "head": branch, "base": "main", "body": "bin/land"})["number"]
        for attempt in (1, 2, 3):   # GitHub computes whether it merges a moment after the PR opens
            try:
                gh.merge(n, sha=sha)
                break
            except GithubError:
                if attempt == 3:
                    raise
                ld.sleep(2 * attempt)
    except (GithubError, KeyError, TypeError) as e:
        undo = [(f"repos/{repo}/git/refs/heads/{branch}", {"method": "DELETE"})]
        if n:
            undo.insert(0, (f"repos/{repo}/pulls/{n}", {"method": "PATCH", "fields": {"state": "closed"}}))
        for path, kw in undo:
            try:
                gh.api(path, **kw)
            except GithubError:
                pass
        raise ld.refuse(1, "github", f"GitHub refused the landing of {ld.slug}, nothing merged: {e}") from e
    try:
        git.fetch("main")
        merged = gh.pr(n, "mergeCommit")["mergeCommit"]["oid"]
    except (GitError, GithubError, KeyError, TypeError) as e:
        raise ld.refuse(4, "pull", f"merged on GitHub (PR {n}) but its commit could not be read: {e}") from e
    try:
        gh.api(f"repos/{repo}/git/refs/heads/{branch}", method="DELETE")
    except GithubError as e:
        ld.warn(f"landed, but the branch {branch} is still on origin: {e}")
    return merged
