"""identity: a declared agent (ADR 0032, 0042, 0067), its grammar and what it is in Claude Code's words (pure: the service reads the
instance's files).

An agent is an identity, and the instance's file alone (`agents/<id>.toml`, in its repository) is its definition: the core declares none
(ADR 0017 A12), nothing above completes it, and it knows no template and no post (ADR 0067). Every key is known; another is a mistake,
refused:

    instructions = \"\"\"…\"\"\"                  # what the agent is: added to Claude Code's system prompt
    brief = \"\"\"…\"\"\"                         # what its session is told first, before the data its birth brings (ADR 0032, D7 bis)
    skills = ["tdd", "pr"]                   # the skills installed on it, from the instance's libraries: its session has these and no other (ADR 0066)
    allowed_tools = ["Bash(debussy *)", "Read"]   # the only tools it has (unwritten: all)
    disallowed_tools = ["WebFetch"]          # the tools it never has
    model = "opus"
    effort = "high"                          # low | medium | high | xhigh | max
    department = "Tech"                      # a label that groups the organisation for the Director
    reports_to = "ravel"                     # the agent it reports to: its line (ADR 0042, D7), written by the instance alone

    [persona]                                # optional: who the agent presents itself as
    name = "Ravel"
    face = "imagery/ravel.png"               # an image of the instance's repository, by a relative path
    personality = "…"

    parse(id, table, where)    the agent a table declares; INVALID with where it is wrong
    an_image(face)             whether its face names an image, by its suffix: the gateway serves no other file
    agent.args(denied)         its launch arguments for Claude Code, with the tools no agent has (`denied`)
    agent.kept()               the agent whole, as an assignment keeps the one it was born of
    cited(text)                the `debussy …` commands a file's text cites: the words of each, then its options"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from debussy.agent.model import KIND, checked_role
from debussy.kernel.errors import DomainError, invalid

AGENTS = "agents"  # the instance's folder of agents, in its repository: one file each, `<id>.toml`
FORMER = "roles"  # where an agent was declared before ADR 0042: refused, saying where to write
EFFORTS = ("low", "medium", "high", "xhigh", "max")
LISTS = ("skills", "allowed_tools", "disallowed_tools")
LINE = ("department", "reports_to")  # where an agent sits in the organisation
FORMER_KEYS = {  # what a file of an earlier version wrote: refused, saying what replaced it (ADR 0067)
    "function": "le type d'un poste se lit à la clé qui le déclare (master, orchestrator…) : retirez la clé",
    "template": "un template n'est qu'un modèle copié dans agents/ : l'agent n'en garde aucun lien, retirez la clé",
    "conversation": "tout agent se converse : retirez la clé `conversation`",
}
NAME_MAX = 60
FACES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg")  # what a face may be: an image, and nothing else of the repository


@dataclass(frozen=True)
class Persona:
    """Who an agent presents itself as. None: not written, the agent below says it."""

    name: str | None = None
    face: str | None = None  # a relative path in the instance's repository
    personality: str | None = None


WRITERS = ("Write", "Edit", "NotebookEdit", "Agent")  # the tools a read-only agent never has: they write, or hand the work to another


@dataclass(frozen=True)
class Agent:
    """An agent as its file says it. None: not written."""

    id: str
    instructions: str | None = None
    skills: tuple[str, ...] | None = None
    allowed_tools: tuple[str, ...] | None = None
    disallowed_tools: tuple[str, ...] | None = None
    model: str | None = None
    effort: str | None = None
    department: str | None = None
    reports_to: str | None = None  # the id of the agent it reports to
    brief: str | None = None  # what its session is told first, before the data of its birth
    persona: Persona = Persona()

    def prompt(self) -> str:
        """What is added to Claude Code's system prompt: who the agent presents itself as, then its instructions."""
        p = self.persona
        lines = [*([f"Tu t'appelles {p.name}."] if p.name else []), *([p.personality.strip()] if p.personality else [])]
        return "\n\n".join(x for x in ("\n".join(lines), (self.instructions or "").strip()) if x)

    def kept(self) -> str:
        """The agent whole, as JSON: what an assignment keeps of the agent it was born of, to read its version again (`model.fingerprint`)
        and what it was."""
        return json.dumps(asdict(self), ensure_ascii=False)

    def args(self, denied: Sequence[str] = (), reads: Sequence[str] | None = None) -> list[str]:
        """The agent in Claude Code's words: an agent definition (`--agents`, `--agent`) for what restricts it, with an empty prompt, and
        its prompt in `--append-system-prompt` (a definition's prompt would replace Claude Code's whole system prompt). Its tools are
        the definition's `tools`, which hold under `bypassPermissions`, where `--allowed-tools` holds nothing. `denied`: the tools
        every agent of the instance never has, which the bricks above give (a permission, no instruction), added to those it never has;
        not the agent's, they make no version of it.

        A tool never had by its name (`WebFetch`) stays in the definition's `disallowedTools`. One never had for some of its uses
        (`Bash(rm *)`) goes to `--disallowedTools=` instead: in a definition, Claude Code takes such a pattern for the
        whole tool and removes Bash from the agent (measured: 25 tools, no Bash), where the option keeps it and denies the pattern.

        `reads`: given, the agent is read-only for this launch (a birth marked so, ADR 0068): it loses `WRITERS`, and Bash, where it has it, is
        read as these patterns. Declared, not proven: under `bypassPermissions` a Bash pattern leaves Bash whole (measured), the agent's
        brief is what asks it to write nothing. It makes no version: `kept` stays the file's."""
        tools = self.allowed_tools
        if reads is not None:
            if tools is not None:
                kept = [x for t in tools for x in ([*reads] if t.partition("(")[0] == "Bash" else [t]) if x not in WRITERS]
                tools = tuple(dict.fromkeys(kept))
            denied = (*denied, *WRITERS)
        every = tuple(dict.fromkeys((*(self.disallowed_tools or ()), *denied)))
        never = tuple(t for t in every if "(" not in t) or None
        scoped = [f"--disallowedTools={t}" for t in every if "(" in t]
        defined: dict[str, Any] = {
            key: list(value) if isinstance(value, tuple) else value
            for key, value in (
                ("tools", tools),
                ("disallowedTools", never),
                ("skills", self.skills),
                ("model", self.model),
                ("effort", self.effort),
            )
            if value is not None and value != ""
        }
        args = list(scoped)
        if defined:
            agent = {"description": f"L'agent {self.id} de Debussy", "prompt": "", **defined}
            args += ["--agents", json.dumps({self.id: agent}, ensure_ascii=False), "--agent", self.id]
        if prompt := self.prompt():
            args += ["--append-system-prompt", prompt]
        return args


COMMAND = re.compile(r"\bdebussy((?: [^`\n]*)?)")  # a command a text cites, up to the end of its line or its code span


def cited(text: str) -> list[tuple[list[str], list[str]]]:
    """The `debussy …` commands a text cites, each as its words (`thing show`: the leading lowercase words) and its options (`--id`)."""
    found = []
    for rest in COMMAND.findall(text):
        tokens = rest.split()
        words: list[str] = []
        for t in tokens:
            if not re.fullmatch(r"[a-z][a-z-]*", t):
                break
            words.append(t)
        if words:
            found.append((words, [t.split("=")[0] for t in tokens if re.fullmatch(r"--[a-z][a-z-]*(=.*)?", t)]))
    return found


def an_image(face: str) -> bool:
    return face.lower().endswith(FACES)


def parse(id: str, table: Any, where: str) -> Agent:
    """The agent `table` declares under the id `id`; INVALID (`BAD_AGENT`) saying `where` it is wrong."""

    def bad(at: str, why: str) -> DomainError:
        return invalid("BAD_AGENT", f"{where}{at} : {why}")

    try:
        checked_role(id)
    except DomainError:
        raise bad("", f"l'id d'un agent est un mot en minuscules (lead), pas {id!r}") from None
    if not isinstance(table, dict):
        raise bad("", "une table est attendue")
    if former := next((k for k in FORMER_KEYS if k in table), None):
        raise bad(f".{former}", FORMER_KEYS[former])
    known = {"instructions", "brief", "model", "effort", "persona", *LISTS, *LINE}
    if unknown := sorted(set(table) - known):
        raise bad(f".{unknown[0]}", f"clé inconnue ; un agent connaît {', '.join(sorted(known))}")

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
    department = text("department", table["department"], line=True) if "department" in table else None
    if department is not None and len(department) > NAME_MAX:
        raise bad(".department", f"un texte d'une ligne est attendu ({NAME_MAX} caractères au plus)")
    chief = table.get("reports_to")
    if chief is not None:
        if not isinstance(chief, str) or KIND.fullmatch(chief.strip()) is None:
            raise bad(".reports_to", f"l'id d'un agent est attendu, un mot en minuscules (ravel), pas {chief!r}")
        if (chief := chief.strip()) == id:
            raise bad(".reports_to", "un agent ne rend pas compte à lui-même")
    return Agent(
        id=id,
        instructions=text("instructions", table["instructions"], line=False) if "instructions" in table else None,
        brief=text("brief", table["brief"], line=False) if "brief" in table else None,
        skills=strings("skills", table["skills"]) if "skills" in table else None,
        allowed_tools=strings("allowed_tools", table["allowed_tools"]) if "allowed_tools" in table else None,
        disallowed_tools=strings("disallowed_tools", table["disallowed_tools"]) if "disallowed_tools" in table else None,
        model=text("model", table["model"], line=True) if "model" in table else None,
        effort=effort,
        department=department,
        reports_to=chief,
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
    if face is not None and (not isinstance(face, str) or not face.strip() or face.startswith("/") or ".." in face.split("/")):
        raise bad(".persona.face", "le chemin relatif d'une image, dans le dépôt de l'instance")
    if personality is not None and (not isinstance(personality, str) or not personality.strip()):
        raise bad(".persona.personality", "un texte non vide est attendu")
    return Persona(name.strip() if name else None, face, personality)
