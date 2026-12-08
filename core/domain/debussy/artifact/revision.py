"""revision: a text compared line by line with the version before it, pure. The standard library's `difflib` alone.

revised(before, after, against)    every line of the two texts as a `RevisedLine`, kept, added or removed, with the counts"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from debussy.artifact.views import RevisedLine, Revision


_WORD = re.compile(r"\s+|\S+")
_LEAST = 0.5   # a pair shares at least half its words, or its words are not marked


def _words(gone: str, came: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """The spans of `gone` and of `came` that differ, word by word; none for a pair that shares less than half its text."""
    a, b = _WORD.findall(gone), _WORD.findall(came)
    m = SequenceMatcher(None, a, b, autojunk=False)
    kept = sum(len(a[i]) for t in m.get_matching_blocks() for i in range(t.a, t.a + t.size) if not a[i].isspace())
    total = sum(len(x) for x in a + b if not x.isspace())
    if total == 0 or 2 * kept / total < _LEAST:   # the share of the non-blank text the two lines keep
        return [], []
    out: tuple[list[tuple[int, int]], list[tuple[int, int]]] = ([], [])
    for tag, i1, i2, j1, j2 in m.get_opcodes():
        if tag == "equal":
            continue
        for spans, toks, lo, hi in ((out[0], a, i1, i2), (out[1], b, j1, j2)):
            if hi > lo:
                start = sum(map(len, toks[:lo]))
                spans.append((start, start + sum(map(len, toks[lo:hi]))))
    return out


def revised(before: list[str], after: list[str], against: int) -> Revision:
    """`after` compared to `before`, the lines of version `against`: each line of both, in the order of reading (a removed block, then the
    block added in its place). `new` is a line's number in `after`, what a comment anchors on; a removed line has none."""
    rows: list[RevisedLine] = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if tag == "equal":
            rows += [
                RevisedLine(kind="ctx", old=i + 1, new=j + 1, text=before[i]) for i, j in zip(range(i1, i2), range(j1, j2), strict=True)
            ]
            continue
        gone = [RevisedLine(kind="del", old=i + 1, new=None, text=before[i]) for i in range(i1, i2)]
        came = [RevisedLine(kind="add", old=None, new=j + 1, text=after[j]) for j in range(j1, j2)]
        for g, c in zip(gone, came, strict=False):   # the blocks are paired line by line; the unpaired stay whole
            g.words, c.words = _words(g.text, c.text)
        rows += gone + came
    return Revision(
        against=against,
        added=sum(r.kind == "add" for r in rows),
        removed=sum(r.kind == "del" for r in rows),
        rows=rows,
    )
