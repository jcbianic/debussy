"""roles: a declared role (ADR 0032), its grammar, how one completes another, and what it is in Claude Code's words.

A role is declared by the core (the brick that bears its agents, in its code), by the instance (`roles/<id>.toml`, in its
repository) and by the brick above that bears its agents, in its own files, in that order: each completes the one below it, field by
field, a field written replacing the one below whole. Every key is known; another is a mistake, refused:

    instructions = \"\"\"…\"\"\"                  # what the agent is: added to Claude Code's system prompt
    skills = ["tdd", "pr"]                   # the skills loaded when its session starts
    allowed_tools = ["Bash(debussy *)", "Read"]   # the only tools it has (unwritten: all)
    disallowed_tools = ["WebFetch"]          # the tools it never has
    model = "opus"
    effort = "high"                          # low | medium | high | xhigh | max

    [persona]                                # optional: who its agents present themselves as
    name = "Ravel"
    face = "imagery/ravel.png"               # an image of the instance's repository, by a relative path
    personality = "…"

    parse(id, table, where)    the role a table declares; INVALID with where it is wrong
    read(folder, id)           the role `<folder>/<id>.toml` declares, None when there is no such file
    role.over(other)           this role completed by `other`
    role.args()                its launch arguments for Claude Code"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, fields, replace
from pathlib import Path, PurePosixPath
from typing import Any

from debussy.agent.model import checked_role
from debussy.kernel.errors import DomainError, invalid

ROLES = "roles"  # the instance's folder of roles, in its repository: one file each, `<id>.toml`
EFFORTS = ("low", "medium", "high", "xhigh", "max")
LISTS = ("skills", "allowed_tools", "disallowed_tools")
NAME_MAX = 60


@dataclass(frozen=True)
class Persona:
    """Who a role's agents present themselves as. None: not written, the role below says it."""

    name: str | None = None
    face: str | None = None  # a relative path in the instance's repository
    personality: str | None = None


@dataclass(frozen=True)
class Role:
    """A role as one declaration says it. None: not written, the declaration below says it."""

    id: str
    instructions: str | None = None
    skills: tuple[str, ...] | None = None
    allowed_tools: tuple[str, ...] | None = None
    disallowed_tools: tuple[str, ...] | None = None
    model: str | None = None
    effort: str | None = None
    persona: Persona = Persona()

    def over(self, other: Role | None) -> Role:
        """This role completed by `other`: each field `other` writes replaces this one's whole, the persona's too."""
        if other is None:
            return self
        written = {f.name: v for f in fields(Role) if f.name not in ("id", "persona") and (v := getattr(other, f.name)) is not None}
        mine = {f.name: v for f in fields(Persona) if (v := getattr(other.persona, f.name)) is not None}
        return replace(self, **written, persona=replace(self.persona, **mine))

    def prompt(self) -> str:
        """What is added to Claude Code's system prompt: who the agent presents itself as, then its instructions."""
        p = self.persona
        lines = [*([f"Tu t'appelles {p.name}."] if p.name else []), *([p.personality.strip()] if p.personality else [])]
        return "\n\n".join(x for x in ("\n".join(lines), (self.instructions or "").strip()) if x)

    def args(self) -> list[str]:
        """The role in Claude Code's words: an agent definition (`--agents`, `--agent`) for what restricts it, with an empty prompt, and
        its prompt in `--append-system-prompt` (a definition's prompt would replace Claude Code's whole system prompt). Its tools are
        the definition's `tools`, which hold under `bypassPermissions`, where `--allowed-tools` holds nothing."""
        defined: dict[str, Any] = {
            key: list(value) if isinstance(value, tuple) else value
            for key, value in (
                ("tools", self.allowed_tools),
                ("disallowedTools", self.disallowed_tools),
                ("skills", self.skills),
                ("model", self.model),
                ("effort", self.effort),
            )
            if value is not None and value != ""
        }
        args = []
        if defined:
            agent = {"description": f"Le rôle {self.id} de Debussy", "prompt": "", **defined}
            args += ["--agents", json.dumps({self.id: agent}, ensure_ascii=False), "--agent", self.id]
        if prompt := self.prompt():
            args += ["--append-system-prompt", prompt]
        return args


def parse(id: str, table: Any, where: str) -> Role:
    """The role `table` declares under the id `id`; INVALID (`BAD_ROLE`) saying `where` it is wrong."""

    def bad(at: str, why: str) -> DomainError:
        return invalid("BAD_ROLE", f"{where}{at} : {why}")

    try:
        checked_role(id)
    except DomainError:
        raise bad("", f"l'id d'un rôle est un mot en minuscules (lead), pas {id!r}") from None
    if not isinstance(table, dict):
        raise bad("", "une table est attendue")
    known = {"instructions", "model", "effort", "persona", *LISTS}
    if unknown := sorted(set(table) - known):
        raise bad(f".{unknown[0]}", f"clé inconnue ; un rôle connaît {', '.join(sorted(known))}")

    def text(key: str, value: Any, *, line: bool) -> str:
        if not isinstance(value, str) or not value.strip() or (line and "\n" in value.strip()):
            raise bad(f".{key}", "un texte d'une ligne est attendu" if line else "un texte non vide est attendu")
        return value.strip() if line else value

    def strings(key: str, value: Any) -> tuple[str, ...]:
        if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() and "\n" not in x for x in value):
            raise bad(f".{key}", "une liste de noms est attendue")
        return tuple(x.strip() for x in value)

    effort = table.get("effort")
    if effort is not None and effort not in EFFORTS:
        raise bad(".effort", f"parmi {', '.join(EFFORTS)}, pas {effort!r}")
    return Role(
        id=id,
        instructions=text("instructions", table["instructions"], line=False) if "instructions" in table else None,
        skills=strings("skills", table["skills"]) if "skills" in table else None,
        allowed_tools=strings("allowed_tools", table["allowed_tools"]) if "allowed_tools" in table else None,
        disallowed_tools=strings("disallowed_tools", table["disallowed_tools"]) if "disallowed_tools" in table else None,
        model=text("model", table["model"], line=True) if "model" in table else None,
        effort=effort,
        persona=_persona(table.get("persona", {}), bad),
    )


def _persona(table: Any, bad: Callable[[str, str], DomainError]) -> Persona:
    if not isinstance(table, dict):
        raise bad(".persona", "une table est attendue")
    if unknown := sorted(set(table) - {"name", "face", "personality"}):
        raise bad(f".persona.{unknown[0]}", "clé inconnue ; un persona connaît face, name, personality")
    name, face, personality = table.get("name"), table.get("face"), table.get("personality")
    if name is not None and (not isinstance(name, str) or not name.strip() or "\n" in name or len(name.strip()) > NAME_MAX):
        raise bad(".persona.name", f"un nom d'une ligne est attendu ({NAME_MAX} caractères au plus)")
    if face is not None and (
        not isinstance(face, str) or not face.strip() or PurePosixPath(face).is_absolute() or ".." in PurePosixPath(face).parts
    ):
        raise bad(".persona.face", "le chemin relatif d'une image, dans le dépôt de l'instance")
    if personality is not None and (not isinstance(personality, str) or not personality.strip()):
        raise bad(".persona.personality", "un texte non vide est attendu")
    return Persona(name.strip() if name else None, face, personality)


def read(folder: Path, id: str) -> Role | None:
    """The role `<folder>/<id>.toml` declares (the instance's `roles/`), None when there is no such file; INVALID when it does not
    read."""
    checked_role(id)
    path = folder / f"{id}.toml"
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_ROLE", f"{path} : {e}") from None
    return parse(id, data, str(path))
