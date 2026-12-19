"""draft: where a brick writes the instance's definition (card 331, ADR 0063 D3 amended). A brick that writes a file of the definition
(a board's, an agent's…) names no git and no instance: it is handed a `Draft`, writes under `draft.root`, and says what it did with
`draft.record`. Two adapters make the seam real: `InPlace`, here, writes in the instance's folder itself and keeps no account (a folder
that is no repository of its own: the tests, a new instance, the bac), and the instance's `Worktree`, the draft proper, which commits each
gesture on a branch of its own and has it published.

    draft.root                          the folder a verb writes the definition in (read the file there too, that is the Director's view)
    draft.folder                        the folder the draft writes in, read without git and without making it: it may not exist yet (card 577)
    draft.record(paths, said, caller)   the gesture done: `paths` (relative to the root, a path that is gone included), `said` its words
                                        (`board edit rr0xwy`), `caller` who did it; REFUSED `DRAFT_BUSY` while the draft is being resolved
    draft.removed()                     the paths (relative to the root) the draft deletes from what it was made of, recorded or not: a deletion that
                                        waits. A file the draft merely lacks, because the root received it since, is not one
    draft.committed(path)               the short id of the last commit of `path` (relative to the root) when the file holds nothing that is not
                                        recorded; None when it is modified, not recorded or never committed, and always for `InPlace` (card 385, T6b)"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from debussy.kernel.caller import Caller


class Draft(Protocol):
    @property
    def root(self) -> Path: ...

    @property
    def folder(self) -> Path: ...

    def record(self, paths: Sequence[str], said: str, caller: Caller) -> None: ...

    def removed(self) -> set[str]: ...

    def committed(self, path: str) -> str | None: ...


@dataclass(frozen=True)
class InPlace:
    """The draft of a folder that has no repository of its own: the definition is written where it is read, nothing is recorded."""

    root: Path

    @property
    def folder(self) -> Path:
        return self.root

    def record(self, paths: Sequence[str], said: str, caller: Caller) -> None:
        return None

    def removed(self) -> set[str]:
        return set()

    def committed(self, path: str) -> str | None:
        return None


type Touched = Callable[[str], None]  # says a path (relative to the draft's root) a verb wrote or removed

_open: ContextVar[tuple[Draft, list[str]] | None] = ContextVar("draft-gesture", default=None)


class Gestures:
    """What a brick that writes the definition holds over a `Draft`: `gesture(said, caller)` brackets a verb, which says each path it
    wrote or removed, and the draft records them once, when the verb ends (what was written stays recorded when the verb then fails). A verb
    that calls another, in this brick or in another over the same draft, is one gesture: the outermost's words."""

    def __init__(self, draft: Draft | None, folder: Path | None = None):
        self.draft = draft if draft is not None else InPlace(folder or Path())
        self._folder = folder

    @property
    def root(self) -> Path:
        return self.draft.root

    def at(self, path: Path) -> Path:
        """`path`, a path of the instance's folder, as the draft holds it: where a verb writes it and where the Director's editor reads it."""
        return path if self._folder is None else self.draft.root / path.relative_to(self._folder)

    def seen(self, path: Path) -> Path:
        """`path` as the Director sees the draft, for a read: the draft's folder when it exists (one `stat`), else the instance's. No git, no
        draft made, none put back, none refused: `at` is the writer's door, this is the reader's (card 577).

        The price, accepted (ADR 0095: a read reads apart and writes nothing): a draft where nothing waits is not put back on `origin` by a
        read, so it may lag behind it. The next gesture (`at`, then `root`) puts it back. A reader that merges the draft with the instance's
        own folder, as `installs` does, still counts what the instance gained."""
        if (
            self._folder is None or self.draft.folder == self._folder or not self.draft.folder.is_dir()
        ):  # in place: written where it is read
            return path
        return self.draft.folder / path.relative_to(self._folder)

    @contextmanager
    def gesture(self, said: str, caller: Caller) -> Iterator[Touched]:
        held = _open.get()
        if held is not None and held[0] is self.draft:
            yield held[1].append
            return
        paths: list[str] = []
        token = _open.set((self.draft, paths))
        try:
            yield paths.append
        finally:
            _open.reset(token)
            if paths:
                self.draft.record(list(dict.fromkeys(paths)), said, caller)
