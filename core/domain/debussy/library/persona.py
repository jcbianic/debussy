"""library.persona: the words of a persona, the one who plays an agent (ADR 0096; pure: `personas.py` reads and writes the files). A persona is
the file `personas/<word>.toml` of the instance, its word its identity; the views say it to a person.

    Persona(word, name, face, personality)    who plays an agent: a name, a face (a relative path of the instance's repository), a personality
    persona_of(word, table, bad)    the persona a file declares: a name, required, a face and a personality; any other key is refused
    PersonaView; NewPersona; Miscast    a persona of the instance with who plays it; what the Director writes of one; what is wrong in the cast"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from debussy.kernel.errors import DomainError
from debussy.kernel.views import View

NAME_MAX = 60  # a persona's name: one line


@dataclass(frozen=True)
class Persona:
    """Who plays an agent (ADR 0096): a name, a face, a personality. `word` is its identity, the name of its file `personas/<word>.toml`."""

    word: str = ""
    name: str = ""
    face: str | None = None  # a relative path in the instance's repository
    personality: str | None = None


def persona_of(word: str, table: Any, bad: Callable[[str, str], DomainError]) -> Persona:
    """The persona a file `personas/<word>.toml` declares (ADR 0096): a name, required, a face and a personality; any other key is refused."""
    if not isinstance(table, dict) or "name" not in table:
        raise bad("", 'une persona a un nom (name = "Ravel") : une table avec au moins cette clé est attendue')
    if unknown := sorted(set(table) - {"name", "face", "personality"}):
        raise bad(f".{unknown[0]}", "clé inconnue ; un persona connaît face, name, personality")
    name, face, personality = table["name"], table.get("face"), table.get("personality")
    if not isinstance(name, str) or not name.strip() or "\n" in name or len(name.strip()) > NAME_MAX:
        raise bad(".name", f"un nom d'une ligne est attendu ({NAME_MAX} caractères au plus)")
    if face is not None and (not isinstance(face, str) or not face.strip() or face.startswith("/") or ".." in face.split("/")):
        raise bad(".face", "le chemin relatif d'une image, dans le dépôt de l'instance")
    if personality is not None and (not isinstance(personality, str) or not personality.strip()):
        raise bad(".personality", "un texte non vide est attendu")
    return Persona(word, name.strip(), face, personality)


class PersonaView(View):
    """A persona of the instance (`personas/<word>.toml`, ADR 0096): its `word` (its identity), name, face and personality, and the agent
    that plays it (`agent`, its id, and `agent_name`, what a person reads; both empty for a free persona). `state` says where it comes from:
    `own`, `pulled` (with its `source`, `version` and `update`, as an avatar's) or, offered by a library, `offered` (T5)."""

    word: str
    name: str
    face: str = ""
    personality: str = ""
    agent: str = ""
    agent_name: str = ""
    state: str = "own"  # `own`, `pulled` from a library (its line `[[persona]]`) or `offered` by one, not pulled yet
    source: str = ""
    version: str = ""  # the short id of the version a pulled persona is at
    update: str = ""  # the short id of the version its source holds when the file differs there


class NewPersona(BaseModel):
    """What the Director writes of a persona: a name, a face (a relative path of the instance's repository) and a personality."""

    name: str
    face: str = ""
    personality: str = ""


class Miscast(View):
    """What is wrong in the instance's cast (`cast.toml`, ADR 0096), in the words of the personas, never an id: `orphans`, the personas whose
    line names an agent that is gone; `unknown`, the words of a line that have no file; `doubles`, the personas two agents hold; `unreadable`,
    why a file does not read (`cast.toml` or a persona's), empty when all read."""

    orphans: list[str] = []
    unknown: list[str] = []
    doubles: list[str] = []
    unreadable: str = ""

    @property
    def empty(self) -> bool:
        return not (self.orphans or self.unknown or self.doubles or self.unreadable)
