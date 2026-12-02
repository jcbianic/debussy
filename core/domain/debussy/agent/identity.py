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
    template = "archivist"                          # the word of the template it was copied from (ADR 0076): where it comes from, not received, no part of its version
    owns = ["repo:docs/architecture/", { path = "instance:roadmap/", mode = "strict" }]   # the documents it keeps, alone (ADR 0068)

    [[requires]]                             # where to look for its skills: one of `sources` (OR), every block (AND); no version, no cascade,
    sources = ["acme/skills", "b/skills"]    # nothing plugged by a pull (ADR 0093); no part of its version nor of its kit

    title = "Designer UX/UI"                 # a short line for the Director, never for the session (60 characters at most)
    description = "…"                        # a few lines for the Director, never for the session (280 at most)

    [persona]                                # the former block, read for one more version (ADR 0096): only where `cast.toml` has no line for the agent
    name = "Ravel"
    face = "imagery/ravel.png"               # an image of the instance's repository, by a relative path
    personality = "…"

Who plays an agent is not in its file: a persona is the instance's `personas/<word>.toml` and `cast.toml` says which (ADR 0096).

    parse(id, table, where)    the agent a table declares; INVALID with where it is wrong
    template_of(table, where)  the template a file says it was copied from (`template = "archivist"`), None when it says none
    an_image(face)             whether its face names an image, by its suffix: the gateway serves no other file
    agent.kit(denied, reads, persona)  what a session of it is given (`Kit`, in no harness's words), with the tools no agent has (`denied`),
                               told who plays it (`persona`: the persona of the day, never the file's)
    agent.kept()               the agent as an assignment keeps the one it was born of: its role, no persona, no title
    conflict(agents, of=)      the first two agents that keep the same path or nested ones, in words naming both; None when none does
    owning(id, agents)         what the first message of an agent's session tells of the documents kept (its own, the others')
    cited(text)                the `debussy …` commands a file's text cites: the words of each, then its options
    wrong(known, words, options)  why a command cited is wrong against the commands the CLI has (`known`: each command's path, `thing show`,
                               and the options it takes; a group's too): a word that is no command, an option it does not take; empty when right
    with_instructions(text, instructions)  the file `text` with the value of `instructions` set (empty: removed), nothing else touched
    with_keys(text, keys)      the file `text` with `keys` set in one pass (a text or a list; `None` or empty: removed), nothing else touched
    without_persona(text)      the file `text` without its former `[persona]` table, `title` and `description` raised to the first level (the
                               migration, ADR 0096); INVALID when it cannot be done without touching anything else
    shown_names(agents, personas, templates)  what a person reads of each agent, by id: never its id, two of a name told apart"""

from __future__ import annotations

import json
import re
import tomllib
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import asdict, dataclass, fields
from typing import Any

from debussy.agent.model import checked_role
from debussy.kernel.caller import KIND
from debussy.kernel.errors import DomainError, invalid
from debussy.library import parse_source
from debussy.session import Kit

AGENTS = "agents"  # the instance's folder of agents, in its repository: one file each, `<id>.toml`
FORMER = "roles"  # where an agent was declared before ADR 0042: refused, saying where to write
EFFORTS = ("low", "medium", "high", "xhigh", "max")
LISTS = ("skills", "allowed_tools", "disallowed_tools")
SERVER = re.compile(
    r"[a-z][a-z0-9-]{0,39}"
)  # the name of an MCP server: no `_`, so `mcp__<server>__<tool>` is never ambiguous (ADR 0097, D1)
LINE = ("department",)  # where an agent sits in the organisation
FORMER_KEYS = {  # what a file of an earlier version wrote: refused, saying what replaced it (ADR 0067)
    "function": "le type d'un poste se lit à la clé qui le déclare (steward, handler…) : retirez la clé",
    "conversation": "tout agent se converse, sans drapeau (ADR 0050, D2) : retirez la clé",
    "reports_to": "la hiérarchie n'existe plus, la délégation est ouverte (ADR 0071) : retirez la clé",
}
NAME_MAX = 60
DESCRIPTION_MAX = 280  # the persona's description, a few lines for the Director
PERSONA_KEYS = ("name", "face", "personality", "title", "description")  # the keys of the former `[persona]`, said once
GONE = (
    "requires",
    "persona",
    "title",
    "description",
)  # what `kept` leaves out: who played the agent and its Director's lines are read from today's files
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
    """Who plays an agent (ADR 0096): a name, a face, a personality. `word` is its identity, the name of its file `personas/<word>.toml`;
    empty for the former block `[persona]` of an agent's file, which has none and may write no name."""

    word: str = ""
    name: str = ""
    face: str | None = None  # a relative path in the instance's repository
    personality: str | None = None


WRITERS = ("Write", "Edit", "NotebookEdit", "Agent")  # the tools a read-only agent never has: they write, or hand the work to another


@dataclass(frozen=True)
class Agent:
    """An agent as its file says it. None: not written."""

    id: str
    instructions: str | None = None
    skills: tuple[str, ...] | None = None
    mcp: tuple[str, ...] | None = (
        None  # the MCP servers its sessions have, by name, `mcp.toml` defining them (ADR 0097): none written, the account's; `[]`, none. A version
    )
    allowed_tools: tuple[str, ...] | None = None
    disallowed_tools: tuple[str, ...] | None = None
    model: str | None = None
    effort: str | None = None
    harness: str | None = (
        None  # the CLI of agent its sessions run on (one of `Sessions.harnesses`); None: the default one (ADR 0090, D5). Makes no version
    )
    department: str | None = None
    requires: tuple[tuple[str, ...], ...] | None = (
        None  # where to look for its skills: blocks of sources, ANDed, each ORed. No version, no kit
    )
    owns: tuple[Kept, ...] | None = None  # the documents it keeps, alone to write them (ADR 0068)
    brief: str | None = None  # what its session is told first, before the data of its birth
    title: str | None = None  # a short line for the Director, never for the session (not in the kit, not in the version)
    description: str | None = None  # a few lines for the Director, never for the session
    persona: Persona | None = (
        None  # the former block `[persona]` alone, None when the file has none: who plays it is `cast.toml`'s (ADR 0096)
    )

    def persona_text(self, persona: Persona | None = None) -> str:
        """Who plays the agent at this launch (`persona`, the persona of the day, which the file never says): « Tu t'appelles … » then its
        personality; empty without a persona. The kit's `persona`, apart from its `instructions`."""
        p = persona
        return "\n".join(
            [
                *([f"Tu t'appelles {p.name}."] if p is not None and p.name else []),
                *([p.personality.strip()] if p is not None and p.personality else []),
            ]
        )

    def kept(self) -> str:
        """The agent as JSON: what an assignment keeps of the agent it was born of, to read its version again (`model.fingerprint`) and what
        it was. Not who played it, nor its title: those are read from the files of the day at each launch (ADR 0042, D2 amended)."""
        return json.dumps({k: v for k, v in asdict(self).items() if k not in GONE}, ensure_ascii=False)

    @classmethod
    def from_kept(cls, text: str) -> Agent:
        """The agent `kept` wrote, read back. An assignment keeps the agent of its birth for good, whatever version wrote it: a key absent
        takes its default, a key since removed (`FORMER_KEYS`, `GONE`: the persona an older line kept) is history and is dropped, never refused. Its version is never computed
        from this: the fingerprint is the one kept."""
        data = json.loads(text)
        names = {f.name for f in fields(cls)}
        kept: dict[str, Any] = {
            k: tuple(v) if isinstance(v, list) else v for k, v in data.items() if k in names and k not in (*GONE, "owns")
        }
        if data.get("owns") is not None:
            kept["owns"] = tuple(Kept(**{k: v for k, v in o.items() if k in ("path", "mode")}) for o in data["owns"])
        return cls(**kept)

    def expects(self, denied: Sequence[str] = (), reads: Sequence[str] | None = None) -> tuple[str, ...]:
        """The tools a session of this agent must have when it starts, as Claude Code's `init` lists them: each one it names, `allowed_tools`
        first, a pattern (`Bash(debussy *)`) for its tool, then the tools a pattern bans in part (`disallowed_tools`, `denied`: a partial
        ban supposes the tool); less every tool banned whole (`WebFetch`) and every MCP tool (`mcp__…`), whose server may still be starting at `init`. `Grep` and `Glob` are not expected (this Claude Code gives them
        through Bash, no tool of their own) and `Agent` is `Task` there. None named: none expected, `allowed_tools` empty meaning all.

        `reads`: given, the agent is read-only (`args`): `WRITERS` are banned whole, so not expected, and Bash is the tool its patterns are."""
        if reads is not None:
            denied = (*denied, *WRITERS)
        allowed = self.allowed_tools or ()
        if reads is not None:
            allowed = tuple(x for t in allowed for x in ([*reads] if t.partition("(")[0] == "Bash" else [t]))
        banned = {_tool(t) for t in (*(self.disallowed_tools or ()), *denied) if "(" not in t}
        named = (*allowed, *(t for t in (*(self.disallowed_tools or ()), *denied) if "(" in t))
        return tuple(
            t for t in dict.fromkeys(_tool(n) for n in named) if t not in banned and t not in UNLISTED and not t.startswith(MCP_PREFIX)
        )

    def has_tool(self, tool: str, denied: Sequence[str] = ()) -> bool:
        """Whether a session of this agent has `tool`: `allowed_tools` unwritten or empty meaning every tool, a pattern
        (`Skill(x)`) giving its tool, a partial ban leaving it, a ban of the whole tool, by the agent or by `denied` (the instance's), taking it."""
        banned = {_tool(t) for t in (*(self.disallowed_tools or ()), *denied) if "(" not in t}
        named = {_tool(t) for t in self.allowed_tools or ()}
        return _tool(tool) not in banned and (not named or _tool(tool) in named)

    def kit(self, denied: Sequence[str] = (), reads: Sequence[str] | None = None, persona: Persona | None = None) -> Kit:
        """The agent as a session is given it (ADR 0090): its instructions, the tools it has, those it never has, its skills, its model
        and effort, in the words of no harness. `denied`: the tools every agent of the instance never has, which the bricks above give (a
        permission, no instruction), added to those it never has; not the agent's, they make no version of it. Whether it is isolated, the
        folders of its skills and the text of its context are the service's to add: they are read on the disk.

        `reads`: given, the agent is read-only for this launch (a birth marked so, ADR 0079): it loses `WRITERS`, and Bash, where it has it,
        is read as these patterns. Declared, not proven: under Claude Code's `bypassPermissions` a Bash pattern leaves Bash whole
        (measured), the agent's brief is what asks it to write nothing. It makes no version: `kept` stays the file's.

        `persona`: who plays it at this launch (ADR 0096), which no version counts."""
        tools = self.allowed_tools
        if reads is not None:
            if tools is not None:
                kept = [x for t in tools for x in ([*reads] if t.partition("(")[0] == "Bash" else [t]) if x not in WRITERS]
                tools = tuple(dict.fromkeys(kept))
            denied = (*denied, *WRITERS)
        return Kit(
            agent=self.id,
            persona=self.persona_text(persona),
            instructions=(self.instructions or "").strip(),
            tools=tools,
            denied=tuple(dict.fromkeys((*(self.disallowed_tools or ()), *denied))),
            skills=self.skills,
            model=self.model or "",
            effort=self.effort or "",
        )


MCP_PREFIX = "mcp__"  # an MCP tool comes from a server that may not be ready at `init` (listed `pending`): never expected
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


def shown_names(
    agents: Mapping[str, Agent], personas: Mapping[str, Persona | None] = {}, templates: Mapping[str, str | None] = {}
) -> dict[str, str]:
    """What a person reads of each agent, by id: the name of its persona of the day (`personas`), else its `title`, else the word of its
    template (`templates`: the word each file says it was copied from), else `UNNAMED`; never its id. Agents of the same name are told apart
    by `name (department)`, else `name (template)`; one that has neither keeps the bare name."""
    names = {
        id: (p.name if (p := personas.get(id)) is not None else "") or a.title or templates.get(id) or UNNAMED for id, a in agents.items()
    }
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
        raise invalid("BAD_AGENT", f"{where}.template : le mot d'un template est attendu, en minuscules (archivist), pas {word!r}")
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
    known = {
        "instructions",
        "brief",
        "model",
        "effort",
        "harness",
        "owns",
        "persona",
        "template",
        "title",
        "description",
        "requires",
        "mcp",
        *LISTS,
        *LINE,
    }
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

    def servers(value: Any) -> tuple[str, ...]:
        if not isinstance(value, list) or not all(isinstance(x, str) and SERVER.fullmatch(x) for x in value):
            raise bad(".mcp", "une liste de noms de serveurs est attendue : en minuscules, chiffres et -, 40 caractères au plus")
        return tuple(value)

    owns = _owns(table["owns"], bad) if "owns" in table else None
    effort = table.get("effort")
    if effort is not None and effort not in EFFORTS:
        raise bad(".effort", f"parmi {', '.join(EFFORTS)}, pas {effort!r}")
    harness = table.get("harness")
    if harness is not None and not (isinstance(harness, str) and harness.strip()):
        raise bad(".harness", f"le nom d'un harnais est attendu, pas {harness!r}")  # which ones exist is Session's to say (`Assignments`)
    department = text("department", table["department"], line=True) if "department" in table else None
    if department is not None and len(department) > NAME_MAX:
        raise bad(".department", f"un texte d'une ligne est attendu ({NAME_MAX} caractères au plus)")
    requires = _requires(table["requires"], bad) if "requires" in table else None
    block = _persona(table.get("persona", {}), bad)
    title, description = _lines(table, bad)
    return Agent(
        id=id,
        instructions=text("instructions", table["instructions"], line=False) if "instructions" in table else None,
        brief=text("brief", table["brief"], line=False) if "brief" in table else None,
        skills=strings("skills", table["skills"]) if "skills" in table else None,
        mcp=servers(table["mcp"]) if "mcp" in table else None,
        allowed_tools=strings("allowed_tools", table["allowed_tools"]) if "allowed_tools" in table else None,
        disallowed_tools=strings("disallowed_tools", table["disallowed_tools"]) if "disallowed_tools" in table else None,
        model=text("model", table["model"], line=True) if "model" in table else None,
        effort=effort,
        harness=harness,
        department=department,
        owns=owns,
        requires=requires,
        title=title,
        description=description,
        persona=block if any((block.name, block.face, block.personality)) else None,
    )


def _lines(table: dict[str, Any], bad: Callable[[str, str], DomainError]) -> tuple[str | None, str | None]:
    """The title and the description of an agent: written at the first level, or in the former `[persona]`, never in both (BAD_AGENT)."""
    old = table.get("persona", {}) if isinstance(table.get("persona", {}), dict) else {}
    found: list[str | None] = []
    for key, limit, one in (("title", NAME_MAX, True), ("description", DESCRIPTION_MAX, False)):
        value = table.get(key)
        if value is not None and (
            not isinstance(value, str) or not value.strip() or len(value.strip()) > limit or (one and "\n" in value.strip())
        ):
            raise bad(
                f".{key}",
                f"un titre d'une ligne est attendu ({limit} caractères au plus)"
                if one
                else f"un texte non vide est attendu ({limit} caractères au plus)",
            )
        if value is not None and key in old:
            raise bad(f".{key}", f"deux {'titres' if one else 'descriptions'} : gardez celui du premier niveau, retirez-le de [persona]")
        kept = value if value is not None else old.get(key)
        found.append(kept.strip() if isinstance(kept, str) and kept.strip() else None)
    return found[0], found[1]


def _requires(value: Any, bad: Callable[[str, str], DomainError]) -> tuple[tuple[str, ...], ...]:
    """The blocks of sources an agent's skills are looked for in: a non-empty list of tables with `sources` alone, a non-empty list of
    references `parse_source` reads (that the source exists is not checked)."""
    if not isinstance(value, list) or not value:
        raise bad(".requires", 'une liste non vide de tables est attendue : [[requires]] sources = ["owner/repo"]')
    blocks = []
    for n, item in enumerate(value):
        at = f".requires[{n}]"
        if not isinstance(item, dict):
            raise bad(at, 'une table est attendue : sources = ["owner/repo"]')
        if unknown := sorted(set(item) - {"sources"}):
            raise bad(f"{at}.{unknown[0]}", "clé inconnue ; un bloc ne connaît que sources")
        sources = item.get("sources")
        if not isinstance(sources, list) or not sources or not all(isinstance(x, str) for x in sources):
            raise bad(f"{at}.sources", "une liste non vide de sources est attendue")
        try:
            blocks.append(tuple(parse_source(x).ref for x in sources))
        except DomainError as e:
            raise bad(f"{at}.sources", e.why) from None
    return tuple(blocks)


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


def _basic(text: str) -> str:
    """`text` as the body of a TOML basic string: the backslash, the quote and the control characters escaped, newlines kept."""
    out = []
    for c in text:
        if c == "\\":
            out.append("\\\\")
        elif c == '"':
            out.append('\\"')
        elif c == "\n":
            out.append(c)
        elif ord(c) < 32 or ord(c) == 127:
            out.append(f"\\u{ord(c):04x}")
        else:
            out.append(c)
    return "".join(out)


def _instructions_lines(text: str, delimiter: str) -> list[str]:
    """The lines that write `text` as the value of `instructions`, in `delimiter` (`'''`, `\"\"\"`, `'`, `"`) when it can say the text, else
    in the basic form that always can; a multiline form opens on its own line, so that a text that starts with a newline reads back."""
    plain = all((ord(c) >= 32 and ord(c) != 127) or c in "\t\n" for c in text)
    if delimiter in ("'''", "'") and plain and "'''" not in text and not text.endswith("'"):
        if "\n" not in text and delimiter == "'":
            return [f"instructions = '{text}'"]
        return ["instructions = '''", *(text + "'''").split("\n")]
    if "\n" not in text and delimiter in ('"', "'"):
        return [f'instructions = "{_basic(text)}"']
    return ['instructions = """', *(_basic(text) + '"""').split("\n")]


def with_instructions(text: str, instructions: str) -> str:
    """The file `text` of an agent with the value of `instructions` set at the first level, nothing else touched: only the lines of the key
    change (its delimiter kept when the new text allows it, a trailing comment kept), the key is written after the last line before the first
    table when it is absent, and removed when `instructions` is blank. INVALID (`BAD_AGENT`) when the result is not the same file with
    that one key changed (an inline table, dotted keys, a key written twice): the Director edits it by hand then."""
    hand = "le fichier de l'agent ne s'écrit pas sans toucher à autre chose : éditez-le à la main"
    try:
        before = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise invalid("BAD_AGENT", hand) from None
    lines = text.splitlines()
    table = next((i for i, x in enumerate(lines) if x.lstrip().startswith("[")), len(lines))
    first = next((i for i in range(table) if re.match(r"instructions[ \t]*=", lines[i])), None)
    last, comment, delimiter = first, "", '"'
    if first is not None:
        value = re.sub(r"^instructions[ \t]*=[ \t]*", "", lines[first])
        delimiter = next((d for d in ("'''", '"""', "'", '"') if value.startswith(d)), '"')
        last = next(
            (j for j in range(first, table) if _alone(lines[first : j + 1]) is not None),
            None,
        )
        if last is None:
            raise invalid("BAD_AGENT", hand)
        comment = _comment(lines[first : last + 1])
    wanted = [*_instructions_lines(instructions, delimiter)] if instructions.strip() else []
    if wanted and comment:
        wanted[-1] += comment
    if first is not None and last is not None:
        lines[first : last + 1] = wanted
    elif wanted:
        at = max((i for i in range(table) if lines[i].strip()), default=-1) + 1
        lines[at:at] = wanted
    new = "\n".join(lines) + ("\n" if lines else "")
    try:
        after = tomllib.loads(new)
    except tomllib.TOMLDecodeError:
        raise invalid("BAD_AGENT", hand) from None
    expected = {k: v for k, v in before.items() if k != "instructions"}
    if instructions.strip():
        expected["instructions"] = instructions
    if after != expected:
        raise invalid("BAD_AGENT", hand)
    return new


def _alone(block: list[str]) -> dict[str, Any] | None:
    """The table the lines `block` read as, when they are, alone, a whole `instructions` key; else None."""
    try:
        found = tomllib.loads("\n".join(block))
    except tomllib.TOMLDecodeError:
        return None
    return found if list(found) == ["instructions"] else None


def _comment(block: list[str]) -> str:
    """The trailing comment of the key written by the lines `block` (with its leading blanks), empty when it has none."""
    want = _alone(block)
    for k in (i for i, c in enumerate(block[-1]) if c == "#"):
        if _alone([*block[:-1], block[-1][:k].rstrip()]) == want:
            return block[-1][len(block[-1][:k].rstrip()) :]
    return ""


@dataclass(frozen=True)
class Unheld:
    """What an agent's file declares and a harness does not hold: a `pattern` of `disallowed_tools` (`Bash(rm *)`), a `connector` of `mcp`
    (by name), or the `relief` at the context threshold (`name` empty)."""

    kind: str
    name: str = ""


def unheld(agent: Agent, kinds: Collection[str], relief: bool = False) -> list[Unheld]:
    """What `agent` declares that its sessions would lose on a harness that does not hold `kinds` (ADR 0090, D7; what the harness's adapter
    says, `HarnessView.unheld`): the patterns of its `disallowed_tools` (those that name an argument, `(`), its connectors, and the relief
    at the threshold when its post has one (`relief`). Pure."""
    return [
        *(Unheld("pattern", t) for t in agent.disallowed_tools or () if "pattern" in kinds and "(" in t),
        *(Unheld("connector", n) for n in agent.mcp or () if "connector" in kinds),
        *([Unheld("relief")] if relief and "relief" in kinds else []),
    ]


def with_keys(text: str, keys: Mapping[str, str | Sequence[str] | None]) -> str:
    """The file `text` of an agent with `keys` set at the first level, in one pass: a text or a list of texts, `None` or an empty text
    removing the key. A line is replaced whole where it is written (its trailing comment goes), else written after the last line before
    the first table. A file whose `[persona]` already carries a `title` or a `description` is changed there, where they are (no doubled
    title before the migration moves them). INVALID (`BAD_AGENT`) when a value does not read, or when the result is not the same file
    with those keys changed (an inline table, dotted keys, a multiline value): the Director edits it by hand then."""
    values: dict[str, str | list[str]] = {}
    for key, value in keys.items():
        shown = value.strip() if isinstance(value, str) else None if value is None else list(value)
        values[key] = shown if shown is not None else ""
    hand = "le fichier de l'agent ne s'écrit pas sans toucher à autre chose : éditez-le à la main"
    try:
        before = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise invalid("BAD_AGENT", hand) from None
    former = before.get("persona", {})
    if not isinstance(former, dict):
        raise invalid("BAD_AGENT", hand)
    lines = text.splitlines()
    held = {k for k in ("title", "description") if k in values and k in former}  # the keys the former `[persona]` carries
    if held and not any(re.fullmatch(r"\[persona\][ \t]*(#.*)?", x) for x in lines):
        raise invalid("BAD_AGENT", hand)
    for key, value in values.items():
        inside = key in held
        head = next(i for i, x in enumerate(lines) if re.fullmatch(r"\[persona\][ \t]*(#.*)?", x)) if inside else -1
        start = head + 1
        end = next((i for i in range(start, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
        found = next((i for i in range(start, end) if re.match(rf"{key}[ \t]*=", lines[i])), None)
        line = f"{key} = " + (_array(value) if isinstance(value, list) else json.dumps(value, ensure_ascii=False))
        stop = found
        if found is not None and isinstance(value, list):  # an array written over several lines goes whole
            stop = next((i for i in range(found, end) if "]" in lines[i]), found)
        if found is not None and stop is not None and (value or value == []):
            lines[found : stop + 1] = [line]
        elif found is not None and stop is not None:
            del lines[found : stop + 1]
        elif value or value == []:
            last = max((i for i in range(start, end) if lines[i].strip()), default=start - 1)
            lines.insert(last + 1, line)
    if held:  # nothing left in the table: it goes, with the blank line before it
        start = next(i for i, x in enumerate(lines) if re.fullmatch(r"\[persona\][ \t]*(#.*)?", x)) + 1
        end = next((i for i in range(start, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
        if all(not x.strip() for x in lines[start:end]):
            del lines[start - 1 : end]
            if start > 1 and not lines[start - 2].strip():
                del lines[start - 2]
    new = "\n".join(lines) + ("\n" if lines else "")
    try:
        after = tomllib.loads(new)
    except tomllib.TOMLDecodeError:
        raise invalid("BAD_AGENT", hand) from None

    def bad(at: str, why: str) -> DomainError:
        return invalid("BAD_AGENT", f"agents/<id>.toml{at} : {why}")

    wanted = {k: v for k, v in values.items() if v or v == []}
    _lines({k: v for k, v in wanted.items() if k in ("title", "description")}, bad)
    top = {k: v for k, v in values.items() if k not in held}
    expected = {**{k: v for k, v in before.items() if k not in top}, **{k: v for k, v in wanted.items() if k not in held}}
    if held:
        kept = {k: v for k, v in former.items() if k not in held}
        expected["persona"] = {**kept, **{k: v for k, v in wanted.items() if k in held}}
        if not expected["persona"]:
            del expected["persona"]
    if after != expected:
        raise invalid("BAD_AGENT", hand)
    return new


def _array(names: Sequence[str]) -> str:
    return "[" + ", ".join(json.dumps(n, ensure_ascii=False) for n in names) + "]"


def without_persona(text: str) -> str:
    """The file `text` of an agent without its former `[persona]` table (ADR 0096, the migration), its `title` and `description` raised to the
    first level, before the first table; the rest byte for byte, the file unchanged when it has no such table. INVALID (`BAD_AGENT`) when
    it cannot be done without touching anything else (an inline table, dotted keys, a title written at both levels, a multiline description,
    a line of a value that looks like a table): the Director migrates that agent by hand."""
    hand = "le fichier de l'agent ne se migre pas sans toucher à autre chose : éditez-le à la main"
    try:
        before = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise invalid("BAD_AGENT", hand) from None
    if "persona" not in before:
        return text
    former = before["persona"]
    lines = text.splitlines()
    head = next((i for i, x in enumerate(lines) if re.fullmatch(r"\[persona\][ \t]*(#.*)?", x)), None)
    if not isinstance(former, dict) or head is None:
        raise invalid("BAD_AGENT", hand)
    end = next((i for i in range(head + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
    raised: dict[str, Any] = {}
    for key in ("title", "description"):
        if key not in former:
            continue
        line = next((x for x in lines[head + 1 : end] if re.match(rf"{key}[ \t]*=", x)), None)
        try:
            alone = tomllib.loads(line) if line is not None and key not in before else None
        except tomllib.TOMLDecodeError:
            alone = None
        if alone != {key: former[key]} or line is None:
            raise invalid("BAD_AGENT", hand)
        raised[key] = line
    kept = lines[:head] + lines[end:]
    if end == len(lines):
        while kept and not kept[-1].strip():
            kept.pop()
    if raised:
        table = next((i for i, x in enumerate(kept) if x.lstrip().startswith("[")), len(kept))
        last = max((i for i in range(table) if kept[i].strip()), default=-1)
        kept[last + 1 : last + 1] = [*raised.values(), *([""] if table < len(kept) and last + 1 == table else [])]
    new = "\n".join(kept) + ("\n" if kept else "")
    try:
        after = tomllib.loads(new)
    except tomllib.TOMLDecodeError:
        raise invalid("BAD_AGENT", hand) from None
    if after != {**{k: v for k, v in before.items() if k != "persona"}, **{k: former[k] for k in raised}}:
        raise invalid("BAD_AGENT", hand)
    return new


def persona_of(word: str, table: Any, bad: Callable[[str, str], DomainError]) -> Persona:
    """The persona a file `personas/<word>.toml` declares (ADR 0096): a name, required, a face and a personality; any other key is refused."""
    if not isinstance(table, dict) or "name" not in table:
        raise bad("", 'une persona a un nom (name = "Ravel") : une table avec au moins cette clé est attendue')
    return _persona(table, bad, word=word, at="", keys=("name", "face", "personality"))


def _persona(
    table: Any, bad: Callable[[str, str], DomainError], *, word: str = "", at: str = ".persona", keys: Sequence[str] = PERSONA_KEYS
) -> Persona:
    if not isinstance(table, dict):
        raise bad(at, "une table est attendue")
    if unknown := sorted(set(table) - set(keys)):
        raise bad(f"{at}.{unknown[0]}", f"clé inconnue ; un persona connaît {', '.join(sorted(keys))}")
    name, face, personality, title = table.get("name"), table.get("face"), table.get("personality"), table.get("title")
    if name is not None and (not isinstance(name, str) or not name.strip() or "\n" in name or len(name.strip()) > NAME_MAX):
        raise bad(f"{at}.name", f"un nom d'une ligne est attendu ({NAME_MAX} caractères au plus)")
    if face is not None and (not isinstance(face, str) or not face.strip() or face.startswith("/") or ".." in face.split("/")):
        raise bad(f"{at}.face", "le chemin relatif d'une image, dans le dépôt de l'instance")
    if personality is not None and (not isinstance(personality, str) or not personality.strip()):
        raise bad(f"{at}.personality", "un texte non vide est attendu")
    if title is not None and (not isinstance(title, str) or not title.strip() or "\n" in title or len(title.strip()) > NAME_MAX):
        raise bad(".persona.title", f"un titre d'une ligne est attendu ({NAME_MAX} caractères au plus)")
    description = table.get("description")
    if description is not None and (
        not isinstance(description, str) or not description.strip() or len(description.strip()) > DESCRIPTION_MAX
    ):
        raise bad(".persona.description", f"un texte non vide est attendu ({DESCRIPTION_MAX} caractères au plus)")
    return Persona(word, name.strip() if name else "", face, personality)


def mcp_of(text: str) -> list[str] | None:
    """The MCP servers an agent's file names (None when it writes no key `mcp`: its sessions get the account's connectors)."""
    value = tomllib.loads(text).get("mcp")
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else None
