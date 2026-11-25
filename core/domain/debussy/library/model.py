"""library.model: the words of what an instance pulls from a repository, and the file that says it (pure; the upstream reads and writes the
files). A source is a Git repository (`owner/repo`, or an address), or one folder of a GitHub repository (`owner/repo/<folder>`, or
GitHub's address of that folder, `…/tree/<branch>/<folder>`, on its default branch). What the instance pulls from it is a line of its
lockfile (committed): the source, the item's path there and the commit it is at, the version. ADR 0077, ADR 0088.

    Source(ref, where, folder, branch)    a source as written (GitHub's address of a folder as `owner/repo/<folder>`), the address of
                                its repository, the folder it is limited to (empty: the whole repository) and the branch an address said
    parse_source(text)          the source a text says; INVALID when it is no repository (a folder of this machine no longer is one:
                                ADR 0077, D4)
    walkable(part)              whether a step of a path in a repository may be walked: none empty, `.`, `..` nor `.git`
    is_folder(ref)              whether a source written in the lockfile is a folder: said, never read
    slug(source)                the name of the folder a source's copy is kept in
    Line(name, source, path, version, own)    an item pulled, as the lockfile says it
    read(text, kind, check); write(refs, lines, kind, kept)    the lockfile: its sources, in the order they were plugged, and its lines, one
                                table per `kind` (`[[skill]]`, `[[avatar]]`, `[[persona]]`); `check` is the kind's rule for a name. `write` gives, after
                                its own, the lines of the other kinds (`kept`, from `others`): a kind writes its table, never another's.
                                `skills.toml` (LEGACY) is read when there is no `library.toml`
    others(text, kind)          the lines of the kinds but `kind`, unchecked, as the lockfile says them (empty when it does not read)"""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Callable
from dataclasses import dataclass

from debussy.kernel.errors import invalid

KINDS = (
    "skill",
    "avatar",
    "agent",
    "board",
    "palette",
    "persona",
    "style",
)  # a table each; a new kind goes last: `write` orders the tables by it
FILE = "library.toml"  # in the instance's repository: `[[source]]` tables (`source = "<ref>"`) and a table per kind (a `Line`)
LEGACY = "skills.toml"  # its name before ADR 0088: read when FILE is absent, removed at the first write
PART = r"[A-Za-z0-9][A-Za-z0-9._-]*"  # a name GitHub takes for an owner or a repository
REPOSITORY = re.compile(rf"(?P<repo>{PART}/{PART})(?P<folder>(/[^/\s]+)*)/?")  # owner/repo, GitHub's, and a folder in it
TREE = re.compile(rf"https://github\.com/(?P<repo>{PART}/{PART})/tree/(?P<branch>[^/\s]+)(?P<folder>(/[^/\s]*)*)")  # a folder's page
ADDRESS = re.compile(r"(https://|ssh://|git@)[^\s]+")
NOT_WALKED = re.compile(
    r"|\.{1,2}|\.git", re.IGNORECASE
)  # empty, `.`, `..`, Git's own folder (written as a pattern: the core names no git)


def walkable(part: str) -> bool:
    """Whether `part` may be a step of a path walked in a repository: not empty, not `.` nor `..`, not `.git` (any case). A hidden folder
    (`.claude`) is walked; `.git` is Git's own, never a library's."""
    return not NOT_WALKED.fullmatch(part)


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
            "les skills d'un dossier vont dans skills/ du dépôt de l'instance (ADR 0077)",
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
    """The folder `path` (`/a/b`) says in a repository, as `a/b`; INVALID for an empty, `.`, `..` or `.git` part (a hidden folder is fine)."""
    parts = path.split("/")[1:]
    if not all(walkable(p) for p in parts):
        raise invalid("BAD_SOURCE", f"{ref!r} : un dossier de la bibliothèque se nomme a/b, sans partie vide, « . », « .. » ni « .git »")
    return "/".join(parts)


def slug(source: Source) -> str:
    """The folder name a Git source is kept under: its address without what a folder name refuses."""
    return re.sub(r"[^A-Za-z0-9_-]+", "--", source.ref.removeprefix("https://")).strip("-")


@dataclass(frozen=True)
class Line:
    """An item pulled: the source it comes from, its path there (empty: the source's root) and the commit it is at. `own`: made the
    instance's own, its copy kept in the instance, the rest saying where it came from."""

    name: str
    source: str
    path: str
    version: str
    own: bool = False


def read(text: str, kind: str, check: Callable[[str], str], file: str = FILE) -> tuple[list[str], list[Line]]:
    """The sources the lockfile plugs in and the lines of `kind` it holds, each name through `check`; INVALID, saying where, when it
    does not read so; `file` is the name said then."""
    try:
        table = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_SKILLS", f"{file} : {e}") from None
    refs = [t.get("source") if isinstance(t, dict) else None for t in table.get("source", [])]
    if not all(isinstance(r, str) and r.strip() for r in refs):
        raise invalid("BAD_SKILLS", f'{file} : chaque [[source]] a une clé source = "…"')
    lines: list[Line] = []
    for t in table.get(kind, []):
        fields = {k: t.get(k) for k in ("name", "source", "path", "version")} if isinstance(t, dict) else {}
        if not all(isinstance(v, str) for v in fields.values()) or not fields.get("name") or not fields.get("version"):
            raise invalid("BAD_SKILLS", f"{file} : chaque [[{kind}]] a name, source, path et version, des textes ; pas {t!r}")
        lines.append(
            Line(check(str(fields["name"])), str(fields["source"]), str(fields["path"]), str(fields["version"]), t.get("own") is True)
        )
    return [str(r).strip() for r in refs], lines


def others(text: str, kind: str) -> list[tuple[str, Line]]:
    try:
        table = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return []
    found = []
    for k in KINDS:
        for t in table.get(k, []) if k != kind else []:
            if isinstance(t, dict) and all(isinstance(t.get(f), str) for f in ("name", "source", "path", "version")):
                found.append((k, Line(t["name"], t["source"], t["path"], t["version"], t.get("own") is True)))
    return found


def foreign(text: str) -> list[str]:
    """The tables of the lockfile that no kind of this version names, as written (a later version's, kept through a write)."""
    blocks: list[list[str]] = []
    for row in text.splitlines():
        head = row.strip()
        if head.startswith("[") and head.endswith("]"):
            blocks.append([])
        if blocks:
            blocks[-1].append(row)
    named = {f"[[{k}]]" for k in ("source", *KINDS)}
    return ["\n".join(b).strip() + "\n" for b in blocks if b[0].strip() not in named]


def write(refs: list[str], lines: list[Line], kind: str, kept: list[tuple[str, Line]] | None = None, extra: list[str] | None = None) -> str:
    sources = [f"[[source]]\nsource = {json.dumps(r)}\n" for r in refs]
    items = [_table(kind, p) for p in sorted(lines, key=lambda p: p.name)]
    items += [_table(k, p) for k, p in sorted(kept or [], key=lambda x: (KINDS.index(x[0]), x[1].name))]
    return "\n".join([*sources, *items, *(extra or [])])


def _table(kind: str, p: Line) -> str:
    return (
        f"[[{kind}]]\nname = {json.dumps(p.name)}\nsource = {json.dumps(p.source)}\npath = {json.dumps(p.path)}\n"
        f"version = {json.dumps(p.version)}\n" + ("own = true\n" if p.own else "")
    )
