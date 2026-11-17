"""identity: a declared agent (ADR 0032, 0042), its grammar, how one completes another, and what it is in Claude Code's words (pure: the
service reads the instance's files).

An agent is declared by the instance (`agents/<id>.toml`, in its repository), the core declaring none (ADR 0017 A12), and by the brick above
that bears its assignments, in its own files, in that order: each completes the one below it, field by
field, a field written replacing the one below whole. Every key is known; another is a mistake, refused:

    instructions = \"\"\"…\"\"\"                  # what the agent is: added to Claude Code's system prompt
    brief = \"\"\"…\"\"\"                         # what its session is told first, before the data its birth brings (ADR 0032, D7 bis)
    template = "hr@2"                        # the template this file was pulled from, and its version: a note, it makes no version
    skills = ["tdd", "pr"]                   # the skills installed on it, from the instance's libraries: its session has these and no other (ADR 0066)
    allowed_tools = ["Bash(debussy *)", "Read"]   # the only tools it has (unwritten: all)
    disallowed_tools = ["WebFetch"]          # the tools it never has
    model = "opus"
    effort = "high"                          # low | medium | high | xhigh | max
    department = "Tech"                      # a label that groups the organisation for the Director
    reports_to = "ravel"                     # the agent it reports to: its line (ADR 0042, D7), written by the instance alone
    function = "<word>"                      # optional: the post it may hold, one of the words the bricks above give (ADR 0042, D4)
    conversation = true                      # optional: the Director may converse with it from its page (ADR 0050); unwritten: no
    owns = ["repo:docs/architecture/", { path = "instance:roadmap/", mode = "strict" }]   # the documents it keeps, alone (ADR 0067)

    [persona]                                # optional: who the agent presents itself as
    name = "Ravel"
    face = "imagery/ravel.png"               # an image of the instance's repository, by a relative path
    personality = "…"

    parse(id, table, where, functions, line=)   the agent a table declares, its function one of `functions`; INVALID with where it
                               is wrong (`line` False: a brick above's, which writes neither its department nor its chief: an agent has
                               one line, wherever it works)
    an_image(face)             whether its face names an image, by its suffix: the gateway serves no other file
    agent.over(other)          this agent completed by `other`
    agent.args(denied)         its launch arguments for Claude Code, with the tools no agent has (`denied`)
    agent.kept()               the agent whole, as an assignment keeps the one it was born of
    conflict(agents, of=)      the first two agents that keep the same path or nested ones, in words naming both; None when none does
    owning(id, agents)         what the first message of an agent's session tells of the documents kept (its own, the others')
    cited(text)                the `debussy …` commands a file's text cites: the words of each, then its options"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import asdict, dataclass, fields, replace
from typing import Any

from debussy.agent.model import KIND, checked_role
from debussy.kernel.errors import DomainError, invalid

AGENTS = "agents"  # the instance's folder of agents, in its repository: one file each, `<id>.toml`
FORMER = "roles"  # where an agent was declared before ADR 0042: refused, saying where to write
EFFORTS = ("low", "medium", "high", "xhigh", "max")
LISTS = ("skills", "allowed_tools", "disallowed_tools")
LINE = ("department", "reports_to")  # where an agent sits in the organisation: the instance's file alone writes it
NAME_MAX = 60
SCOPES = ("repo", "instance")  # where a kept path lives: the Product's repository, the instance's folder (default: the first)
MODES = ("shared", "strict")  # how the others stand to a kept path: read it (default), or neither read nor write it
TEMPLATE = re.compile(r"[a-z][a-z0-9-]*@[1-9][0-9]*")  # a template's reference: its id, a version
FACES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg")  # what a face may be: an image, and nothing else of the repository


@dataclass(frozen=True)
class Kept:
    """A path an agent keeps (ADR 0067): its scope, a relative path of it without a trailing slash, and how the others stand to it."""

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


@dataclass(frozen=True)
class Persona:
    """Who an agent presents itself as. None: not written, the agent below says it."""

    name: str | None = None
    face: str | None = None  # a relative path in the instance's repository
    personality: str | None = None


@dataclass(frozen=True)
class Agent:
    """An agent as one declaration says it. None: not written, the declaration below says it."""

    id: str
    instructions: str | None = None
    skills: tuple[str, ...] | None = None
    allowed_tools: tuple[str, ...] | None = None
    disallowed_tools: tuple[str, ...] | None = None
    model: str | None = None
    effort: str | None = None
    function: str | None = None  # the post it may hold (ADR 0042, D4): a word of the bricks above, never Claude Code's
    department: str | None = None
    reports_to: str | None = None  # the id of the agent it reports to
    owns: tuple[Kept, ...] | None = None  # the documents it keeps, alone to write them (ADR 0067)
    conversation: bool | None = None  # whether the Director may converse with it from its page (ADR 0050)
    brief: str | None = None  # what its session is told first, before the data of its birth
    template: str | None = None  # `<id>@<n>`: the template the file was pulled from; informs, makes no version
    persona: Persona = Persona()

    def over(self, other: Agent | None) -> Agent:
        """This agent completed by `other`: each field `other` writes replaces this one's whole, the persona's too."""
        if other is None:
            return self
        written = {f.name: v for f in fields(Agent) if f.name not in ("id", "persona") and (v := getattr(other, f.name)) is not None}
        mine = {f.name: v for f in fields(Persona) if (v := getattr(other.persona, f.name)) is not None}
        return replace(self, **written, persona=replace(self.persona, **mine))

    def prompt(self) -> str:
        """What is added to Claude Code's system prompt: who the agent presents itself as, then its instructions."""
        p = self.persona
        lines = [*([f"Tu t'appelles {p.name}."] if p.name else []), *([p.personality.strip()] if p.personality else [])]
        return "\n\n".join(x for x in ("\n".join(lines), (self.instructions or "").strip()) if x)

    def kept(self) -> str:
        """The agent whole, as JSON: what an assignment keeps of the agent it was born of, to read its version again (`model.fingerprint`)
        and what it was."""
        return json.dumps(asdict(self), ensure_ascii=False)

    def args(self, denied: Sequence[str] = ()) -> list[str]:
        """The agent in Claude Code's words: an agent definition (`--agents`, `--agent`) for what restricts it, with an empty prompt, and
        its prompt in `--append-system-prompt` (a definition's prompt would replace Claude Code's whole system prompt). Its tools are
        the definition's `tools`, which hold under `bypassPermissions`, where `--allowed-tools` holds nothing. `denied`: the tools
        every agent of the instance never has, which the bricks above give (a permission, no instruction), added to those it never has;
        not the agent's, they make no version of it."""
        never = tuple(dict.fromkeys((*(self.disallowed_tools or ()), *denied))) or self.disallowed_tools
        defined: dict[str, Any] = {
            key: list(value) if isinstance(value, tuple) else value
            for key, value in (
                ("tools", self.allowed_tools),
                ("disallowedTools", never),
                ("skills", self.skills),
                ("model", self.model),
                ("effort", self.effort),
            )
            if value is not None and value != ""
        }
        args = []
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


def parse(id: str, table: Any, where: str, functions: Collection[str] = (), *, line: bool = True) -> Agent:
    """The agent `table` declares under the id `id`, its function one of `functions` (the bricks above give their words: this brick
    knows none); INVALID (`BAD_AGENT`) saying `where` it is wrong. `line` False: the declaration of a brick above, which may not write
    the agent's department nor its chief (ADR 0042, D7: one line per agent, whatever its posts)."""

    def bad(at: str, why: str) -> DomainError:
        return invalid("BAD_AGENT", f"{where}{at} : {why}")

    try:
        checked_role(id)
    except DomainError:
        raise bad("", f"l'id d'un agent est un mot en minuscules (lead), pas {id!r}") from None
    if not isinstance(table, dict):
        raise bad("", "une table est attendue")
    known = {"instructions", "brief", "template", "model", "effort", "function", "conversation", "owns", "persona", *LISTS, *LINE}
    if unknown := sorted(set(table) - known):
        raise bad(f".{unknown[0]}", f"clé inconnue ; un agent connaît {', '.join(sorted(known))}")
    if not line and (written := [k for k in LINE if k in table]):
        raise bad(
            f".{written[0]}",
            f"le département et la ligne d'un agent s'écrivent dans son fichier, {AGENTS}/{id}.toml de l'instance :"
            " un agent n'a qu'une ligne (ADR 0042, D7)",
        )

    if not line and "owns" in table:
        raise bad(".owns", f"les documents gardés par un agent s'écrivent dans son fichier, {AGENTS}/{id}.toml de l'instance (ADR 0067)")

    def text(key: str, value: Any, *, line: bool) -> str:
        if not isinstance(value, str) or not value.strip() or (line and "\n" in value.strip()):
            raise bad(f".{key}", "un texte d'une ligne est attendu" if line else "un texte non vide est attendu")
        return value.strip() if line else value

    def strings(key: str, value: Any) -> tuple[str, ...]:
        if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() and "\n" not in x for x in value):
            raise bad(f".{key}", "une liste de noms est attendue")
        return tuple(x.strip() for x in value)

    owns = _owns(table["owns"], bad) if "owns" in table else None
    effort = table.get("effort")
    if effort is not None and effort not in EFFORTS:
        raise bad(".effort", f"parmi {', '.join(EFFORTS)}, pas {effort!r}")
    function = table.get("function")
    if function is not None and function not in functions:
        raise bad(".function", f"une fonction parmi {', '.join(functions)}, pas {function!r}")
    conversation = table.get("conversation")
    if conversation is not None and not isinstance(conversation, bool):
        raise bad(".conversation", "true ou false est attendu")
    template = table.get("template")
    if template is not None and not (isinstance(template, str) and TEMPLATE.fullmatch(template)):
        raise bad(".template", "« <id>@<n> » est attendu : l'id du template et sa version (hr@1)")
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
        template=template,
        skills=strings("skills", table["skills"]) if "skills" in table else None,
        allowed_tools=strings("allowed_tools", table["allowed_tools"]) if "allowed_tools" in table else None,
        disallowed_tools=strings("disallowed_tools", table["disallowed_tools"]) if "disallowed_tools" in table else None,
        model=text("model", table["model"], line=True) if "model" in table else None,
        effort=effort,
        function=function,
        department=department,
        reports_to=chief,
        conversation=conversation,
        owns=owns,
        persona=_persona(table.get("persona", {}), bad),
    )


def _owns(value: Any, bad: Callable[[str, str], DomainError]) -> tuple[Kept, ...]:
    """The paths an agent keeps: each a string, or `{ path, mode }`; the scope unwritten is `repo:`, the mode `shared`."""
    if not isinstance(value, list):
        raise bad(".owns", 'une liste est attendue : « repo:docs/architecture/ » ou { path = "…", mode = "strict" }')
    found: list[Kept] = []
    for n, item in enumerate(value):
        at = f".owns[{n}]"
        if isinstance(item, dict):
            if unknown := sorted(set(item) - {"path", "mode"}):
                raise bad(f"{at}.{unknown[0]}", "clé inconnue ; un chemin gardé connaît path, mode")
            path, mode = item.get("path"), item.get("mode", "shared")
        else:
            path, mode = item, "shared"
        if mode not in MODES:
            raise bad(f"{at}.mode", f"parmi {', '.join(MODES)}, pas {mode!r}")
        if not isinstance(path, str) or not path.strip() or "\n" in path:
            raise bad(f"{at}.path", "un chemin d'une ligne est attendu (repo:docs/architecture/)")
        scope, sep, rest = path.strip().partition(":")
        if not sep:
            scope, rest = "repo", path.strip()
        if scope not in SCOPES:
            raise bad(f"{at}.path", f"la portée est {' ou '.join(f'{s}:' for s in SCOPES)}, pas {scope + ':'!r}")
        parts = [x for x in rest.split("/") if x not in ("", ".")]
        if not parts or rest.startswith("/") or ".." in parts:
            raise bad(f"{at}.path", "un chemin relatif et non vide est attendu, sans « .. »")
        found.append(Kept(f"{scope}:{'/'.join(parts)}", mode))
    return tuple(found)


def conflict(agents: Mapping[str, Agent], of: str = "") -> str | None:
    """The first two agents (by id) that keep the same path or nested ones, in words naming both; None when none does. An agent's own
    paths may nest. `of`: only the conflicts of that agent."""
    ids = sorted(agents)
    for n, a in enumerate(ids):
        for b in ids[n + 1 :]:
            if of and of not in (a, b):
                continue
            for x in agents[a].owns or ():
                for y in agents[b].owns or ():
                    if x.overlaps(y):
                        same = "le même chemin" if x.path == y.path else "des chemins imbriqués"
                        return f"{a} garde {x.path} et {b} garde {y.path} : {same} ; un chemin n'a qu'un gardien (ADR 0067)"
    return None


def owning(agent: str, agents: Mapping[str, Agent]) -> str:
    """What the first message of the session of `agent` tells of the documents kept: its own, then those the others keep and how it
    stands to each; empty when no one keeps any."""
    mine = agents[agent].owns or ()
    others = [(id, o) for id, a in sorted(agents.items()) if id != agent for o in a.owns or ()]
    lines = []
    if mine:
        lines += ["Documents que tu gardes (toi seul les écris ; les autres te passent une requête, tu décides, tu écris, tu réponds) :"]
        lines += [f"- {o.path} ({_MODE_OWN[o.mode]})" for o in mine]
    if others:
        lines += ["Documents gardés par d'autres agents (n'y écris jamais ; pour un changement, adresse une requête au poste du gardien) :"]
        lines += [f"- {o.path}, gardé par {id} ({_MODE_OTHER[o.mode]})" for id, o in others]
    return "\n".join(lines)


_MODE_OWN = {"shared": "partagé : les autres le lisent", "strict": "strict : les autres ne le lisent pas, ils te posent leurs questions"}
_MODE_OTHER = {
    "shared": "partagé : tu peux le lire",
    "strict": "strict : ne le lis pas, ni ne le cherche ; pose ta question au gardien par une requête",
}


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
