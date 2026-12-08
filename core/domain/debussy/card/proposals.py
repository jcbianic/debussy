"""proposals: where each proposal of a markdown text stands (ADR 0113), pure. A proposal is a bullet that opens with `[Pn]`, read when
the text was deposited (`artifact.Proposal`); it is settled by the Director's mark on its line.

    previous(artifact, held, seals) the artifact of the version just before `artifact`'s, with its number: what a text is compared with
    standing(artifact, comments)    each proposal of the artifact as a `ProposalView`, with the mark that settles it

A mark counts when its comment starts on the proposal's line; the last one, in the journal's order, holds; a comment with no mark
settles nothing."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass

from debussy.artifact import Artifact, CommentView, Mark, ProposalView, versions


@dataclass(frozen=True)
class Earlier:
    """An artifact of an earlier version of the same type and file name, with the comments made on it."""

    version: int
    artifact: Artifact
    comments: Sequence[CommentView]


@dataclass(frozen=True)
class Carried:
    """The mark a proposal had in an earlier version: its number, its text then, the mark and the reason given with it."""

    version: int
    text: str
    mark: Mark
    note: str


def earlier(
    artifact: Artifact, held: Iterable[Artifact], seals: Mapping[int, Collection[str]], comments: Mapping[int, Sequence[CommentView]]
) -> list[Earlier]:
    """The artifacts of `held` that stand in the versions before `artifact`'s (`artifact.versions`) with its type and its file name."""
    type = artifact.deposit.type
    shelf = versions([a for a in held if a.deposit.type == type], seals).get(type, [])
    mine = next((n for n, v in enumerate(shelf, 1) if any(a.place == artifact.place for a in v.artifacts)), 0)
    return [
        Earlier(n, a, comments.get(a.place, ()))
        for n, v in enumerate(shelf[: max(mine - 1, 0)], 1)
        for a in v.artifacts
        if a.name == artifact.name
    ]


def previous(artifact: Artifact, held: Iterable[Artifact], seals: Mapping[int, Collection[str]]) -> tuple[int, Artifact] | None:
    """The artifact of version n-1 with `artifact`'s type and file name, and n-1, where `artifact` is in version n. None in a first version,
    or when version n-1 holds no file of that name (a renamed text is not compared: it is another text)."""
    type = artifact.deposit.type
    shelf = versions([a for a in held if a.deposit.type == type], seals).get(type, [])
    mine = next((n for n, v in enumerate(shelf, 1) if any(a.place == artifact.place for a in v.artifacts)), 0)
    if mine < 2:
        return None
    return next(((mine - 1, a) for a in shelf[mine - 2].artifacts if a.name == artifact.name), None)


def carried(proposal_id: str, before: Sequence[Earlier]) -> Carried | None:
    """The mark the proposal `proposal_id` had in the latest earlier version that settled it, None when none did."""
    out = None
    for e in before:
        for p in e.artifact.deposit.proposals:
            if p.id == proposal_id and (m := _last(e.comments, p.line)):
                out = Carried(e.version, p.text, m.mark, m.text)  # type: ignore[arg-type]
    return out


def _last(comments: Sequence[CommentView], line: int) -> CommentView | None:
    return next((c for c in reversed(comments) if c.mark and c.line == line), None)


def standing(artifact: Artifact, comments: Sequence[CommentView], before: Sequence[Earlier] = ()) -> list[ProposalView]:
    """The proposals of `artifact`, each with the mark of the last of `comments` (in the journal's order) made on its line, None when
    open. With none, a proposal of the same text keeps the mark it had in an earlier version (`version`); a reworded one stays open and
    recalls it (`was`, `note`, `version`)."""
    marks = {c.line: c.mark for c in comments if c.mark and c.line}
    out = []
    for p in artifact.deposit.proposals:
        mark, c = marks.get(p.line), carried(p.id, before)
        if c is None:
            out.append(ProposalView(id=p.id, line=p.line, text=p.text, mark=mark))
        elif c.text == p.text:
            out.append(ProposalView(id=p.id, line=p.line, text=p.text, mark=mark or c.mark, version=c.version))
        else:
            out.append(ProposalView(id=p.id, line=p.line, text=p.text, mark=mark, version=c.version, was=c.mark, note=c.note))
    return out
