"""instance: the instance Debussy runs for, as its own repository declares it (ADR 0015). Not a brick: every brick runs for it, none
owns it, and its definition is a versioned file of its repository, not a table of the ledger.

    # <the instance's repository>/debussy.toml
    [instance]
    id = "acme"                 # [a-z0-9][a-z0-9-]*, stable: it names the instance's state folder
    name = "Acme"               # what the console shows
    version = "0.1.0"           # the instance's own version, X.Y.Z, tagged vX.Y.Z in its repository
    icon = "imagery/logo.svg"   # optional: a file of the repository, by a relative path
    product = "acme/shop"       # the Product: the repository (owner/name) the instance moves forward
    dev = true                  # optional: a dev instance, which runs Debussy from its checkout and updates by its commits, not its tags

    find(Path.cwd())     the first folder from there up that holds a `debussy.toml`, or None
    read(folder)         its `Instance`; a bad file is INVALID, a folder without one NOT_FOUND
    debussy_version()    the version of Debussy that runs (its package's)

Only what every brick needs to know the instance it runs for (`Settings` reads it); what Debussy does for the instance (create it,
say what runs, its versions, its session, its restart) is the module `debussy.instance`."""

from __future__ import annotations

import re
import tomllib
from importlib.metadata import version
from pathlib import Path, PurePosixPath

from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.kernel.views import View

FILE = "debussy.toml"
ID = re.compile(r"[a-z0-9][a-z0-9-]*")
VERSION = re.compile(r"\d+\.\d+\.\d+")
PRODUCT = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


class Instance(View):
    folder: Path
    id: str
    name: str
    version: str
    icon: str | None = None
    product: str | None = None
    dev: bool = False


def find(start: Path) -> Path | None:
    for p in (start, *start.parents):
        if (p / FILE).is_file():
            return p
    return None


def read(folder: Path) -> Instance:
    path = folder / FILE
    if not path.is_file():
        raise not_found("NO_INSTANCE", f"{path} : aucune instance n'y est définie")
    try:
        data = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_INSTANCE_FILE", f"{path} : {e}") from None
    section = data.get("instance")

    def bad(why: str) -> DomainError:
        return invalid("BAD_INSTANCE", f"{path} : {why}")

    if not isinstance(section, dict):
        raise bad("pas de table [instance]")
    fields = {k: section.get(k) for k in ("id", "name", "version", "icon", "product", "dev")}
    if not isinstance(fields["id"], str) or not ID.fullmatch(fields["id"]):
        raise bad("id : minuscules, chiffres et -, selon [a-z0-9][a-z0-9-]*")
    if not isinstance(fields["name"], str) or not fields["name"].strip():
        raise bad("name : un texte non vide est attendu")
    if not isinstance(fields["version"], str) or not VERSION.fullmatch(fields["version"]):
        raise bad("version : X.Y.Z est attendu")
    icon = fields["icon"]
    if icon is not None and (not isinstance(icon, str) or PurePosixPath(icon).is_absolute() or ".." in PurePosixPath(icon).parts):
        raise bad("icon : un chemin relatif, dans le dossier de l'instance")
    product = fields["product"]
    if product is not None and (not isinstance(product, str) or not PRODUCT.fullmatch(product)):
        raise bad("product : un dépôt, owner/name")
    dev = fields["dev"]
    if dev is not None and not isinstance(dev, bool):
        raise bad("dev : true ou false")
    return Instance(
        folder=folder, id=fields["id"], name=fields["name"], version=fields["version"], icon=icon, product=product, dev=bool(dev)
    )


def debussy_version() -> str:
    return version("debussy")
