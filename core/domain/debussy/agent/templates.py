"""templates: the agent templates the Debussy package carries and the instance pulls (ADR 0032, D6 bis; ADR 0042, D1 bis). A template
is an agent's file, complete, named by the role it plays (`templates/<id>.toml`), that notes its own reference (`template = "<id>@<n>"`).
Pulling copies it verbatim into the instance's `agents/`: the Director's act, refused where a file is, never done by `init` nor at start;
from then on the file is the agent's.

    Templates(agents, source=)    over the instance's `agents/` folder (None: no instance) and the folder of templates
    .list()                       each template and where the instance stands with it (`TemplateView`)
    .pull(id, caller)             the template copied into `agents/<id>.toml`; not found, refused to a session, to an existing file
    .diff(id)                     the instance's file against the template, line by line
    .cited()                      the commands the instance's files cite (`Citation`), for the CLI to check against its own
    .unfilled(posts)              the agents of `posts` with no file, whose id is a template's"""

from __future__ import annotations

import builtins
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from debussy.agent import learning
from debussy.agent.identity import AGENTS, cited
from debussy.agent.views import AgentPost, Citation, TemplateView, Unfilled
from debussy.kernel.caller import Caller
from debussy.kernel.errors import not_found, refused

PACKAGE = Path(__file__).parent / "templates"


def _reference(text: str) -> str:
    """The reference a file's text says it was pulled from (`<id>@<n>`); empty when it says none or does not read."""
    try:
        ref = tomllib.loads(text).get("template", "")
    except tomllib.TOMLDecodeError:
        return ""
    return ref if isinstance(ref, str) else ""


class Templates:
    def __init__(self, agents: Path | None, source: Path | None = None):
        self._agents, self._source = agents, source or PACKAGE

    def list(self) -> builtins.list[TemplateView]:
        return [self._view(id) for id in self._ids()]

    def pull(self, id: str, caller: Caller) -> TemplateView:
        """The template `id` written as the instance's agent, not committed. Refused to a session (the Director's act), when no
        instance runs and when `agents/<id>.toml` exists (it is the agent's: `diff` shows the gap); NOT_FOUND for no such template."""
        if caller.kind != "director":
            raise refused("DIRECTOR", "seul le Directeur tire un template d'agent (ADR 0032, D6 bis)")
        text = self._text(id)
        if self._agents is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où écrire l'agent")
        path = self._agents / f"{id}.toml"
        if path.exists():
            raise refused("EXISTS", f"{AGENTS}/{id}.toml existe déjà : le fichier fait foi : son écart avec le template se lit par un diff")
        self._agents.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return self._view(id)

    def diff(self, id: str) -> builtins.list[str]:
        """The file of the agent `id` against its template, unified, line by line (empty: identical)."""
        text, path = self._text(id), self._file(id)
        if path is None:
            raise not_found("NO_FILE", f"{AGENTS}/{id}.toml n'existe pas : rien à comparer : tirez d'abord le template")
        return learning.diff(path.read_text(), text, f"{AGENTS}/{id}.toml", "template")

    def cited(self) -> builtins.list[Citation]:
        """The commands each file of the instance's agents cites, in the order of its text."""
        files = sorted(self._agents.glob("*.toml")) if self._agents is not None and self._agents.is_dir() else []
        return [
            Citation(agent=f.stem, command="debussy " + " ".join(words), words=words, options=options)
            for f in files
            for words, options in cited(f.read_text())
        ]

    def unfilled(self, posts: Sequence[AgentPost]) -> builtins.list[Unfilled]:
        """The agents holding a post (`posts`) that have no file in the instance but have a template of their id: one each."""
        held: dict[str, list[str]] = {}
        for p in posts:
            held.setdefault(p.agent, []).append(f"{p.post} ({p.scope_name})")
        ids: set[str] = set(self._ids())
        return [
            Unfilled(agent=a, template=self._view(a).template, posts=names)
            for a, names in sorted(held.items())
            if a in ids and self._file(a) is None
        ]

    def _ids(self) -> builtins.list[str]:
        return sorted(f.stem for f in self._source.glob("*.toml"))

    def _text(self, id: str) -> str:
        path = self._source / f"{id}.toml"
        if not path.is_file():
            raise not_found("NO_TEMPLATE", f"pas de template {id!r} ; ceux que Debussy porte : {', '.join(self._ids())}")
        return path.read_text()

    def _file(self, id: str) -> Path | None:
        path = self._agents / f"{id}.toml" if self._agents is not None else None
        return path if path is not None and path.is_file() else None

    def _view(self, id: str) -> TemplateView:
        text = self._text(id)
        ref = _reference(text)
        version = int(ref.partition("@")[2] or 1)
        function = tomllib.loads(text).get("function", "")
        file = self._file(id)
        pulled = _reference(file.read_text()) if file is not None else ""
        state: Literal["to_pull", "current", "behind", "own"]
        if file is None:
            state = "to_pull"
        elif pulled.partition("@")[0] != id:
            state = "own"
        else:
            state = "current" if int(pulled.partition("@")[2]) >= version else "behind"
        return TemplateView(id=id, version=version, template=ref or f"{id}@1", function=function, state=state, pulled=pulled)
