"""library: what an instance pulls from a repository (ADR 0077, ADR 0088, ADR 0093; a module, not a brick: it names none). Its words are a
source, a line of the lockfile and the kinds of item an owner declares; it hides Git, the copies kept in the runtime and the lockfile.

    wire(settings)                  the instance's `Upstream` (no lockfile to write when Debussy runs without an instance)
    Upstream(file, home, fetch=, refresh=); .declare(kind, check=, only=, offered=, files=, looks_for=, limit=)    the one upstream and the handle of a kind, `Declared`;
    .offers(ref)                    what a source offers, `{kind: n}`, for the kinds that say how to count it (ADR 0093)
    Declared.offered(first=, source=); .take(name, source, missing); .read(item); .record(*lines); .renew(name, caller, write=)
                                    one pull from a source, once for every kind: the items the sources offer (`Offer`: name, source,
                                    path, file, the line `pulled` from it), one of them found and read at the version its source's copy
                                    holds, the lines of what was pulled, and the line whose source moved taken to that version
    Upstream.avatars; AvatarView   the avatars the sources offer and the instance pulls (`avatars.py`): `.list(collection)`, `.pull(names, caller,
                                    collection=)`, `.updates()`, `.image(name)`, `.upstream(name)`, `.replace(name, caller)`, `.keep(name, caller)`
    avatar_kind(up); AVATAR_FOLDER; AVATAR_SUFFIXES    the kind `avatar` on an upstream (what a persona pulled brings its avatar by), where an instance keeps them, and the suffixes of an image
    parse_source, is_folder, walkable, Line, FILE, SHORT    the words of a source and of a line pulled (`walkable`: whether a step of a path may be walked)

`avatars.py`: the images an instance pulls from a library (ADR 0088).
`model.py`: the words of what an instance pulls from a repository, and the file that says it (pure; the upstream reads and
    writes the files).
`service.py`: what an instance pulls from a repository, and keeps there (ADR 0077, ADR 0088).
"""

from __future__ import annotations

from debussy.kernel.draft import Draft
from debussy.kernel.settings import Settings
from debussy.library.avatars import FOLDER as AVATAR_FOLDER
from debussy.library.avatars import SUFFIXES as AVATAR_SUFFIXES
from debussy.library.avatars import AvatarView
from debussy.library.avatars import declared as avatar_kind
from debussy.library.model import FILE, Line, is_folder, parse_source, walkable
from debussy.library.service import SHORT, Declared, Offer, Upstream

__all__ = ["AVATAR_FOLDER", "AVATAR_SUFFIXES", "FILE", "SHORT", "AvatarView", "Declared", "Line", "Offer", "Upstream", "is_folder", "avatar_kind", "parse_source", "walkable", "wire"]


def wire(settings: Settings, draft: Draft | None = None) -> Upstream:
    """The instance's upstream: its `library.toml`, and the copies in the runtime (None for the lockfile without an instance)."""
    file = settings.instance.folder / FILE if settings.instance else None
    return Upstream(file, settings.runtime / "library", draft=draft)
