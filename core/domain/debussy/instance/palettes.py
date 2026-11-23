"""palettes: the palettes an instance pulls from a library (ADR 0093, D3, D6). A source offers `palettes/<word>.toml`, data only (its CSS,
if it has any, is never offered); the instance has the file at the same path of its repository, copied byte for byte after the screen
of trust, with a line `[[palette]]` of `library.toml` that says where it came from and at which version. No id is emitted: the word is
the name. Only the Director pulls, and nothing is written over.

    Palettes(upstream, instance)    over the instance's library and its repository (None: no instance)
    .list()                         the palettes pulled and those the sources offer, each with its tokens (`PaletteView`)
    .preview(word, source)          the screen of a palette of `source`, written nowhere; NOT_FOUND (NO_SOURCE, NO_PALETTE), INVALID (BAD_PALETTE)
    .pull(word, caller, source, version)
                                    the file written and its line kept; REFUSED `MOVED` when the source holds another version than the
                                    one shown, `EXISTS` for a palette already there, `DIRECTOR` for a session
    offers(root)                    the files a source's folder offers in `palettes/`, by word (pure reading of a folder)"""

from __future__ import annotations

from pathlib import Path

from debussy.instance.palette import LIMIT, WORD, PaletteView, checked_word, parse
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import SHORT, Declared, Line, Upstream

FOLDER = "palettes"  # in a source, and in the instance
SUFFIX = ".toml"


def offers(root: Path) -> dict[str, Path]:
    here = root / FOLDER
    return {f.stem: f for f in sorted(here.glob(f"*{SUFFIX}")) if f.is_file() and WORD.fullmatch(f.stem)} if here.is_dir() else {}


def declared(up: Upstream) -> Declared:
    """The kind `palette` declared on `up`: what a source offers of it is counted there, whoever asks (copied, never pinned in place)."""
    return up.declare(
        "palette",
        check=checked_word,
        only="seul le Directeur tire une palette dans l'instance (ADR 0093, D3)",
        offered=offers,
        looks_for="palette (palettes/)",
    )


class Palettes:
    def __init__(self, upstream: Upstream, instance: Path | None):
        self._lib = declared(upstream)
        self._folder = instance / FOLDER if instance is not None else None

    def list(self) -> list[PaletteView]:
        lines = {p.name: p for p in self._lib.lines()}
        found = [self._pulled(p) for _, p in sorted(lines.items())]
        for ref in self._lib.refs():
            root = self._lib.root(ref)
            for word, file in (offers(root) if root is not None else {}).items():
                path = file.relative_to(self._lib.copy(ref)).as_posix()
                if word in lines or any(v.word == word and v.state == "to_pull" for v in found):
                    continue
                try:
                    found.append(self._shown(word, ref, path)[1])
                except DomainError:
                    continue  # a file that does not read is not offered: its preview says why
        return found

    def preview(self, word: str, source: str) -> PaletteView:
        return self._load(word, source)[2]

    def pull(self, word: str, caller: Caller, source: str, version: str = "") -> PaletteView:
        self._lib.director(caller)
        self._lib.writable()
        commit, text, shown = self._load(word, source)
        if version and not commit.startswith(version):
            raise refused(
                "MOVED",
                f"{source} est passée de {version} à {commit[:SHORT]} depuis l'écran : ce qui a été montré n'est plus ce que la source tient, rien n'est tiré",
            )
        folder = self._need_folder()
        if (folder / f"{word}{SUFFIX}").exists() or any(p.name == word for p in self._lib.lines()):
            raise refused("EXISTS", f"la palette {word} ({FOLDER}/{word}{SUFFIX}) est déjà dans l'instance : le fichier fait foi")
        folder.mkdir(exist_ok=True)
        (folder / f"{word}{SUFFIX}").write_bytes(text)
        path = f"{self._path(source)}{word}{SUFFIX}"
        self._lib.edit(lambda refs, lines: (refs, [*lines, Line(word, source, path, commit)]))
        return shown.model_copy(update={"state": "pulled"})

    def _need_folder(self) -> Path:
        if self._folder is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où tirer une palette")
        return self._folder

    def _path(self, source: str) -> str:
        root = self._lib.root(source)
        return (Path(root) / FOLDER).relative_to(self._lib.copy(source)).as_posix() + "/" if root is not None else f"{FOLDER}/"

    def _load(self, word: str, source: str) -> tuple[str, bytes, PaletteView]:
        """(version, file, screen) of the palette `word` of `source` at the version its copy holds."""
        refs = self._lib.refs()
        if source not in refs:
            raise not_found("NO_SOURCE", f"{source!r} n'est pas branchée ; les bibliothèques : {', '.join(refs) or 'aucune'}")
        root = self._lib.root(source)
        found = offers(root) if root is not None else {}
        if word not in found:
            raise not_found("NO_PALETTE", f"{source} n'offre pas de palette {word!r} ; elle offre : {', '.join(found) or 'aucune'}")
        path = found[word].relative_to(self._lib.copy(source)).as_posix()
        version, data = self._lib.blob(source, path, LIMIT)
        return version, data, self._screen(word, source, version, data)

    def _screen(self, word: str, source: str, version: str, data: bytes) -> PaletteView:
        try:
            name, light, dark = parse(data.decode())
        except UnicodeDecodeError:
            raise invalid("BAD_PALETTE", f"{source} : {word}{SUFFIX} n'est pas du texte UTF-8") from None
        return PaletteView(word=word, source=source, state="to_pull", name=name, version=version[:SHORT], light=light, dark=dark)

    def _shown(self, word: str, source: str, path: str) -> tuple[str, PaletteView]:
        version, data = self._lib.blob(source, path, LIMIT)
        return version, self._screen(word, source, version, data)

    def _pulled(self, line: Line) -> PaletteView:
        """A palette of the instance as its own file says it now."""
        base = PaletteView(word=line.name, source=line.source, state="pulled", version=line.version[:SHORT], update=self._lib.moved(line))
        here = self._folder / f"{line.name}{SUFFIX}" if self._folder is not None else None
        try:
            if here is None or not here.is_file():
                raise invalid("BAD_PALETTE", f"{FOLDER}/{line.name}{SUFFIX} n'est plus dans le dépôt de l'instance")
            name, light, dark = parse(here.read_text(encoding="utf-8"))
        except (DomainError, UnicodeDecodeError) as e:
            return base.model_copy(update={"problem": e.why if isinstance(e, DomainError) else "le fichier n'est pas du texte UTF-8"})
        return base.model_copy(update={"name": name, "light": light, "dark": dark})
