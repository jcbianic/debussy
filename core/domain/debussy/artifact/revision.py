"""revision: a text compared line by line with the version before it, pure. The standard library's `difflib` alone.

revised(before, after, against)    every line of the two texts as a `RevisedLine`, kept, added or removed, with the counts"""

from __future__ import annotations

from difflib import SequenceMatcher

from debussy.artifact.views import RevisedLine, Revision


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
        rows += [RevisedLine(kind="del", old=i + 1, new=None, text=before[i]) for i in range(i1, i2)]
        rows += [RevisedLine(kind="add", old=None, new=j + 1, text=after[j]) for j in range(j1, j2)]
    return Revision(
        against=against,
        added=sum(r.kind == "add" for r in rows),
        removed=sum(r.kind == "del" for r in rows),
        rows=rows,
    )
