"""installed: the skills an agent has, and the session that runs on them (ADR 0066, ADR 0116). An agent has the skills installed on it
(`skills = [...]` in its file, the Director's act) and no other: its session runs on those alone, never the skills of the repository it works
in. What the catalogue holds is the fonds' (`Upstream.skills`); this reads and writes the agent's file, and asks the fonds for the folders.

    Installed(agents, folder, gestures, upstream, read, denied)   over the instance's `agents/` folder (None: no instance), `Folder` (the one door that writes an
                                    agent's file), the gestures of the writes, the fonds, whose catalogue `upstream.skills` it asks, how an agent is read
                                    and the tools the instance denies
    .read(id)                       the skills an agent's file installs; NOT_FOUND (NO_FILE) for an agent with no file
    .install(id, names, caller)     skills installed on the agent: its file's `skills` completed, the order kept; one a library offers and the
                                    instance has not pulled is pulled first. NOT_FOUND (NO_SKILL) naming those no library holds, before anything is
                                    written. In the same write `Skill` joins the `allowed_tools` the file writes, unless the agent or the instance forbids it
    .uninstall(id, names, caller)   skills taken off an agent's file; NOT_FOUND (NOT_INSTALLED) for one it does not install
    .installs()                     each agent that has a file, with the skills it installs (none for a file that does not read), the draft's file before the instance's: what the fonds asks
    .uncallable(id)                 why each skill installed on the agent cannot be called by its sessions
    .isolation(role, cwd)           what keeps a session of `role` to its own skills (`Isolation`): the folder of each skill installed on it, each plugin at its pinned folder, and what the
                                    repository's `CLAUDE.md` files say, given back as text, written nowhere"""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Literal

from debussy.agent import context
from debussy.agent.folder import Folder
from debussy.agent.identity import AGENTS, Agent
from debussy.agent.identity import parse as parse_agent
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.draft import Gestures
from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.library import Upstream, skills_of


@dataclass(frozen=True)
class Isolation:
    """What keeps a session to its own skills: `folders`, each skill installed on the agent at its folder, and `context`, the text of
    the repository's instructions given back ('' for none); `missing`, the skills installed that have no folder (neither the
    instance's nor pinned, or pinned and gone), which the session goes without. `plugins`: the plugins installed on it, each at its pinned
    folder, passed whole."""

    folders: dict[str, str]
    plugins: dict[str, str] = field(default_factory=dict)
    context: str = ""
    missing: tuple[str, ...] = ()


class Installed:
    def __init__(
        self,
        agents: Path | None,
        folder: Folder,
        gestures: Gestures,
        upstream: Upstream,
        read: Callable[[str], Agent | None],
        denied: Sequence[str],
    ):
        """`read`: the agent a file declares (`Declarations.read`), INVALID when it does not read; `denied`: the tools the instance denies every
        agent."""
        self._agents, self._files, self._w, self._skills = agents, folder, gestures, upstream.skills
        self._read, self._denied = read, denied

    def read(self, id: str) -> list[str]:
        return skills_of(self._text(id))

    def install(self, id: str, names: list[str], caller: Caller) -> list[str]:
        self._skills.director(caller)
        self._text(id, drafted=True)
        library = self._skills.unpulled(names)
        with self._w.gesture(f"skill install {id}", caller):
            self._skills.pull(library, caller)
            return self._set(
                id,
                lambda current: [*current, *[n for n in dict.fromkeys(names) if n not in current]],
                lambda text: {"allowed_tools": tools} if (tools := _with_skill_tool(id, text, self._denied)) else {},
            )

    def uninstall(self, id: str, names: list[str], caller: Caller) -> list[str]:
        self._skills.director(caller)
        current = skills_of(self._text(id, drafted=True))
        missing = [n for n in names if n not in current]
        if missing:
            raise not_found(
                "NOT_INSTALLED", f"{', '.join(missing)} n'est pas installé sur {id} ; installés : {', '.join(current) or 'aucun'}"
            )
        with self._w.gesture(f"skill uninstall {id}", caller):
            return self._set(id, lambda held: [n for n in held if n not in names])

    def installs(self) -> dict[str, list[str]]:
        """Each agent that has a file, with the skills that file installs (none for a file that does not read): what the fonds asks of the
        agents, a port `build.py` gives it (a persona is played by an agent with a file, a skill is dropped when none installs it). A file the
        draft holds and the instance does not yet counts: it is the file the Director is writing. Read by `Folder`, a `stat` each."""
        if self._agents is None:
            return {}
        drafted = self._w.seen(self._agents)  # a read: no git, no draft made
        stems = (
            {*self._files.stems(), *(f.stem for f in drafted.glob("*.toml"))}
            if drafted != self._agents and drafted.is_dir()
            else self._files.stems()
        )
        found: dict[str, list[str]] = {}
        for id in sorted(stems):
            try:
                found[id] = self._files.read(id, _skills_written) or []
            except DomainError:
                found[id] = []
        return found

    def uncallable(self, id: str) -> dict[str, Literal["no_tool", "human_only"]]:
        """Why each skill installed on the agent `id` cannot be called by its sessions, by name (ADR 0066 §5, amended): `no_tool` when the
        agent's file of today leaves it no `Skill` tool (this instance's denied tools counted), which comes first; else `human_only` when
        the skill's `SKILL.md` reserves it to the human. A read of files alone, none downloaded: no session, no catalogue. A file that does
        not read, or a skill that does not, gives none."""
        try:
            agent = self._read(id)
        except DomainError:
            return {}
        if agent is None or not agent.skills:
            return {}
        if not agent.has_tool("Skill", self._denied):
            return dict.fromkeys(agent.skills, "no_tool")
        return dict.fromkeys(self._skills.locked(agent.skills), "human_only")

    def isolation(self, role: Agent, cwd: str) -> Isolation:
        """Read at every launch; a skill pulled and not on this machine yet is downloaded, and left out when it cannot be."""
        folders, plugins, missing = self._skills.folders(role.skills or ())
        text = context.gathered(Path(cwd or (self._agents.parent if self._agents else ".")))
        return Isolation(folders, plugins, text, tuple(missing))

    def _text(self, id: str, drafted: bool = False) -> str:
        path = self._w.at(self._agents) if drafted and self._agents is not None else self._agents
        path = path / f"{id}.toml" if path is not None else None
        if path is None or not path.is_file():
            raise not_found("NO_FILE", f"{AGENTS}/{id}.toml n'existe pas : tirez d'abord le template de l'agent, ou écrivez son fichier")
        return path.read_text()

    def _set(
        self,
        id: str,
        change: Callable[[list[str]], list[str]],
        also: Callable[[str], Mapping[str, Any]] | None = None,
    ) -> list[str]:
        """The skills of the agent `id` once `change` has made them of those its file installs when the write holds its lock: two installs lose none."""
        self._text(id, drafted=True)
        made: list[str] = []

        def skills(text: str) -> list[str]:
            made[:] = change(skills_of(text))
            return made

        with self._w.gesture(f"skill set {id}", DIRECTOR) as touched:
            self._files.write(id, {"skills": skills, **(also(self._text(id, drafted=True)) if also else {})})
            touched(f"{AGENTS}/{id}.toml")
        return made


def _skills_written(path: Path, text: str) -> list[str]:
    """The skills the file `path` installs, its key `skills` alone: the rest of the file may not read (that is its own matter), and
    the guard that refuses to drop an installed skill must still see it."""
    try:
        return skills_of(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_AGENT", f"{path} : {e}") from None


def _with_skill_tool(id: str, text: str, denied: Sequence[str]) -> list[str] | None:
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
