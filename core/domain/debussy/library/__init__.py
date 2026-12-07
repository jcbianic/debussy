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
    Upstream.personas; Persona, PersonaView, NewPersona, Miscast    the personas of the instance and the cast (`personas.py`, `persona.py`): `.of(ids)`, `.miscast(ids)`,
                                    `.list()`, `.write(word, name, face, personality, caller)`, `.rename`, `.drop`, `.cast(agent, word, caller)`, `.offered()`, `.pull(words, caller,
                                    version=)`, `.updates()`, `.upstream(word)`, `.replace`, `.keep`, `.stamp()`; the ports `names` and `files` come from `build.py`
    Avatars.kind; .FOLDER; .SUFFIXES    the kind `avatar` on the upstream (what a persona pulled brings its avatar by), where an instance keeps them, the suffixes of an image
    parse_source, is_folder, walkable, Line, FILE, SHORT    the words of a source and of a line pulled (`walkable`: whether a step of a path may be walked)

`avatars.py`: the images an instance pulls from a library (ADR 0088).
`persona.py`: the words of a persona and its views (pure).
`personas.py`: who plays each agent of the instance and the persona files it pulls (ADR 0096), `cast.toml` and `personas/`.
`model.py`: the words of what an instance pulls from a repository, and the file that says it (pure; the upstream reads and
    writes the files).
`service.py`: what an instance pulls from a repository, and keeps there (ADR 0077, ADR 0088).
"""

from __future__ import annotations

from collections.abc import Callable, Container, Iterable, Mapping

from debussy.kernel.draft import Draft
from debussy.kernel.settings import Settings
from debussy.library.avatars import AvatarView
from debussy.library.model import FILE, SHORT, Line, is_folder, parse_source, walkable
from debussy.library.persona import Miscast, NewPersona, Persona, PersonaView
from debussy.library.service import Declared, Offer, Upstream

__all__ = [
    "FILE",
    "SHORT",
    "AvatarView",
    "Declared",
    "Line",
    "Miscast",
    "NewPersona",
    "Offer",
    "Persona",
    "PersonaView",
    "Upstream",
    "is_folder",
    "parse_source",
    "walkable",
    "wire",
]


def wire(
    settings: Settings,
    draft: Draft | None = None,
    *,
    names: Callable[[Iterable[str]], Mapping[str, str]] = lambda ids: {},
    files: Callable[[], Container[str]] | None = None,
) -> Upstream:
    """The instance's upstream: its `library.toml`, and the copies in the runtime (None for the lockfile without an instance)."""
    file = settings.instance.folder / FILE if settings.instance else None
    return Upstream(file, settings.runtime / "library", draft=draft, names=names, files=files)
