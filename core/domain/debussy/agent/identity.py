"""identity: a declared agent (ADR 0032, 0042, 0067), its grammar and the kit it hands a session (pure: the service reads the
instance's files).

An agent is an identity, and the instance's file alone (`agents/<id>.toml`, in its repository) is its definition: the core declares none
(ADR 0017 A12), nothing above completes it, and it knows no template and no post (ADR 0067). Every key is known; another is a mistake,
refused:

    instructions = \"\"\"…\"\"\"                  # what the agent is: added to the harness's own instructions
    brief = \"\"\"…\"\"\"                         # what its session is told first, before the data its birth brings (ADR 0032, D7 bis)
    skills = ["tdd", "pr"]                   # the skills installed on it, from the instance's libraries: its session has these and no other (ADR 0066)
    allowed_tools = ["Bash(debussy *)", "Read"]   # the only tools it has (unwritten: all)
    disallowed_tools = ["WebFetch"]          # the tools it never has
    model = "opus"
    effort = "high"                          # low | medium | high | xhigh | max
    department = "Tech"                      # a label that groups the organisation for the Director
    template = "hr"                          # the word of the template it was copied from (ADR 0076): where it comes from, not received, no part of its version
    owns = ["repo:docs/architecture/", { path = "instance:roadmap/", mode = "strict" }]   # the documents it keeps, alone (ADR 0068)

    [persona]                                # optional: who the agent presents itself as
    name = "Ravel"
    face = "imagery/ravel.png"               # an image of the instance's repository, by a relative path
    personality = "…"

    parse(id, table, where)    the agent a table declares; INVALID with where it is wrong
    template_of(table, where)  the template a file says it was copied from (`template = "hr"`), None when it says none
    an_image(face)             whether its face names an image, by its suffix: the gateway serves no other file
    agent.kit(denied, reads)   what a session of it is given (`Kit`, in no harness's words), with the tools no agent has (`denied`)
    agent.kept()               the agent whole, as an assignment keeps the one it was born of
    conflict(agents, of=)      the first two agents that keep the same path or nested ones, in words naming both; None when none does
    owning(id, agents)         what the first message of an agent's session tells of the documents kept (its own, the others')
    cited(text)                the `debussy …` commands a file's text cites: the words of each, then its options
    wrong(known, words, options)  why a command cited is wrong against the commands the CLI has (`known`: each command's path, `thing show`,
                               and the options it takes; a group's too): a word that is no command, an option it does not take; empty when right
    with_title(text, title, description)  the file `text` with `persona.title` and `persona.description` set (empty: removed), nothing else touched
    shown_names(agents, templates)  what a person reads of each agent, by id: never its id, two of a name told apart"""

from __future__ import annotations

import json
import re
import tomllib
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, fields
from typing import Any

from debussy.agent.model import KIND, checked_role
from debussy.kernel.errors import DomainError, invalid
from debussy.session import Kit

AGENTS = "agents"  # the instance's folder of agents, in its repository: one file each, `<id>.toml`
FORMER = "roles"  # where an agent was declared before ADR 0042: refused, saying where to write
EFFORTS = ("low", "medium", "high", "xhigh", "max")
HARNESSES = ("claude", "vibe")  # the harnesses Session knows (ADR 0090, D1); it refuses any other at a start
LISTS = ("skills", "allowed_tools", "disallowed_tools")
LINE = ("department",)  # where an agent sits in the organisation
FORMER_KEYS = {  # what a file of an earlier version wrote: refused, saying what replaced it (ADR 0067)
    "function": "le type d'un poste se lit à la clé qui le déclare (steward, handler…) : retirez la clé",
    "conversation": "tout agent se converse, sans drapeau (ADR 0050, D2) : retirez la clé",
    "reports_to": "la hiérarchie n'existe plus, la délégation est ouverte (ADR 0071) : retirez la clé",
}
NAME_MAX = 60
DESCRIPTION_MAX = 280  # the persona's description, a few lines for the Director
PERSONA_KEYS = ("name", "face", "personality", "title", "description")  # the keys of `[persona]`, said once
SCOPES = ("repo", "instance")  # where a kept path lives: the Product's repository, the instance's folder (default: the first)
MODES = ("shared", "strict")  # how the others stand to a kept path: read it (default), or neither read nor write it
FACES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg")  # what a face may be: an image, and nothing else of the repository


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


@dataclass(frozen=True)
class Persona:
    """Who an agent presents itself as. None: not written, the agent below says it."""

    name: str | None = None
    face: str | None = None  # a relative path in the instance's repository
    personality: str | None = None
    title: str | None = None  # a short line for the Director, never for the session (not in the kit)
    description: str | None = None  # a few lines for the Director, never for the session (not in the kit)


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
    harness: str | None = None  # the CLI of agent its sessions run on (`HARNESSES`); None: Claude Code (ADR 0090, D5). Makes no version
    department: str | None = None
    owns: tuple[Kept, ...] | None = None  # the documents it keeps, alone to write them (ADR 0068)
    brief: str | None = None  # what its session is told first, before the data of its birth
    persona: Persona = Persona()

    def prompt(self) -> str:
        """What is added to the harness's own instructions (the kit's `instructions`): who the agent presents itself as, then its instructions."""
        p = self.persona
        lines = [*([f"Tu t'appelles {p.name}."] if p.name else []), *([p.personality.strip()] if p.personality else [])]
        return "\n\n".join(x for x in ("\n".join(lines), (self.instructions or "").strip()) if x)

    def kept(self) -> str:
        """The agent whole, as JSON: what an assignment keeps of the agent it was born of, to read its version again (`model.fingerprint`)
        and what it was."""
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_kept(cls, text: str) -> Agent:
        """The agent `kept` wrote, read back. An assignment keeps the agent of its birth for good, whatever version wrote it: a key absent
        takes its default, a key since removed (`FORMER_KEYS`) is history and is dropped, never refused. Its version is never computed
        from this: the fingerprint is the one kept."""
        data = json.loads(text)
        names = {f.name for f in fields(cls)}
        kept: dict[str, Any] = {
            k: tuple(v) if isinstance(v, list) else v for k, v in data.items() if k in names and k not in ("persona", "owns")
        }
        if data.get("owns") is not None:
            kept["owns"] = tuple(Kept(**{k: v for k, v in o.items() if k in ("path", "mode")}) for o in data["owns"])
        return cls(
            **kept,
            persona=Persona(**{k: v for k, v in (data.get("persona") or {}).items() if k in PERSONA_KEYS}),
        )

    def expects(self, denied: Sequence[str] = (), reads: Sequence[str] | None = None) -> tuple[str, ...]:
        """The tools a session of this agent must have when it starts, as Claude Code's `init` lists them: each one it names, `allowed_tools`
        first, a pattern (`Bash(debussy *)`) for its tool, then the tools a pattern bans in part (`disallowed_tools`, `denied`: a partial
        ban supposes the tool); less every tool banned whole (`WebFetch`). `Grep` and `Glob` are not expected (this Claude Code gives them
        through Bash, no tool of their own) and `Agent` is `Task` there. None named: none expected, `allowed_tools` empty meaning all.

        `reads`: given, the agent is read-only (`args`): `WRITERS` are banned whole, so not expected, and Bash is the tool its patterns are."""
        if reads is not None:
            denied = (*denied, *WRITERS)
        allowed = self.allowed_tools or ()
        if reads is not None:
            allowed = tuple(x for t in allowed for x in ([*reads] if t.partition("(")[0] == "Bash" else [t]))
        banned = {_tool(t) for t in (*(self.disallowed_tools or ()), *denied) if "(" not in t}
        named = (*allowed, *(t for t in (*(self.disallowed_tools or ()), *denied) if "(" in t))
        return tuple(t for t in dict.fromkeys(_tool(n) for n in named) if t not in banned and t not in UNLISTED)

    def kit(self, denied: Sequence[str] = (), reads: Sequence[str] | None = None) -> Kit:
        """The agent as a session is given it (ADR 0090): its instructions, the tools it has, those it never has, its skills, its model
        and effort, in the words of no harness. `denied`: the tools every agent of the instance never has, which the bricks above give (a
        permission, no instruction), added to those it never has; not the agent's, they make no version of it. Whether it is isolated, the
        folders of its skills and the file of its context are the service's to add: they are files.

        `reads`: given, the agent is read-only for this launch (a birth marked so, ADR 0079): it loses `WRITERS`, and Bash, where it has it,
        is read as these patterns. Declared, not proven: under Claude Code's `bypassPermissions` a Bash pattern leaves Bash whole
        (measured), the agent's brief is what asks it to write nothing. It makes no version: `kept` stays the file's."""
        tools = self.allowed_tools
        if reads is not None:
            if tools is not None:
                kept = [x for t in tools for x in ([*reads] if t.partition("(")[0] == "Bash" else [t]) if x not in WRITERS]
                tools = tuple(dict.fromkeys(kept))
            denied = (*denied, *WRITERS)
        return Kit(
            agent=self.id,
            instructions=self.prompt(),
            tools=tools,
            denied=tuple(dict.fromkeys((*(self.disallowed_tools or ()), *denied))),
            skills=self.skills,
            model=self.model or "",
            effort=self.effort or "",
        )


UNLISTED = ("Grep", "Glob")  # named by an agent, never in Claude Code's `init.tools` (measured on 2.1.328): its Bash gives them


def _tool(name: str) -> str:
    """The tool a name or a pattern speaks of, as Claude Code's `init` says it (`Bash(rm *)` is `Bash`, `Agent` is `Task`)."""
    tool = name.split("(")[0].strip()
    return "Task" if tool == "Agent" else tool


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


def wrong(known: Mapping[str, Sequence[str]], words: Sequence[str], options: Sequence[str]) -> str:
    """Why a cited command is wrong: a word that is no command, or an option its command does not take; empty when it is right.
    A command that is no group takes the words after it as arguments."""
    walked: list[str] = []
    for word in words:
        if walked and not any(k.startswith(" ".join(walked) + " ") for k in known):
            break
        path = " ".join([*walked, word])
        if path not in known:
            return f"no command `debussy {path}`"
        walked.append(word)
    path = " ".join(walked)
    unknown = [o for o in options if o not in {*known.get(path, ()), "--help"}]
    return f"`debussy {path}` takes no {', '.join(unknown)}" if unknown else ""


UNNAMED = "agent sans nom"  # what is read of an agent with neither a persona nor a template


def shown_names(agents: Mapping[str, Agent], templates: Mapping[str, str | None] = {}) -> dict[str, str]:
    """What a person reads of each agent, by id its persona's name, else the word of its template (`templates`: the word each
    file says it was copied from), else `UNNAMED`; never its id. Agents of the same name are told apart by `name (department)`, else
    `name (template)`; one that has neither keeps the bare name."""
    names = {id: a.persona.name or templates.get(id) or UNNAMED for id, a in agents.items()}
    count = Counter(names.values())
    return {
        id: f"{n} ({extra})" if count[n] > 1 and (extra := agents[id].department or templates.get(id)) else n for id, n in names.items()
    }


def an_image(face: str) -> bool:
    return face.lower().endswith(FACES)


def template_of(table: Any, where: str) -> str | None:
    """The word of the template a file says it was copied from (ADR 0076): None when it says none; INVALID when it is no word. It is
    where the agent comes from: the agent does not receive it and it is no part of its version."""
    if not isinstance(table, dict) or "template" not in table:
        return None
    word = table["template"]
    if not isinstance(word, str) or KIND.fullmatch(word) is None:
        raise invalid("BAD_AGENT", f"{where}.template : le mot d'un template est attendu, en minuscules (hr), pas {word!r}")
    return word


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
    template_of(table, where)  # a bad word is refused here too
    known = {"instructions", "brief", "model", "effort", "harness", "owns", "persona", "template", *LISTS, *LINE}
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

    owns = _owns(table["owns"], bad) if "owns" in table else None
    effort = table.get("effort")
    if effort is not None and effort not in EFFORTS:
        raise bad(".effort", f"parmi {', '.join(EFFORTS)}, pas {effort!r}")
    harness = table.get("harness")
    if harness is not None and harness not in HARNESSES:
        raise bad(".harness", f"parmi {', '.join(HARNESSES)}, pas {harness!r}")
    department = text("department", table["department"], line=True) if "department" in table else None
    if department is not None and len(department) > NAME_MAX:
        raise bad(".department", f"un texte d'une ligne est attendu ({NAME_MAX} caractères au plus)")
    return Agent(
        id=id,
        instructions=text("instructions", table["instructions"], line=False) if "instructions" in table else None,
        brief=text("brief", table["brief"], line=False) if "brief" in table else None,
        skills=strings("skills", table["skills"]) if "skills" in table else None,
        allowed_tools=strings("allowed_tools", table["allowed_tools"]) if "allowed_tools" in table else None,
        disallowed_tools=strings("disallowed_tools", table["disallowed_tools"]) if "disallowed_tools" in table else None,
        model=text("model", table["model"], line=True) if "model" in table else None,
        effort=effort,
        harness=harness,
        department=department,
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
                        return f"{a} garde {x.path} et {b} garde {y.path} : {same} ; un chemin n'a qu'un gardien (ADR 0068)"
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


def with_title(text: str, title: str, description: str) -> str:
    """The file `text` of an agent with `persona.title` and `persona.description` set, an empty value removing its key: the lines are
    changed where they are written, the table `[persona]` made at the end of the file when there is none. INVALID (`BAD_AGENT`) when a
    value does not read as the persona's, or when the result is not the same file with those two keys changed (an inline table, dotted
    keys, a multiline value): the Director edits it by hand then."""
    values = {"title": title.strip(), "description": description.strip()}
    lines = text.splitlines()
    head = next((i for i, x in enumerate(lines) if re.fullmatch(r"\[persona\][ \t]*(#.*)?", x)), None)
    if head is None:
        wanted = [f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in values.items() if v]
        new = text if not wanted else text.rstrip("\n") + ("\n\n" if text.strip() else "") + "\n".join(["[persona]", *wanted]) + "\n"
    else:
        end = next((i for i in range(head + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
        for key, value in values.items():
            found = next((i for i in range(head + 1, end) if re.match(rf"{key}[ \t]*=", lines[i])), None)
            line = f"{key} = {json.dumps(value, ensure_ascii=False)}"
            if found is not None and value:
                lines[found] = line
            elif found is not None:
                del lines[found]
                end -= 1
            elif value:
                last = max((i for i in range(head + 1, end) if lines[i].strip()), default=head)
                lines.insert(last + 1, line)
                end += 1
        if all(not x.strip() for x in lines[head + 1 : end]):  # nothing left in the table: it goes, with the blank line before it
            del lines[head:end]
            if head and not lines[head - 1].strip():
                del lines[head - 1]
        new = "\n".join(lines) + ("\n" if lines else "")
    hand = "le fichier de l'agent ne s'écrit pas sans toucher à autre chose : éditez-le à la main"
    try:
        before, after = tomllib.loads(text), tomllib.loads(new)
    except tomllib.TOMLDecodeError:
        raise invalid("BAD_AGENT", hand) from None

    def bad(at: str, why: str) -> DomainError:
        return invalid("BAD_AGENT", f"agents/<id>.toml{at} : {why}")

    persona = {k: v for k, v in after.get("persona", {}).items() if k not in values} if isinstance(after.get("persona", {}), dict) else None
    if persona is None or not isinstance(before.get("persona", {}), dict):
        raise invalid("BAD_AGENT", hand)
    _persona({**persona, **{k: v for k, v in values.items() if v}}, bad)
    expected = {
        **before,
        "persona": {**{k: v for k, v in before.get("persona", {}).items() if k not in values}, **{k: v for k, v in values.items() if v}},
    }
    if not expected["persona"]:
        del expected["persona"]
    if after != expected:
        raise invalid("BAD_AGENT", hand)
    return new


def _persona(table: Any, bad: Callable[[str, str], DomainError]) -> Persona:
    if not isinstance(table, dict):
        raise bad(".persona", "une table est attendue")
    if unknown := sorted(set(table) - set(PERSONA_KEYS)):
        raise bad(f".persona.{unknown[0]}", f"clé inconnue ; un persona connaît {', '.join(sorted(PERSONA_KEYS))}")
    name, face, personality, title = table.get("name"), table.get("face"), table.get("personality"), table.get("title")
    if name is not None and (not isinstance(name, str) or not name.strip() or "\n" in name or len(name.strip()) > NAME_MAX):
        raise bad(".persona.name", f"un nom d'une ligne est attendu ({NAME_MAX} caractères au plus)")
    if face is not None and (not isinstance(face, str) or not face.strip() or face.startswith("/") or ".." in face.split("/")):
        raise bad(".persona.face", "le chemin relatif d'une image, dans le dépôt de l'instance")
    if personality is not None and (not isinstance(personality, str) or not personality.strip()):
        raise bad(".persona.personality", "un texte non vide est attendu")
    if title is not None and (not isinstance(title, str) or not title.strip() or "\n" in title or len(title.strip()) > NAME_MAX):
        raise bad(".persona.title", f"un titre d'une ligne est attendu ({NAME_MAX} caractères au plus)")
    description = table.get("description")
    if description is not None and (
        not isinstance(description, str) or not description.strip() or len(description.strip()) > DESCRIPTION_MAX
    ):
        raise bad(".persona.description", f"un texte non vide est attendu ({DESCRIPTION_MAX} caractères au plus)")
    return Persona(
        name.strip() if name else None, face, personality, title.strip() if title else None, description.strip() if description else None
    )
