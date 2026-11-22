"""skills: the words and the rules of an agent's skills (pure; the library reads the files). An agent has no access to the skills of the
repository it works in: it has its own, installed on it (`skills = [...]` in its file) from the instance's catalogue (ADR 0066, ADR 0077).
A library is a Git repository (`owner/repo`, or an address), or one folder of a GitHub repository (`owner/repo/<folder>`, or GitHub's
address of that folder, `…/tree/<branch>/<folder>`, on its default branch); every `SKILL.md` it holds is a skill it offers. The instance pulls the ones
it wants: a line of its `skills.toml` (committed, like a lockfile) with the library, the skill's folder there and its version. A skill of
the instance lives in its `skills/` folder: written there, or made its own from a pulled one (its line kept, `own = true`).

    Source(ref, where, folder, branch)    a library as written (GitHub's address of a folder as `owner/repo/<folder>`), the address of
                                its repository, the folder it is limited to (empty: the whole repository) and the branch an address said
    parse_source(text)          the library a text says; INVALID when it is no repository (a folder of this machine no longer is one:
                                ADR 0077, D4)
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
from collections.abc import Collection
from dataclasses import dataclass

from debussy.kernel.errors import invalid

FILE = "skills.toml"  # in the instance's repository: `[[source]]` tables (`source = "<ref>"`) and `[[skill]]` tables (a `Pin`)
OWN = "skills"  # the instance's own skills, beside `agents/`: a folder Claude Code never reads (it is no `.claude/skills`)
SKILL = "SKILL.md"
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,59}")
PART = r"[A-Za-z0-9][A-Za-z0-9._-]*"  # a name GitHub takes for an owner or a repository
REPOSITORY = re.compile(rf"(?P<repo>{PART}/{PART})(?P<folder>(/[^/\s]+)*)/?")  # owner/repo, GitHub's, and a folder in it
TREE = re.compile(rf"https://github\.com/(?P<repo>{PART}/{PART})/tree/(?P<branch>[^/\s]+)(?P<folder>(/[^/\s]*)*)")  # a folder's page
ADDRESS = re.compile(r"(https://|ssh://|git@)[^\s]+")
FOLDER = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]*")  # a folder's name: none hidden, no `.` nor `..`


@dataclass(frozen=True)
class Source:
    ref: str  # as written by the Director, GitHub's address of a folder written short
    where: str  # its repository's address
    folder: str = ""  # the folder of the repository it is limited to; empty: the whole repository
    branch: str = ""  # the branch GitHub's address of a folder said; only the default one is followed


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
    if tree := TREE.fullmatch(ref.rstrip("/")):
        folder = _folder(ref, tree["folder"])
        return Source("/".join(filter(None, [tree["repo"], folder])), f"https://github.com/{tree['repo']}", folder, tree["branch"])
    if ADDRESS.fullmatch(ref):
        return Source(ref, ref)
    if short := REPOSITORY.fullmatch(ref):
        folder = _folder(ref, short["folder"])
        return Source("/".join(filter(None, [short["repo"], folder])), f"https://github.com/{short['repo']}", folder)
    raise invalid("BAD_SOURCE", f"{ref!r} n'est ni « owner/repo » (suivi d'un dossier ou non), ni l'adresse d'un dépôt Git")


def _folder(ref: str, path: str) -> str:
    """The folder `path` (`/a/b`) says in a repository, as `a/b`; INVALID for an empty, hidden, `.` or `..` part."""
    parts = path.split("/")[1:]
    if not all(FOLDER.fullmatch(p) for p in parts):
        raise invalid("BAD_SOURCE", f"{ref!r} : un dossier de la bibliothèque se nomme a/b, sans partie vide, cachée, « . » ni « .. »")
    return "/".join(parts)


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


def funnel(ref: str, pins: list[Pin], held: Collection[str], called: Collection[str] | None = None) -> tuple[int, int, int | None]:
    """What a library gave: the skills pulled from it (those made the instance's own too), and, of them, those installed on at least
    one agent (`held`: the names installed anywhere), each counted once whatever the number of agents; and, of those, the ones a session
    called (`called`: the names as the catalogue says them; None when they were not read: then None)."""
    names = {p.name for p in pins if p.source == ref}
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
