"""kept: a path an agent keeps (ADR 0068), as its file writes it. Pure."""

from __future__ import annotations

from dataclasses import dataclass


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
