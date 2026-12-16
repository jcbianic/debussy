"""review: the body of a review as GitHub takes it (pure, card 545): the comments the Director sent, already sorted into those that sit on
a line of the pull request's diff and the text for the rest. `review_payload` is its one verb; the module Git alone knows what the forge
wants (`commit_id`, `side`, `start_line`)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

Placed = tuple[str, int, int, str, str]  # path as the diff names it, first line, last line, side ("new" or "old"), text


def review_payload(sha: str, body: str, placed: Sequence[Placed], prefix: str = "") -> dict[str, Any]:
    """The review of `body` and of `placed` comments, one `COMMENT` review on the commit `sha`: a range carries `start_line` and
    `start_side`, a single line does not; `new` lines are `RIGHT`, `old` ones `LEFT`; `prefix`, the id of a repository that is not the
    default one, leads the paths the diff names and is dropped, GitHub knowing the repository's own."""
    out = []
    for path, first, last, side, text in placed:
        s = "RIGHT" if side == "new" else "LEFT"
        one: dict[str, Any] = {"path": path.removeprefix(f"{prefix}/") if prefix else path, "body": text, "line": last, "side": s}
        if last > first:
            one |= {"start_line": first, "start_side": s}
        out.append(one)
    return {"commit_id": sha, "event": "COMMENT", "body": body, "comments": out}
