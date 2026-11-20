"""library: the skills an agent can have (ADR 0066). The instance plugs libraries in, sources of `SKILL.md` (a Git repository, or a folder),
written in its `skills.toml`; the catalogue is the skills they hold; an agent has those installed on it (`skills = [...]` in its file,
the Director's act) and no other: its session runs with an assembled plugin of them alone, never the skills of the repository it works in.

    Library(agents, runtime, claude=)  over the instance's `agents/` folder (None: no instance), the runtime, where Git sources are kept,
                                    and the instance's Claude folder, whose settings give the hooks a session runs
    .sources()                      the libraries plugged in, each with its skills' number (`SkillSource`)
    .add(ref, caller)               a library plugged in: the Director's; its skills read; refused when it holds none, or is plugged already
    .remove(ref, caller)            a library unplugged
    .update(ref, caller)            the Git libraries brought up to date (one, or each when `ref` is empty)
    .catalogue(id)                  each skill the libraries hold, by name, the first source to hold it winning (`LibrarySkill`), those of
                                    the agent `id` marked installed
    .show(name)                     a skill to read: its `SKILL.md`, its files (`SkillDetail`)
    .installed(id)                  the skills an agent's file installs
    .install(id, names, caller)     skills installed on an agent, written in its file (the Director's); refused, saying so, for a name
                                    the catalogue does not hold; `.uninstall(id, names, caller)` the same the other way
    .isolation(role, cwd)           Claude Code's arguments for a session of `role`: no setting source, the instance's hooks (`--settings`,
                                    nothing else of its settings), a plugin of its installed skills and the instructions of `cwd`'s
                                    repository given back"""

from __future__ import annotations

import builtins
import hashlib
import json
import shutil
from collections.abc import Callable
from pathlib import Path

from debussy import git
from debussy.agent import context
from debussy.agent.identity import AGENTS, Agent
from debussy.agent.skills import (
    FILE,
    SKILL,
    Source,
    checked_skill,
    front_matter,
    parse_source,
    read_sources,
    set_skills,
    skills_of,
    slug,
    write_sources,
)
from debussy.agent.views import LibrarySkill, SkillDetail, SkillSource
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused

PLUGIN = "debussy"  # the plugin's name: a skill is `debussy:<name>` for Claude Code
SKIPPED = {"node_modules"}  # and every hidden folder
DEPTH = 5
FILES = 100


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
        self._kept, self._plugins, self._context = (
            runtime / "skills" / "sources",
            runtime / "skills" / "plugins",
            runtime / "skills" / "context",
        )

    # ------------------------------------------------------------------------------------------------------------------ libraries

    def sources(self) -> builtins.list[SkillSource]:
        return [self._shown(parse_source(r)) for r in self._refs()]

    def add(self, ref: str, caller: Caller) -> SkillSource:
        """The library `ref` plugged in (written in `skills.toml`, not committed). Refused to a session, without an instance and for a library
        plugged already; INVALID for a library with no skill; NOT_FOUND for a folder or a repository that is not there."""
        self._director(caller)
        source = parse_source(ref)
        file = self._need_file()
        refs = self._refs()
        if source.ref in refs:
            raise refused("EXISTS", f"{source.ref} est déjà branchée : « update » la remet à jour")
        fresh = source.kind == "remote"
        here = self._at(source)
        if source.kind == "path" and not here.is_dir():
            raise not_found("NO_FOLDER", f"{here} n'est pas un dossier")
        if fresh:
            shutil.rmtree(here, ignore_errors=True)
            self._fetch(source.where, here)
        if not _scan(here):
            if fresh:
                shutil.rmtree(here, ignore_errors=True)
            raise invalid("EMPTY_SOURCE", f"{source.ref} ne contient aucun skill (aucun {SKILL}) : une source vide est refusée")
        file.write_text(write_sources([*refs, source.ref]))
        return self._shown(source)

    def remove(self, ref: str, caller: Caller) -> None:
        self._director(caller)
        file, refs = self._need_file(), self._refs()
        if ref.strip() not in refs:
            raise not_found("NO_SOURCE", f"{ref!r} n'est pas branchée ; les sources : {', '.join(refs) or 'aucune'}")
        source = parse_source(ref)
        if source.kind == "remote":
            shutil.rmtree(self._at(source), ignore_errors=True)
        file.write_text(write_sources([r for r in refs if r != source.ref]))

    def update(self, ref: str, caller: Caller) -> builtins.list[SkillSource]:
        self._director(caller)
        refs = self._refs()
        if ref.strip() and ref.strip() not in refs:
            raise not_found("NO_SOURCE", f"{ref!r} n'est pas branchée ; les sources : {', '.join(refs) or 'aucune'}")
        for r in [ref.strip()] if ref.strip() else refs:
            source = parse_source(r)
            if source.kind != "remote":
                continue
            here = self._at(source)
            self._refresh(here) if here.is_dir() else self._fetch(source.where, here)
        return self.sources()

    # ------------------------------------------------------------------------------------------------------------------ catalogue

    def catalogue(self, id: str = "") -> builtins.list[LibrarySkill]:
        """The catalogue; with the id of an agent, which of its skills that agent has installed."""
        have = self.installed(id) if id else []
        return [
            LibrarySkill(
                name=n,
                description=front_matter((f / SKILL).read_text(errors="replace")).get("description", ""),
                source=s,
                installed=n in have,
            )
            for n, (s, f) in sorted(self._skills().items())
        ]

    def show(self, name: str) -> SkillDetail:
        source, folder = self._need(name)
        text = (folder / SKILL).read_text(errors="replace")
        files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and not SKIPPED & set(p.parts))
        return SkillDetail(
            name=name,
            description=front_matter(text).get("description", ""),
            source=source,
            text=text,
            files=[f for f in files if f != SKILL][:FILES],
        )

    # ------------------------------------------------------------------------------------------------------------------ installed

    def installed(self, id: str) -> builtins.list[str]:
        return skills_of(self._text(id))

    def install(self, id: str, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        """`names` installed on the agent `id`: its file's `skills`, completed, the order kept. NOT_FOUND (NO_SKILL) naming those the
        catalogue does not hold, before anything is written. Takes effect for the sessions born after: an assignment keeps its launch."""
        self._director(caller)
        known = self._skills()
        unknown = [n for n in names if n not in known]
        if unknown:
            raise not_found("NO_SKILL", self._unknown(unknown, known))
        current = self.installed(id)
        return self._write(id, [*current, *[n for n in dict.fromkeys(names) if n not in current]])

    def uninstall(self, id: str, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        self._director(caller)
        current = self.installed(id)
        missing = [n for n in names if n not in current]
        if missing:
            raise not_found(
                "NOT_INSTALLED", f"{', '.join(missing)} n'est pas installé sur {id} ; installés : {', '.join(current) or 'aucun'}"
            )
        return self._write(id, [n for n in current if n not in names])

    # ------------------------------------------------------------------------------------------------------------------ a session

    def isolation(self, role: Agent, cwd: str) -> builtins.list[str]:
        """The arguments that keep a session of `role` to its own skills: no setting source (the repository's skills and settings are not
        read), a plugin of the skills installed on it, and what the repository's `CLAUDE.md` files say, given back as a file of the prompt.
        Read at every launch, so it writes a file only when its content is new (a plugin and a context file are named by their content)."""
        args = ["--setting-sources", ""]
        if hooks := self._hooks():
            args += ["--settings", json.dumps({"hooks": hooks})]
        known = self._skills()
        names = [n for n in dict.fromkeys(role.skills or ()) if n in known]
        if names:
            args += ["--plugin-dir", str(self._assemble({n: known[n][1] for n in names}))]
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
            raise refused("DIRECTOR", "seul le Directeur branche les bibliothèques de skills et en installe sur un agent (ADR 0066)")

    def _need_file(self) -> Path:
        if self._file is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où écrire les skills")
        return self._file

    def _refs(self) -> builtins.list[str]:
        return read_sources(self._file.read_text()) if self._file is not None and self._file.is_file() else []

    def _at(self, source: Source) -> Path:
        return Path(source.where).expanduser() if source.kind == "path" else self._kept / slug(source)

    def _shown(self, source: Source) -> SkillSource:
        here = self._at(source)
        return SkillSource(source=source.ref, kind=source.kind, skills=len(_scan(here)) if here.is_dir() else 0, path=str(here))

    def _skills(self) -> dict[str, tuple[str, Path]]:
        """The catalogue, by name: the source that holds the skill (the first plugged) and its folder."""
        found: dict[str, tuple[str, Path]] = {}
        for ref in self._refs():
            here = self._at(parse_source(ref))
            if here.is_dir():
                for name, folder in _scan(here).items():
                    found.setdefault(name, (ref, folder))
        return found

    def _need(self, name: str) -> tuple[str, Path]:
        known = self._skills()
        if name not in known:
            raise not_found("NO_SKILL", self._unknown([name], known))
        return known[name]

    def _unknown(self, names: builtins.list[str], known: dict[str, tuple[str, Path]]) -> str:
        return f"{', '.join(names)} : aucun skill de ce nom dans les bibliothèques de l'instance ; disponibles : " + (
            ", ".join(sorted(known)) or "aucun (branchez une source : debussy skills source add)"
        )

    def _text(self, id: str) -> str:
        path = self._agents / f"{id}.toml" if self._agents is not None else None
        if path is None or not path.is_file():
            raise not_found("NO_FILE", f"{AGENTS}/{id}.toml n'existe pas : tirez d'abord le template de l'agent, ou écrivez son fichier")
        return path.read_text()

    def _write(self, id: str, names: builtins.list[str]) -> builtins.list[str]:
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
