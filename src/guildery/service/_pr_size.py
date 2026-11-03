"""_pr_size: the size box of `PullRequests.size` (private helper): the PR's real size measured on its diff (the lines of code
bin/lib loc-history counts, not the comments), the markdown box and its place in the PR body."""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from typing import Callable

from guildery.repository.git import Git, GitError


@dataclass(frozen=True)
class SizeReport:
    """`box`: the markdown box; `measured`: {rows, app, total, files}; `updated`: the PR's body was rewritten."""
    box: str
    measured: dict
    updated: bool = False


_BEGIN, _END = "<!-- guildery:size -->", "<!-- /guildery:size -->"
_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_APP = {"backend_app": "backend", "frontend_app": "frontend", "mcp_app": "mcp"}
_TESTS = {"backend_test", "frontend_test", "mcp_test"}
_TLDR = re.compile(r"^\s*(?:[>*_#\s]*)TL;?DR", re.I | re.M)


def _show(git: Git, rev: str, path: str) -> str:
    try:
        return git.read("show", f"{rev}:{path}", strip=False)
    except GitError:
        return ""   # a file the revision does not have


def _changed_numbers(git: Git, base: str, head: str, path: str) -> tuple[set[int], set[int]]:
    """(removed line numbers in base, added line numbers in head) for one file."""
    removed: set[int] = set()
    added: set[int] = set()
    for line in git.read("diff", "-U0", "--no-renames", base, head, "--", path).splitlines():
        m = _HUNK.match(line)
        if m:
            o, oc = int(m[1]), 1 if m[2] is None else int(m[2])
            n, nc = int(m[3]), 1 if m[4] is None else int(m[4])
            removed.update(range(o, o + oc))
            added.update(range(n, n + nc))
    return removed, added


def _upsert(body: str, block: str) -> str:
    """Body with the size box in place: TL;DR paragraph first (moved up if
    something else got above it), then the box, then the rest."""
    if _BEGIN in body and _END in body:
        start, end = body.index(_BEGIN), body.index(_END) + len(_END)
        body = body[:start].rstrip("\n") + ("\n\n" if body[:start].strip() else "") + body[end:].lstrip("\n")
    m = _TLDR.search(body)
    if not m:
        return block + "\n\n" + body
    para_end = body.find("\n\n", m.start())
    para_end = len(body) if para_end < 0 else para_end
    tldr = body[m.start():para_end].strip("\n")
    rest = (body[:m.start()].rstrip("\n") + "\n\n" + body[para_end:].lstrip("\n")).strip("\n")
    return tldr + "\n\n" + block + ("\n\n" + rest if rest else "") + "\n"


class _Sizing:
    """The measure and the box of a PR's size. A mixin of `PullRequests` (service/pull_requests.py): it reads the attributes its `__init__` sets."""

    def _tools(self) -> tuple[Callable, Callable]:
        if self._loc_tools is None:
            sys.path.insert(0, str(self._cfg.inklyne / "scripts" / "loc-history"))
            from collect_loc_history import classify   # inklyne's own, so the numbers match its report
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
            if cat in _APP:
                removed, added = _changed_numbers(git, base, head, path)
                code_a = self._code_lines(_show(git, head, path), path, added)
                code_d = self._code_lines(_show(git, base, path), path, removed)
                rows[_APP[cat]][0] += code_a
                rows[_APP[cat]][1] += code_d
                rows["app_other"][0] += a - code_a
                rows["app_other"][1] += d - code_d
            else:
                key = "tests" if cat in _TESTS else "docs" if cat == "docs" else "tooling"
                rows[key][0] += a
                rows[key][1] += d
        app = [sum(rows[k][i] for k in _APP.values()) for i in (0, 1)]
        total = [sum(r[i] for r in rows.values()) for i in (0, 1)]
        return {"rows": rows, "app": app, "total": total, "files": files}

    def _code_lines(self, text: str, path: str, numbers: set[int]) -> int:
        """How many of these line numbers are code: non-blank and not a comment."""
        lines = text.splitlines()
        counter = self._tools()[1](path)
        comments = counter(text)[1] if counter else set()
        return sum(1 for n in numbers if n <= len(lines) and lines[n - 1].strip() and n not in comments)

    def _box(self, m: dict) -> str:
        cfg = self._cfg
        over = []
        if m["app"][0] > cfg.max_app_loc:
            over.append(f"app code +{m['app'][0]} > {cfg.max_app_loc}")
        if m["total"][0] > cfg.max_total_loc:
            over.append(f"total +{m['total'][0]} > {cfg.max_total_loc}")
        if m["files"] > cfg.max_files:
            over.append(f"{m['files']} files > {cfg.max_files}")
        r = m["rows"]
        table = [
            ("App code — backend", r["backend"]), ("App code — frontend", r["frontend"]), ("App code — MCP", r["mcp"]),
            ("App files — comments, blank lines", r["app_other"]), ("Tests", r["tests"]), ("Docs", r["docs"]),
            ("Tooling (scripts, config, CI)", r["tooling"]),
        ]
        lines = [_BEGIN, "> [!WARNING]" if over else "> [!NOTE]",
                 f"> **App code: +{m['app'][0]} / −{m['app'][1]} lines** — product code only, without tests, docs, "
                 f"tooling, comments or blank lines (cap {cfg.max_app_loc}).", ">",
                 "> | | added | removed |", "> |---|---:|---:|"]
        lines += [f"> | {name} | {a} | {d} |" for name, (a, d) in table if a or d]
        lines.append(f"> | **Whole diff** ({m['files']} files, lockfiles excluded) | **{m['total'][0]}** | **{m['total'][1]}** |")
        if over:
            lines += [">", f"> ⚠ Over the review cap ({', '.join(over)}). Split it, or cut tests down to what "
                           "the acceptance criteria need (norms/L5-quality.md)."]
        lines.append(_END)
        return "\n".join(lines)
