"""personas: who plays each agent of the instance, read (ADR 0096). A persona is a file of the instance, `personas/<word>.toml`, whose
identity is its word (never an emitted id, ADR 0076); `cast.toml`, at the root of the instance beside `library.toml`, says which agent each
plays, a line `<agent id> = "<word>"` and nothing else. Nothing here writes: a file is the Director's, by hand, until the verbs of the
cast come.

    name = "Farrenc"                  # required: one line, 60 characters at most
    face = "avatars/farrenc.png"      # an image of the instance's repository, by a relative path
    personality = \"\"\"…\"\"\"            # a text

    Personas(instance)                over the instance's folder (None: no instance, nobody cast)
    .of(agents)                       the persona of the day of each agent: its line of `cast.toml` and the file that word names; with no
                                      line, the former block `[persona]` of its file (a version more); with a line the file does not give,
                                      none: the line is a choice, nothing replaces it. The only rule of resolution
    .miscast(agents)                  what is wrong in the cast, in words: lines of agents that are gone, words with no file, a persona
                                      two agents hold, a file that does not read (`Miscast`); reading stops nothing
    .stamp()                          when `cast.toml`, `personas/` and each of its files last changed: a `stat` each, nothing opened"""

from __future__ import annotations

import tomllib
from collections.abc import Collection, Mapping
from pathlib import Path

from debussy.agent.identity import Agent, Persona, persona_of
from debussy.agent.model import KIND
from debussy.agent.views import Miscast
from debussy.kernel.errors import DomainError, invalid, not_found

CAST = "cast.toml"  # at the root of the instance
FOLDER = "personas"  # in the instance: one file each, `<word>.toml`


class Personas:
    def __init__(self, instance: Path | None):
        self._root = instance

    def of(self, agents: Mapping[str, Agent]) -> dict[str, Persona | None]:
        cast, _ = self._cast()
        found: dict[str, Persona | None] = {}
        for id, agent in agents.items():
            if id not in cast:
                found[id] = agent.persona
                continue
            try:
                found[id] = self._persona(cast[id])
            except DomainError:
                found[id] = None
        return found

    def miscast(self, agents: Collection[str]) -> Miscast:
        cast, why = self._cast()
        orphans = sorted({w for id, w in cast.items() if id not in agents})
        held = [w for id, w in cast.items() if id in agents]
        unknown: set[str] = set()
        for word in set(held):
            try:
                self._persona(word)
            except DomainError as e:
                if e.code == "NO_PERSONA":
                    unknown.add(word)
                else:
                    why = why or e.why
        return Miscast(
            orphans=orphans,
            unknown=sorted(unknown),
            doubles=sorted({w for w in held if held.count(w) > 1}),
            unreadable=why,
        )

    def stamp(self) -> tuple[tuple[str, tuple[int, int] | None], ...]:
        if self._root is None:
            return ()
        folder = self._root / FOLDER
        files = sorted(folder.glob("*.toml")) if folder.is_dir() else []
        return tuple((f.name if f.parent == folder else CAST, _stat(f)) for f in [self._root / CAST, folder, *files])

    def _cast(self) -> tuple[dict[str, str], str]:
        """The lines of `cast.toml` (agent id to word), and why it does not read: an unreadable file casts nobody."""
        path = self._root / CAST if self._root is not None else None
        if path is None or not path.is_file():
            return {}, ""
        try:
            data = tomllib.loads(path.read_text())
            for id, word in data.items():
                if not isinstance(word, str) or KIND.fullmatch(word) is None:
                    raise invalid("BAD_CAST", f"{CAST}.{id} : le mot d'une persona est attendu, en minuscules (farrenc), pas {word!r}")
        except (tomllib.TOMLDecodeError, OSError) as e:
            return {}, f"{CAST} : {e}"
        except DomainError as e:
            return {}, e.why
        return data, ""

    def _persona(self, word: str) -> Persona:
        """The persona of the file `personas/<word>.toml`; NOT_FOUND (`NO_PERSONA`) when there is none, INVALID (`BAD_PERSONA`) when it does
        not read."""
        path = self._root / FOLDER / f"{word}.toml" if self._root is not None else None
        if path is None or not path.is_file():
            raise not_found("NO_PERSONA", f"{FOLDER}/{word}.toml n'existe pas")
        where = f"{FOLDER}/{word}.toml"

        def bad(at: str, why: str) -> DomainError:
            return invalid("BAD_PERSONA", f"{where}{at} : {why}")

        try:
            return persona_of(word, tomllib.loads(path.read_text()), bad)
        except (tomllib.TOMLDecodeError, OSError) as e:
            raise bad("", str(e)) from None


def _stat(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size
