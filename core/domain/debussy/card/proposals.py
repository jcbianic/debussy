"""proposals: where each proposal of a markdown text stands (ADR 0113), pure. A proposal is a bullet that opens with `[Pn]`, read when
the text was deposited (`artifact.Proposal`); it is settled by the Director's mark on its line.

    standing(artifact, comments)    each proposal of the artifact as a `ProposalView`, with the mark that settles it

A mark counts when its comment starts on the proposal's line; the last one, in the journal's order, holds; a comment with no mark
settles nothing."""

from __future__ import annotations

from collections.abc import Sequence

from debussy.artifact import Artifact, CommentView, ProposalView


def standing(artifact: Artifact, comments: Sequence[CommentView]) -> list[ProposalView]:
    """The proposals of `artifact`, each with the mark of the last of `comments` (in the journal's order) that is made on its line, None when open."""
    marks = {c.line: c.mark for c in comments if c.mark and c.line}
    return [ProposalView(id=p.id, line=p.line, text=p.text, mark=marks.get(p.line)) for p in artifact.deposit.proposals]
