"""skill: the words and the rules of a skill of the instance's catalogue (pure; `skills.py` reads the files). An agent has no access to the skills of
the repository it works in: it has its own, installed on it (`skills = [...]` in its file) from the instance's catalogue (ADR 0066, ADR 0077, ADR 0116).
A library is a source (`library`: a Git repository, or one folder of it); every `SKILL.md` it holds is a skill it offers. The instance
pulls the ones it wants: a line of its lockfile (committed) with the library, the skill's folder there and its version. A skill of the
instance lives in its `skills/` folder: written there, or made its own from a pulled one (its line kept, `own = true`).

    front_matter(text)          the `name` and the `description` a `SKILL.md` says in its head
    checked_skill(name)         a skill's name (a word in lowercase, digits, `.`, `_`, `-`); INVALID otherwise
    new_skill(name, description)    the `SKILL.md` of a skill written from nothing
    skills_of(text)             the skills an agent's file installs
    locked(head); unlocked(text)    whether a head reserves the skill to the human; a `SKILL.md` without that line
    bare(name)                  a skill's name as the catalogue says it, from the one a session called
    funnel(ref, lines, held, called)   what a library gave: the skills pulled, adopted (installed on an agent) and used (called by a session)
    SkillNeed; SkillSource; LibrarySkill; SkillDetail    the views of the catalogue: what an agent's skill stands at, a library, a skill, a skill to read
    inverted(installs)          the agents that install each skill, from the skills each agent installs (what `build.py` hands the fonds)"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Collection, Mapping, Sequence
from typing import Literal

from debussy.kernel.errors import invalid
from debussy.kernel.views import View
from debussy.library.model import Line

OWN = "skills"  # the instance's own skills, beside `agents/`: a folder Claude Code never reads (it is no `.claude/skills`)
SKILL = "SKILL.md"
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,59}")


def checked_skill(name: str) -> str:
    if not NAME.fullmatch(name):
        raise invalid("BAD_SKILL", f"un skill est un mot en minuscules, chiffres, « . », « _ » ou « - » (tdd), pas {name!r}")
    return name


def front_matter(text: str) -> dict[str, str]:
    """The `key: value` lines of the head of a `SKILL.md` (between two `---`), the values unquoted: its `name` and `description`. A value
    written as a YAML block (`key: >` or `key: |`, its lines indented below) is read as those lines joined by a space."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    found: dict[str, str] = {}
    block = ""  # the key whose block the indented lines continue
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if block and (line.startswith((" ", "\t")) or not line.strip()):
            found[block] = f"{found[block]} {line.strip()}".strip()
            continue
        block = ""
        key, colon, value = line.partition(":")
        if colon and re.fullmatch(r"[a-z-]+", key.strip()):
            value = value.strip()
            if re.fullmatch(r"[>|][+-]?", value):
                block, value = key.strip(), ""
            found[key.strip()] = value.strip("\"'")
    return found


def locked(head: dict[str, str]) -> bool:
    """Whether the head of a `SKILL.md` (as `front_matter` reads it) reserves the skill to the human: `disable-model-invocation: true`,
    whatever the case. `user-invocable` does not count: it hides a skill from the menu, it does not keep the model from it."""
    return head.get("disable-model-invocation", "").lower() == "true"


def unlocked(text: str) -> str:
    """The text of a `SKILL.md` without the `disable-model-invocation` line of its head, the rest byte for byte (the body may cite it)."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return text
    end = next((i for i, x in enumerate(lines[1:], 1) if x.strip() == "---"), len(lines))
    kept = [x for i, x in enumerate(lines) if not (0 < i < end and re.match(r"disable-model-invocation\s*:", x))]
    return "".join(kept)


def new_skill(name: str, description: str) -> str:
    said = " ".join(description.split()) or "À décrire : quand s'en servir, et ce qu'il fait."
    return f"---\nname: {checked_skill(name)}\ndescription: {said}\n---\n# {name}\n\n{said}\n"


def skills_of(text: str) -> list[str]:
    """The skills an agent's file installs (empty when it writes none)."""
    value = tomllib.loads(text).get("skills", [])
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def bare(name: str) -> str:
    """A skill's name as the catalogue says it: Claude Code calls an installed one `<plugin>:<name>`, after the plugin that holds it. A
    skill of the plugin `debussy` is the skill itself; a skill of another plugin counts for that plugin, installed whole (card 427)."""
    plugin, sep, skill = name.partition(":")
    return skill if plugin == "debussy" else plugin if sep else name


def funnel(ref: str, lines: list[Line], held: Collection[str], called: Collection[str] | None = None) -> tuple[int, int, int | None]:
    """What a library gave: the skills pulled from it (those made the instance's own too), and, of them, those installed on at least
    one agent (`held`: the names installed anywhere), each counted once whatever the number of agents; and, of those, the ones a session
    called (`called`: the names as the catalogue says them; None when they were not read: then None)."""
    names = {p.name for p in lines if p.source == ref}
    adopted = names & set(held)
    return len(names), len(adopted), None if called is None else len(adopted & set(called))


def inverted(installs: Mapping[str, Sequence[str]]) -> dict[str, list[str]]:
    """The agents that install each skill, in the order `installs` lists them: the port `holders` of the fonds."""
    held: dict[str, list[str]] = {}
    for id, names in installs.items():
        for n in names:
            held.setdefault(n, []).append(id)
    return held


class SkillNeed(View):
    """A skill an agent installs, as the catalogue stands to it (ADR 0088): `here` (the instance's, or pinned already), `to_pin` (a plugged
    source offers it: `source` and `version`, the short id of its copy's commit, say what a pull would pin), `to_plug` (none offers it, and the agent
    names `sources` to plug, one of which the Director may) or `unknown` (none offers it, nothing to plug)."""

    name: str
    state: str  # here | to_pin | to_plug | unknown
    source: str = ""
    version: str = ""
    sources: list[str] = []  # for `to_plug`: the sources the agent says to look in, one button each


class SkillSource(View):
    """A library of skills the instance plugs in (`library.toml`): where it is read from, the version it is at (the short id of its
    commit; empty when it is not copied on this machine) and its funnel: `available`, the skills its copy holds (None when `problem`
    says why it gives nothing: a folder, no longer a library, ADR 0077, or a copy not made yet); `pulled`, the skills pinned from it,
    those made the instance's own included; `adopted`, those of them installed on at least one agent; `used`, those a session called at least once (None when this answer did not read
    the sessions: `Assignments.library_usage` does)."""

    source: str
    available: int | None
    pulled: int
    adopted: int
    commit: str
    path: str
    problem: str = ""
    used: int | None = None
    offers: dict[str, int] = {}  # what its copy offers, by kind (`skill`, `avatar`, `agent`, ...: those declared, ADR 0088, ADR 0093)


class LibrarySkill(View):
    """A skill of the instance's catalogue (ADR 0077): `own`, in its `skills/` folder (written there, or made its own: `origin` says from
    where); `pulled`, pinned in `library.toml` at `version`; or `library`, offered by a library it has not pulled. `source` is the library
    (`skills/` for one of the instance's own), `path` its folder there; `update`, the short id of a newer version of that folder in the
    library's copy (for one made its own: the library moved since); `folder`, the folder that holds it, relative to the root of its library
    (`skills/` for an own one; a library limited to a folder, ADR 0077 D6, from that folder), in posix, `""` at the root; `agents`, those
    that install it."""

    name: str
    description: str
    source: str
    path: str = ""
    folder: str = ""
    state: Literal["own", "pulled", "library"] = "library"
    version: str = ""
    update: str = ""
    origin: str = ""
    agents: list[str] = []
    installed: bool = False  # on the agent the catalogue was read for
    form: Literal["skill", "plugin"] = (
        "skill"  # a plugin is pinned whole (card 427): its `path` is its folder, its `brings` what it carries
    )
    brings: dict[
        str, int
    ] = {}  # a plugin's components by kind (`skills`, `hooks`, `agents`, `commands`, `servers`, `others`), the non-zero ones


class SkillDetail(View):
    """A skill to read: its line of the catalogue, its `SKILL.md`, the other files of its folder (relative paths), and `diff`, the lines
    of what its update changes (for one made its own: what its library changed since), empty when there is none."""

    skill: LibrarySkill
    text: str
    files: list[str]
    diff: list[str] = []
