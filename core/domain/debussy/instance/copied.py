"""copied: a kind of the library the instance copies as data (ADR 0093, D3, D12), one mechanism for the palettes and the styles. A source
offers `<folder>/<word>.toml`, data only (a CSS beside it is never offered); the instance has the file at the same path of its repository,
copied byte for byte after the screen of trust, with a line `[[<kind>]]` of `library.toml` that says where it came from and at which
version. No id is emitted: the word is the name. Only the Director pulls, and nothing is written over. The kind brings its grammar
(`parse`: the fields of its view, INVALID `BAD_<KIND>` for a file that is not one) and its view.

    Copied(upstream, instance, kind, folder, parse, view, a=, the=, adr=)
                                    over the instance's library and its repository (None: no instance); `a`, `the`: the kind in words
                                    (« une palette », « la palette »); `adr`: the decision its refusals cite
    .list()                         the items pulled and those the sources offer, each as its view
    .preview(word, source)          the screen of an item of `source`, written nowhere; NOT_FOUND (NO_SOURCE, NO_<KIND>), INVALID (BAD_<KIND>)
    .pull(word, caller, source, version)
                                    the file written and its line kept; REFUSED `MOVED` when the source holds another version than the
                                    one shown, `EXISTS` for an item already there, `DIRECTOR` for a session
    offers(root, folder)            the files a source's folder offers in `folder`, by word (pure reading of a folder)"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.views import View
from debussy.library import SHORT, Line, Upstream

WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
LIMIT = 16 * 1024
SUFFIX = ".toml"


def offers(root: Path, folder: str) -> dict[str, Path]:
    here = root / folder
    return {f.stem: f for f in sorted(here.glob(f"*{SUFFIX}")) if f.is_file() and WORD.fullmatch(f.stem)} if here.is_dir() else {}


class Copied[V: View]:
    def __init__(
        self,
        upstream: Upstream,
        instance: Path | None,
        kind: str,
        folder: str,
        parse: Callable[[str], dict[str, Any]],
        view: Callable[..., V],
        *,
        a: str,
        the: str,
        adr: str,
    ):
        self._kind, self._name, self._parse, self._view, self._a, self._the = kind, folder, parse, view, a, the
        self._missing, self._bad = f"NO_{kind.upper()}", f"BAD_{kind.upper()}"
        self._lib = upstream.declare(  # what a source offers of the kind is counted there, whoever asks (copied, never pinned in place)
            kind,
            check=self._checked,
            only=f"seul le Directeur tire {a} dans l'instance (ADR 0093, {adr})",
            offered=lambda root: offers(root, folder),
            looks_for=f"{kind} ({folder}/)",
        )
        self._folder = instance / folder if instance is not None else None

    def _checked(self, word: str) -> str:
        if not WORD.fullmatch(word):
            raise invalid(self._bad, f"{word!r} n'est pas un mot de {self._kind} (minuscules, chiffres, - et _, sans dossier)")
        return word

    def list(self) -> list[V]:
        lines = {p.name: p for p in self._lib.lines()}
        found, offered = [self._pulled(p) for _, p in sorted(lines.items())], set[str]()
        for ref in self._lib.refs():
            root = self._lib.root(ref)
            for word, file in (offers(root, self._name) if root is not None else {}).items():
                path = file.relative_to(self._lib.copy(ref)).as_posix()
                if word in lines or word in offered:
                    continue
                try:
                    version, data = self._lib.blob(ref, path, LIMIT)
                    found.append(self._screen(word, ref, version, data))
                    offered.add(word)
                except DomainError:
                    continue  # a file that does not read is not offered: its preview says why
        return found

    def preview(self, word: str, source: str) -> V:
        return self._load(word, source)[2]

    def pull(self, word: str, caller: Caller, source: str, version: str = "") -> V:
        self._lib.director(caller)
        self._lib.writable()
        commit, text, shown = self._load(word, source)
        if version and not commit.startswith(version):
            raise refused(
                "MOVED",
                f"{source} est passée de {version} à {commit[:SHORT]} depuis l'écran : ce qui a été montré n'est plus ce que la source tient, rien n'est tiré",
            )
        if self._folder is None:
            raise refused("NO_INSTANCE", f"Debussy tourne sans instance : aucun dépôt où tirer {self._a}")
        file = self._folder / f"{word}{SUFFIX}"
        if file.exists() or any(p.name == word for p in self._lib.lines()):
            raise refused("EXISTS", f"{self._the} {word} ({self._name}/{word}{SUFFIX}) est déjà dans l'instance : le fichier fait foi")
        self._folder.mkdir(exist_ok=True)
        file.write_bytes(text)
        root = self._lib.root(source)
        here = (Path(root) / self._name).relative_to(self._lib.copy(source)).as_posix() + "/" if root is not None else f"{self._name}/"
        self._lib.edit(lambda refs, lines: (refs, [*lines, Line(word, source, f"{here}{word}{SUFFIX}", commit)]))
        return shown.model_copy(update={"state": "pulled"})

    def _load(self, word: str, source: str) -> tuple[str, bytes, V]:
        """(version, file, screen) of the item `word` of `source` at the version its copy holds."""
        refs = self._lib.refs()
        if source not in refs:
            raise not_found("NO_SOURCE", f"{source!r} n'est pas branchée ; les bibliothèques : {', '.join(refs) or 'aucune'}")
        root = self._lib.root(source)
        found = offers(root, self._name) if root is not None else {}
        if word not in found:
            raise not_found(self._missing, f"{source} n'offre pas de {self._kind} {word!r} ; elle offre : {', '.join(found) or 'rien'}")
        version, data = self._lib.blob(source, found[word].relative_to(self._lib.copy(source)).as_posix(), LIMIT)
        return version, data, self._screen(word, source, version, data)

    def _screen(self, word: str, source: str, version: str, data: bytes) -> V:
        try:
            given = self._parse(data.decode())
        except UnicodeDecodeError:
            raise invalid(self._bad, f"{source} : {word}{SUFFIX} n'est pas du texte UTF-8") from None
        return self._view(word=word, source=source, state="to_pull", version=version[:SHORT], **given)

    def _pulled(self, line: Line) -> V:
        """An item of the instance as its own file says it now."""
        base = self._view(word=line.name, source=line.source, state="pulled", version=line.version[:SHORT], update=self._lib.moved(line))
        here = self._folder / f"{line.name}{SUFFIX}" if self._folder is not None else None
        try:
            if here is None or not here.is_file():
                raise invalid(self._bad, f"{self._name}/{line.name}{SUFFIX} n'est plus dans le dépôt de l'instance")
            given = self._parse(here.read_text(encoding="utf-8"))
        except (DomainError, UnicodeDecodeError) as e:
            return base.model_copy(update={"problem": e.why if isinstance(e, DomainError) else "le fichier n'est pas du texte UTF-8"})
        return base.model_copy(update=given)
