"""library: the skills an agent can have (ADR 0066, ADR 0077). The instance plugs libraries in (Git repositories, written in its
`library.toml`, each copied into the runtime) and pulls the skills it wants from them: a line of `library.toml` (committed) says a skill's
library, folder and version, and the runtime keeps it downloaded at that version, where no agent reads it. What comes from a repository
(Git, the copies, the lockfile, the versions) is the module library's (ADR 0088, ADR 0093); the library reads skills in what it hands back. A skill of the instance lives
in its `skills/` folder, committed: written there, or made its own from a pulled one. The catalogue is the instance's skills and those
pulled; an agent has those installed on it (`skills = [...]` in its file, the Director's act) and no other: its session runs on those
alone, never the skills of the repository it works in.

    Library(agents, runtime)        over the instance's `agents/` folder (None: no instance) and the runtime, where copies are kept
    .sources()                      the libraries plugged in, each with its funnel (offered, pulled, installed) and the version its copy is at (`SkillSource`)
    .add(ref, caller)               a library plugged in, a whole repository or one of its folders: the Director's; refused when it
                                    holds no skill, is plugged already, or names a folder off its default branch or not in it
    .remove(ref, caller)            a library unplugged, its lines with it; refused while an agent installs one of its skills pulled
    .update(ref, caller)            the copies of the libraries read again (one, or each when `ref` is empty): « Vérifier »
    .catalogue(id)                  every skill: the instance's, pulled, or offered by a library, with its state, version, update and
                                    agents (`LibrarySkill`), those of the agent `id` marked installed
    .installable()                  the names an agent may install: the instance's skills and those pulled
    .show(name)                     a skill to read: its `SKILL.md`, its files, what its update changes (`SkillDetail`)
    .pull(names, caller)            skills of the libraries pulled at the version their copy holds, downloaded, pinned: `pin` at the head
    .pin(pins, caller)              skills pinned at the version given (`{name: version}`, as a screen showed it): REFUSED (MOVED) when
                                    their copy holds another, every check before the one write, no source plugged
    .needs(names, requires)         each skill as the catalogue stands to it (`SkillNeed`): here, to pin (a plugged source offers it), to plug (an unsatisfied `[[requires]]` block) or unknown
    .upgrade(names, caller)         skills pulled moved to their update (each that has one when `names` is empty)
    .drop(names, caller)            skills pulled unpinned, skills of the instance deleted; refused while an agent installs one
    .own(name, caller)              a skill pulled made the instance's own: copied into `skills/`, followed no more
    .write(name, description, caller); .edit(name, text, caller)    a skill of the instance written from nothing; its `SKILL.md` edited
    .installed(id)                  the skills an agent's file installs
    .install(id, names, caller)     skills installed on an agent, written in its file (the Director's), a library's skill pulled first;
                                    refused, saying so, for a name no library holds; `.uninstall(id, names, caller)` the other way
    .isolation(role, cwd)           what keeps a session of `role` to its own skills (`Isolation`): the folder of each skill installed on
                                    it, and the file of the instructions of `cwd`'s repository, given back, and the skills with no folder (`missing`); how a harness has them is
                                    its adapter's (the plugin and the hooks of Claude Code's are `session/claude.py`)"""

from __future__ import annotations

import builtins
import hashlib
import shutil
import tomllib
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Any

from debussy.agent import avatars, context, personas, templates
from debussy.agent.folder import Folder
from debussy.agent.identity import AGENTS, Agent
from debussy.agent.identity import parse as parse_agent
from debussy.agent.skills import OWN, SKILL, checked_skill, front_matter, funnel, locked, new_skill, skills_of, unlocked
from debussy.agent.views import LibrarySkill, SkillDetail, SkillNeed, SkillSource
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import FILE, SHORT, Line, Upstream, is_folder, parse_source, walkable

SKIPPED = {"node_modules"}  # skipped when a library is scanned; a hidden folder is walked (but `.git`) and a visible path wins on a name
DEPTH = 5
FILES = 100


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
    for md in sorted(root.rglob(SKILL), key=lambda m: (any(x.startswith(".") for x in m.relative_to(root).parts), m)):
        rel = md.relative_to(root).parts
        if len(rel) > DEPTH or SKIPPED & set(rel) or not all(walkable(x) for x in rel[:-1]) or not md.is_file():
            continue
        name = front_matter(md.read_text(errors="replace")).get("name") or (md.parent.name if rel[:-1] else root.name)
        try:
            found.setdefault(checked_skill(name), md.parent)
        except DomainError:  # a name Claude Code would not take: not a skill of the catalogue
            continue
    return found


@dataclass(frozen=True)
class Isolation:
    """What keeps a session to its own skills, as files: `folders`, each skill installed on the agent at its folder, and `context`, the
    file of the repository's instructions given back ('' for none); `missing`, the skills installed that have no folder (neither the
    instance's nor pinned, or pinned and gone), which the session goes without."""

    folders: dict[str, str]
    context: str = ""
    missing: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Found:
    """A skill of the catalogue as read here: its view, the folder that holds it now (None: not on this machine) and its line."""

    view: LibrarySkill
    folder: Path | None
    pin: Line | None


class Library:
    def __init__(
        self,
        agents: Path | None,
        runtime: Path,
        *,
        fetch: Callable[[str, Path], None] | None = None,
        refresh: Callable[[Path], None] | None = None,
        upstream: Upstream | None = None,
    ):
        self._agents = agents
        self._files = Folder(agents, runtime)  # the one door that writes an agent's file
        self._own = agents.parent / OWN if agents is not None else None
        shared = upstream
        if shared is None:  # on its own, it still counts what a source offers of the other kinds
            shared = Upstream(agents.parent / FILE if agents is not None else None, runtime / "library", fetch=fetch, refresh=refresh)
            avatars.declared(shared)
            templates.declared(shared)
            personas.declared(shared)
        self._offers = shared.offers  # what a source offers, by kind
        self._up = shared.declare(
            "skill",
            check=checked_skill,
            only="seul le Directeur gère les skills de l'instance et en installe sur un agent (ADR 0066)",
            offered=_scan,
            looks_for=f"skill (aucun {SKILL})",
        )
        self._context = runtime / "skills" / "context"

    # ------------------------------------------------------------------------------------------------------------------ libraries

    def sources(self, called: Collection[str] | None = None) -> builtins.list[SkillSource]:
        """`called`: the skills' names that sessions called, as the catalogue says them; given, each library also says how many of its
        adopted skills were (`used`)."""
        lines = self._up.lines()
        held = self._holders()
        return [self._shown(r, lines, held, called) for r in self._up.refs()]

    def add(self, ref: str, caller: Caller) -> SkillSource:
        """The library `ref` plugged in (written in `library.toml`), a whole repository or one of its folders. Refused to a session, without
        an instance and for a library plugged already; INVALID for a folder of this machine (ADR 0077, D4), a branch other than the
        repository's default (BRANCH: its copy follows that one alone), a folder the repository does not hold (NO_SUCH_FOLDER) or a
        library with no skill; NOT_FOUND for a repository that does not answer."""
        self._director(caller)
        source = parse_source(ref)
        self._up.plug(source, caller)
        return self._shown(source.ref, self._up.lines(), self._holders())

    def remove(self, ref: str, caller: Caller) -> None:
        """The library `ref` unplugged: its lines go with it, and its copy. Refused while an agent installs one of the skills pulled from
        it; the skills made the instance's own stay."""
        holders = self._holders()
        self._up.unplug(ref, caller, lambda lines: [p.name for p in lines if holders.get(p.name)])

    def update(self, ref: str, caller: Caller) -> builtins.list[SkillSource]:
        """The copies of the libraries read again from their repositories (`ref`, or each when it is empty): what the updates are read
        against. A copy not made yet on this machine is made."""
        self._up.refresh(ref, caller)
        return self.sources()

    # ------------------------------------------------------------------------------------------------------------------ catalogue

    def catalogue(self, id: str = "") -> builtins.list[LibrarySkill]:
        """Every skill: the instance's first in the order of their names, each once (the instance's winning over a pin, a pin over a
        library, the first library plugged over the others); with the id of an agent, those it has installed marked."""
        have = self.installed(id) if id else []
        return [f.view.model_copy(update={"installed": f.view.name in have}) for f in self._found().values()]

    def installable(self) -> set[str]:
        pins = self._up.lines()
        return set(self._own_skills()) | {p.name for p in pins if not p.own}

    def show(self, name: str) -> SkillDetail:
        found = self._need(name)
        folder = found.folder
        if found.view.state == "pulled" and found.pin is not None:
            folder = self._up.at(found.pin) or folder
        text = (folder / SKILL).read_text(errors="replace") if folder is not None and (folder / SKILL).is_file() else ""
        files = (
            sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and not _hidden(p.relative_to(folder)))
            if folder is not None
            else []
        )
        diff: builtins.list[str] = []
        if found.view.update and found.pin is not None:
            diff = self._up.changes(found.pin)
        return SkillDetail(skill=found.view, text=text, files=[f for f in files if f != SKILL][:FILES], diff=diff)

    # ------------------------------------------------------------------------------------------------------------------ pulled

    def pull(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """`names` pulled from the libraries that offer them, at the version their copy holds: `pin` at its head. One pulled already or
        the instance's own is left as it is; NOT_FOUND (NO_SKILL), before anything is written, for a name no library offers. Returns
        those pulled now."""
        self._director(caller)
        found = self._found()
        unknown = [n for n in names if n not in found]
        if unknown:
            raise not_found("NO_SKILL", self._unknown(unknown, found))
        heads = {n: self._up.head(found[n].view.source) for n in dict.fromkeys(names) if found[n].view.state == "library"}
        if lost := [n for n, h in heads.items() if h is None]:
            raise not_found("UPSTREAM", f"la copie de {found[lost[0]].view.source} ne dit pas sa version : « Vérifier » la refait")
        return self.pin({n: h for n, h in heads.items() if h}, caller)

    def pin(self, pins: Mapping[str, str], caller: Caller) -> builtins.list[str]:
        """Each skill of `pins` (name: version) that a library offers pinned in `library.toml` at that version, which its copy must hold
        (REFUSED MOVED when it moved) and which downloads (NOT_FOUND UPSTREAM); one pulled already or the instance's own is left as it
        is; NOT_FOUND (NO_SKILL) for a name no library offers. Every check comes before the one write; no source is plugged. Returns
        those pinned now."""
        self._director(caller)
        self._up.writable()
        found = self._found()
        unknown = [n for n in pins if n not in found]
        if unknown:
            raise not_found("NO_SKILL", self._unknown(unknown, found))
        added = []
        for n, shown in pins.items():
            f = found[n]
            if f.view.state != "library":
                continue
            head = self._up.head(f.view.source)
            if head is None:
                raise not_found("UPSTREAM", f"la copie de {f.view.source} ne dit pas sa version : « Vérifier » la refait")
            if not head.startswith(shown):
                raise refused(
                    "MOVED",
                    f"{f.view.source} est passée de {shown[:SHORT]} à {head[:SHORT]} depuis l'écran : {n} n'est pas ce qui a été montré, rien n'est tiré",
                )
            line = Line(n, f.view.source, f.view.path, head)
            if self._up.at(line) is None:
                raise not_found("UPSTREAM", f"{n} ne se télécharge pas de {f.view.source} à {head[:SHORT]}")
            added.append(line)
        if added:
            self._up.record(*added)
        return [p.name for p in added]

    def needs(self, names: Iterable[str], requires: Sequence[Sequence[str]] = ()) -> builtins.list[SkillNeed]:
        """What the catalogue holds of each skill of `names`, by the rule a launch applies (`_folder_of`): `here` when it has a folder,
        `to_pin` when a plugged source offers it (with that source and the commit of its copy). Otherwise `to_plug` when a block of
        `requires` (an agent's `[[requires]]`: a block is satisfied when one of its sources is plugged, all must be) is not, with the
        sources of those blocks; `unknown` when every block is satisfied or there is none. It plugs nothing."""
        plugged = set(self._up.refs())
        to_plug = [s for block in requires if not plugged.intersection(block) for s in block]
        own, pinned = self._own_skills(), {p.name: p for p in self._up.lines() if not p.own}
        found = self._found()
        shown = []
        for n in dict.fromkeys(names):
            if self._folder_of(n, own, pinned) is not None:
                shown.append(SkillNeed(name=n, state="here"))
            elif n in found and found[n].view.state == "library":
                source = found[n].view.source
                shown.append(SkillNeed(name=n, state="to_pin", source=source, version=self._up.commit(source)))
            else:
                shown.append(SkillNeed(name=n, state="to_plug", sources=to_plug) if to_plug else SkillNeed(name=n, state="unknown"))
        return shown

    def locked(self, names: Iterable[str]) -> set[str]:
        """The skills of `names` whose `SKILL.md` reserves them to the human (`disable-model-invocation`), read where a session would
        receive them: the instance's folder, else the pin's kept folder, else its source's copy at that version. Nothing is downloaded;
        a skill with no file readable is not locked here."""
        own, pinned = self._own_skills(), {p.name: p for p in self._up.lines() if not p.own}
        found = set()
        for n in dict.fromkeys(names):
            if n in own:
                file = own[n] / SKILL
                data = file.read_bytes() if file.is_file() else None
            else:
                data = self._up.local(pinned[n], SKILL) if n in pinned else None
            if data is not None and locked(front_matter(data.decode("utf-8", "replace"))):
                found.add(n)
        return found

    def upgrade(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """Skills pulled moved to their update: their pin to the version the library's copy holds, downloaded first. With no name, each
        that has one. REFUSED (NOT_PULLED) for a name not pulled; one with no update is left as it is. Returns those moved."""
        self._director(caller)
        pins = self._up.lines()
        found = self._found()
        stray = [n for n in names if n not in found or found[n].view.state != "pulled"]
        if stray:
            raise refused("NOT_PULLED", f"{', '.join(stray)} : pas un skill tiré ; seul un skill tiré se met à jour")
        targets = set(names) or {n for n, f in found.items() if f.view.state == "pulled" and f.view.update}
        moved: dict[str, Line] = {}
        for p in pins:
            if p.own or p.name not in targets or not found[p.name].view.update:
                continue
            version = self._up.head(p.source) or p.version
            new = replace(p, version=version)
            if self._up.at(new) is None:
                raise not_found("UPSTREAM", f"{p.name} ne se télécharge pas de {p.source} à {version[:SHORT]}")
            moved[p.name] = new
        self._up.edit(lambda refs, now: (refs, [moved.get(p.name, p) for p in now]))
        return sorted(moved)

    def drop(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """Skills out of the catalogue: one pulled loses its pin, one of the instance its folder in `skills/`. NOT_FOUND (NO_SKILL) for a
        name the catalogue does not hold; REFUSED (INSTALLED) while an agent installs one: nothing is done then."""
        self._director(caller)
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
        self._up.edit(lambda refs, now: (refs, [p for p in now if p.name not in names]))
        return list(dict.fromkeys(names))

    # ------------------------------------------------------------------------------------------------------------------ the instance's

    def own(self, name: str, caller: Caller) -> None:
        """A skill pulled made the instance's own: its files copied into `skills/<name>/`, to edit; its pin kept, `own = true`, to say
        where it came from. REFUSED (NOT_PULLED) for one not pulled, (EXISTS) when `skills/` holds that name already."""
        self._director(caller)
        found = self._found().get(name)
        if found is None or found.view.state != "pulled" or found.pin is None:
            raise refused("NOT_PULLED", f"{name} : pas un skill tiré ; seul un skill tiré se fait sien")
        assert self._own is not None
        target = self._own / name
        if target.exists():
            raise refused("EXISTS", f"{OWN}/{name} existe déjà dans le dépôt de l'instance")
        folder = self._up.at(found.pin)
        if folder is None:
            raise not_found("UPSTREAM", f"{name} ne se télécharge pas de {found.pin.source}")
        shutil.copytree(folder, target)
        self._up.edit(lambda refs, now: (refs, [replace(p, own=True) if p.name == name else p for p in now]))

    def unlock(self, name: str, caller: Caller) -> None:
        """A skill made callable by the model: made the instance's own (`own`, unless it is already), then the `disable-model-invocation`
        line of its `SKILL.md` removed, the rest as it was. NOT_FOUND (NO_SKILL) for a name the catalogue lacks; the refusals of `own`."""
        self._director(caller)
        found = self._found().get(name)
        if found is None:
            raise not_found("NO_SKILL", f"{name} : ni tiré, ni un skill de l'instance")
        if found.view.state != "own":
            self.own(name, caller)
        assert self._own is not None
        file = self._own / name / SKILL
        file.write_text(unlocked(file.read_text()))

    def write(self, name: str, description: str, caller: Caller) -> None:
        """A skill of the instance written from nothing: `skills/<name>/SKILL.md`, its head saying its name and description. INVALID for a
        name Claude Code would not take; REFUSED (EXISTS) for a name the catalogue holds."""
        self._director(caller)
        self._up.writable()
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

    def install(self, id: str, names: builtins.list[str], caller: Caller, denied: Sequence[str] = ()) -> builtins.list[str]:
        """`names` installed on the agent `id`: its file's `skills`, completed, the order kept; one a library offers and the instance has
        not pulled is pulled first. NOT_FOUND (NO_SKILL) naming those no library holds, before anything is written. Takes effect for the
        sessions born after: an assignment keeps its launch. In the same write, `Skill` joins the `allowed_tools` the file writes (non-empty,
        with no `Skill` in it), unless the agent or `denied` (the instance's) forbids that tool: the skills are then installed, not callable."""
        self._director(caller)
        self._text(id)
        found = self._found()
        unknown = [n for n in names if n not in found]
        if unknown:
            raise not_found("NO_SKILL", self._unknown(unknown, found))
        self.pull([n for n in names if found[n].view.state == "library"], caller)
        return self._set(
            id,
            lambda current: [*current, *[n for n in dict.fromkeys(names) if n not in current]],
            lambda text: {"allowed_tools": tools} if (tools := _with_skill_tool(id, text, denied)) else {},
        )

    def uninstall(self, id: str, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        self._director(caller)
        current = self.installed(id)
        missing = [n for n in names if n not in current]
        if missing:
            raise not_found(
                "NOT_INSTALLED", f"{', '.join(missing)} n'est pas installé sur {id} ; installés : {', '.join(current) or 'aucun'}"
            )
        return self._set(id, lambda held: [n for n in held if n not in names])

    # ------------------------------------------------------------------------------------------------------------------ a session

    def isolation(self, role: Agent, cwd: str) -> Isolation:
        """What keeps a session of `role` to its own skills: the folder of each skill installed on it, and what the repository's `CLAUDE.md`
        files say, given back as a file of instructions. Read at every launch, so it writes a file only when its content is new (a context
        file is named by its content); a skill pulled and not on this machine yet is downloaded, and left out when it cannot be."""
        own = self._own_skills()
        pinned = {p.name: p for p in self._up.lines() if not p.own}
        folders: dict[str, str] = {}
        missing: builtins.list[str] = []
        for n in dict.fromkeys(role.skills or ()):
            if (folder := self._folder_of(n, own, pinned)) is not None:
                folders[n] = str(folder)
            else:
                missing.append(n)
        file = ""
        if text := context.gathered(Path(cwd or (self._agents.parent if self._agents else "."))):
            path = self._context / f"{hashlib.sha256(text.encode()).hexdigest()[:16]}.md"
            if not path.is_file():  # named by what it says: one that is there says it already (read at every launch, written once)
                self._context.mkdir(parents=True, exist_ok=True)
                building = path.with_suffix(".building")
                building.write_text(text)
                building.replace(path)
            file = str(path)
        return Isolation(folders, file, tuple(missing))

    # ------------------------------------------------------------------------------------------------------------------ internal

    def _folder_of(self, name: str, own: Mapping[str, Path], pinned: Mapping[str, Line]) -> Path | None:
        """The folder a skill is read from: the instance's, else its pin's, downloaded when it is not on this machine; None when it has
        none. The one rule of a launch, of the screen of a pull and of an agent's page."""
        return own.get(name) or (self._up.at(pinned[name]) if name in pinned else None)

    def _director(self, caller: Caller) -> None:
        self._up.director(caller)

    def _shown(self, ref: str, lines: builtins.list[Line], held: Collection[str], called: Collection[str] | None = None) -> SkillSource:
        pulled, adopted, used = funnel(ref, lines, held, called)

        def shown(available: int | None, commit: str, path: str, problem: str = "", offers: dict[str, int] | None = None) -> SkillSource:
            return SkillSource(
                source=ref,
                available=available,
                pulled=pulled,
                adopted=adopted,
                used=used,
                commit=commit,
                path=path,
                problem=problem,
                offers=offers or {},
            )

        if is_folder(ref):
            return shown(None, "", ref, f"un dossier n'est plus une bibliothèque : ses skills vont dans {OWN}/ (ADR 0077)")
        here = self._up.copy(ref)
        if not here.is_dir():
            return shown(None, "", str(here), "pas encore copiée sur cette machine : « Vérifier » la copie")
        commit = self._up.commit(ref)
        if (root := self._up.root(ref)) is None:
            return shown(None, commit, str(here / parse_source(ref).folder), f"{parse_source(ref).folder} n'est plus un dossier du dépôt")
        offers = self._offers(ref)
        return shown(offers.get("skill", 0), commit, str(root), offers=offers)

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
        pins = self._up.lines()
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
                update=self._up.moved(pin) if pin else "",
                folder=_parent(folder.relative_to(self._own)) if self._own is not None else "",
                agents=held.get(name, []),
            )
            found[name] = _Found(view, folder, pin)
        for pin in pins:
            if pin.own or pin.name in found:
                continue
            shown = self._up.shown(pin)
            view = LibrarySkill(
                name=pin.name,
                description=_described(shown),
                source=pin.source,
                path=pin.path,
                folder=_parent(pin.path, parse_source(pin.source).folder),
                state="pulled",
                version=pin.version[:SHORT],
                update=self._up.moved(pin),
                agents=held.get(pin.name, []),
            )
            found[pin.name] = _Found(view, shown, pin)
        for o in self._up.offered(first=True):
            if o.name in found:
                continue
            view = LibrarySkill(
                name=o.name,
                description=_described(o.file),
                source=o.source,
                path="" if o.path == "." else o.path,
                folder=_parent(o.path, parse_source(o.source).folder),
                agents=held.get(o.name, []),
            )
            found[o.name] = _Found(view, o.file, None)
        return dict(sorted(found.items(), key=lambda kv: (kv[1].view.state != "own", kv[0])))

    def _need(self, name: str) -> _Found:
        found = self._found()
        if name not in found:
            raise not_found("NO_SKILL", self._unknown([name], found))
        return found[name]

    def _unknown(self, names: builtins.list[str], known: dict[str, _Found]) -> str:
        return f"{', '.join(names)} : aucun skill de ce nom dans les bibliothèques de l'instance ; disponibles : " + (
            ", ".join(sorted(known)) or "aucun (branchez une bibliothèque : debussy library source add)"
        )

    def _text(self, id: str) -> str:
        path = self._agents / f"{id}.toml" if self._agents is not None else None
        if path is None or not path.is_file():
            raise not_found("NO_FILE", f"{AGENTS}/{id}.toml n'existe pas : tirez d'abord le template de l'agent, ou écrivez son fichier")
        return path.read_text()

    def _set(
        self,
        id: str,
        change: Callable[[builtins.list[str]], builtins.list[str]],
        also: Callable[[str], Mapping[str, Any]] | None = None,
    ) -> builtins.list[str]:
        """The skills of the agent `id` once `change` has made them of those its file installs when the write holds its lock: two installs lose none."""
        self._text(id)
        made: builtins.list[str] = []

        def skills(text: str) -> builtins.list[str]:
            made[:] = change(skills_of(text))
            return made

        self._files.write(id, {"skills": skills, **(also(self._text(id)) if also else {})})
        return made


def _with_skill_tool(id: str, text: str, denied: Sequence[str]) -> builtins.list[str] | None:
    """The `allowed_tools` of an agent's file with `Skill` added, or None when nothing is to change: none written or empty (every tool),
    a `Skill` there already (a pattern `Skill(x)` counts), or the tool forbidden by the agent or by `denied`."""
    try:
        agent = parse_agent(id, tomllib.loads(text), "")
    except tomllib.TOMLDecodeError, DomainError:
        return None
    if not agent.allowed_tools or agent.has_tool("Skill", denied):
        return None
    if not replace(agent, allowed_tools=None).has_tool("Skill", denied):
        return None
    return [*agent.allowed_tools, "Skill"]
