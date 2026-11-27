"""library: what an instance pulls from a repository (ADR 0077, ADR 0088, ADR 0093; a module, not a brick: it names none). Its words are a
source, a line of the lockfile and the kinds of item an owner declares; it hides Git, the copies kept in the runtime and the lockfile.

    wire(settings)                  the instance's `Upstream` (no lockfile to write when Debussy runs without an instance)
    Upstream(file, home, fetch=, refresh=); .declare(kind, check=, only=, offered=, looks_for=)    the one upstream and the handle of a kind, `Declared`;
    .offers(ref)                    what a source offers, `{kind: n}`, for the kinds that say how to count it (ADR 0093)
    Declared.offered(first=, source=); .stale(name, caller); .keep(name, caller)    the items the sources offer (`Offer`: name, source, path, file),
                                    the line whose source moved, and that line kept at the source's version: once for every kind
    parse_source, is_folder, walkable, Line, FILE, SHORT    the words of a source and of a line pulled (`walkable`: whether a step of a path may be walked)

`model.py`: the words of what an instance pulls from a repository, and the file that says it (pure; the upstream reads and
    writes the files).
`service.py`: what an instance pulls from a repository, and keeps there (ADR 0077, ADR 0088).
"""

from __future__ import annotations

from debussy.kernel.settings import Settings
from debussy.library.model import FILE, Line, is_folder, parse_source, walkable
from debussy.library.service import SHORT, Declared, Offer, Upstream

__all__ = ["FILE", "SHORT", "Declared", "Line", "Offer", "Upstream", "is_folder", "parse_source", "walkable", "wire"]


def wire(settings: Settings) -> Upstream:
    """The instance's upstream: its `library.toml`, and the copies in the runtime (None for the lockfile without an instance)."""
    file = settings.instance.folder / FILE if settings.instance else None
    return Upstream(file, settings.runtime / "library")
