"""templates: the agent templates the Debussy package carries and the instance pulls (ADR 0032, D6 bis; ADR 0042, D1 bis; ADR 0067). A
template is only a model: an agent's file, complete (`templates/<word>.toml`). Pulling copies it into the instance's `agents/<word>.toml`
under a first line `template = "<word>"` (ADR 0076): the Director's act, refused where an agent already comes from it, never done by
`init` nor at start; from then on the file is the agent's alone, and the line is only where it comes from (it is not received and makes
no version).

    Templates(agents, ids, source=, folder=, runtime=, fetch=, refresh=, upstream=, skills=, faces=)   over the instance's `agents/` folder (None: no
                                  instance), the registry of ids, the folder of templates, the instance's files as read (`Folder`, the one the
                                  brick shares), the runtime that keeps the sources' copies, the fonds (`upstream`), the skills' catalogue (`skills`: `needs` and `pin`, the port `Catalogue`) and the avatars
                                  a library offers (`faces`)
    .ids()                        the words of the package's templates, sorted
    .list()                       each template and whether the instance has pulled it, with the agent that comes from it (`TemplateView`), the
                                  package's, then each plugged source's (`source` set; `update`: the version its file moved to there, when it did)
    .pull(word, caller, source=, version=, pins=)  the template copied into `agents/<id>.toml`, the id emitted now; not found, refused to a session, to an agent already from it.
                                  With a `source` (a library plugged in), the file of its `agents/<word>.toml` at the version its copy holds, as it is
                                  (no `template` line: its line `[[agent]]` of `library.toml` says where it comes from, ADR 0088, D7). Given the
                                  `version` the preview showed, REFUSED (MOVED) when the source holds another since: what is written is what was shown.
                                  Given `pins` (`{skill: version}`, as the preview showed them to pin), the skills a plugged source offers are
                                  pinned first, at those versions (REFUSED MOVED when a copy moved, nothing written then); no source is plugged
    .preview(word, source)        what that pull would write and what it grants, read and checked, written nowhere (`AgentPreview`, its face read from the source's own `cast.toml`, `<word> = "<persona>"`, and that persona's file: none when the source gives no link): INVALID
                                  (BAD_AGENT) for a file that is no TOML, that the grammar refuses (`[[test]]`, a routine) or that carries a
                                  `template` line; REFUSED (EXISTS) for a template already pulled from that source. Its `skills_needed` say each skill's state; its `commands` carry `wrong`; a pull with one wrong is INVALID (BAD_COMMAND)
    .diff(word)                   the file of the agent from the template against it, line by line
    .cited()                      the commands the instance's files cite (`Citation`), each with `wrong` against `<runtime>/cli-commands.json`
                                  (`know(known)`, `remember(runtime, known)`: what the CLI writes; absent, unverified: `relancez debussy start`)
    .unfilled(posts)              the references of `posts` that no agent fills and that name a template
    .answers(agents, skills=())   what the instance has of the words a template cites (`Answers`): each agent, each skill, the face of each agent to pull
"""

from __future__ import annotations

import builtins
import json
import tomllib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import Protocol

from debussy.agent import learning
from debussy.agent.folder import Folder, Referents
from debussy.agent.identity import AGENTS, Agent, cited, parse, wrong
from debussy.agent.model import checked_role
from debussy.agent.views import AgentAnswer, AgentPost, AgentPreview, Answers, Citation, FaceAnswer, TemplateView, Unfilled
from debussy.ids import Ids
from debussy.kernel.caller import KIND, Caller, is_director
from debussy.kernel.draft import Draft, Gestures
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import FILE, SHORT, Declared, Line, Offer, SkillNeed, Upstream, flat

PACKAGE = Path(__file__).parent / "templates"
FOLDER = "agents"
LIMIT = 256 * 1024
COMMANDS = "cli-commands.json"  # in the runtime: the commands the CLI has, written by `debussy start` ({"thing show": ["--id", …], …})
UNKNOWN = "non vérifiée : la liste des commandes de la CLI manque, relancez debussy start"


class Catalogue(Protocol):
    """What a pull asks of the catalogue of skills (`Upstream.skills` is it): how each skill an agent installs stands, and the pinning of those a
    plugged source offers."""

    def needs(self, names: Iterable[str], requires: Sequence[Sequence[str]] = ()) -> builtins.list[SkillNeed]: ...

    def pin(self, pins: Mapping[str, str], caller: Caller) -> builtins.list[str]: ...


def remember(runtime: Path, known: Mapping[str, Sequence[str]]) -> None:
    """The commands the CLI has (each one's path and the options it takes), written where the domain reads them."""
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / COMMANDS).write_text(json.dumps(known, indent=1, sort_keys=True))


def declared(up: Upstream) -> Declared:
    """The kind `agent` declared on `up`: what a source offers of it is counted there, whoever asks."""
    return up.declare(
        "agent",
        check=checked_role,
        only="seul le Directeur tire un template d'agent (ADR 0032, D6 bis)",
        files=(FOLDER, KIND),
        looks_for="agent (agents/)",
        limit=LIMIT,
    )


class Templates:
    def __init__(
        self,
        agents: Path | None,
        ids: Ids,
        source: Path | None = None,
        folder: Folder | None = None,
        *,
        runtime: Path | None = None,
        fetch: Callable[[str, Path], None] | None = None,
        refresh: Callable[[Path], None] | None = None,
        upstream: Upstream | None = None,
        skills: Catalogue | None = None,
        faces: Callable[[], set[str]] = set,
        draft: Draft | None = None,
    ):
        self._agents, self._ids, self._source = agents, ids, source or PACKAGE
        self.ids = Folder(self._source).stems
        self._w = Gestures(draft, agents.parent if agents is not None else None)
        self._runtime = runtime or (agents.parent / "runtime" if agents is not None else Path("runtime"))
        self._folder = folder or Folder(agents)
        self._skills, self._faces = skills, faces
        shared = upstream or Upstream(
            agents.parent / FILE if agents is not None else None, self._runtime / "library", fetch=fetch, refresh=refresh
        )
        self._upstream = shared
        self._up = declared(shared)
        self.referents = Referents(agents, self._folder, ids, self.ids, self._up.lines)

    def list(self) -> builtins.list[TemplateView]:
        origins = self.referents.origins()  # the instance's files read once, not once per template
        return [*(self._view(id, origins) for id in self.ids()), *self._offered(origins)]

    def know(self, known: Mapping[str, Sequence[str]]) -> None:
        """The commands the CLI has, written in the runtime (`remember`): what a command cited is checked against."""
        remember(self._runtime, known)

    def preview(self, word: str, source: str) -> AgentPreview:
        offer, _, text, agent = self._load(word, source)
        if offer.pulled:
            raise self._exists(offer.pulled)
        face = self._face_of(offer)
        missing = bool(face) and not self._has(face)
        name = flat(face).removeprefix("avatars/")
        held = self._serving(word)
        return AgentPreview(
            gap=self._gap(held, text, source, word) if held else [],
            word=word,
            source=source,
            version=self._up.commit(source),
            text=text,
            allowed_tools=list(agent.allowed_tools or ()),
            disallowed_tools=list(agent.disallowed_tools or ()),
            owns=[k.path + (" (strict)" if k.mode == "strict" else "") for k in agent.owns or ()],
            model=agent.model or "",
            effort=agent.effort or "",
            skills=list(agent.skills or ()),
            skills_needed=self._skills.needs(agent.skills or (), agent.requires or ())
            if self._skills
            else [SkillNeed(name=n, state="unknown") for n in agent.skills or ()],
            commands=self._marked([(word, w, o) for w, o in cited(text)]),
            face=face,
            face_missing=missing,
            face_offer=name if missing and face.startswith("avatars/") and name in self._faces() else "",
        )

    def pull(self, id: str, caller: Caller, source: str = "", version: str = "", pins: Mapping[str, str] | None = None) -> TemplateView:
        """The template `id` written as a new agent of the instance, at an id emitted now, not committed, under `template = "<id>"`.
        Refused to a session (the Director's act), when no instance runs and when an agent already comes from it (it is named, and `diff`
        shows the gap); NOT_FOUND for no such template."""
        if not is_director(caller):
            raise refused("DIRECTOR", "seul le Directeur tire un template d'agent (ADR 0032, D6 bis)")
        if source:
            return self._pull_from(id, source, version, pins or {}, caller)
        text = self._text(id)
        if self._agents is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où écrire l'agent")
        if made := self.referents.makers(id):
            raise refused(
                "EXISTS",
                f"l'agent {made[0]} ({AGENTS}/{made[0]}.toml) existe déjà et vient de ce template : le fichier fait foi : son écart se lit par un diff",
            )
        agent = self.referents.issue()  # the agent's id is the system's, never the template's word
        with self._w.gesture(f"template pull {agent}", caller) as touched:
            folder = self._w.at(self._agents)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{agent}.toml").write_text(f'template = "{id}"\n{text}')
            touched(f"{AGENTS}/{agent}.toml")
        return self._view(id)

    def diff(self, id: str) -> builtins.list[str]:
        """The file of the agent that comes from the template `id` against it, unified, line by line (empty: identical; the line that
        says where the file comes from is no gap). NOT_FOUND `NO_FILE` when no agent comes from it; INVALID when two do."""
        text = self._text(id)
        made = self.referents.one(id)
        if made is None:
            raise not_found("NO_FILE", f"aucun agent ne vient du template {id!r} : rien à comparer : tirez d'abord le template")
        return self._gap(made, text, "template", made)

    def _gap(self, agent: str, text: str, name: str, shown: str) -> builtins.list[str]:
        """The file of `agent` against `text`, headed by `shown`: the console, which shows no emitted id (ADR 0076), asks for the word."""
        mine = (self._agents or Path()) / f"{agent}.toml"
        return learning.diff(_without_template(mine.read_text()), text, f"{AGENTS}/{shown}.toml", name)

    def cited(self) -> builtins.list[Citation]:
        """The commands each file of the instance's agents cites, in the order of its text."""
        return self._marked(
            [(stem, words, options) for stem in self.referents.agents() for words, options in self._folder.read(stem, _cited) or []]
        )

    def unfilled(self, posts: Sequence[AgentPost]) -> builtins.list[Unfilled]:
        """The references of the posts (`posts`) that no agent fills (no file of that id, none from that template) and that name a template:
        one each."""
        held: dict[str, list[AgentPost]] = {}
        for p in posts:
            held.setdefault(p.agent, []).append(p)
        ids = set(self.ids())
        origins = self.referents.origins() if held else {}  # the files read once, not once a post
        return [
            Unfilled(agent=a, posts=names)
            for a, names in sorted(held.items())
            if a in ids and self._file(a) is None and not self.referents.makers(a, origins)
        ]

    def answers(self, agents: Iterable[str], skills: Iterable[str] = ()) -> Answers:
        """What the instance has of the words `agents` and the skills `skills` (a file at the form of an emitted id is inscribed as it is met, nothing else is written): each agent by the rule of
        its word (`here`, `generic`, `to_pull`, `two`, `unknown`), each skill by `Skills.needs` (those asked, and those an agent to pull
        brings, with the sources it says to plug), and the face of each agent to pull. One rule for the screen of a brick above and an agent's."""
        found = [self._agent_answer(w) for w in dict.fromkeys(agents)]
        pulled = [a.grants for a in found if a.grants is not None]
        need: dict[str, SkillNeed] = {}
        for n in [*self._upstream.skills.needs(list(skills)), *(n for g in pulled for n in g.skills_needed)]:
            need[n.name] = _kept(need.get(n.name), n)
        return Answers(agents=found, skills=list(need.values()), faces=self._face_answers(pulled))

    def _agent_answer(self, word: str) -> AgentAnswer:
        """The answer for one word: the rule of `Templates` (what the word resolves to, whether two agents come from it, what a source
        offers), told in a state."""
        try:
            referred = self.referents.resolve(word)
        except DomainError as e:
            if word in self.referents.words():  # refuses itself when what `resolve` met is `library.toml`, not two agents
                return AgentAnswer(word=word, state="two", agent=next(iter(self.referents.makers(word)), ""), why=e.why)
        else:
            mine = referred != word or self.referents.adopted(word)
            return AgentAnswer(word=word, state="here", agent=referred) if mine else AgentAnswer(word=word, state="generic")
        source = next((t.source for t in self.list() if t.source and t.id == word and t.state == "to_pull"), "")
        if not source:
            return AgentAnswer(
                word=word,
                state="unknown",
                why=f"aucune source branchée n'offre l'agent {word!r}, et ce n'est ni un agent de l'instance ni le mot d'un template du "
                "paquet : un template désigne son équipe par des mots, jamais par l'id d'une autre instance",
            )
        try:
            grants = self.preview(word, source)
        except DomainError as e:
            return AgentAnswer(word=word, state="unknown", source=source, why=e.why)
        return AgentAnswer(word=word, state="to_pull", source=source, version=grants.version, grants=grants)

    def _face_answers(self, pulled: Sequence[AgentPreview]) -> builtins.list[FaceAnswer]:
        """The face each agent to pull wears, once each: held by the instance, offered by a source, or unknown."""
        faced = [g for g in pulled if g.face]
        offered = {a.name: a.source for a in self._upstream.avatars.list() if a.state == "offered"} if faced else {}
        faces: dict[str, FaceAnswer] = {}
        for g in faced:
            name = flat(g.face).removeprefix("avatars/")
            source = offered.get(g.face_offer, "") if g.face_offer else ""
            state = "here" if not g.face_missing else "to_pull" if source else "unknown"
            faces.setdefault(name, FaceAnswer(name=name, state=state, source=source))
        return list(faces.values())

    def _pull_from(self, word: str, source: str, shown: str, pins: Mapping[str, str], caller: Caller) -> TemplateView:
        """`word` of `source` written as a new agent, the file as the preview shows it, and its line `[[agent]]` written; the skills `pins`
        names pinned before, all the checks being done first."""
        self._up.writable()
        offer, version, text, _ = self._load(word, source)
        if bad := [c for c in self._marked([(word, w, o) for w, o in cited(text)]) if c.wrong]:
            raise invalid("BAD_COMMAND", f"{len(bad)} commande(s) citée(s) par {word} n'existent pas dans cette CLI : rien n'est tiré")
        if shown and not version.startswith(shown):
            raise refused(
                "MOVED",
                f"{source} est passée de {shown} à {version[:SHORT]} depuis l'écran : ce qui a été montré n'est plus ce que la source tient, rien n'est tiré",
            )
        if offer.pulled:
            raise self._exists(offer.pulled)
        assert self._agents is not None
        agent = self.referents.issue()
        with self._w.gesture(f"template pull {agent}", caller) as touched:
            if pins and self._skills is not None:
                self._skills.pin(pins, caller)  # its own checks come before its one write; this agent's are done above
            folder = self._w.at(self._agents)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{agent}.toml").write_text(text)
            touched(f"{AGENTS}/{agent}.toml")
            self._up.record(Line(agent, source, offer.path, version))
        return TemplateView(id=word, state="pulled", agent=agent, source=source)

    def _load(self, word: str, source: str) -> tuple[Offer, str, str, Agent]:
        """The file `agents/<word>.toml` of `source` at the version its copy holds: (its offer, version, text, the agent it declares).
        NOT_FOUND for a source not plugged and a template it does not offer; INVALID for a file that does not read."""
        offer, version, data = self._up.take(
            word,
            source,
            lambda has: not_found("NO_TEMPLATE", f"{source} n'offre pas de template {word!r} ; elle offre : {', '.join(has) or 'aucun'}"),
        )
        path = offer.path
        try:
            text = data.decode()
            table = tomllib.loads(text)
        except (UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
            raise invalid("BAD_AGENT", f"{source} : {path} n'est pas du TOML ({e})") from None
        if "template" in table:
            raise invalid(
                "BAD_AGENT",
                f"{path} porte une ligne `template` : un agent tiré d'un dépôt n'en a pas, sa provenance est sa ligne de library.toml (ADR 0088, D7)",
            )
        return offer, version, text, parse(word, table, f"{source}:{path}")

    def _marked(self, found: Sequence[tuple[str, builtins.list[str], builtins.list[str]]]) -> builtins.list[Citation]:
        """The commands cited (agent, words, options), each with why the CLI lacks it; unverified when no list of its commands is known."""
        try:
            known = json.loads((self._runtime / COMMANDS).read_text())
        except OSError, ValueError:
            known = None
        return [
            Citation(agent=a, command="debussy " + " ".join(w), words=w, options=o, wrong=UNKNOWN if known is None else wrong(known, w, o))
            for a, w, o in found
        ]

    def _exists(self, made: Line) -> DomainError:
        return refused(
            "EXISTS",
            f"l'agent {made.name} ({AGENTS}/{made.name}.toml) existe déjà et vient de ce template : le fichier fait foi",
        )

    def _serving(self, word: str, origins: Mapping[str, str | None] | None = None) -> str:
        """The agent of the instance that serves `word` already, wherever it comes from: its id, or it comes from a template of that word."""
        return word if self.referents.adopted(word) else next(iter(self.referents.makers(word, origins)), "")

    def _offered(self, origins: Mapping[str, str | None]) -> builtins.list[TemplateView]:
        found = []
        for o in self._up.offered():
            made = o.pulled
            held = "" if made else self._serving(o.name, origins)
            found.append(
                TemplateView(
                    id=o.name,
                    state="pulled" if made else "held" if held else "to_pull",
                    agent=made.name if made else held,
                    source=o.source,
                    update=self._up.moved(made) if made else "",
                )
            )
        return found

    def _face_of(self, offer: Offer) -> str:
        """The face of the persona that plays the template in its source: the `cast.toml` beside the source's `agents/` says which persona
        (`<word> = "<persona>"`), `personas/<persona>.toml` of the same version gives the face. Empty when the source gives no link, no
        such persona or a file that does not read: a preview shows what it can, it never refuses for this."""
        root = PurePosixPath(offer.path).parent.parent

        def read(path: PurePosixPath) -> dict[str, object]:
            try:
                return tomllib.loads(self._up.read(replace(offer, path=path.as_posix()))[1].decode())
            except DomainError, UnicodeDecodeError, tomllib.TOMLDecodeError:
                return {}

        persona = read(root / "cast.toml").get(offer.name)
        if not isinstance(persona, str) or KIND.fullmatch(persona) is None:
            return ""
        face = read(root / "personas" / f"{persona}.toml").get("face")
        return face if isinstance(face, str) else ""

    def _has(self, face: str) -> bool:
        """Whether the instance's repository holds the image `face` names (a path out of it holds none)."""
        if self._agents is None or face.startswith("/") or ".." in face.split("/"):
            return False
        return (self._agents.parent / face).is_file() or (self._agents.parent / flat(face)).is_file()

    def _text(self, id: str) -> str:
        path = self._source / f"{id}.toml"
        if not path.is_file():
            raise not_found("NO_TEMPLATE", f"pas de template {id!r} ; ceux que Debussy porte : {', '.join(self.ids())}")
        return path.read_text()

    def _file(self, id: str) -> Path | None:
        path = self._agents / f"{id}.toml" if self._agents is not None else None
        return path if path is not None and path.is_file() and self.referents.adopted(id) else None

    def _view(self, id: str, origins: Mapping[str, str | None] | None = None) -> TemplateView:
        made = self.referents.makers(id, origins)
        return TemplateView(id=id, state="pulled" if made else "to_pull", agent=made[0] if made else "")


def _kept(had: SkillNeed | None, now: SkillNeed) -> SkillNeed:
    """Two readings of one skill, one: `here` or `to_pin` as soon as one says so (the catalogue is the same for both), else the sources
    to plug of both."""
    if had is None or now.state in ("here", "to_pin"):
        return now
    if had.state in ("here", "to_pin"):
        return had
    sources = list(dict.fromkeys([*had.sources, *now.sources]))
    return SkillNeed(name=now.name, state="to_plug" if sources else "unknown", sources=sources)


def _cited(path: Path, text: str) -> builtins.list[tuple[builtins.list[str], builtins.list[str]]]:
    """The commands a file cites (`identity.cited`)."""
    return cited(text)


def _without_template(text: str) -> str:
    """The text of a file without its first line when that says the template it comes from."""
    first, _, rest = text.partition("\n")
    return rest if first.startswith("template = ") else text
