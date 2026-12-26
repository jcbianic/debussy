"""declarations: `Declarations`, what the instance declares of its agents today: each file of its `agents/` read back as an `Agent`, who keeps which
documents, who holds which post, and the name each agent is shown by. Private to the brick.

    Declarations(agents, folder, templates, upstream, harnesses, mcp, hooks, posts=)   over the instance's `agents/` folder (None: no instance)
    .files()                      the ids that have a file
    .read(id)                     the agent its file declares (None: no such file); INVALID when it does not read
    .declaration(id, keepers)     the same, with why it does not read in place of a refusal
    .text(id)                     the file as it is written
    .keepers()                    the agents that keep documents (`owns`)
    .kept(id)                     the documents an agent keeps
    .seen(ref, origins)           a reference read as the agent it names
    .posts()                      the posts the bricks above give, each held by the agent its reference names; `.referents(posts)`, those agents
    .need(id, played)             NOT_FOUND for an agent nobody declares, plays or gives a post
    .organisation(played)         every agent declared, or played, as declared (`Organisation`)
    .today()                      what a person reads of the agents (`Personas`), worked out again only when one of their files changed
    .names(ids), .name(id)        the name each agent is shown by; `.personas(ids)`, what else a person reads of it
    .naming()                     one read that names many times: one `stat` of each file

It takes no lock: it reads files, and is called with the ledger's released, but for the names of the assignments a caller shows while it
holds it (`Reading.view`, `Reading.owned`). What the files said is kept from a read to the next, and the read `naming` opens is its own: an
`Assignments` has one, which all its modules share."""

from __future__ import annotations

import contextlib
import contextvars
import os
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from debussy.agent import identity
from debussy.agent import model as d
from debussy.agent.connectors import Connectors
from debussy.agent.folder import Folder
from debussy.agent.harnesses import Harnesses
from debussy.agent.hooks import Hooks
from debussy.agent.identity import AGENTS, FORMER, Agent
from debussy.agent.templates import Templates
from debussy.agent.views import AgentHook, AgentPersona, AgentPost, AgentView
from debussy.documents import Kept
from debussy.ids import is_issued
from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.library import FILE, Miscast, Persona, Upstream


@dataclass(frozen=True)
class Personas:
    """What a person reads of the instance's agents, by id: their names (`identity.shown_names`), those with a face to fetch, their role and its description.
    And those whose file reads (`filed`)."""

    names: dict[str, str] = field(default_factory=dict)
    faced: frozenset[str] = frozenset()
    titles: dict[str, str] = field(default_factory=dict)
    descriptions: dict[str, str] = field(default_factory=dict)
    persona: dict[str, Persona] = field(default_factory=dict)
    cast: dict[str, str] = field(default_factory=dict)
    miscast: Miscast = field(default_factory=Miscast)
    departments: dict[str, str] = field(default_factory=dict)
    filed: tuple[str, ...] = ()


class Organisation:
    """The agents known, each as the instance declares it,"""

    def __init__(
        self,
        declared: dict[str, tuple[Agent | None, str]],
        names: Mapping[str, str],
        personas: Personas | None = None,
        mcp_problem: str = "",
        harness: str = "",
        unread: Callable[[Agent | None], bool] = lambda a: False,
        hooks: Callable[[Agent | None], tuple[Sequence[AgentHook], str, bool]] = lambda a: ([], "", False),
    ):
        self.hooks = hooks
        self.unread = unread
        self.declared = declared
        self.harness = harness
        self.mcp_problem = mcp_problem
        self.personas = personas or Personas()
        agents = {id: mine or Agent(id) for id, (mine, _) in declared.items()}
        self.department = {id: a.department or "" for id, a in agents.items()}
        self.names = dict(names)

    def title(self, id: str) -> str:
        """What the file of the agent `id` writes of its role: empty when it writes none, or the agent is no file."""
        return self.personas.titles.get(id, "")

    def description(self, id: str) -> str:
        return self.personas.descriptions.get(id, "")

    def view(self, id: str, assignments: int, cost_usd: float, missing: Sequence[str] = ()) -> AgentView:
        """The agent `id` as declared, with how many assignments play it and what they cost."""
        mine, error = self.declared[id]
        return AgentView.of(
            id,
            mine,
            error,
            assignments,
            cost_usd,
            self.names[id],
            missing,
            self.mcp_problem,
            self.personas.persona.get(id),
            self.personas.cast.get(id, ""),
            self.harness,
            self.unread(mine),
            *self.hooks(mine),
        )


class Declarations:
    def __init__(
        self,
        agents: Path | None,
        folder: Folder,
        templates: Templates,
        upstream: Upstream,
        harnesses: Harnesses,
        mcp: Connectors,
        hooks: Hooks,
        *,
        posts: Callable[[], Sequence[AgentPost]],
    ):
        """`folder`: the files as read; `templates`: to which agent a word refers (`referents`); `upstream`: the cast and the personas;
        `harnesses`, `mcp`, `hooks`: what a declaration names, read against what is there; `posts`: every post the bricks above give (a
        read of their ledger, the lock released)."""
        self._agents, self._folder, self._templates, self._upstream = agents, folder, templates, upstream
        self._harnesses, self._mcp, self._hooks, self._posts = harnesses, mcp, hooks, posts
        self._one_read: contextvars.ContextVar[list[Personas] | None] = contextvars.ContextVar(f"named-{id(self)}", default=None)
        # the files the agents' names are read from, their stamps, the cast's, and what they said (`_validated`)
        self._worked: tuple[Sequence[str], object, object, Personas] = ((), None, None, Personas())

    def files(self) -> list[str]:
        """The agents the instance declares, a file each in its `agents/`."""
        return self._folder.stems()

    def read(self, id: str) -> Agent | None:
        """The agent `agents/<id>.toml` declares (None: no instance, or no such file); INVALID when it does not read, or when its id has the
        form of an emitted one that nothing emitted (ADR 0076: a hand cannot make an agent)."""
        if self._agents is None:
            return None
        if (self._agents / f"{id}.toml").is_file() and (
            why := self._templates.referents.refusal(id)
        ):  # a file first: an id with none inscribes nothing
            raise invalid("NOT_EMITTED", why)
        d.checked_role(id)
        if (self._agents.parent / FORMER / f"{id}.toml").is_file():
            raise invalid("BAD_AGENT", f"{FORMER}/{id}.toml ne se lit plus : l'agent s'écrit {AGENTS}/{id}.toml")
        mine = self._folder.read(id, _declared_by)
        if mine is not None and mine.harness and mine.harness not in (known := [h.harness for h in self._harnesses.runs_on()]):
            raise invalid("BAD_AGENT", f"{self._agents / f'{id}.toml'}.harness : parmi {', '.join(known)}, pas {mine.harness!r}")
        return mine

    def declaration(self, id: str, keepers: Mapping[str, Agent] | None = None) -> tuple[Agent | None, str]:
        """The agent `id` as the instance declares it (None: not there), and why the instance's file does not read. `keepers`: the
        instance's, read once by a caller that asks it of every agent (else read now, when the agent keeps documents)."""
        try:
            mine = self.read(id)
            if (
                mine is not None
                and mine.owns
                and (clash := identity.conflict({**(self.keepers() if keepers is None else keepers), id: mine}, of=id))
            ):
                return None, f"owns : {clash}"
            return mine, ""
        except DomainError as e:
            return None, e.why

    def text(self, id: str) -> str:
        """The instance's file of the agent `id`, as it is written; empty when there is none."""
        path = self._agents / f"{id}.toml" if self._agents is not None else None
        return path.read_text() if path is not None and path.is_file() else ""

    def keepers(self) -> dict[str, Agent]:
        """The agents of the instance that keep documents (`owns`), each as its file declares it; a file that does not read keeps none
        (it says why elsewhere). A read of files, before the lock."""
        found = {}
        for id in self.files():
            try:
                agent = self.read(id)
            except DomainError:
                continue
            if agent is not None and agent.owns:
                found[id] = agent
        return found

    def kept(self, id: str) -> tuple[Kept, ...]:
        """What the agent `id` keeps, as its file declares it (none for a file that does not read or that keeps nothing)."""
        mine, _ = self.declaration(id)
        return mine.owns or () if mine is not None else ()

    def seen(self, ref: str, origins: Mapping[str, str | None] | None = None) -> str:
        """A reference to an agent read as the agent it names; as given when it is ambiguous (a read does not fail for it). `origins`: see
        `Referents.resolve`."""
        try:
            return self._templates.referents.resolve(ref, origins) if ref else ref
        except DomainError:
            return ref

    def posts(self) -> list[AgentPost]:
        """Every post the bricks above give, each held by the agent its reference names (ADR 0076, D10: a post may name it by the word
        of the template it comes from): what an agent's page, its kind and the posts no file fills are read on."""
        posts = list(self._posts())
        named = self.referents(posts)
        return [p.model_copy(update={"agent": named[p.agent]}) for p in posts]

    def referents(self, posts: Sequence[AgentPost]) -> dict[str, str]:
        """The agent each reference of `posts` names, each read once (the files are read): an ambiguous one is left as written."""
        refs = dict.fromkeys(p.agent for p in posts)
        origins = self._templates.referents.origins() if refs else {}  # the files read once, not once a reference
        return {ref: self.seen(ref, origins) for ref in refs}

    def need(self, id: str, played: bool) -> None:
        """NOT_FOUND unless an assignment plays `id` (`played`), the instance has its file (one that does not read counts) or it holds a
        post: asked in that order, each read only when the one before says no."""
        if not played and self.declaration(id) == (None, "") and all(p.agent != id for p in self.posts()):
            raise not_found(
                "UNKNOWN",
                f"pas d'agent {id!r} : l'instance ne le déclare pas, aucune affectation ne le joue, il ne tient aucun poste",
            )

    def organisation(self, played: set[str]) -> Organisation:
        """Every agent the instance declares, or an assignment plays (`played`), as declared (a read of every file)."""
        ids, keepers = sorted({*self.files(), *played}), self.keepers()
        declared = {id: self.declaration(id, keepers) for id in ids}
        return Organisation(
            declared,
            self.names(ids),
            self.today(),
            self._mcp.read()[1],
            self._harnesses.runs_on()[0].harness,
            lambda a: "connector" in self._harnesses.on(a).unheld,
            self._hooks_of,
        )

    def _hooks_of(self, agent: Agent | None) -> tuple[Sequence[AgentHook], str, bool]:
        """The hooks `agent` names as `hooks.toml` defines them now, why a launch of it is refused (`Hooks.resolve`, the one rule), and
        whether its harness holds none (ADR 0118). Nothing is read for an agent that names none."""
        names = list(dict.fromkeys(agent.hooks or ())) if agent is not None else None
        if not names:
            return [], "", False
        defined, _ = self._hooks.read()
        shown = [
            AgentHook(name=n, event=h.event, matcher=h.matcher, command=h.command) if (h := defined.get(n)) else AgentHook(name=n)
            for n in names
        ]
        return shown, self._hooks.resolve(names)[1], "hook" in self._harnesses.on(agent).unheld

    def names(self, ids: Iterable[str]) -> dict[str, str]:
        """The name of each of these agents, by id, as a person reads it (`identity.shown_names`): worked out once for the instance, from
        its files, and again only when `agents/` or one of its files changed (a `stat`, nothing opened); the lock is not held."""
        asked = set(ids)
        if not asked:
            return {}
        shown = self.today().names
        return {id: shown[id] if id in shown else self._unfiled(id) for id in asked}

    def name(self, id: str) -> str:
        """What a person reads of the agent `id` (`names`)."""
        return self.names([id])[id]

    def personas(self, ids: Iterable[str]) -> dict[str, AgentPersona]:
        """What a person reads of each of these agents, by id (`names` for the name; its face, role, description and department from
        the file of today): the same cache, a `stat` each while no file changed, the lock not held and no assignment read. An id with no
        file stays bare."""
        asked = set(ids)
        if not asked:
            return {}
        w = self.today()
        names = self.names(asked)
        return {
            id: AgentPersona(
                id=id,
                name=names[id],
                has_face=id in w.faced,
                title=w.titles.get(id, ""),
                description=w.descriptions.get(id, ""),
                department=w.departments.get(id, ""),
            )
            for id in asked
        }

    @contextlib.contextmanager
    def naming(self) -> Iterator[None]:
        """One read that names agents many times (once for each owner it reads): their files are `stat`ed at its first name and not
        again until it ends, so that a read costs one `stat` of each file, not one for each time it names; a file changed during it is
        seen at the next. A scope opened inside another is the outer one."""
        if self._one_read.get() is not None:
            yield
            return
        token = self._one_read.set([])
        try:
            with self._templates.referents.reading():
                yield
        finally:
            self._one_read.reset(token)

    def today(self) -> Personas:
        """The instance's agents as a person reads them, worked out from their files and again only when one changed (`_validated`);
        inside `naming`, as its first name found them."""
        if self._agents is None:
            return Personas()
        held = self._one_read.get()
        if held:
            return held[0]
        worked = self._validated()
        if held is not None:
            held.append(worked)
        return worked

    def _validated(self) -> Personas:
        """`today`, its files `stat`ed now, nothing opened: the cached one while `agents/`, the library's lockfile (which says where a
        pulled agent comes from), each agent's file, the cast and the personas have not changed."""
        assert self._agents is not None
        paths, stamp, cast_stamp, worked = self._worked
        if paths and [_stat(p) for p in paths] == stamp and self._upstream.personas.stamp() == cast_stamp:
            return worked
        files = self.files()
        paths = [str(p) for p in (self._agents, self._agents.parent / FILE, *(self._agents / f"{n}.toml" for n in files))]
        # taken before the files are read: a change during the read is seen at the next call
        stamp, cast_stamp = [_stat(p) for p in paths], self._upstream.personas.stamp()
        agents: dict[str, Agent] = {}
        origins = self._templates.referents.origins()
        for id in files:
            try:
                agents[id] = self.read(id) or Agent(id)
            except DomainError, tomllib.TOMLDecodeError:
                agents[id] = Agent(id)
        day, keepers = self._upstream.personas.of(agents), self.keepers()
        shown = {id: self._unfiled(id) if n == identity.UNNAMED else n for id, n in identity.shown_names(agents, day, origins).items()}
        worked = Personas(
            shown,
            frozenset(id for id, p in day.items() if p is not None and p.face),
            {id: a.title for id, a in agents.items() if a.title},
            {id: a.description for id, a in agents.items() if a.description},
            {id: p for id, p in day.items() if p is not None},
            {id: p.word for id, p in day.items() if p is not None and p.word},
            self._upstream.personas.miscast(agents),
            {id: a.department for id, a in agents.items() if a.department},
            tuple(id for id in files if self.declaration(id, keepers)[0] is not None),
        )
        self._worked = (paths, stamp, cast_stamp, worked)
        return worked

    def _unfiled(self, id: str) -> str:
        """The name of an agent with no file: its id when that is a word (vocabulary), never an id the registry emitted (a word, even one at the form of an id, is vocabulary)."""
        return identity.UNNAMED if is_issued(id) and self._templates.referents.adopted(id) else id


def _stat(path: str) -> tuple[int, int] | None:
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size


def _declared_by(path: Path, text: str) -> Agent:
    """The agent the file `path` declares (`agents/<id>.toml`) in its `text`; INVALID when it does not read."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_AGENT", f"{path} : {e}") from None
    return identity.parse(path.stem, data, str(path))
