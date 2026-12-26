"""launches: `Launches`, what a session of an agent is launched with, worked out from the files of now: the agent, its kit (ADR 0066), the
documents it is told of (ADR 0068) and the terms Session reads at each launch (ADR 0042). Private to the brick.

    Launches(agents, home, store, lock, declarations, harnesses, reading, skills, mcp, hooks, denied=, reads=, guidance=, paused=, isolated=)
    .role(birth)                  the agent a birth gives, as the instance declares it, the tuning its owner asked laid over it
    .kit(role, birth)             the kit that birth gives its assignment
    .documents(role)              what its first message says of the documents kept, by it and by the others
    .terms(a, current, root)      what the sessions of an assignment are told at each launch (`LaunchTerms`), worked out from the agent it keeps

It reads files, asks the bricks above and has a skill that is not on this machine yet downloaded: always with the ledger's lock released, so a
birth asks for its `role`, its `kit` and its `documents` before it opens its transaction."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from debussy.agent import identity
from debussy.agent.connectors import Connectors
from debussy.agent.declarations import Declarations
from debussy.agent.harnesses import Harnesses
from debussy.agent.hooks import Hooks
from debussy.agent.identity import Agent
from debussy.agent.installed import Installed
from debussy.agent.model import Listed
from debussy.agent.reading import Reading
from debussy.agent.store import AssignmentStore
from debussy.agent.views import Birth
from debussy.documents import edits
from debussy.kernel.errors import invalid
from debussy.library import Persona
from debussy.session import Kit, LaunchTerms, McpServer, SessionView


class Launches:
    def __init__(
        self,
        agents: Path | None,
        home: Path,
        store: AssignmentStore,
        lock: Any,
        declarations: Declarations,
        harnesses: Harnesses,
        reading: Reading,
        skills: Installed,
        mcp: Connectors,
        hooks: Hooks,
        *,
        denied: Sequence[str],
        reads: Sequence[str],
        guidance: Callable[[str, str], str],
        paused: Callable[[str], bool],
        isolated: bool,
    ):
        """`home`: the runtime, where what the Director edited of the documents is written down; `lock`: the ledger's; `skills`, `mcp`, `hooks`: what
        the agent's file names, as it is there now; `denied`: the tools the instance denies every agent. Given by the bricks above: `reads`, what Bash
        reads as in a read-only launch; `guidance`, the text the root of a chain of owners tells an agent it launches; `paused`, whether the owner of an
        assignment is put aside (a work the Director paused), asked of the root of a chain of owners. `isolated`: a session of an agent runs on its own
        skills alone (ADR 0066), the instance's; without one, as Claude Code does."""
        self._agents, self._home, self._store, self._lock = agents, home, store, lock
        self._declarations, self._harnesses, self._reading = declarations, harnesses, reading
        self._skills, self._mcp, self._hooks = skills, mcp, hooks
        self._denied, self._reads, self._isolated = denied, reads, isolated
        self._guidance, self._paused = guidance, paused

    def role(self, birth: Birth | None) -> Agent | None:
        """The agent a birth gives, read before the lock (a file): the instance's declaration, and nothing completes it. An agent
        declared nowhere is a bare one: Claude Code's defaults."""
        if birth is None:
            return None
        instance = self._declarations.read(birth.role)
        if (
            instance is not None
            and instance.owns
            and (clash := identity.conflict({**self._declarations.keepers(), birth.role: instance}, of=birth.role))
        ):
            raise invalid("BAD_AGENT", f"{self._agents}/{birth.role}.toml owns : {clash}")
        return self._harnesses.tuned(instance or Agent(birth.role), birth.tuning)

    def kit(self, role: Agent | None, birth: Birth | None) -> Kit | None:
        """Read before the lock (files): the kit a birth gives its assignment, kept as the fallback of one that keeps no agent
        (`_translation`)."""
        if role is None or birth is None:
            return None
        return self._translation(role, birth.cwd, self._reads if birth.read_only else None, self._played(role.id))

    def documents(self, role: Agent | None) -> str:
        """What the first message of a session of `role` tells, after its mission, of the documents kept (`identity.owning`), read before the lock; empty when none is."""
        if role is None:
            return ""
        keepers = self._declarations.keepers()
        if role.owns is not None:
            keepers[role.id] = role
        else:
            keepers.pop(role.id, None)
        told = identity.owning(role.id, {role.id: role, **keepers}) if keepers else ""
        return "\n\n".join(x for x in (told, self._edited(role.id) if role.owns else "") if x)

    def terms(self, a: Listed, current: SessionView | None, root: str) -> LaunchTerms:
        """The word of `a`'s sessions: its threshold (`Reading.threshold`), its brief, and the agent it keeps as a kit, worked out now (a
        read of files, the lock released); no kit when it keeps no agent, its session's own stays. `paused` is the word of `root`, the
        owner where the chain of owners stops: a delegation is put aside with the work it serves."""
        e = a.entry
        reads = self._reads if e.read_only else None  # the mark is kept with the assignment: each launch is worked out under it
        kit = self._translation(Agent.from_kept(e.agent), e.cwd, reads, self._played(e.role)) if e.agent else None
        if kit is not None and root and (told := self._guidance(root, e.role)):
            kit = kit.model_copy(update={"instructions": "\n\n".join(x for x in (kit.instructions, told) if x)})
        expects = Agent.from_kept(e.agent).expects(self._denied, reads) if e.agent else ()
        refused = self._hooks.resolve(Agent.from_kept(e.agent).hooks or ())[1] if e.agent else ""
        return LaunchTerms(
            at=self._reading.threshold(a, current),
            instructions=e.brief,
            hold=e.relief and not a.archived,
            paused=self._paused(root),
            refused=refused,
            expects=expects,
            kit=kit,
        )

    def _translation(self, role: Agent, cwd: str, reads: Sequence[str] | None = None, persona: Persona | None = None) -> Kit:
        """The kit of `role`, in the words of no harness: its own skills alone when the brick isolates its sessions (ADR 0066: its `skills`
        are then the folders of those installed, not a list of names), what its definition says otherwise. Files are read, and written
        when what they say changed: never with the lock held. `reads`: given, the agent is read-only (`Agent.kit`); `persona`: who plays it
        now."""
        servers, hooks = self._servers(role), self._hooks.resolve(role.hooks or ())[0]
        if not self._isolated:
            return role.kit(self._denied, reads, persona).model_copy(update={"mcp": servers, "hooks": hooks})
        where = cwd or (str(self._agents.parent) if self._agents is not None else "")
        isolation = self._skills.isolation(role, where)
        return (
            replace(role, skills=None)
            .kit(self._denied, reads, persona)
            .model_copy(
                update={
                    "isolated": True,
                    "folders": isolation.folders,
                    "plugins": isolation.plugins,
                    "context": isolation.context,
                    "mcp": servers,
                    "hooks": hooks,
                }
            )
        )

    def _servers(self, role: Agent) -> dict[str, McpServer] | None:
        """The MCP servers a launch gives `role` (ADR 0097): none said when it names none (the account's connectors stay); else those it
        names that `mcp.toml` defines now, the others left out, all of them when the file is unreadable (closed, not open)."""
        if role.mcp is None:
            return None
        defined, _ = self._mcp.read()
        return {n: defined[n] for n in role.mcp if n in defined}

    def _played(self, id: str) -> Persona | None:
        """Who plays the agent `id` today (the library's `Personas.of`): the files of now, never what an assignment kept (ADR 0096)."""
        return self._declarations.today().persona.get(id)

    def _edited(self, id: str) -> str:
        """What the Director edited of the documents `id` keeps since its latest assignment was born, told to a new one; empty when none."""
        with self._lock:
            born = max((a.entry.born_at for a in self._store.listed(role=id, archived=None)), default="")
        told = edits(self._home, id, born)
        if not told:
            return ""
        return "Le Directeur a modifié depuis ta dernière affectation, dans les documents que tu gardes (relis-les) :\n" + "\n".join(
            f"- {path} ({at})" for path, at in told
        )
