"""github: the issues of a board's repository, read on GitHub through its command line (`gh`), logged in on this machine: Debussy keeps
no token of it. The only file of the brick that asks GitHub.

    Gh("gh").issues("acme/app", group)    the issues of an issue group (`model.IssueGroup`), as `gh issue list` gives them: the
                                          newest first, `LIMIT` at most

A `gh` that cannot run, or does not answer in time, is NOT_FOUND (GITHUB): it is not there to ask. One that answers an error (not
logged in, a repository it cannot read, a milestone that does not exist) is REFUSED (GITHUB), with what it said."""

from __future__ import annotations

import json
import os
import subprocess
from typing import Any

from debussy.board.model import Issue, IssueGroup
from debussy.kernel.errors import not_found, refused

LIMIT = 100
TIMEOUT = 30.0
FIELDS = "number,title,body,url,state,assignees,milestone,labels,updatedAt"


class Gh:
    def __init__(self, gh: str = "gh", *, timeout: float = TIMEOUT):
        self._gh, self._timeout = gh, timeout

    def issues(self, repository: str, g: IssueGroup) -> tuple[Issue, ...]:
        args = ["issue", "list", "--repo", repository, "--state", g.state, "--limit", str(LIMIT), "--json", FIELDS]
        args += ["--assignee", g.assignee] if g.assignee else []
        args += ["--milestone", g.milestone] if g.milestone else []
        said = self._run(args, f"gh issue list --repo {repository}")
        try:
            found = json.loads(said or "[]")
        except ValueError:
            raise refused("GITHUB", f"gh issue list --repo {repository} : une réponse illisible") from None
        return tuple(_issue(x) for x in found if isinstance(x, dict) and isinstance(x.get("number"), int))

    def _run(self, args: list[str], what: str) -> str:
        env = {**os.environ, "GH_PROMPT_DISABLED": "1", "NO_COLOR": "1"}  # never waits on a question, never colours its words
        try:
            r = subprocess.run(
                [self._gh, *args], capture_output=True, text=True, timeout=self._timeout, stdin=subprocess.DEVNULL, env=env, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            raise not_found("GITHUB", f"{what} : {e}") from None
        if r.returncode != 0:
            lines = (r.stderr.strip() or r.stdout.strip()).splitlines()
            raise refused("GITHUB", f"{what} : {lines[-1].strip() if lines else f'code {r.returncode}'}")
        return r.stdout


def _issue(x: dict[str, Any]) -> Issue:
    """An issue from what gh says of it, each field read for what it is (a missing or odd one is empty)."""

    def text(v: Any) -> str:
        return v if isinstance(v, str) else ""

    def names(v: Any, key: str) -> tuple[str, ...]:
        return tuple(n for y in v if isinstance(y, dict) and (n := text(y.get(key)))) if isinstance(v, list) else ()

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
    )
