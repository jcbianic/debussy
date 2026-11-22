"""library: the skills an agent can have (ADR 0066, ADR 0077). The instance plugs libraries in (Git repositories, written in its
`skills.toml`, each copied into the runtime) and pulls the skills it wants from them: a pin of `skills.toml` (committed) says a skill's
library, folder and version, and the runtime keeps it downloaded at that version, where no agent reads it. A skill of the instance lives
in its `skills/` folder, committed: written there, or made its own from a pulled one. The catalogue is the instance's skills and those
pulled; an agent has those installed on it (`skills = [...]` in its file, the Director's act) and no other: its session runs with a plugin
of them alone, assembled here, never the skills of the repository it works in.

    Library(agents, runtime, claude=)  over the instance's `agents/` folder (None: no instance), the runtime, where copies are kept,
                                    and the instance's Claude folder, whose settings give the hooks a session runs
    .sources()                      the libraries plugged in, each with its skills' number and the version its copy is at (`SkillSource`)
    .add(ref, caller)               a library plugged in, a whole repository or one of its folders: the Director's; refused when it
                                    holds no skill, is plugged already, or names a folder off its default branch or not in it
    .remove(ref, caller)            a library unplugged, its pins with it; refused while an agent installs one of its skills pulled
    .update(ref, caller)            the copies of the libraries read again (one, or each when `ref` is empty): « Vérifier »
    .catalogue(id)                  every skill: the instance's, pulled, or offered by a library, with its state, version, update and
                                    agents (`LibrarySkill`), those of the agent `id` marked installed
    .installable()                  the names an agent may install: the instance's skills and those pulled
    .show(name)                     a skill to read: its `SKILL.md`, its files, what its update changes (`SkillDetail`)
    .pull(names, caller)            skills of the libraries pulled at the version their copy holds, downloaded, pinned
    .upgrade(names, caller)         skills pulled moved to their update (each that has one when `names` is empty)
    .drop(names, caller)            skills pulled unpinned, skills of the instance deleted; refused while an agent installs one
    .own(name, caller)              a skill pulled made the instance's own: copied into `skills/`, followed no more
    .write(name, description, caller); .edit(name, text, caller)    a skill of the instance written from nothing; its `SKILL.md` edited
    .installed(id)                  the skills an agent's file installs
    .install(id, names, caller)     skills installed on an agent, written in its file (the Director's), a library's skill pulled first;
                                    refused, saying so, for a name no library holds; `.uninstall(id, names, caller)` the other way
    .isolation(role, cwd)           Claude Code's arguments for a session of `role`: no setting source, the instance's hooks (`--settings`,
                                    nothing else of its settings), a plugin of its installed skills and the instructions of `cwd`'s
                                    repository given back"""

from __future__ import annotations

import builtins
import hashlib
import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath

from debussy import git
from debussy.agent import context
from debussy.agent.identity import AGENTS, Agent
from debussy.agent.skills import (
    FILE,
    OWN,
    SKILL,
    Pin,
    Source,
    checked_skill,
    front_matter,
    is_folder,
    new_skill,
    parse_source,
    read_file,
    set_skills,
    skills_of,
    slug,
    write_file,
)
from debussy.agent.views import LibrarySkill, SkillDetail, SkillSource
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused

PLUGIN = "debussy"  # the plugin's name: a skill is `debussy:<name>` for Claude Code
SKIPPED = {"node_modules"}  # and every hidden folder
DEPTH = 5
FILES = 100
SHORT = 7  # a version as shown


def _described(folder: Path | None) -> str:
    """What a skill's `SKILL.md` says it is for (its head's `description`); empty when there is none to read."""
    text = (folder / SKILL).read_text(errors="replace") if folder is not None and (folder / SKILL).is_file() else ""
    return front_matter(text).get("description", "")


def _parent(path: Path | PurePosixPath | str, root: Path | PurePosixPath | str = "") -> str:
    """The folder that holds the skill at `path`, relative to `root` (posix, `""` at the root); the whole parent when `path` is not under it."""
    here = PurePosixPath(Path(path).as_posix())
    base = PurePosixPath(Path(root).as_posix())
    if here.is_relative_to(base):
        here = here.relative_to(base)
    return "" if (parent := here.parent.as_posix()) == "." else parent


def _hidden(rel: Path) -> bool:
    return bool(SKIPPED & set(rel.parts)) or any(x.startswith(".") for x in rel.parts)


def _scan(root: Path) -> dict[str, Path]:
    """The skills a folder holds: each `SKILL.md`'s folder, by its name (its head's `name`, else its folder's), the first found winning."""
    found: dict[str, Path] = {}
    for md in sorted(root.rglob(SKILL)):
        rel = md.relative_to(root).parts
        if len(rel) > DEPTH or SKIPPED & set(rel) or any(x.startswith(".") for x in rel) or not md.is_file():
            continue
        name = front_matter(md.read_text(errors="replace")).get("name") or (md.parent.name if rel[:-1] else root.name)
        try:
            found.setdefault(checked_skill(name), md.parent)
        except DomainError:  # a name Claude Code would not take: not a skill of the catalogue
            continue
    return found


@dataclass(frozen=True)
class _Found:
    """A skill of the catalogue as read here: its view, the folder that holds it now (None: not on this machine) and its pin."""

    view: LibrarySkill
    folder: Path | None
    pin: Pin | None


class Library:
    def __init__(
        self,
        agents: Path | None,
        runtime: Path,
        *,
        fetch: Callable[[str, Path], None] = git.clone,
        refresh: Callable[[Path], None] = git.update,
        claude: Path | None = None,
    ):
        self._claude = claude
        self._agents, self._fetch, self._refresh = agents, fetch, refresh
        self._file = agents.parent / FILE if agents is not None else None
        self._own = agents.parent / OWN if agents is not None else None
        self._kept, self._pulled, self._plugins, self._context = (
            runtime / "skills" / "sources",
            runtime / "skills" / "pulled",
            runtime / "skills" / "plugins",
            runtime / "skills" / "context",
        )

    # ------------------------------------------------------------------------------------------------------------------ libraries

    def sources(self) -> builtins.list[SkillSource]:
        return [self._shown(r) for r in self._read()[0]]

    def add(self, ref: str, caller: Caller) -> SkillSource:
        """The library `ref` plugged in (written in `skills.toml`), a whole repository or one of its folders. Refused to a session, without
        an instance and for a library plugged already; INVALID for a folder of this machine (ADR 0077, D4), a branch other than the
        repository's default (BRANCH: its copy follows that one alone), a folder the repository does not hold (NO_SUCH_FOLDER) or a
        library with no skill; NOT_FOUND for a repository that does not answer."""
        self._director(caller)
        source = parse_source(ref)
        self._need_file()
        refs, pins = self._read()
        if source.ref in refs:
            raise refused("EXISTS", f"{source.ref} est déjà branchée : « Vérifier » la relit")
        here = self._copy(source.ref)
        shutil.rmtree(here, ignore_errors=True)
        self._fetch(source.where, here)
        problem = self._unfit(source, here)
        if problem is not None:
            shutil.rmtree(here, ignore_errors=True)
            raise problem
        self._write([*refs, source.ref], pins)
        return self._shown(source.ref)

    def remove(self, ref: str, caller: Caller) -> None:
        """The library `ref` unplugged: its pins go with it, and its copy. Refused while an agent installs one of the skills pulled from
        it; the skills made the instance's own stay."""
        self._director(caller)
        refs, pins = self._read()
        ref = ref.strip()
        if ref not in refs:
            raise not_found("NO_SOURCE", f"{ref!r} n'est pas branchée ; les bibliothèques : {', '.join(refs) or 'aucune'}")
        holders = self._holders()
        used = [p.name for p in pins if p.source == ref and not p.own and holders.get(p.name)]
        if used:
            raise refused("IN_USE", f"{', '.join(used)} de {ref} sont installés sur des agents : désinstallez-les d'abord")
        if not is_folder(ref):
            shutil.rmtree(self._copy(ref), ignore_errors=True)
        self._write([r for r in refs if r != ref], [p for p in pins if p.source != ref or p.own])

    def update(self, ref: str, caller: Caller) -> builtins.list[SkillSource]:
        """The copies of the libraries read again from their repositories (`ref`, or each when it is empty): what the updates are read
        against. A copy not made yet on this machine is made."""
        self._director(caller)
        refs = self._read()[0]
        if ref.strip() and ref.strip() not in refs:
            raise not_found("NO_SOURCE", f"{ref!r} n'est pas branchée ; les bibliothèques : {', '.join(refs) or 'aucune'}")
        for r in [ref.strip()] if ref.strip() else refs:
            if is_folder(r):
                continue
            here = self._copy(r)
            self._refresh(here) if here.is_dir() else self._fetch(parse_source(r).where, here)
        return self.sources()

    # ------------------------------------------------------------------------------------------------------------------ catalogue

    def catalogue(self, id: str = "") -> builtins.list[LibrarySkill]:
        """Every skill: the instance's first in the order of their names, each once (the instance's winning over a pin, a pin over a
        library, the first library plugged over the others); with the id of an agent, those it has installed marked."""
        have = self.installed(id) if id else []
        return [f.view.model_copy(update={"installed": f.view.name in have}) for f in self._found().values()]

    def installable(self) -> set[str]:
        pins = self._read()[1]
        return set(self._own_skills()) | {p.name for p in pins if not p.own}

    def show(self, name: str) -> SkillDetail:
        found = self._need(name)
        folder = found.folder
        if found.view.state == "pulled" and found.pin is not None:
            folder = self._download(found.pin) or folder
        text = (folder / SKILL).read_text(errors="replace") if folder is not None and (folder / SKILL).is_file() else ""
        files = (
            sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and not _hidden(p.relative_to(folder)))
            if folder is not None
            else []
        )
        diff: builtins.list[str] = []
        if found.view.update and found.pin is not None:
            copy = self._copy(found.pin.source)
            diff = git.changes(copy, found.pin.version, git.revision(copy) or "", found.pin.path)
        return SkillDetail(skill=found.view, text=text, files=[f for f in files if f != SKILL][:FILES], diff=diff)

    # ------------------------------------------------------------------------------------------------------------------ pulled

    def pull(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """`names` pulled from the libraries that offer them, at the version their copy holds: downloaded, then pinned in `skills.toml`.
        One pulled already or the instance's own is left as it is; NOT_FOUND (NO_SKILL), before anything is written, for a name no
        library offers. Returns those pulled now."""
        self._director(caller)
        self._need_file()
        refs, pins = self._read()
        found = self._found()
        unknown = [n for n in names if n not in found]
        if unknown:
            raise not_found("NO_SKILL", self._unknown(unknown, found))
        fresh = [found[n] for n in dict.fromkeys(names) if found[n].view.state == "library"]
        if not fresh:
            return []
        added = []
        for f in fresh:
            copy = self._copy(f.view.source)
            version = git.revision(copy)
            if version is None:
                raise not_found("UPSTREAM", f"la copie de {f.view.source} ne dit pas sa version : « Vérifier » la refait")
            pin = Pin(f.view.name, f.view.source, f.view.path, version)
            if self._download(pin) is None:
                raise not_found("UPSTREAM", f"{f.view.name} ne se télécharge pas de {f.view.source} à {version[:SHORT]}")
            added.append(pin)
        self._write(refs, [*pins, *added])
        return [p.name for p in added]

    def upgrade(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """Skills pulled moved to their update: their pin to the version the library's copy holds, downloaded first. With no name, each
        that has one. REFUSED (NOT_PULLED) for a name not pulled; one with no update is left as it is. Returns those moved."""
        self._director(caller)
        refs, pins = self._read()
        found = self._found()
        stray = [n for n in names if n not in found or found[n].view.state != "pulled"]
        if stray:
            raise refused("NOT_PULLED", f"{', '.join(stray)} : pas un skill tiré ; seul un skill tiré se met à jour")
        targets = set(names) or {n for n, f in found.items() if f.view.state == "pulled" and f.view.update}
        moved: dict[str, Pin] = {}
        for p in pins:
            if p.own or p.name not in targets or not found[p.name].view.update:
                continue
            version = git.revision(self._copy(p.source)) or p.version
            new = replace(p, version=version)
            if self._download(new) is None:
                raise not_found("UPSTREAM", f"{p.name} ne se télécharge pas de {p.source} à {version[:SHORT]}")
            moved[p.name] = new
        self._write(refs, [moved.get(p.name, p) for p in pins])
        return sorted(moved)

    def drop(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """Skills out of the catalogue: one pulled loses its pin, one of the instance its folder in `skills/`. NOT_FOUND (NO_SKILL) for a
        name the catalogue does not hold; REFUSED (INSTALLED) while an agent installs one: nothing is done then."""
        self._director(caller)
        refs, pins = self._read()
        found = self._found()
        stray = [n for n in names if n not in found or found[n].view.state == "library"]
        if stray:
            raise not_found("NO_SKILL", f"{', '.join(stray)} : ni tiré, ni un skill de l'instance")
        used = [n for n in names if found[n].view.agents]
        if used:
            raise refused(
                "INSTALLED",
                "; ".join(f"{n} est installé sur {', '.join(found[n].view.agents)}" for n in used) + " : désinstallez-le d'abord",
            )
        for n in names:
            folder = found[n].folder
            if found[n].view.state == "own" and folder is not None:
                shutil.rmtree(folder)
        self._write(refs, [p for p in pins if p.name not in names])
        return list(dict.fromkeys(names))

    # ------------------------------------------------------------------------------------------------------------------ the instance's

    def own(self, name: str, caller: Caller) -> None:
        """A skill pulled made the instance's own: its files copied into `skills/<name>/`, to edit; its pin kept, `own = true`, to say
        where it came from. REFUSED (NOT_PULLED) for one not pulled, (EXISTS) when `skills/` holds that name already."""
        self._director(caller)
        refs, pins = self._read()
        found = self._found().get(name)
        if found is None or found.view.state != "pulled" or found.pin is None:
            raise refused("NOT_PULLED", f"{name} : pas un skill tiré ; seul un skill tiré se fait sien")
        assert self._own is not None
        target = self._own / name
        if target.exists():
            raise refused("EXISTS", f"{OWN}/{name} existe déjà dans le dépôt de l'instance")
        folder = self._download(found.pin)
        if folder is None:
            raise not_found("UPSTREAM", f"{name} ne se télécharge pas de {found.pin.source}")
        shutil.copytree(folder, target)
        self._write(refs, [replace(p, own=True) if p.name == name else p for p in pins])

    def write(self, name: str, description: str, caller: Caller) -> None:
        """A skill of the instance written from nothing: `skills/<name>/SKILL.md`, its head saying its name and description. INVALID for a
        name Claude Code would not take; REFUSED (EXISTS) for a name the catalogue holds."""
        self._director(caller)
        self._need_file()
        assert self._own is not None
        checked_skill(name)
        if name in self._found() or (self._own / name).exists():
            raise refused("EXISTS", f"{name} existe déjà dans le catalogue de l'instance : choisissez un autre nom")
        (self._own / name).mkdir(parents=True)
        (self._own / name / SKILL).write_text(new_skill(name, description))

    def edit(self, name: str, text: str, caller: Caller) -> None:
        """The `SKILL.md` of a skill of the instance written as the Director edited it. REFUSED (NOT_OWN) for one that is not the
        instance's (a pulled one is made its own first); INVALID when its head names another skill."""
        self._director(caller)
        found = self._found().get(name)
        if found is None or found.view.state != "own" or found.folder is None:
            raise refused("NOT_OWN", f"{name} n'est pas un skill de l'instance : faites-le sien d'abord")
        said = front_matter(text).get("name", name)
        if said != name:
            raise invalid("BAD_SKILL", f"la tête du SKILL.md nomme {said!r} : le nom d'un skill ne change pas ({name})")
        (found.folder / SKILL).write_text(text)

    # ------------------------------------------------------------------------------------------------------------------ installed

    def installed(self, id: str) -> builtins.list[str]:
        return skills_of(self._text(id))

    def install(self, id: str, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """`names` installed on the agent `id`: its file's `skills`, completed, the order kept; one a library offers and the instance has
        not pulled is pulled first. NOT_FOUND (NO_SKILL) naming those no library holds, before anything is written. Takes effect for the
        sessions born after: an assignment keeps its launch."""
        self._director(caller)
        self._text(id)
        found = self._found()
        unknown = [n for n in names if n not in found]
        if unknown:
            raise not_found("NO_SKILL", self._unknown(unknown, found))
        self.pull([n for n in names if found[n].view.state == "library"], caller)
        current = self.installed(id)
        return self._set(id, [*current, *[n for n in dict.fromkeys(names) if n not in current]])

    def uninstall(self, id: str, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        self._director(caller)
        current = self.installed(id)
        missing = [n for n in names if n not in current]
        if missing:
            raise not_found(
                "NOT_INSTALLED", f"{', '.join(missing)} n'est pas installé sur {id} ; installés : {', '.join(current) or 'aucun'}"
            )
        return self._set(id, [n for n in current if n not in names])

    # ------------------------------------------------------------------------------------------------------------------ a session

    def isolation(self, role: Agent, cwd: str) -> builtins.list[str]:
        """The arguments that keep a session of `role` to its own skills: no setting source (the repository's skills and settings are not
        read), a plugin of the skills installed on it, and what the repository's `CLAUDE.md` files say, given back as a file of the prompt.
        Read at every launch, so it writes a file only when its content is new (a plugin and a context file are named by their content);
        a skill pulled and not on this machine yet is downloaded, and left out when it cannot be."""
        args = ["--setting-sources", ""]
        if hooks := self._hooks():
            args += ["--settings", json.dumps({"hooks": hooks})]
        pins = self._read()[1]
        own = self._own_skills()
        pinned = {p.name: p for p in pins if not p.own}
        folders: dict[str, Path] = {}
        for n in dict.fromkeys(role.skills or ()):
            folder = own.get(n) or (self._download(pinned[n]) if n in pinned else None)
            if folder is not None:
                folders[n] = folder
        if folders:
            args += ["--plugin-dir", str(self._assemble(folders))]
        if text := context.gathered(Path(cwd or (self._agents.parent if self._agents else "."))):
            file = self._context / f"{hashlib.sha256(text.encode()).hexdigest()[:16]}.md"
            if not file.is_file():  # named by what it says: one that is there says it already (read at every launch, written once)
                self._context.mkdir(parents=True, exist_ok=True)
                building = file.with_suffix(".building")
                building.write_text(text)
                building.replace(file)
            args += ["--append-system-prompt-file", str(file)]
        return args

    # ------------------------------------------------------------------------------------------------------------------ internal

    def _hooks(self) -> dict[str, object]:
        """The `hooks` of the instance's Claude settings, and nothing else of that file; empty when it is absent, unreadable or has none."""
        if self._claude is None:
            return {}
        try:
            data = json.loads((self._claude / "settings.json").read_text())
        except OSError, ValueError:
            return {}
        hooks = data.get("hooks") if isinstance(data, dict) else None
        return hooks if isinstance(hooks, dict) else {}

    def _director(self, caller: Caller) -> None:
        if caller.kind != "director":
            raise refused("DIRECTOR", "seul le Directeur gère les skills de l'instance et en installe sur un agent (ADR 0066)")

    def _need_file(self) -> Path:
        if self._file is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où écrire les skills")
        return self._file

    def _read(self) -> tuple[builtins.list[str], builtins.list[Pin]]:
        return read_file(self._file.read_text()) if self._file is not None and self._file.is_file() else ([], [])

    def _write(self, refs: builtins.list[str], pins: builtins.list[Pin]) -> None:
        self._need_file().write_text(write_file(refs, pins))

    def _copy(self, ref: str) -> Path:
        return self._kept / slug(parse_source(ref))

    def _shown(self, ref: str) -> SkillSource:
        if is_folder(ref):
            return SkillSource(
                source=ref,
                skills=0,
                commit="",
                path=ref,
                problem=f"un dossier n'est plus une bibliothèque : ses skills vont dans {OWN}/ (ADR 0077)",
            )
        here = self._copy(ref)
        if not here.is_dir():
            return SkillSource(
                source=ref, skills=0, commit="", path=str(here), problem="pas encore copiée sur cette machine : « Vérifier » la copie"
            )
        root = here / parse_source(ref).folder
        commit = (git.revision(here) or "")[:SHORT]
        if not root.is_dir():
            return SkillSource(
                source=ref, skills=0, commit=commit, path=str(root), problem=f"{parse_source(ref).folder} n'est plus un dossier du dépôt"
            )
        return SkillSource(source=ref, skills=len(_scan(root)), commit=commit, path=str(root))

    def _unfit(self, source: Source, here: Path) -> DomainError | None:
        """Why the copy `here` just made of `source` is no library, None when it is one."""
        if source.branch and git.revision(here, f"origin/{source.branch}") != git.revision(here):
            return invalid(
                "BRANCH",
                f"{source.branch} n'est pas la branche par défaut de {source.where} : une bibliothèque suit celle-là seule ; "
                f"écrivez {source.ref}",
            )
        root = here / source.folder
        if not root.is_dir():
            return invalid("NO_SUCH_FOLDER", f"{source.folder} n'est pas un dossier de {source.where}")
        if not _scan(root):
            return invalid("EMPTY_SOURCE", f"{source.ref} ne contient aucun skill (aucun {SKILL}) : une bibliothèque vide est refusée")
        return None

    def _own_skills(self) -> dict[str, Path]:
        return _scan(self._own) if self._own is not None and self._own.is_dir() else {}

    def _holders(self) -> dict[str, builtins.list[str]]:
        """The agents that install each skill, read from their files."""
        held: dict[str, builtins.list[str]] = {}
        for f in sorted(self._agents.glob("*.toml")) if self._agents is not None and self._agents.is_dir() else []:
            try:
                names = skills_of(f.read_text())
            except ValueError:  # a file that does not read: its agent says so on its own page
                continue
            for n in names:
                held.setdefault(n, []).append(f.stem)
        return held

    def _found(self) -> dict[str, _Found]:
        """The catalogue, by name: the instance's skills, then the pinned ones, then what the libraries offer."""
        refs, pins = self._read()
        held = self._holders()
        found: dict[str, _Found] = {}
        made = {p.name: p for p in pins if p.own}
        for name, folder in self._own_skills().items():
            pin = made.get(name)
            view = LibrarySkill(
                name=name,
                description=_described(folder),
                source=f"{OWN}/",
                state="own",
                origin=f"{pin.source}@{pin.version[:SHORT]}" if pin else "",
                update=self._newer(pin) if pin else "",
                folder=_parent(folder.relative_to(self._own)) if self._own is not None else "",
                agents=held.get(name, []),
            )
            found[name] = _Found(view, folder, pin)
        for pin in pins:
            if pin.own or pin.name in found:
                continue
            kept = self._pulled / f"{pin.name}@{pin.version[:12]}"
            shown = kept if kept.is_dir() else self._at_head(pin)
            view = LibrarySkill(
                name=pin.name,
                description=_described(shown),
                source=pin.source,
                path=pin.path,
                folder=_parent(pin.path, parse_source(pin.source).folder),
                state="pulled",
                version=pin.version[:SHORT],
                update=self._newer(pin),
                agents=held.get(pin.name, []),
            )
            found[pin.name] = _Found(view, shown, pin)
        for ref in refs:
            if is_folder(ref) or not (root := (copy := self._copy(ref)) / parse_source(ref).folder).is_dir():
                continue
            for name, offered in _scan(root).items():
                if name in found:
                    continue
                rel = offered.relative_to(copy).as_posix()
                view = LibrarySkill(
                    name=name,
                    description=_described(offered),
                    source=ref,
                    path="" if rel == "." else rel,
                    folder=_parent(offered.relative_to(root)),
                    agents=held.get(name, []),
                )
                found[name] = _Found(view, offered, None)
        return dict(sorted(found.items(), key=lambda kv: (kv[1].view.state != "own", kv[0])))

    def _at_head(self, pin: Pin) -> Path | None:
        """The folder of a pinned skill in its library's copy, when it is not downloaded here yet: what its head says, to show."""
        here = self._copy(pin.source) / pin.path
        return here if here.is_dir() else None

    def _newer(self, pin: Pin) -> str:
        """The short id of the version the library's copy holds, when the pinned folder differs there; empty when it does not, or when
        the copy cannot say (an older commit is fetched to compare, once: the copy keeps it)."""
        copy = self._copy(pin.source)
        head = git.revision(copy)
        if head is None or head == pin.version:
            return ""
        now = git.revision(copy, f"{head}:{pin.path}")
        then = git.revision(copy, f"{pin.version}:{pin.path}")
        if then is None and git.fetch(copy, pin.version):
            then = git.revision(copy, f"{pin.version}:{pin.path}")
        return head[:SHORT] if now and then and now != then else ""

    def _download(self, pin: Pin) -> Path | None:
        """The folder of a pinned skill at its version in the runtime, downloaded when it is not there; None when it cannot be (no copy of
        its library, its commit gone)."""
        target = self._pulled / f"{pin.name}@{pin.version[:12]}"
        if target.is_dir():
            return target
        copy = self._copy(pin.source)
        try:
            if not copy.is_dir():
                self._fetch(parse_source(pin.source).where, copy)
            if not git.fetch(copy, pin.version):
                return None
            building = target.with_name(target.name + ".building")
            shutil.rmtree(building, ignore_errors=True)
            git.export(copy, pin.version, pin.path, building)
        except DomainError:
            return None
        building.rename(target)
        return target

    def _need(self, name: str) -> _Found:
        found = self._found()
        if name not in found:
            raise not_found("NO_SKILL", self._unknown([name], found))
        return found[name]

    def _unknown(self, names: builtins.list[str], known: dict[str, _Found]) -> str:
        return f"{', '.join(names)} : aucun skill de ce nom dans les bibliothèques de l'instance ; disponibles : " + (
            ", ".join(sorted(known)) or "aucun (branchez une bibliothèque : debussy skills source add)"
        )

    def _text(self, id: str) -> str:
        path = self._agents / f"{id}.toml" if self._agents is not None else None
        if path is None or not path.is_file():
            raise not_found("NO_FILE", f"{AGENTS}/{id}.toml n'existe pas : tirez d'abord le template de l'agent, ou écrivez son fichier")
        return path.read_text()

    def _set(self, id: str, names: builtins.list[str]) -> builtins.list[str]:
        text = self._text(id)
        assert self._agents is not None
        (self._agents / f"{id}.toml").write_text(set_skills(text, names))
        return names

    def _assemble(self, folders: dict[str, Path]) -> Path:
        """A plugin holding these skills alone, kept by what it holds (a session started later finds the same folder)."""
        digest = hashlib.sha256()
        for name, folder in sorted(folders.items()):
            for p in sorted(folder.rglob("*")):
                if p.is_file() and not _hidden(p.relative_to(folder)):
                    digest.update(f"{name}/{p.relative_to(folder).as_posix()}".encode() + p.read_bytes())
        target = self._plugins / digest.hexdigest()[:16]
        if not target.is_dir():
            building = target.with_suffix(".building")
            shutil.rmtree(building, ignore_errors=True)
            (building / ".claude-plugin").mkdir(parents=True)
            (building / ".claude-plugin" / "plugin.json").write_text(
                json.dumps({"name": PLUGIN, "version": "1.0.0", "description": "The skills installed on an agent"})
            )
            for name, folder in folders.items():
                shutil.copytree(folder, building / "skills" / name, ignore=shutil.ignore_patterns(*SKIPPED, ".*"))
            building.rename(target)
        return target
