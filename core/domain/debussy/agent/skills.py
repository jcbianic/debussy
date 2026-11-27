"""skills: the words and the rules of an agent's skills (pure; the library reads the files). An agent has no access to the skills of the
repository it works in: it has its own, installed on it (`skills = [...]` in its file) from the instance's catalogue (ADR 0066, ADR 0077).
A library is a source (`library`: a Git repository, or one folder of it); every `SKILL.md` it holds is a skill it offers. The instance
pulls the ones it wants: a line of its lockfile (committed) with the library, the skill's folder there and its version. A skill of the
instance lives in its `skills/` folder: written there, or made its own from a pulled one (its line kept, `own = true`).

    front_matter(text)          the `name` and the `description` a `SKILL.md` says in its head
    checked_skill(name)         a skill's name (a word in lowercase, digits, `.`, `_`, `-`); INVALID otherwise
    new_skill(name, description)    the `SKILL.md` of a skill written from nothing
    set_skills(text, names); skills_of(text)    the agent's file with its `skills` set; the skills it installs
    funnel(ref, lines, held, called)   what a library gave: the skills pulled, adopted (installed on an agent) and used (called by a session)
    bare(name); tally(installed, calls)         a skill's name as the catalogue says it; what an agent's skills were used for"""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Collection

from debussy.kernel.errors import invalid
from debussy.library import Line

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


def new_skill(name: str, description: str) -> str:
    said = " ".join(description.split()) or "À décrire : quand s'en servir, et ce qu'il fait."
    return f"---\nname: {checked_skill(name)}\ndescription: {said}\n---\n# {name}\n\n{said}\n"


def set_skills(text: str, names: list[str]) -> str:
    """The file `text` of an agent with its `skills` set to `names`: the line replaced where it is written, else written first (a
    key before every table). INVALID when the result does not read as the same file with that one key changed."""
    line = "skills = [" + ", ".join(json.dumps(n) for n in names) + "]"
    found = re.search(r"^skills[ \t]*=[ \t]*\[[^\]]*\][ \t]*(#[^\n]*)?$", text, re.MULTILINE)
    new = text[: found.start()] + line + text[found.end() :] if found else line + "\n" + text
    try:
        before, after = tomllib.loads(text), tomllib.loads(new)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_AGENT", f"le fichier de l'agent ne se lit pas : {e}") from None
    if after != {**before, "skills": names}:
        raise invalid("BAD_AGENT", "le fichier de l'agent ne s'écrit pas sans toucher à autre chose : éditez-le à la main")
    return new


def skills_of(text: str) -> list[str]:
    """The skills an agent's file installs (empty when it writes none)."""
    value = tomllib.loads(text).get("skills", [])
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def funnel(ref: str, lines: list[Line], held: Collection[str], called: Collection[str] | None = None) -> tuple[int, int, int | None]:
    """What a library gave: the skills pulled from it (those made the instance's own too), and, of them, those installed on at least
    one agent (`held`: the names installed anywhere), each counted once whatever the number of agents; and, of those, the ones a session
    called (`called`: the names as the catalogue says them; None when they were not read: then None)."""
    names = {p.name for p in lines if p.source == ref}
    adopted = names & set(held)
    return len(names), len(adopted), None if called is None else len(adopted & set(called))


def bare(name: str) -> str:
    """A skill's name as the catalogue says it: Claude Code calls an installed one `debussy:<name>`, after the plugin that holds it."""
    return name.removeprefix("debussy:")


def tally(installed: list[str], calls: list[tuple[str, int, str]]) -> list[tuple[str, int, str]]:
    """What an agent's skills were used for: `(name, calls, last use)`, from `calls`, each a skill, how many times a session called it and
    when it last did (the start of its run).
    The installed ones first, in their order, with zero for the one never called (`last` empty); then those called without being
    installed (a skill of an older version of the agent, or of Claude Code), the most called first."""
    count: dict[str, int] = {}
    last: dict[str, str] = {}
    for name, n, at in calls:
        name = bare(name)
        count[name] = count.get(name, 0) + n
        last[name] = max(last.get(name, ""), at)
    others = sorted((n for n in count if n not in installed), key=lambda n: (-count[n], n))
    return [(n, count.get(n, 0), last.get(n, "")) for n in [*installed, *others]]
