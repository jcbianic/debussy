"""templates: the agent templates the Debussy package carries and the instance pulls (ADR 0032, D6 bis; ADR 0042, D1 bis; ADR 0067). A
template is only a model: an agent's file, complete (`templates/<word>.toml`). Pulling copies it into the instance's `agents/<word>.toml`
under a first line `template = "<word>"` (ADR 0076): the Director's act, refused where an agent already comes from it, never done by
`init` nor at start; from then on the file is the agent's alone, and the line is only where it comes from (it is not received and makes
no version).

    Templates(agents, ids, source=, folder=, runtime=, fetch=, refresh=, skills=, faces=)   over the instance's `agents/` folder (None: no
                                  instance), the registry of ids, the folder of templates, the instance's files as read (`Folder`, shared with the
                                  brick's service), the runtime that keeps the sources' copies, the skills' catalogue (`skills`: `needs` and `pin`, the port `Catalogue`) and the avatars
                                  a library offers (`faces`)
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
"""

from __future__ import annotations

import builtins
import contextlib
import contextvars
import json
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import Protocol

from debussy.agent import learning
from debussy.agent.folder import Folder
from debussy.agent.identity import AGENTS, Agent, cited, flat, parse, template_of, wrong
from debussy.agent.model import checked_role
from debussy.agent.views import AgentPost, AgentPreview, Citation, TemplateView, Unfilled
from debussy.ids import Ids
from debussy.kernel.caller import KIND, Caller, is_director
from debussy.kernel.draft import Draft, Gestures
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import FILE, SHORT, Declared, Line, Offer, SkillNeed, Upstream

PACKAGE = Path(__file__).parent / "templates"
FOLDER = "agents"  # in a source: `agents/<word>.toml`
LIMIT = 256 * 1024  # a file of an agent is some KB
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
        self._w = Gestures(draft, agents.parent if agents is not None else None)  # where a pulled agent is written (ADR 0063, D3)
        self._runtime = runtime or (agents.parent / "runtime" if agents is not None else Path("runtime"))
        self._folder = folder or Folder(agents)
        self._skills, self._faces = skills, faces
        shared = upstream or Upstream(
            agents.parent / FILE if agents is not None else None, self._runtime / "library", fetch=fetch, refresh=refresh
        )
        self._up = declared(shared)
        self._emitted: set[str] = set()  # the ids known emitted: the registry never forgets one, so they are asked once
        self._one_read: contextvars.ContextVar[list[dict[str, str | None]] | None] = contextvars.ContextVar(
            f"origins-{id(self)}", default=None
        )  # `_reading`

    def _issue(self) -> str:
        """A new id for an agent, emitted (ADR 0076) and in the registry from now: drawn again while it is a file of the instance's
        `agents/` or a word of a template."""
        files = {f.stem for f in self._agents.glob("*.toml")} if self._agents is not None and self._agents.is_dir() else set()
        return self._ids.emit("agent", avoid={*files, *self._ids_of_templates()})

    def _adopted(self, stem: str) -> bool:
        """Whether the file `stem` is an agent: an id the registry holds, or a file at the form of an emitted id, adopted now.
        A word is not. One admitted is kept: the console asks it of every file at every read."""
        if stem in self._emitted:
            return True
        carried = self._agents is not None and (self._agents / f"{stem}.toml").is_file()
        # a word typed (`answers`) that no file carries is only looked up: asking never writes the registry
        if admitted := self._ids.admits(stem, "agent") if carried else self._ids.known(stem, "agent"):
            self._emitted.add(stem)
        return admitted

    def _refusal(self, stem: str) -> str:
        """Why the file `stem` is no agent (empty when it is one)."""
        if self._adopted(stem):
            return ""
        return (
            f"{AGENTS}/{stem}.toml : Debussy n'a pas émis cet id : l'id d'un agent est émis à sa "
            "création (par son nom, ou en tirant un template) ; un fichier au format d'un id émis est adopté, un mot ne l'est pas"
        )

    def list(self) -> builtins.list[TemplateView]:
        origins = self._origins()  # the instance's files read once, not once per template
        return [*(self._view(id, origins) for id in self._ids_of_templates()), *self._offered()]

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
        return AgentPreview(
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
        if made := self._makers(id):
            raise refused(
                "EXISTS",
                f"l'agent {made[0]} ({AGENTS}/{made[0]}.toml) existe déjà et vient de ce template : le fichier fait foi : son écart se lit par un diff",
            )
        agent = self._issue()  # the agent's id is the system's, never the template's word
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
        made = self._one(id)
        if made is None:
            raise not_found("NO_FILE", f"aucun agent ne vient du template {id!r} : rien à comparer : tirez d'abord le template")
        mine = (self._agents or Path()) / f"{made}.toml"
        return learning.diff(_without_template(mine.read_text()), text, f"{AGENTS}/{made}.toml", "template")

    def _resolve(self, ref: str, origins: Mapping[str, str | None] | None = None) -> str:
        """The agent a reference names (ADR 0076): an id the registry emitted is that agent; a template's word is the agent that comes from
        it, or, when none does, itself (the generic agent served under that word). INVALID when two agents come from the word, and for a
        reference that is neither. `origins`: the files' (`_origins`), read once by a caller that resolves many references, else now."""
        if self._adopted(ref):
            return ref
        if (one := self._one(ref, origins)) is not None:
            return one
        if ref in self._ids_of_templates():
            return ref
        raise invalid(
            "BAD_AGENT", f"{ref!r} n'est ni l'id d'un agent ni le mot d'un template : un agent se désigne par son id (`debussy agent list`)"
        )

    def cited(self) -> builtins.list[Citation]:
        """The commands each file of the instance's agents cites, in the order of its text."""
        return self._marked([(stem, words, options) for stem in self._read() for words, options in self._folder.read(stem, _cited) or []])

    def unfilled(self, posts: Sequence[AgentPost]) -> builtins.list[Unfilled]:
        """The references of the posts (`posts`) that no agent fills (no file of that id, none from that template) and that name a template:
        one each."""
        held: dict[str, list[str]] = {}
        for p in posts:
            held.setdefault(p.agent, []).append(f"{p.post} ({p.scope_name})")
        ids: set[str] = set(self._ids_of_templates())
        origins = self._origins() if held else {}  # the files read once, not once a post
        return [
            Unfilled(agent=a, posts=names)
            for a, names in sorted(held.items())
            if a in ids and self._file(a) is None and not self._makers(a, origins)
        ]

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
        agent = self._issue()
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

    def _offered(self) -> builtins.list[TemplateView]:
        found = []
        for o in self._up.offered():
            made = o.pulled
            found.append(
                TemplateView(
                    id=o.name,
                    state="pulled" if made else "to_pull",
                    agent=made.name if made else "",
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

    def _words(self) -> builtins.list[str]:
        """The words the agents pulled from a source answer to."""
        return sorted({w for w in self._origins().values() if w})

    def _ids_of_templates(self) -> builtins.list[str]:
        return sorted(f.stem for f in self._source.glob("*.toml"))

    def _read(self) -> builtins.list[str]:
        """The files of the instance's `agents/` that are agents (`adopted`), by name."""
        return [stem for stem in self._folder.stems() if self._adopted(stem)]

    def _text(self, id: str) -> str:
        path = self._source / f"{id}.toml"
        if not path.is_file():
            raise not_found("NO_TEMPLATE", f"pas de template {id!r} ; ceux que Debussy porte : {', '.join(self._ids_of_templates())}")
        return path.read_text()

    def _file(self, id: str) -> Path | None:
        path = self._agents / f"{id}.toml" if self._agents is not None else None
        return path if path is not None and path.is_file() and self._adopted(id) else None

    def _view(self, id: str, origins: Mapping[str, str | None] | None = None) -> TemplateView:
        made = self._makers(id, origins)
        return TemplateView(id=id, state="pulled" if made else "to_pull", agent=made[0] if made else "")

    @contextlib.contextmanager
    def _reading(self) -> Iterator[None]:
        """One read (`Assignments.naming`, which opens it once): the files' origins are read at its first ask and not again until it ends;
        a file changed during it is seen at the next."""
        token = self._one_read.set([])
        try:
            yield
        finally:
            self._one_read.reset(token)

    def _origins(self) -> dict[str, str | None]:
        """Each agent file of the instance and the template it comes from: its `template` line, else, for an agent pulled from a
        source, the word of the file it was pulled from (`agents/<word>.toml`); None for one that comes from none (or that does not read).
        Inside `_reading`, as its first ask found them."""
        held = self._one_read.get()
        if held:
            return held[0]
        found = self._origins_now()
        if held is not None:
            held.append(found)
        return found

    def _origins_now(self) -> dict[str, str | None]:
        pulled = {p.name: Path(p.path).stem for p in self._up.lines() if not p.own}
        found = {}
        for stem in self._read():
            try:
                word = self._folder.read(stem, _origin)
            except DomainError, tomllib.TOMLDecodeError:
                word = None
            found[stem] = word or pulled.get(stem)
        return found

    def _makers(self, word: str, origins: Mapping[str, str | None] | None = None) -> builtins.list[str]:
        """The agents of the instance that come from the template `word`, by id (`origins`: the files' as read, else read now)."""
        return [id for id, w in (self._origins() if origins is None else origins).items() if w == word]

    def _one(self, word: str, origins: Mapping[str, str | None] | None = None) -> str | None:
        """The agent that comes from the template `word` (None: none does); INVALID when two do, saying to name one by its id."""
        made = self._makers(word, origins)
        if len(made) > 1:
            raise invalid(
                "BAD_AGENT",
                f"{len(made)} agents viennent du template {word!r} ({', '.join(made)}) : nommez l'un des deux par son id, pas par le mot du template",
            )
        return made[0] if made else None


def _origin(path: Path, text: str) -> str | None:
    """The template a file says it comes from (`identity.template_of`)."""
    return template_of(tomllib.loads(text), path.stem)


def _cited(path: Path, text: str) -> builtins.list[tuple[builtins.list[str], builtins.list[str]]]:
    """The commands a file cites (`identity.cited`)."""
    return cited(text)


def _without_template(text: str) -> str:
    """The text of a file without its first line when that says the template it comes from."""
    first, _, rest = text.partition("\n")
    return rest if first.startswith("template = ") else text
