"""skills: the catalogue of the instance's skills (ADR 0066, ADR 0077, ADR 0116). The instance plugs libraries in (Git repositories, written in its
`library.toml`, each copied into the runtime) and pulls the skills it wants from them: a line of `library.toml` (committed) says a skill's
library, folder and version, and the runtime keeps it downloaded at that version, where no agent reads it. What comes from a repository
(Git, the copies, the lockfile, the versions) is the upstream's (ADR 0088, ADR 0093). A skill of the instance lives in its `skills/`
folder, committed: written there, or made its own from a pulled one. The catalogue is the instance's skills and those pulled. Which agent
installs which skill is not known here: `build.py` gives the port `holders` (a skill's name to the agents that install it), and the fonds
names no agent.

    Upstream.skills                 the catalogue (`Skills`), over the upstream and the port `holders`
    .sources(called)                the libraries plugged in, each with its funnel (offered, pulled, installed) and the version its copy is at (`SkillSource`)
    .add(ref, caller)               a library plugged in, a whole repository or one of its folders: the Director's; refused when it
                                    holds no skill, is plugged already, or names a folder off its default branch or not in it
    .remove(ref, caller)            a library unplugged, its lines with it; refused while an agent installs one of its skills pulled
    .update(ref, caller)            the copies of the libraries read again (one, or each when `ref` is empty): « Vérifier »
    .catalogue(id)                  every skill: the instance's, pulled, or offered by a library, with its state, version, update and
                                    agents (`LibrarySkill`), those of the agent `id` marked installed
    .show(name)                     a skill to read: its `SKILL.md`, its files, what its update changes (`SkillDetail`)
    .pull(names, caller)            skills of the libraries pulled at the version their copy holds, downloaded, pinned: `pin` at the head
    .upgrade(names, caller)         skills pulled moved to their update (each that has one when `names` is empty)
    .drop(names, caller)            skills pulled unpinned, skills of the instance deleted; refused while an agent installs one
    .pin_plugin(source, folder, caller)    a folder of a plugged source pinned whole as a plugin (card 427): the Director names it; refused
                                    (NO_PLUGIN) when it holds no `.claude-plugin/plugin.json`; its name is the manifest's
    .own(name, caller); .unlock(name, caller)    a skill pulled made the instance's own: copied into `skills/`, followed no more; made callable by the model
    .write(name, description, caller); .edit(name, text, caller)    a skill of the instance written from nothing; its `SKILL.md` edited

What an agent asks of it, to install a skill, to pull a template and to launch a session:

    .director(caller)               REFUSED (DIRECTOR) unless the Director
    .unpulled(names)                the names a library offers and the instance has not pulled; NOT_FOUND (NO_SKILL) for a name the catalogue lacks
    .installable()                  the names of the skills the instance owns or has pulled
    .needs(names, requires)         how each skill stands (`SkillNeed`): here, to pin, to plug or unknown
    .pin(pins, caller)              the skills of `pins` (name: version shown) pinned, each checked before the one write
    .locked(names)                  those whose `SKILL.md` reserves them to the human
    .folders(names)                 the folder of each skill that has one, of each plugin pinned (card 427), and the names that have none"""

from __future__ import annotations

import builtins
import shutil
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import plugin
from debussy.library.model import SHORT, Line, is_folder, parse_source, walkable
from debussy.library.skill import (
    OWN,
    SKILL,
    LibrarySkill,
    SkillDetail,
    SkillNeed,
    SkillSource,
    checked_skill,
    front_matter,
    funnel,
    new_skill,
    unlocked,
)
from debussy.library.skill import locked as reserves

if TYPE_CHECKING:
    from debussy.library.service import Declared, Upstream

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
class _Found:
    """A skill of the catalogue as read here: its view, the folder that holds it now (None: not on this machine) and its line."""

    view: LibrarySkill
    folder: Path | None
    pin: Line | None


class Skills:
    def __init__(
        self,
        upstream: Upstream,
        *,
        holders: Callable[[], Mapping[str, Sequence[str]]] = lambda: {},
        called: Callable[[], Collection[str]] = lambda: (),
    ):
        self._shared = upstream  # what a source offers, by kind: `offers`
        self._w = upstream.gestures  # where the verbs write (ADR 0063, D3), and the gesture each is
        self._own = upstream.file.parent / OWN if upstream.file is not None else None
        self._held = holders  # the agents that install each skill: what `build.py` gives of the agents
        self._called = called  # the skills' names that sessions called, as the catalogue says them: what `build.py` gives of the sessions
        self._up = upstream.declare(
            "skill",
            check=checked_skill,
            only="seul le Directeur gère les skills de l'instance et en installe sur un agent (ADR 0066)",
            offered=_scan,
            looks_for=f"skill (aucun {SKILL})",
        )
        self._pl = upstream.declare(
            "plugin", check=checked_skill, only="seul le Directeur épingle un plugin (ADR 0093)"
        )  # offers nothing: a folder is named

    # ------------------------------------------------------------------------------------------------------------------ libraries

    def sources(self, used: bool = False) -> builtins.list[SkillSource]:
        """`used`: each library also says how many of its adopted skills a session called (`used`), read from the port `called`, which reads
        the streams of the whole instance's runs the first time: asked once a page, never polled."""
        lines = self._lines()
        held = self._holders()
        called = self._called() if used else None
        return [self._shown(r, lines, held, called) for r in self._up.refs()]

    def add(self, ref: str, caller: Caller) -> SkillSource:
        """The library `ref` plugged in (written in `library.toml`), a whole repository or one of its folders. Refused to a session, without
        an instance and for a library plugged already; INVALID for a folder of this machine (ADR 0077, D4), a branch other than the
        repository's default (BRANCH: its copy follows that one alone), a folder the repository does not hold (NO_SUCH_FOLDER) or a
        library with no skill; NOT_FOUND for a repository that does not answer."""
        self.director(caller)
        source = parse_source(ref)
        self._up.plug(source, caller)
        return self._shown(source.ref, self._lines(), self._holders())

    def remove(self, ref: str, caller: Caller) -> None:
        """The library `ref` unplugged: its lines go with it, and its copy. Refused while an agent installs one of the skills pulled from
        it, the plugins pinned from it too; the skills made the instance's own stay."""
        holders = self._holders()
        ref = ref.strip()
        plugins = [p for p in self._pl.lines() if p.source == ref]
        self._up.unplug(ref, caller, lambda lines: [p.name for p in [*lines, *plugins] if holders.get(p.name)])
        if plugins:
            self._pl.edit(lambda refs, now: (refs, [p for p in now if p.source != ref]))

    def update(self, ref: str, caller: Caller) -> builtins.list[SkillSource]:
        """The copies of the libraries read again from their repositories (`ref`, or each when it is empty): what the updates are read
        against. A copy not made yet on this machine is made."""
        self._up.refresh(ref, caller)
        return self.sources()

    # ------------------------------------------------------------------------------------------------------------------ catalogue

    def catalogue(self, id: str = "") -> builtins.list[LibrarySkill]:
        """Every skill: the instance's first in the order of their names, each once (the instance's winning over a pin, a pin over a
        library, the first library plugged over the others); with the id of an agent, those it has installed marked."""
        held = self._holders()
        have = {n for n, ids in held.items() if id in ids} if id else set()
        return [f.view.model_copy(update={"installed": f.view.name in have}) for f in self._found().values()]

    def director(self, caller: Caller) -> None:
        """REFUSED (DIRECTOR) unless `caller` is the Director: the one rule of the catalogue's writes, and of an agent's installs."""
        self._up.director(caller)

    def unpulled(self, names: Iterable[str]) -> builtins.list[str]:
        """Those of `names` that a library offers and the instance has not pulled. NOT_FOUND (NO_SKILL) for a name the catalogue lacks,
        before anything is written."""
        found = self._found()
        unknown = [n for n in names if n not in found]
        if unknown:
            raise not_found("NO_SKILL", self._unknown(unknown, found))
        return [n for n in names if found[n].view.state == "library"]

    def folders(self, names: Iterable[str]) -> tuple[dict[str, str], dict[str, str], builtins.list[str]]:
        """The folder each skill of `names` is read from (the instance's, else its pin's, downloaded when it is not on this machine), the
        folder of each plugin of `names` (its pin's, whole, downloaded likewise), and the names that have none: neither the instance's nor
        pinned, or pinned and gone. The rule of a launch."""
        own = self._own_skills()
        pinned = {p.name: p for p in self._up.lines() if not p.own}
        plugins = {p.name: p for p in self._pl.lines()}
        folders: dict[str, str] = {}
        wholes: dict[str, str] = {}
        missing: builtins.list[str] = []
        for n in dict.fromkeys(names):
            if n in plugins and n not in own and n not in pinned:
                folder = self._pl.at(plugins[n])
                if (
                    folder is not None and (folder / plugin.MANIFEST).is_file()
                ):  # a version without its manifest is gone, as a missing skill
                    wholes[n] = str(folder)
                else:
                    missing.append(n)
            elif (folder := self._folder_of(n, own, pinned)) is not None:
                folders[n] = str(folder)
            else:
                missing.append(n)
        return folders, wholes, missing

    def installable(self) -> set[str]:
        """The names of the skills the instance owns or has pulled: those an agent may install."""
        return set(self._own_skills()) | {p.name for p in self._lines() if not p.own}

    def show(self, name: str) -> SkillDetail:
        found = self._need(name)
        folder = found.folder
        decl = self._handle(found)
        if found.view.state == "pulled" and found.pin is not None:
            folder = decl.at(found.pin) or folder
        main = (
            plugin.MANIFEST if found.view.form == "plugin" else SKILL
        )  # what is read first: the manifest of a plugin, the `SKILL.md` of a skill
        text = (folder / main).read_text(errors="replace") if folder is not None and (folder / main).is_file() else ""
        files = (
            sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and not _hidden(p.relative_to(folder)))
            if folder is not None
            else []
        )
        diff: builtins.list[str] = []
        if found.view.update and found.pin is not None:
            diff = decl.changes(found.pin)
        return SkillDetail(skill=found.view, text=text, files=[f for f in files if f not in (SKILL, main)][:FILES], diff=diff)

    # ------------------------------------------------------------------------------------------------------------------ pulled

    def pull(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """`names` pulled from the libraries that offer them, at the version their copy holds: `pin` at its head. One pulled already or
        the instance's own is left as it is; NOT_FOUND (NO_SKILL), before anything is written, for a name no library offers. Returns
        those pulled now."""
        self.director(caller)
        found = self._found()
        unknown = [n for n in names if n not in found]
        if unknown:
            raise not_found("NO_SKILL", self._unknown(unknown, found))
        heads = {n: self._up.head(found[n].view.source) for n in dict.fromkeys(names) if found[n].view.state == "library"}
        if lost := [n for n, h in heads.items() if h is None]:
            raise not_found("UPSTREAM", f"la copie de {found[lost[0]].view.source} ne dit pas sa version : « Vérifier » la refait")
        with self._w.gesture(f"skill pull {', '.join(dict.fromkeys(names))}", caller):
            return self.pin({n: h for n, h in heads.items() if h}, caller)

    def pin(self, pins: Mapping[str, str], caller: Caller) -> builtins.list[str]:
        """Each skill of `pins` (name: version) that a library offers pinned in `library.toml` at that version, which its copy must hold
        (REFUSED MOVED when it moved) and which downloads (NOT_FOUND UPSTREAM); one pulled already or the instance's own is left as it
        is; NOT_FOUND (NO_SKILL) for a name no library offers. Every check comes before the one write; no source is plugged. Returns
        those pinned now."""
        self.director(caller)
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
        plugins = {p.name for p in self._pl.lines()}
        found = self._found()
        shown = []
        for n in dict.fromkeys(names):
            if self._folder_of(n, own, pinned) is not None or n in plugins:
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
            if data is not None and reserves(front_matter(data.decode("utf-8", "replace"))):
                found.add(n)
        return found

    def upgrade(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """Skills pulled moved to their update: their pin to the version the library's copy holds, downloaded first; a plugin's manifest is read
        again there, and its name must not change (REFUSED RENAMED). With no name, each that has one. REFUSED (NOT_PULLED) for a name not pulled; one with no update is left as it is. Returns those moved."""
        self.director(caller)
        found = self._found()
        stray = [n for n in names if n not in found or found[n].view.state != "pulled"]
        if stray:
            raise refused("NOT_PULLED", f"{', '.join(stray)} : pas un skill tiré ; seul un skill tiré se met à jour")
        targets = set(names) or {n for n, f in found.items() if f.view.state == "pulled" and f.view.update}
        moved: dict[str, tuple[Declared, Line]] = {}
        for decl in (self._up, self._pl):
            for p in decl.lines():
                if p.own or p.name not in targets or not found[p.name].view.update:
                    continue
                version = decl.head(p.source) or p.version
                new = replace(p, version=version)
                if (folder := decl.at(new)) is None:
                    raise not_found("UPSTREAM", f"{p.name} ne se télécharge pas de {p.source} à {version[:SHORT]}")
                if decl is self._pl:
                    self._same_plugin(p.name, folder)
                moved[p.name] = (decl, new)
        with self._w.gesture(f"skill upgrade {', '.join(sorted(moved))}", caller):
            self._up.edit(
                lambda refs, now: (refs, [moved[p.name][1] if p.name in moved and moved[p.name][0] is self._up else p for p in now])
            )
            if any(d is self._pl for d, _ in moved.values()):
                self._pl.edit(lambda refs, now: (refs, [moved[p.name][1] if p.name in moved else p for p in now]))
        return sorted(moved)

    def drop(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """Skills out of the catalogue: one pulled loses its pin, one of the instance its folder in `skills/`. NOT_FOUND (NO_SKILL) for a
        name the catalogue does not hold; REFUSED (INSTALLED) while an agent installs one: nothing is done then."""
        self.director(caller)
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
        with self._w.gesture(f"skill drop {', '.join(dict.fromkeys(names))}", caller) as touched:
            for n in names:
                folder = found[n].folder
                if found[n].view.state == "own" and folder is not None:
                    shutil.rmtree(self._w.at(folder))
                    touched(f"{OWN}/{n}")
            self._up.edit(lambda refs, now: (refs, [p for p in now if p.name not in names]))
            if any(found[n].view.form == "plugin" for n in names):
                self._pl.edit(lambda refs, now: (refs, [p for p in now if p.name not in names]))
        return list(dict.fromkeys(names))

    def plugins(self, names: Iterable[str]) -> builtins.list[str]:
        """Those of `names` that are pinned plugins, in order. Reads `library.toml` alone."""
        held = {p.name for p in self._pl.lines()}
        return [n for n in dict.fromkeys(names) if n in held]

    def pin_plugin(self, source: str, folder: str, caller: Caller) -> LibrarySkill:
        """The folder `folder` of the plugged source `source` pinned whole as a plugin, at the commit its copy holds, downloaded. The Director
        names the folder: nothing is guessed between two plugins of one name. Its name is its manifest's. NOT_FOUND (NO_SOURCE) for a source
        not plugged; INVALID (NO_PLUGIN) for a folder without `.claude-plugin/plugin.json`, (BAD_PLUGIN) for a manifest that does not read or names
        `debussy`; REFUSED (EXISTS) for a name the instance owns or has pulled. One write."""
        self.director(caller)
        self._pl.writable()
        ref = parse_source(source).ref
        if ref not in self._up.refs():
            raise not_found("NO_SOURCE", f"{ref!r} n'est pas branchée ; les bibliothèques : {', '.join(self._up.refs()) or 'aucune'}")
        parts = [x for x in [*parse_source(ref).folder.split("/"), *folder.strip().strip("/").split("/")] if x not in ("", ".")]
        if not all(walkable(x) for x in parts):
            raise invalid("BAD_SOURCE", f"{folder!r} : un dossier se nomme a/b, sans « .. » ni « .git »")
        path = "/".join(parts)
        shown = f"{folder.strip().strip('/') or '.'}/{plugin.MANIFEST}".removeprefix("./")
        head = self._up.head(ref)
        if head is None:
            raise not_found("UPSTREAM", f"la copie de {ref} ne dit pas sa version : « Vérifier » la refait")
        data = self._pl.local(Line("plugin", ref, path, head), plugin.MANIFEST)
        if data is None:
            raise invalid("NO_PLUGIN", f"{shown} manque dans {ref} : un plugin est un dossier qui a ce fichier, nommez le bon dossier")
        name = plugin.manifest(data.decode("utf-8", "replace"))
        held = self._found().get(name)
        if held is not None and held.view.state != "library":  # a skill a source merely offers under that name gives way to the plugin
            raise refused("EXISTS", f"{name} existe déjà dans le catalogue de l'instance : retirez-le d'abord (debussy skills drop)")
        line = Line(name, ref, path, head)
        if self._pl.at(line) is None:
            raise not_found("UPSTREAM", f"{name} ne se télécharge pas de {ref} à {head[:SHORT]}")
        with self._w.gesture(f"skill plugin {name}", caller):
            self._pl.record(line)
        return self._found()[name].view

    # ------------------------------------------------------------------------------------------------------------------ the instance's

    def own(self, name: str, caller: Caller) -> None:
        """A skill pulled made the instance's own: its files copied into `skills/<name>/`, to edit; its pin kept, `own = true`, to say
        where it came from. REFUSED (NOT_PULLED) for one not pulled, (EXISTS) when `skills/` holds that name already."""
        self.director(caller)
        found = self._found().get(name)
        self._not_plugin(found)
        if found is None or found.view.state != "pulled" or found.pin is None:
            raise refused("NOT_PULLED", f"{name} : pas un skill tiré ; seul un skill tiré se fait sien")
        assert self._own is not None
        target = self._w.at(self._own) / name
        if target.exists():
            raise refused("EXISTS", f"{OWN}/{name} existe déjà dans le dépôt de l'instance")
        folder = self._up.at(found.pin)
        if folder is None:
            raise not_found("UPSTREAM", f"{name} ne se télécharge pas de {found.pin.source}")
        with self._w.gesture(f"skill own {name}", caller) as touched:
            shutil.copytree(folder, target)
            touched(f"{OWN}/{name}")
            self._up.edit(lambda refs, now: (refs, [replace(p, own=True) if p.name == name else p for p in now]))

    def unlock(self, name: str, caller: Caller) -> None:
        """A skill made callable by the model: made the instance's own (`own`, unless it is already), then the `disable-model-invocation`
        line of its `SKILL.md` removed, the rest as it was. NOT_FOUND (NO_SKILL) for a name the catalogue lacks; the refusals of `own`."""
        self.director(caller)
        found = self._found().get(name)
        if found is None:
            raise not_found("NO_SKILL", f"{name} : ni tiré, ni un skill de l'instance")
        self._not_plugin(found)
        if found.view.state != "own":
            self.own(name, caller)
        assert self._own is not None
        file = self._w.at(self._own) / name / SKILL
        with self._w.gesture(f"skill unlock {name}", caller) as touched:
            file.write_text(unlocked(file.read_text()))
            touched(f"{OWN}/{name}/{SKILL}")

    def write(self, name: str, description: str, caller: Caller) -> None:
        """A skill of the instance written from nothing: `skills/<name>/SKILL.md`, its head saying its name and description. INVALID for a
        name Claude Code would not take; REFUSED (EXISTS) for a name the catalogue holds."""
        self.director(caller)
        self._up.writable()
        assert self._own is not None
        checked_skill(name)
        if name in self._found() or (self._own / name).exists():
            raise refused("EXISTS", f"{name} existe déjà dans le catalogue de l'instance : choisissez un autre nom")
        here = self._w.at(self._own) / name
        with self._w.gesture(f"skill write {name}", caller) as touched:
            here.mkdir(parents=True)
            (here / SKILL).write_text(new_skill(name, description))
            touched(f"{OWN}/{name}/{SKILL}")

    def edit(self, name: str, text: str, caller: Caller) -> None:
        """The `SKILL.md` of a skill of the instance written as the Director edited it. REFUSED (NOT_OWN) for one that is not the
        instance's (a pulled one is made its own first); INVALID when its head names another skill."""
        self.director(caller)
        found = self._found().get(name)
        self._not_plugin(found)
        if found is None or found.view.state != "own" or found.folder is None:
            raise refused("NOT_OWN", f"{name} n'est pas un skill de l'instance : faites-le sien d'abord")
        said = front_matter(text).get("name", name)
        if said != name:
            raise invalid("BAD_SKILL", f"la tête du SKILL.md nomme {said!r} : le nom d'un skill ne change pas ({name})")
        with self._w.gesture(f"skill edit {name}", caller) as touched:
            (self._w.at(found.folder) / SKILL).write_text(text)
            touched(f"{OWN}/{name}/{SKILL}")

    # ------------------------------------------------------------------------------------------------------------------ internal

    def _folder_of(self, name: str, own: Mapping[str, Path], pinned: Mapping[str, Line]) -> Path | None:
        """The folder a skill is read from: the instance's, else its pin's, downloaded when it is not on this machine; None when it has
        none. The one rule of a launch, of the screen of a pull and of an agent's page."""
        return own.get(name) or (self._up.at(pinned[name]) if name in pinned else None)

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
        offers = self._shared.offers(ref)
        return shown(offers.get("skill", 0), commit, str(root), offers=offers)

    def _lines(self) -> builtins.list[Line]:
        """The lines of both kinds: the skills pulled and the plugins pinned."""
        return [*self._up.lines(), *self._pl.lines()]

    def _handle(self, found: _Found) -> Declared:
        """The kind a catalogue entry is written under."""
        return self._pl if found.view.form == "plugin" else self._up

    def _not_plugin(self, found: _Found | None) -> None:
        if found is not None and found.view.form == "plugin":
            raise refused(
                "PLUGIN", f"{found.view.name} est un plugin : un plugin se lit tel que son auteur l'écrit, il ne se fait pas sien"
            )

    def _same_plugin(self, name: str, folder: Path) -> None:
        """REFUSED (RENAMED) when the manifest at a plugin's new version names it otherwise: a name is what agents install."""
        file = folder / plugin.MANIFEST
        said = plugin.manifest(file.read_text(errors="replace")) if file.is_file() else None
        if said != name:
            raise refused(
                "RENAMED",
                f"{name} : à la nouvelle version, {plugin.MANIFEST} "
                + (f"nomme {said!r}" if said else "manque")
                + " : rien n'est mis à jour",
            )

    def _own_skills(self) -> dict[str, Path]:
        return _scan(self._own) if self._own is not None and self._own.is_dir() else {}

    def _holders(self) -> dict[str, builtins.list[str]]:
        """The agents that install each skill, as the port says them."""
        return {n: list(ids) for n, ids in self._held().items()}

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
        for pin in self._pl.lines():
            if pin.name in found:
                continue
            shown = self._pl.shown(pin)
            head = (shown / plugin.MANIFEST) if shown is not None else None
            view = LibrarySkill(
                name=pin.name,
                description=plugin.description(head.read_text(errors="replace")) if head is not None and head.is_file() else "",
                source=pin.source,
                path=pin.path,
                folder=_parent(pin.path + "/x", parse_source(pin.source).folder),
                state="pulled",
                version=pin.version[:SHORT],
                update=self._pl.moved(pin),
                agents=held.get(pin.name, []),
                form="plugin",
                brings=plugin.brings(shown) if shown is not None else {},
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
