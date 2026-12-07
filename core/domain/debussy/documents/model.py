"""model: a path kept (ADR 0068), as the owner's file writes it, and the views of the documents it opens. Pure."""

from __future__ import annotations

from dataclasses import dataclass

from debussy.kernel.views import View


@dataclass(frozen=True)
class Kept:
    """A path an agent keeps (ADR 0068): its scope, a relative path of it without a trailing slash, and how the others stand to it."""

    path: str  # `<scope>:<path>`, written whole: `repo:docs/architecture`
    mode: str = "shared"

    @property
    def scope(self) -> str:
        return self.path.split(":", 1)[0]

    @property
    def parts(self) -> tuple[str, ...]:
        return tuple(self.path.split(":", 1)[1].split("/"))

    def overlaps(self, other: Kept) -> bool:
        """Whether the two paths are the same or one holds the other (same scope; folders by their names, not by their letters)."""
        a, b = self.parts, other.parts
        return self.scope == other.scope and a[: len(b)] == b[: len(a)]


class OwnedPath(View):
    """A path the agent keeps, as its file says it, and whether it is there."""

    path: str  # `repo:docs/architecture`
    mode: str  # shared | strict
    present: bool
    where: str = ""  # why it is not readable now (no clone of the Product, no such folder); empty when it is


class DocumentEntry(View):
    """A Markdown file under a path the agent keeps."""

    path: str  # `repo:docs/architecture/overview.md`
    name: str  # its file's name
    mode: str
    size: int
    modified: str  # a UTC stamp


class DocumentEdit(View):
    at: str
    by: str
    size: int


class DocumentList(View):
    agent: str
    owns: list[OwnedPath]
    documents: list[DocumentEntry]


class DocumentRead(View):
    agent: str
    path: str
    name: str
    mode: str
    text: str
    modified: str
    edits: list[DocumentEdit]  # the Director's last edits, newest first
