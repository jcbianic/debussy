"""documents: the documents an agent keeps (`owns`, ADR 0068), read and edited from its page, in a module beside Agent. It names no brick:
the keeper is an opaque key, what it keeps and where the Product's clone is are given to it (`build.py`).

    documents = wire(settings, draft, kept=lambda id: …, repo=lambda: …)
    documents.listing(id) / .read(id, path) / .write(id, path, text, caller) / .question(id, path)    (`service.py`)
    edits(runtime, id, at)            what the Director edited since a stamp, told to the keeper at its next session
    Kept(path, mode)                  a path kept: `repo:docs/architecture`, shared or strict

`kept.py`: the path kept, pure. `service.py`: the adapter, which reads and writes the files and the trace."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from debussy.documents.kept import Kept
from debussy.documents.service import DocumentEdit, DocumentEntry, DocumentList, DocumentRead, Documents, OwnedPath, edits
from debussy.kernel.draft import Draft
from debussy.kernel.settings import Settings


def wire(
    settings: Settings,
    draft: Draft | None = None,
    *,
    kept: Callable[[str], Sequence[Kept]] = lambda id: (),
    repo: Callable[[], Path | None] = lambda: None,
) -> Documents:
    """The documents of the instance, over its folder and the runtime. `kept`: what an owner keeps, asked by its key; `repo`: where the
    Product's clone is (None while there is none): both given by `build.py`."""
    return Documents(settings.instance.folder if settings.instance else None, settings.runtime, kept, repo, draft=draft)


__all__ = [
    "DocumentEdit",
    "DocumentEntry",
    "DocumentList",
    "DocumentRead",
    "Documents",
    "Kept",
    "OwnedPath",
    "edits",
    "wire",
]
