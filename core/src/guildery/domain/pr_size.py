"""pr_size: the size box of a product PR, and its place in the PR body.

Pure rules, no I/O. The service measures the diff (`service/_pr_size.py`: git, the product's own line classification); this
module says what the numbers mean against the caps and how they are written. `measured` is
{rows: {backend, frontend, mcp, app_other, tests, docs, tooling: [added, removed]}, app: [a, d], total: [a, d], files}.

Public interface: box, upsert, changed_numbers; constants APP_ROWS (the rows that count as app code, by the product's
category), TEST_CATEGORIES.
"""
from __future__ import annotations

import re

_BEGIN, _END = "<!-- guildery:size -->", "<!-- /guildery:size -->"
_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_TLDR = re.compile(r"^\s*(?:[>*_#\s]*)TL;?DR", re.I | re.M)
APP_ROWS = {"backend_app": "backend", "frontend_app": "frontend", "mcp_app": "mcp"}
TEST_CATEGORIES = {"backend_test", "frontend_test", "mcp_test"}


def changed_numbers(diff: str) -> tuple[set[int], set[int]]:
    """(removed line numbers in the base, added line numbers in the head) from a `git diff -U0` of one file."""
    removed: set[int] = set()
    added: set[int] = set()
    for line in diff.splitlines():
        m = _HUNK.match(line)
        if m:
            o, oc = int(m[1]), 1 if m[2] is None else int(m[2])
            n, nc = int(m[3]), 1 if m[4] is None else int(m[4])
            removed.update(range(o, o + oc))
            added.update(range(n, n + nc))
    return removed, added


def upsert(body: str, block: str) -> str:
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


def box(m: dict, *, max_app_loc: int, max_total_loc: int, max_files: int) -> str:
    """The markdown box for the measure `m`: a warning naming each cap it goes over, a note otherwise."""
    over = []
    if m["app"][0] > max_app_loc:
        over.append(f"app code +{m['app'][0]} > {max_app_loc}")
    if m["total"][0] > max_total_loc:
        over.append(f"total +{m['total'][0]} > {max_total_loc}")
    if m["files"] > max_files:
        over.append(f"{m['files']} files > {max_files}")
    r = m["rows"]
    table = [
        ("App code — backend", r["backend"]), ("App code — frontend", r["frontend"]), ("App code — MCP", r["mcp"]),
        ("App files — comments, blank lines", r["app_other"]), ("Tests", r["tests"]), ("Docs", r["docs"]),
        ("Tooling (scripts, config, CI)", r["tooling"]),
    ]
    lines = [_BEGIN, "> [!WARNING]" if over else "> [!NOTE]",
             f"> **App code: +{m['app'][0]} / −{m['app'][1]} lines** — product code only, without tests, docs, "
             f"tooling, comments or blank lines (cap {max_app_loc}).", ">",
             "> | | added | removed |", "> |---|---:|---:|"]
    lines += [f"> | {name} | {a} | {d} |" for name, (a, d) in table if a or d]
    lines.append(f"> | **Whole diff** ({m['files']} files, lockfiles excluded) | **{m['total'][0]}** | **{m['total'][1]}** |")
    if over:
        lines += [">", f"> ⚠ Over the review cap ({', '.join(over)}). Split it, or cut tests down to what "
                       "the acceptance criteria need (norms/L5-quality.md)."]
    lines.append(_END)
    return "\n".join(lines)
