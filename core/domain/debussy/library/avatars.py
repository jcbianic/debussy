"""avatars: the images an instance pulls from a library (ADR 0088; the fonds, ADR 0116). A source offers them in its `avatars/` folder, one file each, no
metadata, no folder around it; the instance has them at the same path, `avatars/<word>.<ext>`, which an agent's `persona.face` cites as it
is, and a line `[[avatar]]` of `library.toml` (committed) says where the file came from and at which version. Only the Director pulls, and
nothing is ever written over: the file of the instance is the reference.

A source may range its avatars in **collections**, one level of sub-folders (`avatars/<collection>/<word>.png`, ADR 0088 D1 amended); the
instance stays flat (`avatars/<word>.png`), the collection lives in the line's `path` alone.

    Upstream.avatars                the kind's handle, `Avatars(upstream)`: over the instance's repository (None: no instance) and the
                                    sources' copies the one upstream keeps, shared with every other kind
    .list()                         every avatar the sources offer and the instance has pulled, by name (`AvatarView`)
    .list(collection=None)          the same, only those of `collection` when given ("" : those outside any collection)
    .pull(names, caller, collection=)   avatars written at `avatars/<name>` at the version their source's copy holds, each with its line;
                                    the names pulled. With `collection`, also every avatar of it the instance lacks (those it has are
                                    skipped; NOT_FOUND (NO_COLLECTION) for a collection no source offers; REFUSED (AMBIGUOUS), naming both
                                    paths, when a name to write is offered at two paths of its source). NOT_FOUND (NO_AVATAR) for a name no source offers; INVALID for a suffix that is no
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
    offers(root)                    the files a source's folder offers in `avatars/` and one level below, by their path under it
                                    (`bach.png`, `musiciens/bach.png`: pure reading of a folder)"""

from __future__ import annotations

import builtins
import re
from pathlib import Path
from typing import TYPE_CHECKING

from debussy.kernel.caller import Caller
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.views import View
from debussy.library.model import SHORT, Line

if TYPE_CHECKING:
    from debussy.library.service import Declared, Offer, Upstream

FOLDER = "avatars"  # in a source, and in the instance
SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif")  # raster images: no `.svg` comes from outside
LIMIT = 2 * 1024 * 1024  # 2 MiB: the portraits in use weigh about 500 KB
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class AvatarView(View):
    """An avatar of a source's `avatars/` (state `offered`) or pulled into the instance's (`pulled`): its file's name, the source, the version
    it was pulled at (short; empty while offered), and `update`, the short id of the version its source holds when the image differs there
    (empty: it does not, or the source cannot say). `collection` is the sub-folder of `avatars/` it sits in at its source, empty outside any
    (ADR 0088 D1, amended)."""

    name: str
    source: str
    state: str
    version: str = ""
    update: str = ""
    collection: str = ""


def checked(name: str) -> str:
    """`name` as a file name of `avatars/` (no path, nothing hidden); INVALID otherwise."""
    if not NAME.fullmatch(name):
        raise invalid("BAD_AVATAR", f"{name!r} n'est pas un nom de fichier d'avatar (mot.png, sans dossier ni point au début)")
    return name


def offers(root: Path) -> dict[str, Path]:
    here = root / FOLDER
    if not here.is_dir():
        return {}
    found = {f.name: f for f in sorted(here.iterdir()) if f.is_file() and NAME.fullmatch(f.name)}
    for d in sorted(here.iterdir()):
        if d.is_dir() and NAME.fullmatch(d.name):
            found.update({f"{d.name}/{f.name}": f for f in sorted(d.iterdir()) if f.is_file() and NAME.fullmatch(f.name)})
    return found


def collection_of(path: str) -> str:
    """The collection a path of `avatars/` sits in: `avatars/musiciens/bach.png` is `musiciens`, `avatars/bach.png` none."""
    parts = path.split("/")
    return parts[-2] if len(parts) >= 3 and parts[-3] == FOLDER else ""


def declared(up: Upstream) -> Declared:
    """The kind `avatar` declared on `up`: what a source offers of it is counted there, whoever asks."""
    return up.declare(
        "avatar",
        check=checked,
        only="seul le Directeur tire un avatar dans l'instance (ADR 0088)",
        offered=offers,
        looks_for="avatar (avatars/)",
        limit=LIMIT,
    )


class Avatars:
    FOLDER = FOLDER  # where the instance keeps them, and a source
    SUFFIXES = SUFFIXES  # the raster images an avatar may be

    def __init__(self, upstream: Upstream):
        instance = upstream.file.parent if upstream.file is not None else None
        self._folder = instance / FOLDER if instance is not None else None
        self._w = upstream.gestures  # where the verbs write (ADR 0063, D3): the upstream's, over the instance's repository
        self._up = self.kind = declared(upstream)  # `kind`: the handle a persona pulled with its avatar writes the line by

    def list(self, collection: str | None = None) -> builtins.list[AvatarView]:
        found: dict[tuple[str, str], AvatarView] = {}
        for p in self._up.lines():
            c = collection_of(p.path)
            found[(c, p.name)] = AvatarView(
                name=p.name, source=p.source, state="pulled", version=p.version[:SHORT], update=self._up.moved(p), collection=c
            )
        pulled = {n for _, n in found}
        for o in self._up.offered(first=True):
            if o.name not in pulled:
                c = collection_of(o.path)
                found.setdefault((c, o.name), AvatarView(name=o.name, source=o.source, state="offered", collection=c))
        return [found[k] for k in sorted(found) if collection is None or k[0] == collection]

    def pull(self, names: builtins.list[str], caller: Caller, *, collection: str = "") -> builtins.list[str]:
        self._up.director(caller)
        self._up.writable()
        assert self._folder is not None
        offered = self._up.offered(first=True)
        by_name: dict[str, builtins.list[Offer]] = {}
        for o in offered:
            by_name.setdefault(o.name, []).append(o)
        unknown = [n for n in names if n not in by_name]
        if unknown:
            raise not_found(
                "NO_AVATAR", f"{', '.join(unknown)} : aucun avatar de ce nom ; offerts : {', '.join(sorted(by_name)) or 'aucun'}"
            )
        wanted = list(dict.fromkeys(names))
        for n in wanted:
            if (self._folder / n).exists():
                raise refused("EXISTS", f"{FOLDER}/{n} existe déjà dans le dépôt de l'instance : un avatar tiré n'écrase rien")
        if collection:
            members = [o for o in offered if collection_of(o.path) == collection]
            if not members:
                have = ", ".join(sorted({collection_of(o.path) for o in offered if collection_of(o.path)})) or "aucune"
                raise not_found("NO_COLLECTION", f"{collection} : aucune collection de ce nom ; offertes : {have}")
            for o in members:
                if o.name not in wanted and not (self._folder / o.name).exists():
                    wanted.append(o.name)
        chosen: dict[str, Offer] = {}
        for n in wanted:
            if not n.lower().endswith(SUFFIXES):
                raise invalid("BAD_AVATAR", f"{n} : un avatar est une image {', '.join(SUFFIXES)} (un .svg peut porter du script)")
            options = by_name[n]
            if len(options) > 1:
                where = " et ".join(o.path for o in options)
                raise refused("AMBIGUOUS", f"{n} est offert à deux chemins : {where} ; l'instance est à plat, rien n'est écrit")
            chosen[n] = options[0]
        read = {n: self._up.read(o) for n, o in chosen.items()}
        with self._w.gesture(f"avatar pull {', '.join(wanted)}", caller) as touched:
            folder = self._w.at(self._folder)
            if read:
                folder.mkdir(exist_ok=True)
            for n, (_, data) in read.items():
                (folder / n).write_bytes(data)
                touched(f"{FOLDER}/{n}")
            added = [Line(n, chosen[n].source, chosen[n].path, v) for n, (v, _) in read.items()]
            if added:
                self._up.record(*added)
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
            return self._up.read(line)[1]
        return self._up.take(name, None, lambda _: not_found("NO_AVATAR", f"{name} : aucune source n'offre cet avatar"))[2]

    def replace(self, name: str, caller: Caller) -> str:
        def write(_: Line, data: bytes) -> None:
            with self._w.gesture(f"avatar replace {name}", caller) as touched:
                (self._w.at(self._need_folder()) / name).write_bytes(data)
                touched(f"{FOLDER}/{name}")

        with self._w.gesture(f"avatar replace {name}", caller):
            self._up.renew(name, caller, write)
        return name

    def keep(self, name: str, caller: Caller) -> str:
        self._up.renew(name, caller)
        return name

    def _need_folder(self) -> Path:
        if self._folder is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où lire les avatars")
        return self._folder
