"""github_fake: FakeGithub, the in-memory Github for tests (same contract as GhCli)."""
from __future__ import annotations

from typing import Any

from guildery.repository.github import GithubError


class FakeGithub:
    """PRs and issues (the lists given are kept, a test may change them later) as gh's JSON rows (`state` OPEN|CLOSED|MERGED, `baseRefName`, `headRefName`,
    `labels` [{name}], `milestone` {title}); `rest` maps an api path to its answer. `fail` makes every
    call raise, `unreadable` only the `pr` read of those refs; PRs sort by createdAt, then number. `merged`, `bodies` and `writes` record the writes, `calls` every verb."""

    def __init__(self, repo: str = "o/r", *, prs: list[dict] | None = None, issues: list[dict] | None = None,
                 rest: dict[str, Any] | None = None, fail: str = "", unreadable: set | None = None):
        self.repo, self._prs, self._issues, self.rest, self.fail, self.unreadable = repo, prs if prs is not None else [], issues if issues is not None else [], dict(rest or {}), fail, {str(x) for x in unreadable or ()}
        self.calls: list[tuple] = []
        self.merged: list[tuple[int, str]] = []
        self.bodies: dict[int, str] = {}
        self.comments: list[tuple[int, str]] = []         # `comment` writes: (PR, body)
        self.writes: list[tuple[str, str, dict]] = []   # REST writes: (method, path, fields)

    def prs(self, *, base=None, head=None, state="open", label=None, fields, limit=100, author=None):
        self._enter("prs", base, head, state, label)
        rows = [p for p in sorted(self._prs, key=lambda p: (p.get("createdAt") or "", p["number"]), reverse=True)
                if (base is None or p.get("baseRefName") == base) and (head is None or p.get("headRefName") == head)
                and (state == "all" or p.get("state", "OPEN").lower() == state)
                and (label is None or label in [x["name"] for x in p.get("labels") or []])
                and (author is None or (p.get("author") or {}).get("login") == author)]
        return [_project(p, fields) for p in rows[:limit]]

    def pr(self, ref, fields):
        self._enter("pr", ref)
        if str(ref) in self.unreadable:
            raise GithubError(f"gh pr view: HTTP 502 on {ref}")
        for p in self._prs:
            if str(p["number"]) == str(ref) or p.get("headRefName") == ref:
                return _project(p, fields)
        raise GithubError(f"gh pr view: no pull request found for {ref}")

    def issues(self, *, milestone=None, state="open", label=None, search=None, fields, limit=100):
        self._enter("issues", milestone, state)
        rows = [i for i in self._issues if (milestone is None or (i.get("milestone") or {}).get("title") == milestone)
                and (label is None or label in [x["name"] for x in i.get("labels") or []])
                and (state == "all" or i.get("state", "OPEN").lower() == state)]
        return [_project(i, fields) for i in rows[:limit]]

    def api(self, path, *, paginate=False, method="GET", fields=None):
        if method != "GET":
            self._enter("api", path, method, fields)
            self.writes.append((method, path, dict(fields or {})))
            return {}
        self._enter("api", path)
        if path not in self.rest:
            raise GithubError(f"gh api {path}: HTTP 404")
        return self.rest[path]

    def merge(self, n, *, sha):
        self._enter("merge", n, sha)
        pr = next((p for p in self._prs if p["number"] == n), None)
        if pr is None or pr.get("state", "OPEN") != "OPEN":
            raise GithubError(f"gh pr merge: #{n} is not open")
        if pr.get("headRefOid") != sha:
            raise GithubError(f"gh pr merge: head of #{n} is not {sha}")
        pr["state"] = "MERGED"
        pr.setdefault("mergeCommit", {"oid": "merge-" + sha})
        self.merged.append((n, sha))

    def edit_body(self, n, body):
        self._enter("edit_body", n)
        pr = next((p for p in self._prs if p["number"] == n), None)
        if pr is None:
            raise GithubError(f"gh pr edit: no pull request {n}")
        pr["body"] = self.bodies[n] = body

    def ready(self, n):
        self._enter("ready", n)
        pr = next((p for p in self._prs if p["number"] == n), None)
        if pr is None:
            raise GithubError(f"gh pr ready: no pull request {n}")
        pr["isDraft"] = False

    def graphql(self, query, **variables):
        """`rest["graphql"]`: the answer, or a function of (query, variables)."""
        self._enter("graphql", query, variables)
        answer = self.rest.get("graphql")
        return answer(query, variables) if callable(answer) else answer

    def edit(self, n, *, milestone=None, add_labels=(), remove_labels=()):
        self._enter("edit", n, milestone, tuple(add_labels), tuple(remove_labels))
        pr = next((p for p in self._prs if p["number"] == n), None)
        if pr is None:
            raise GithubError(f"gh pr edit: no pull request {n}")
        names = [x["name"] for x in pr.get("labels") or [] if x["name"] not in remove_labels]
        pr["labels"] = [{"name": x} for x in [*names, *(a for a in add_labels if a not in names)]]
        if milestone:
            pr["milestone"] = {"title": milestone}

    def comment(self, n, body):
        self._enter("comment", n)
        self.comments.append((n, body))

    def _enter(self, verb: str, *args) -> None:
        self.calls.append((verb, *args))
        if self.fail:
            raise GithubError(f"gh {_CMD[verb]}: {self.fail}")


_CMD = {"prs": "pr list", "pr": "pr view", "issues": "issue list", "api": "api", "merge": "pr merge", "edit_body": "pr edit", "ready": "pr ready",
        "graphql": "api graphql", "edit": "pr edit", "comment": "pr comment"}


def _project(row: dict, fields: str) -> dict:
    return {k: row[k] for k in fields.split(",") if k in row}
