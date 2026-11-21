"""templates: the agent templates the Debussy package carries and the instance pulls (ADR 0032, D6 bis; ADR 0042, D1 bis; ADR 0067). A
template is only a model: an agent's file, complete (`templates/<word>.toml`). Pulling copies it into the instance's `agents/<word>.toml`
under a first line `template = "<word>"` (ADR 0076): the Director's act, refused where an agent already comes from it, never done by
`init` nor at start; from then on the file is the agent's alone, and the line is only where it comes from (it is not received and makes
no version).

    Templates(agents, ids, source=, folder=)   over the instance's `agents/` folder (None: no instance), the registry of ids, the folder of
                                  templates, and the instance's files as read (`Folder`, shared with the brick's service)
    .list()                       each template and whether the instance has pulled it, with the agent that comes from it (`TemplateView`)
    .pull(word, caller)           the template copied into `agents/<id>.toml`, the id emitted now; not found, refused to a session, to an agent already from it
    .issue()                      a new id for an agent, emitted: never a file's, nor a template's word
    .adopted(stem)                whether the file `stem` is an agent: an id the registry emitted; the others are refused
    .refusal(stem)                why a file is no agent: nothing emitted its id
    .diff(word)                   the file of the agent from the template against it, line by line
    .resolve(ref)                 the agent a reference names: an id the registry emitted, else the agent from that template, else the word itself; else INVALID
    .cited()                      the commands the instance's files cite (`Citation`), for the CLI to check against its own
    .unfilled(posts)              the references of `posts` that no agent fills and that name a template
    .rekey(agents)                the files of `agents/` under the ids the ledger's migration drew (ADR 0076, once): renamed, an id emitted for a file
                                  the ledger never cited, `template` said for a template's word; the map of the files that moved"""

from __future__ import annotations

import builtins
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path

from debussy.agent import learning
from debussy.agent.folder import Folder
from debussy.agent.identity import AGENTS, cited, template_of
from debussy.agent.views import AgentPost, Citation, TemplateView, Unfilled
from debussy.ids import Ids, is_issued
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused

PACKAGE = Path(__file__).parent / "templates"


class Templates:
    def __init__(self, agents: Path | None, ids: Ids, source: Path | None = None, folder: Folder | None = None):
        self._agents, self._ids, self._source = agents, ids, source or PACKAGE
        self._folder = folder or Folder(agents)
        self._adopted: set[str] = set()  # the ids known emitted: the registry never forgets one, so they are asked once

    def issue(self) -> str:
        """A new id for an agent, emitted (ADR 0076) and in the registry from now: drawn again while it is a file of the instance's
        `agents/` or a word of a template."""
        files = {f.stem for f in self._agents.glob("*.toml")} if self._agents is not None and self._agents.is_dir() else set()
        return self._ids.emit("agent", avoid={*files, *self._ids_of_templates()})

    def adopted(self, stem: str) -> bool:
        """Whether the file `stem` is an agent: an id the registry emitted. A word, or an id that nothing emitted, is not: a hand can
        imitate the form, not the emission. One known is kept: the console asks it of every file at every read."""
        if stem in self._adopted:
            return True
        if known := self._ids.known(stem, "agent"):
            self._adopted.add(stem)
        return known

    def refusal(self, stem: str) -> str:
        """Why the file `stem` is no agent (empty when it is one)."""
        if self.adopted(stem):
            return ""
        return (
            f"{AGENTS}/{stem}.toml : Debussy n'a pas émis cet id : l'id d'un agent est émis à sa "
            "création (par son nom, ou en tirant un template), jamais écrit à la main"
        )

    def list(self) -> builtins.list[TemplateView]:
        origins = self._origins()  # the instance's files read once, not once per template
        return [self._view(id, origins) for id in self._ids_of_templates()]

    def pull(self, id: str, caller: Caller) -> TemplateView:
        """The template `id` written as a new agent of the instance, at an id emitted now, not committed, under `template = "<id>"`.
        Refused to a session (the Director's act), when no instance runs and when an agent already comes from it (it is named, and `diff`
        shows the gap); NOT_FOUND for no such template."""
        if caller.kind != "director":
            raise refused("DIRECTOR", "seul le Directeur tire un template d'agent (ADR 0032, D6 bis)")
        text = self._text(id)
        if self._agents is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où écrire l'agent")
        if made := self._makers(id):
            raise refused(
                "EXISTS",
                f"l'agent {made[0]} ({AGENTS}/{made[0]}.toml) existe déjà et vient de ce template : le fichier fait foi : son écart se lit par un diff",
            )
        agent = self.issue()  # the agent's id is the system's, never the template's word
        self._agents.mkdir(parents=True, exist_ok=True)
        (self._agents / f"{agent}.toml").write_text(f'template = "{id}"\n{text}')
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

    def resolve(self, ref: str) -> str:
        """The agent a reference names (ADR 0076): an id the registry emitted is that agent; a template's word is the agent that comes from
        it, or, when none does, itself (the generic agent served under that word). INVALID when two agents come from the word, and for a
        reference that is neither."""
        if self.adopted(ref):
            return ref
        if (one := self._one(ref)) is not None:
            return one
        if ref in self._ids_of_templates():
            return ref
        raise invalid(
            "BAD_AGENT", f"{ref!r} n'est ni l'id d'un agent ni le mot d'un template : un agent se désigne par son id (`debussy agent list`)"
        )

    def cited(self) -> builtins.list[Citation]:
        """The commands each file of the instance's agents cites, in the order of its text."""
        return [
            Citation(agent=stem, command="debussy " + " ".join(words), words=words, options=options)
            for stem in self._read()
            for words, options in self._folder.read(stem, _cited) or []
        ]

    def unfilled(self, posts: Sequence[AgentPost]) -> builtins.list[Unfilled]:
        """The references of the posts (`posts`) that no agent fills (no file of that id, none from that template) and that name a template:
        one each."""
        held: dict[str, list[str]] = {}
        for p in posts:
            held.setdefault(p.agent, []).append(f"{p.post} ({p.scope_name})")
        ids: set[str] = set(self._ids_of_templates())
        return [
            Unfilled(agent=a, posts=names)
            for a, names in sorted(held.items())
            if a in ids and self._file(a) is None and not self._makers(a)
        ]

    def rekey(self, agents: Mapping[str, str]) -> dict[str, str]:
        """The files of the instance's `agents/` under their emitted ids: `agents/<old>.toml` is `agents/<new>.toml` for each old id the
        migration drew (`agents`), and a file of a word the ledger never cited (an agent never played) gets an id emitted now; a file at a
        template's word says `template = "<word>"` first, unless it says where it comes from. The agents with no file are the ledger's alone.
        The files that moved, by old id; one at an id already emitted stays, so that doing it twice changes nothing."""
        if self._agents is None or not self._agents.is_dir():
            return {}
        files, words, moved = sorted(f.stem for f in self._agents.glob("*.toml")), set(self._ids_of_templates()), {}
        for old in files:
            if old in agents:
                new = agents[old]
            elif not is_issued(old) and not self._ids.known(old, "agent"):
                new = self.issue()  # a file the ledger never cited
            else:
                continue
            text = (self._agents / f"{old}.toml").read_text()
            if old in words and not _says_template(text):
                text = f'template = "{old}"\n{text}'
            (self._agents / f"{new}.toml").write_text(text)
            (self._agents / f"{old}.toml").unlink()
            moved[old] = new
        return moved

    def _ids_of_templates(self) -> builtins.list[str]:
        return sorted(f.stem for f in self._source.glob("*.toml"))

    def _read(self) -> builtins.list[str]:
        """The files of the instance's `agents/` that are agents (`adopted`), by name."""
        return [stem for stem in self._folder.stems() if self.adopted(stem)]

    def _text(self, id: str) -> str:
        path = self._source / f"{id}.toml"
        if not path.is_file():
            raise not_found("NO_TEMPLATE", f"pas de template {id!r} ; ceux que Debussy porte : {', '.join(self._ids_of_templates())}")
        return path.read_text()

    def _file(self, id: str) -> Path | None:
        path = self._agents / f"{id}.toml" if self._agents is not None else None
        return path if path is not None and path.is_file() and self.adopted(id) else None

    def _view(self, id: str, origins: Mapping[str, str | None] | None = None) -> TemplateView:
        made = self._makers(id, origins)
        return TemplateView(id=id, state="pulled" if made else "to_pull", agent=made[0] if made else "")

    def _origins(self) -> dict[str, str | None]:
        """Each agent file of the instance and the template it comes from: its `template` line; None for one that comes
        from none (or that does not read)."""
        found = {}
        for stem in self._read():
            try:
                word = self._folder.read(stem, _origin)
            except DomainError, tomllib.TOMLDecodeError:
                word = None
            found[stem] = word
        return found

    def _makers(self, word: str, origins: Mapping[str, str | None] | None = None) -> builtins.list[str]:
        """The agents of the instance that come from the template `word`, by id (`origins`: the files' as read, else read now)."""
        return [id for id, w in (self._origins() if origins is None else origins).items() if w == word]

    def _one(self, word: str) -> str | None:
        """The agent that comes from the template `word` (None: none does); INVALID when two do, saying to name one by its id."""
        made = self._makers(word)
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


def _says_template(text: str) -> bool:
    """Whether a file already says where it comes from (a file that does not read is left as it is)."""
    try:
        return "template" in tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return True
