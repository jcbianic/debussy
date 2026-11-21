"""skills: the words and the rules of an agent's skills (pure; the library reads the files). An agent has no access to the skills of the
repository it works in: it has its own, installed on it (`skills = [...]` in its file) from the instance's catalogue (ADR 0066, ADR 0077).
A library is a Git repository (`owner/repo`, or an address); every `SKILL.md` it holds is a skill it offers. The instance pulls the ones
it wants: a line of its `skills.toml` (committed, like a lockfile) with the library, the skill's folder there and its version. A skill of
the instance lives in its `skills/` folder: written there, or made its own from a pulled one (its line kept, `own = true`).

    Source(ref, where)          a library as written, and the address of its repository
    parse_source(text)          the library a text says; INVALID when it is no repository (a folder no longer is one: ADR 0077, D4)
    is_folder(ref)              whether a source written in `skills.toml` is a folder: said, never read
    slug(source)                the name of the folder a library's copy is kept in
    front_matter(text)          the `name` and the `description` a `SKILL.md` says in its head
    checked_skill(name)         a skill's name (a word in lowercase, digits, `.`, `_`, `-`); INVALID otherwise
    new_skill(name, description)    the `SKILL.md` of a skill written from nothing
    Pin(name, source, path, version, own)    a skill pulled, as `skills.toml` says it
    read_file(text); write_file(sources, pins)    the instance's `skills.toml`: its libraries, in the order they were plugged, and its pins"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass

from debussy.kernel.errors import invalid

FILE = "skills.toml"  # in the instance's repository: `[[source]]` tables (`source = "<ref>"`) and `[[skill]]` tables (a `Pin`)
OWN = "skills"  # the instance's own skills, beside `agents/`: a folder Claude Code never reads (it is no `.claude/skills`)
SKILL = "SKILL.md"
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,59}")
REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*")  # owner/repo, GitHub's
ADDRESS = re.compile(r"(https://|ssh://|git@)[^\s]+")


@dataclass(frozen=True)
class Source:
    ref: str  # as written by the Director
    where: str  # its repository's address


def is_folder(ref: str) -> bool:
    return ref.strip().startswith(("/", "./", "../", "~"))


def parse_source(text: str) -> Source:
    ref = text.strip()
    if not ref:
        raise invalid("BAD_SOURCE", "une bibliothèque est attendue : « owner/repo » ou l'adresse d'un dépôt Git")
    if is_folder(ref):
        raise invalid(
            "NO_FOLDER",
            f"{ref} est un dossier : une bibliothèque est un dépôt Git, qui se télécharge partout où l'instance tourne ; "
            f"les skills d'un dossier vont dans {OWN}/ du dépôt de l'instance (ADR 0077)",
        )
    if ADDRESS.fullmatch(ref):
        return Source(ref, ref)
    if REPOSITORY.fullmatch(ref):
        return Source(ref, f"https://github.com/{ref}")
    raise invalid("BAD_SOURCE", f"{ref!r} n'est ni « owner/repo », ni l'adresse d'un dépôt Git")


def slug(source: Source) -> str:
    """The folder name a Git source is kept under: its address without what a folder name refuses."""
    return re.sub(r"[^A-Za-z0-9_-]+", "--", source.ref.removeprefix("https://")).strip("-")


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


def new_skill(name: str, description: str) -> str:
    said = " ".join(description.split()) or "À décrire : quand s'en servir, et ce qu'il fait."
    return f"---\nname: {checked_skill(name)}\ndescription: {said}\n---\n# {name}\n\n{said}\n"


@dataclass(frozen=True)
class Pin:
    """A skill pulled: the library it comes from, its folder there (empty: the library's root) and the commit it is at. `own`: made the
    instance's own, its copy in `skills/`, the rest saying where it came from."""

    name: str
    source: str
    path: str
    version: str
    own: bool = False


def read_file(text: str) -> tuple[list[str], list[Pin]]:
    """The libraries `skills.toml` plugs in and the skills it pins; INVALID, saying where, when it does not read so."""
    try:
        table = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_SKILLS", f"{FILE} : {e}") from None
    refs = [t.get("source") if isinstance(t, dict) else None for t in table.get("source", [])]
    if not all(isinstance(r, str) and r.strip() for r in refs):
        raise invalid("BAD_SKILLS", f'{FILE} : chaque [[source]] a une clé source = "…"')
    pins: list[Pin] = []
    for t in table.get("skill", []):
        fields = {k: t.get(k) for k in ("name", "source", "path", "version")} if isinstance(t, dict) else {}
        if not all(isinstance(v, str) for v in fields.values()) or not fields.get("name") or not fields.get("version"):
            raise invalid("BAD_SKILLS", f"{FILE} : chaque [[skill]] a name, source, path et version, des textes ; pas {t!r}")
        pins.append(
            Pin(
                checked_skill(str(fields["name"])), str(fields["source"]), str(fields["path"]), str(fields["version"]), t.get("own") is True
            )
        )
    return [str(r).strip() for r in refs], pins


def write_file(refs: list[str], pins: list[Pin]) -> str:
    sources = [f"[[source]]\nsource = {json.dumps(r)}\n" for r in refs]
    skills = [
        f"[[skill]]\nname = {json.dumps(p.name)}\nsource = {json.dumps(p.source)}\npath = {json.dumps(p.path)}\n"
        f"version = {json.dumps(p.version)}\n" + ("own = true\n" if p.own else "")
        for p in sorted(pins, key=lambda p: p.name)
    ]
    return "\n".join([*sources, *skills])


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
