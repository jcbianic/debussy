"""_pr_size: `Sizer`, the size of a product PR (private helper of service/pull_requests.py): measured on its diff (the lines of
code the product's loc-history counts, not the comments), then written as the box the domain rule makes (guildery.domain.pr_size)
and put in the PR body. Takes the `Github` and `Git` ports and the caps it is given; reads nothing of `PullRequests`."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from guildery.domain import pr_size as box_rules
from guildery.repository.git import Git, GitError
from guildery.repository.github import Github


@dataclass(frozen=True)
class SizeReport:
    """`box`: the markdown box; `measured`: {rows, app, total, files}; `updated`: the PR's body was rewritten."""
    box: str
    measured: dict
    updated: bool = False


def _show(git: Git, rev: str, path: str) -> str:
    try:
        return git.read("show", f"{rev}:{path}", strip=False)
    except GitError:
        return ""   # a file the revision does not have


class Sizer:
    """How much product code a PR really adds. One verb: `size`."""

    def __init__(self, *, github: Github, git: Callable[[Path | str], Git], product: Path, release_branch: str,
                 max_app_loc: int, max_total_loc: int, max_files: int, loc_tools: tuple[Callable, Callable] | None = None):
        """`git(path)`: the Git port on a checkout; `product`: the product checkout (its scripts/loc-history is the
        measure's tooling); the three caps are the box's thresholds; `loc_tools`: (classify, comment_counter) of the product's
        scripts/loc-history, loaded on first use when not given."""
        self._github, self._git_for, self._product = github, git, product
        self._release_branch = release_branch
        self._caps = {"max_app_loc": max_app_loc, "max_total_loc": max_total_loc, "max_files": max_files}
        self._loc_tools = loc_tools

    def size(self, pr: int | str | None = None, *, update: bool = False, base: str | None = None,
             repo: Path | str | None = None) -> SizeReport:
        """The box for PR `pr` (its diff against the merge base with its base branch, fetched). `update`: upsert the box
        into the PR's body, under its TL;DR. `pr` None: the checkout `repo`'s HEAD against origin/<base> (default
        RELEASE_BRANCH). GitError when git fails."""
        if pr is None:
            git = self._git_for(repo or Path.cwd())
            base_branch = base or self._release_branch
            git.fetch(base_branch)
            merge_base = git.read("merge-base", f"origin/{base_branch}", "HEAD")
            m = self._measure(git, merge_base, "HEAD")
            return SizeReport(box_rules.box(m, **self._caps), m)
        info = self._github.pr(pr, "baseRefName,headRefOid,body")
        git = self._git_for(self._product)
        git.fetch(info["baseRefName"], f"pull/{pr}/head")
        merge_base = git.read("merge-base", f"origin/{info['baseRefName']}", info["headRefOid"])
        m = self._measure(git, merge_base, info["headRefOid"])
        block = box_rules.box(m, **self._caps)
        done = False
        if update:
            new = box_rules.upsert(info["body"] or "", block)
            if new != info["body"]:
                self._github.edit_body(int(pr), new)
                done = True
        return SizeReport(block, m, done)

    def _tools(self) -> tuple[Callable, Callable]:
        if self._loc_tools is None:
            sys.path.insert(0, str(self._product / "scripts" / "loc-history"))
            from collect_loc_history import classify   # the product's own, so the numbers match its report
            from pr_metrics import _comment_counter
            self._loc_tools = (classify, _comment_counter)
        return self._loc_tools

    def _measure(self, git: Git, base: str, head: str) -> dict:
        classify, _ = self._tools()
        rows = {k: [0, 0] for k in ("backend", "frontend", "mcp", "app_other", "tests", "docs", "tooling")}
        files = 0
        for line in git.read("diff", "--numstat", "--no-renames", base, head).splitlines():
            a, d, path = line.split("\t", 2)
            cat = classify(path)
            if cat == "lockfiles":
                continue
            files += 1
            if a == "-":  # binary
                continue
            a, d = int(a), int(d)
            if cat in box_rules.APP_ROWS:
                removed, added = box_rules.changed_numbers(git.read("diff", "-U0", "--no-renames", base, head, "--", path))
                code_a = self._code_lines(_show(git, head, path), path, added)
                code_d = self._code_lines(_show(git, base, path), path, removed)
                rows[box_rules.APP_ROWS[cat]][0] += code_a
                rows[box_rules.APP_ROWS[cat]][1] += code_d
                rows["app_other"][0] += a - code_a
                rows["app_other"][1] += d - code_d
            else:
                key = "tests" if cat in box_rules.TEST_CATEGORIES else "docs" if cat == "docs" else "tooling"
                rows[key][0] += a
                rows[key][1] += d
        app = [sum(rows[k][i] for k in box_rules.APP_ROWS.values()) for i in (0, 1)]
        total = [sum(r[i] for r in rows.values()) for i in (0, 1)]
        return {"rows": rows, "app": app, "total": total, "files": files}

    def _code_lines(self, text: str, path: str, numbers: set[int]) -> int:
        """How many of these line numbers are code: non-blank and not a comment."""
        lines = text.splitlines()
        counter = self._tools()[1](path)
        comments = counter(text)[1] if counter else set()
        return sum(1 for n in numbers if n <= len(lines) and lines[n - 1].strip() and n not in comments)
