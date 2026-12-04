"""draft: where a brick writes the instance's definition (card 331, ADR 0063 D3 amended). A brick that writes a file of the definition
(a board's, an agent's…) names no git and no instance: it is handed a `Draft`, writes under `draft.root`, and says what it did with
`draft.record`. Two adapters make the seam real: `InPlace`, here, writes in the instance's folder itself and keeps no account (a folder
that is no repository of its own: the tests, a new instance, the bac), and the instance's `Worktree`, the draft proper, which commits each
gesture on a branch of its own and has it published.

    draft.root                          the folder a verb writes the definition in (read the file there too, that is the Director's view)
    draft.record(paths, said, caller)   the gesture done: `paths` (relative to the root, a path that is gone included), `said` its words
                                        (`board edit rr0xwy`), `caller` who did it; REFUSED `DRAFT_BUSY` while the draft is being resolved
    draft.removed()                     the paths (relative to the root) the draft deletes from what it was made of, recorded or not: a deletion that
                                        waits. A file the draft merely lacks, because the root received it since, is not one"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from debussy.kernel.caller import Caller


class Draft(Protocol):
    @property
    def root(self) -> Path: ...

    def record(self, paths: Sequence[str], said: str, caller: Caller) -> None: ...

    def removed(self) -> set[str]: ...


@dataclass(frozen=True)
class InPlace:
    """The draft of a folder that has no repository of its own: the definition is written where it is read, nothing is recorded."""

    root: Path

    def record(self, paths: Sequence[str], said: str, caller: Caller) -> None:
        return None

    def removed(self) -> set[str]:
        return set()
