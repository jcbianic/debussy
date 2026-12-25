"""github: the issues of a repository and the state of a pull request, read on GitHub through its command line (`gh`), logged in on
this machine: Debussy keeps no token of it. The only file of the core that asks GitHub.

    Gh("gh").issues("acme/app", "open", "@me", "v5")   the issues of a repository by their state, their assignee (empty: anyone) and
                                          their milestone (empty: any), as `gh issue list` gives them: the newest first, `LIMIT` at most
    Gh("gh").pulls("acme/app", ("remise",), "")   the open pull requests of a repository that carry all the labels (and are assigned to the
                                          assignee; empty: anyone), the newest first, `LIMIT` at most
    Gh("gh").merges(repository)           the merge commit of every merged pull request of a repository, `{number: commit}`, in one question
    open_pull(gh, folder, head, base, title, body), merge_pull(gh, folder, url, body)
                                          the pull request of a branch opened (the open one is taken up) and merged as a squash, asked from a
                                          clone: the instance's draft is published through them (draft.py)
    Gh("gh").pull(url)                    the state, title, head and base of the pull request at `url`, or None when `url` is not one of
                                          GitHub's (nothing is asked then)

What `gh` said is kept `TTL` seconds in memory, by its question: a second look inside that time asks nothing. `fresh=True` reads anew
and replaces what was kept. An error is never kept, and what is stale is never served in its place.

A `gh` that cannot run, or does not answer in time, is NOT_FOUND (GITHUB): it is not there to ask. One that answers an error (not
logged in, a repository it cannot read, a milestone that does not exist) is REFUSED (GITHUB), with what it said."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from debussy.git.model import Issue, IssueProject, Pull, is_pull
from debussy.kernel.errors import DomainError, Kind, not_found, refused

GH = "gh"
LIMIT = 100
MERGED_LIMIT = 100000
TIMEOUT = 30.0
TTL = 60.0  # seconds what `gh` said is kept in memory
PULL_FIELDS = "state,title,headRefName,baseRefName,number,url,body,author,isDraft,isCrossRepository,headRefOid"
FIELDS = "number,title,body,url,state,assignees,milestone,labels,updatedAt,projectItems"


class Gh:
    def __init__(self, gh: str = GH, *, timeout: float = TIMEOUT, ttl: float = TTL, clock: Callable[[], float] = time.monotonic):
        self._gh, self._timeout, self._ttl, self._clock = gh, timeout, ttl, clock
        self._kept: dict[tuple[str, ...], tuple[float, Any]] = {}
        self._lock = threading.Lock()  # guards the dict alone, never held while `gh` runs

    def issues(
        self, repository: str, state: str, assignee: str = "", milestone: str = "", fresh: bool = False, labels: tuple[str, ...] = ()
    ) -> tuple[Issue, ...]:
        """The issues of a repository (those that carry all of `labels`), kept `TTL` seconds; `fresh` reads GitHub anew."""
        key = ("issues", repository, state, assignee, milestone, *labels)
        return self._read(key, fresh, lambda: self._issues(repository, state, assignee, milestone, labels))  # type: ignore[no-any-return]

    def _issues(self, repository: str, state: str, assignee: str, milestone: str, labels: tuple[str, ...]) -> tuple[Issue, ...]:
        args = ["issue", "list", "--repo", repository, "--state", state, "--limit", str(LIMIT), "--json", FIELDS]
        args += ["--assignee", assignee] if assignee else []
        args += ["--milestone", milestone] if milestone else []
        for label in labels:
            args += ["--label", label]
        said = self._run(args, f"gh issue list --repo {repository}")
        try:
            found = json.loads(said or "[]")
        except ValueError:
            raise refused("GITHUB", f"gh issue list --repo {repository} : une réponse illisible") from None
        return tuple(_issue(x) for x in found if isinstance(x, dict) and isinstance(x.get("number"), int))

    def pull(self, url: str, fresh: bool = False) -> Pull | None:
        """The pull request at `url`, as `gh pr view` says it; None when `url` is no pull request of GitHub or its state is not one
        of open, merged, closed. Kept `TTL` seconds, `fresh` reads anew. Raises as `issues` does when `gh` cannot say."""
        if not is_pull(url):
            return None
        return self._read(("pull", url), fresh, lambda: self._pull(url))  # type: ignore[no-any-return]

    def _pull(self, url: str) -> Pull | None:
        said = self._run(
            ["pr", "view", url, "--json", PULL_FIELDS],
            f"gh pr view {url}",
        )
        try:
            found = json.loads(said)
        except ValueError:
            raise refused("GITHUB", f"gh pr view {url} : une réponse illisible") from None
        return _pull_of(found)

    def pulls(self, repository: str, labels: tuple[str, ...], assignee: str = "", fresh: bool = False) -> tuple[Pull, ...]:
        """The open pull requests of a repository that carry all of `labels` (and are assigned to `assignee`; empty: anyone), as
        `gh pr list` gives them: the newest first, `LIMIT` at most. Kept `TTL` seconds like `issues`, `fresh` reads anew."""
        key = ("pulls", repository, assignee, *labels)
        return self._read(key, fresh, lambda: self._pulls(repository, labels, assignee))  # type: ignore[no-any-return]

    def _pulls(self, repository: str, labels: tuple[str, ...], assignee: str) -> tuple[Pull, ...]:
        what = f"gh pr list --repo {repository}"
        args = ["pr", "list", "--repo", repository, "--state", "open"]
        for label in labels:
            args += ["--label", label]
        args += ["--assignee", assignee] if assignee else []
        said = self._run([*args, "--limit", str(LIMIT), "--json", PULL_FIELDS], what)
        try:
            found = json.loads(said or "[]")
        except ValueError:
            raise refused("GITHUB", f"{what} : une réponse illisible") from None
        pulls = (_pull_of(x) for x in found if isinstance(x, dict) and isinstance(x.get("number"), int)) if isinstance(found, list) else ()
        return tuple(p for p in pulls if p is not None)

    def merges(self, repository: str, fresh: bool = False) -> dict[int, str]:
        """The merge commit of every merged pull request of `repository`, `{number: full commit id}`, in one `gh pr list` (which pages
        itself), not one question a pull request. A pull request with no merge commit is not there. Kept `TTL` seconds, `fresh` reads anew.
        Raises as `issues` does when `gh` cannot say."""
        return self._read(("merges", repository), fresh, lambda: self._merges(repository))  # type: ignore[no-any-return]

    def _merges(self, repository: str) -> dict[int, str]:
        what = f"gh pr list --repo {repository}"
        said = self._run(
            ["pr", "list", "--repo", repository, "--state", "merged", "--limit", str(MERGED_LIMIT), "--json", "number,mergeCommit"], what
        )
        try:
            found = json.loads(said or "[]")
        except ValueError:
            raise refused("GITHUB", f"{what} : une réponse illisible") from None
        out: dict[int, str] = {}
        for x in found if isinstance(found, list) else ():
            if not isinstance(x, dict):
                continue
            commit = x.get("mergeCommit")
            oid = commit.get("oid") if isinstance(commit, dict) else None
            if isinstance(x.get("number"), int) and isinstance(oid, str) and oid:
                out[x["number"]] = oid
        return out

    def _read(self, key: tuple[str, ...], fresh: bool, ask: Callable[[], Any]) -> Any:
        """What was kept for `key` if younger than the ttl and not `fresh`; else `ask()`, run unlocked, kept, the expired purged."""
        if not fresh:
            with self._lock:
                hit = self._kept.get(key)
            if hit is not None and self._clock() - hit[0] < self._ttl:
                return hit[1]
        value = ask()  # an exception writes nothing
        now = self._clock()
        with self._lock:
            self._kept = {k: v for k, v in self._kept.items() if now - v[0] < self._ttl}
            self._kept[key] = (now, value)
        return value

    def _run(self, args: list[str], what: str, folder: Path | None = None) -> str:
        env = {**os.environ, "GH_PROMPT_DISABLED": "1", "NO_COLOR": "1"}  # never waits on a question, never colours its words
        try:
            r = subprocess.run(
                [self._gh, *args],
                capture_output=True,
                text=True,
                timeout=self._timeout,
                stdin=subprocess.DEVNULL,
                env=env,
                cwd=folder,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            raise not_found("GITHUB", f"{what} : {e}") from None
        if r.returncode != 0:
            lines = (r.stderr.strip() or r.stdout.strip()).splitlines()
            raise refused("GITHUB", f"{what} : {lines[-1].strip() if lines else f'code {r.returncode}'}")
        return r.stdout


def open_pull(gh: Gh, folder: Path, head: str, base: str, title: str, body: str) -> str:
    """The address of the open pull request of `head`, taken up (its title is not touched) or, when there is none, opened on `base`.
    Asked from `folder`, a clone of the repository: `gh` reads the repository from there. Never kept: it is a write."""
    what = f"gh pr list -H {head}"
    said = gh._run(["pr", "list", "-H", head, "--state", "open", "--json", "number,url"], what, folder)
    try:
        found = json.loads(said or "[]")
    except ValueError:
        raise refused("GITHUB", f"{what} : une réponse illisible") from None
    for x in found if isinstance(found, list) else ():
        if isinstance(x, dict) and isinstance(url := x.get("url"), str) and url:
            return url
    args = ["pr", "create", "-H", head, "-B", base, "--title", title, "--body", body]
    lines = gh._run(args, f"gh pr create -H {head}", folder).strip().splitlines()
    if not lines:
        raise refused("GITHUB", f"gh pr create -H {head} : aucune adresse en réponse")
    return lines[-1].strip()


class Conflicted(DomainError):
    """REFUSED `CONFLICT`, with the address (`url`) of the pull request that stays open."""

    def __init__(self, why: str, url: str):
        super().__init__(Kind.REFUSED, "CONFLICT", why)
        self.url = url


def merge_pull(gh: Gh, folder: Path, url: str, body: str) -> None:
    """The pull request at `url` merged as a squash, `body` its commit's (the title stays GitHub's). A merge `gh` refuses is REFUSED `CONFLICT` when GitHub, asked for it, says the pull
    request is `CONFLICTING` (the branch stays as it is); any other case is `GITHUB`'s, with what `gh` said of the merge. `gh`'s words are not
    read: the last line alone is kept, and it need not name the conflict."""
    try:
        gh._run(["pr", "merge", url, "--squash", "--body", body], f"gh pr merge {url}", folder)
    except DomainError as e:
        if e.kind is Kind.REFUSED and _conflicting(gh, folder, url):  # a `gh` that did not answer is not asked again
            raise Conflicted("le brouillon est en conflit avec la branche par défaut : il reste en place", url) from None
        raise


def _conflicting(gh: Gh, folder: Path, url: str) -> bool:
    """Whether GitHub says the pull request at `url` conflicts with its base; False when it cannot be read."""
    try:
        found = json.loads(gh._run(["pr", "view", url, "--json", "mergeable"], f"gh pr view {url}", folder))
    except DomainError, ValueError:
        return False
    return isinstance(found, dict) and found.get("mergeable") == "CONFLICTING"


def _pull_of(found: Any) -> Pull | None:
    """A pull request from what gh says of it; None when its state is not one of open, merged, closed."""
    state = str(found.get("state", "")).lower() if isinstance(found, dict) else ""
    if state not in ("open", "merged", "closed"):
        return None
    return Pull(
        state,
        str(found.get("title") or "").strip(),
        str(found.get("headRefName") or "").strip(),
        str(found.get("baseRefName") or "").strip(),
        number=found["number"] if isinstance(found.get("number"), int) else 0,
        url=str(found.get("url") or ""),
        body=str(found.get("body") or ""),
        author=str((found.get("author") or {}).get("login") or "") if isinstance(found.get("author"), dict) else "",
        draft=found.get("isDraft") is True,
        cross=found.get("isCrossRepository") is True,
        sha=str(found.get("headRefOid") or ""),
    )


def _issue(x: dict[str, Any]) -> Issue:
    """An issue from what gh says of it, each field read for what it is (a missing or odd one is empty)."""

    def text(v: Any) -> str:
        return v if isinstance(v, str) else ""

    def names(v: Any, key: str) -> tuple[str, ...]:
        return tuple(n for y in v if isinstance(y, dict) and (n := text(y.get(key)))) if isinstance(v, list) else ()

    def project(v: Any) -> IssueProject | None:
        """A project item as gh says it: the project's title and the issue's status there, which gh names or says as `{name}`."""
        if not isinstance(v, dict):
            return None
        status = v.get("status")
        title = v.get("project", {}).get("title") if isinstance(v.get("project"), dict) else v.get("title")
        return IssueProject(text(title), text(status.get("name")) if isinstance(status, dict) else text(status))

    items = x.get("projectItems")
    milestone = x.get("milestone")
    return Issue(
        number=x["number"],
        title=text(x.get("title")).strip(),
        url=text(x.get("url")),
        body=text(x.get("body")),
        state=text(x.get("state")).lower() or "open",
        assignees=names(x.get("assignees"), "login"),
        milestone=text(milestone.get("title")) if isinstance(milestone, dict) else "",
        labels=names(x.get("labels"), "name"),
        updated_at=text(x.get("updatedAt")),
        projects=tuple(p for v in items if (p := project(v))) if isinstance(items, list) else (),
    )
