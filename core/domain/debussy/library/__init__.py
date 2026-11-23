"""library: what an instance pulls from a repository (ADR 0077, ADR 0088, ADR 0092; a module, not a brick: it names none). Its words are a
source, a line of the lockfile and the kinds of item an owner declares; it hides Git, the copies kept in the runtime and the lockfile.

    wire(settings)                  the instance's `Upstream` (no lockfile to write when Debussy runs without an instance)
    Upstream(file, home, fetch=, refresh=); .declare(kind, check=, only=)    the one upstream and the handle of a kind
    Source, parse_source, is_folder, Line, FILE, SHORT    the words of a source and of a line pulled"""

from __future__ import annotations

from debussy.kernel.settings import Settings
from debussy.library.model import FILE, Line, Source, is_folder, parse_source
from debussy.library.service import SHORT, Upstream

__all__ = ["FILE", "SHORT", "Line", "Source", "Upstream", "is_folder", "parse_source", "wire"]


def wire(settings: Settings) -> Upstream:
    """The instance's upstream: its `library.toml`, and the copies in the runtime (None for the lockfile without an instance)."""
    file = settings.instance.folder / FILE if settings.instance else None
    return Upstream(file, settings.runtime / "skills")
