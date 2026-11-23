"""avatars: the images an instance pulls from a library (ADR 0088). A source offers them in its `avatars/` folder, one file each, no
metadata, no folder around it; the instance has them at the same path, `avatars/<word>.<ext>`, which an agent's `persona.face` cites as it
is, and a line `[[avatar]]` of `library.toml` (committed) says where the file came from and at which version. Only the Director pulls, and
nothing is ever written over: the file of the instance is the reference.

    Avatars(instance, runtime, fetch=, refresh=)    over the instance's repository (None: no instance) and the runtime that keeps the
                                    sources' copies, shared with the skills' library
    .list()                         every avatar the sources offer and the instance has pulled, by name (`AvatarView`)
    .pull(names, caller)            avatars written at `avatars/<name>` at the version their source's copy holds, each with its line;
                                    the names pulled. NOT_FOUND (NO_AVATAR) for a name no source offers; INVALID for a suffix that is no
                                    raster image (the `.svg` of a stranger could carry a script) and for a file over 2 MiB; REFUSED
                                    (EXISTS) when `avatars/<name>` is there already. Nothing is written unless every name passes
    .updates()                      the pulled avatars whose image changed in their source (`update` set): what waits for the Director
    .image(name); .upstream(name)   the instance's image, and the source's at the version it holds, as bytes (the first source that offers
                                    it when it is not pulled yet, to see it before pulling)
    .replace(name, caller)          the instance's image written over by the source's (size checked again) and the line moved to that
                                    version; the name. REFUSED (CURRENT) when the source holds no other image, NOT_FOUND (NO_AVATAR)
                                    for a name not pulled
    .keep(name, caller)             the line moved to the source's version, the file left as it is: the version the Director last saw
                                    (it is no « ignore »: the next change in the source is a signal again)
    offers(root)                    the files a source's folder offers in `avatars/`, by name (pure reading of a folder)"""

from __future__ import annotations

import builtins
import re
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from debussy.agent.views import AvatarView
from debussy.kernel.caller import Caller
from debussy.kernel.errors import invalid, not_found, refused
from debussy.library import FILE, SHORT, Declared, Line, Upstream

FOLDER = "avatars"  # in a source, and in the instance
SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif")  # raster images: no `.svg` comes from outside
LIMIT = 2 * 1024 * 1024  # 2 MiB: the portraits in use weigh about 500 KB
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def checked(name: str) -> str:
    """`name` as a file name of `avatars/` (no path, nothing hidden); INVALID otherwise."""
    if not NAME.fullmatch(name):
        raise invalid("BAD_AVATAR", f"{name!r} n'est pas un nom de fichier d'avatar (mot.png, sans dossier ni point au début)")
    return name


def offers(root: Path) -> dict[str, Path]:
    here = root / FOLDER
    return {f.name: f for f in sorted(here.iterdir()) if f.is_file() and NAME.fullmatch(f.name)} if here.is_dir() else {}


def declared(up: Upstream) -> Declared:
    """The kind `avatar` declared on `up`: what a source offers of it is counted there, whoever asks."""
    return up.declare(
        "avatar",
        check=checked,
        only="seul le Directeur tire un avatar dans l'instance (ADR 0088)",
        offered=offers,
        looks_for="avatar (avatars/)",
    )


class Avatars:
    def __init__(
        self,
        instance: Path | None,
        runtime: Path,
        *,
        fetch: Callable[[str, Path], None] | None = None,
        refresh: Callable[[Path], None] | None = None,
        upstream: Upstream | None = None,
    ):
        self._folder = instance / FOLDER if instance is not None else None
        shared = upstream or Upstream(instance / FILE if instance is not None else None, runtime / "library", fetch=fetch, refresh=refresh)
        self._up = declared(shared)

    def list(self) -> list[AvatarView]:
        pulled = {p.name: p for p in self._up.lines()}
        found = {
            n: AvatarView(name=n, source=p.source, state="pulled", version=p.version[:SHORT], update=self._up.moved(p))
            for n, p in pulled.items()
        }
        for name, ref in self._offered().items():
            found.setdefault(name, AvatarView(name=name, source=ref, state="offered"))
        return [found[n] for n in sorted(found)]

    def pull(self, names: builtins.list[str], caller: Caller) -> builtins.list[str]:
        self._up.director(caller)
        self._up.writable()
        assert self._folder is not None
        offered = self._offered()
        unknown = [n for n in names if n not in offered]
        if unknown:
            raise not_found(
                "NO_AVATAR", f"{', '.join(unknown)} : aucun avatar de ce nom ; offerts : {', '.join(sorted(offered)) or 'aucun'}"
            )
        wanted = list(dict.fromkeys(names))
        for n in wanted:
            if not n.lower().endswith(SUFFIXES):
                raise invalid("BAD_AVATAR", f"{n} : un avatar est une image {', '.join(SUFFIXES)} (un .svg peut porter du script)")
            if (self._folder / n).exists():
                raise refused("EXISTS", f"{FOLDER}/{n} existe déjà dans le dépôt de l'instance : un avatar tiré n'écrase rien")
        read = {n: self._up.blob(offered[n], f"{self._path(offered[n], n)}", LIMIT) for n in wanted}
        self._folder.mkdir(exist_ok=True)
        for n, (_, data) in read.items():
            (self._folder / n).write_bytes(data)
        added = [Line(n, offered[n], self._path(offered[n], n), v) for n, (v, _) in read.items()]
        self._up.edit(lambda refs, lines: (refs, [*lines, *added]))
        return wanted

    def updates(self) -> builtins.list[AvatarView]:
        return [v for v in self.list() if v.update]

    def image(self, name: str) -> bytes:
        here = self._need_folder() / checked(name)
        if not here.is_file():
            raise not_found("NO_AVATAR", f"{FOLDER}/{name} n'est pas dans le dépôt de l'instance")
        return here.read_bytes()

    def upstream(self, name: str) -> bytes:
        line = next((p for p in self._up.lines() if p.name == name), None)
        if line is not None:
            return self._up.blob(line.source, line.path, LIMIT)[1]
        ref = self._offered().get(name)
        if ref is None:
            raise not_found("NO_AVATAR", f"{name} : aucune source n'offre cet avatar")
        return self._up.blob(ref, self._path(ref, name), LIMIT)[1]

    def replace(self, name: str, caller: Caller) -> str:
        line = self._moved(name, caller)
        version, data = self._up.blob(line.source, line.path, LIMIT)
        (self._need_folder() / name).write_bytes(data)
        self._move(line, version)
        return name

    def keep(self, name: str, caller: Caller) -> str:
        line = self._moved(name, caller)
        self._move(line, self._up.head(line.source) or line.version)
        return name

    def _need_folder(self) -> Path:
        if self._folder is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où lire les avatars")
        return self._folder

    def _line(self, name: str) -> Line:
        line = next((p for p in self._up.lines() if p.name == name), None)
        if line is None:
            raise not_found("NO_AVATAR", f"{name} n'est pas un avatar tiré d'une bibliothèque")
        return line

    def _moved(self, name: str, caller: Caller) -> Line:
        """The line of `name` when its source holds another image; only the Director chooses."""
        self._up.director(caller)
        self._up.writable()
        line = self._line(name)
        if not self._up.moved(line):
            raise refused("CURRENT", f"{name} : la source ne tient pas d'autre image que celle de l'instance")
        return line

    def _move(self, line: Line, version: str) -> None:
        self._up.edit(lambda refs, lines: (refs, [replace(p, version=version) if p.name == line.name else p for p in lines]))

    def _path(self, ref: str, name: str) -> str:
        """The path of the avatar `name` in the repository behind the source `ref`: the source's folder, then `avatars/`."""
        root = self._up.root(ref)
        copy = self._up.copy(ref)
        return (root / FOLDER / name).relative_to(copy).as_posix() if root is not None else f"{FOLDER}/{name}"

    def _offered(self) -> dict[str, str]:
        """Each name a plugged source offers and the source that does, the first plugged winning."""
        found: dict[str, str] = {}
        for ref in self._up.refs():
            if (root := self._up.root(ref)) is not None:
                for name in offers(root):
                    found.setdefault(name, ref)
        return found
