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

    [shortcuts]                 # optional: the console's shortcuts the instance chooses, by command id (ADR 0024)
    palette = ["meta+k", "?"]   # a chord or two plain keys one after the other ("g s"); several; false: none
    go.sessions = "g s"         # a nested table is a dotted id: [shortcuts.go] sessions = "g s" says the same

    find(Path.cwd())     the first folder from there up that holds a `debussy.toml`, or None
    read(folder)         its `Instance`; a bad file is INVALID, a folder without one NOT_FOUND
    debussy_version()    the version of Debussy that runs (its package's)

Only what every brick needs to know the instance it runs for (`Settings` reads it); what Debussy does for the instance (create it,
say what runs, its versions, its session, its restart) is the module `debussy.instance`."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path, PurePosixPath

from pydantic import BaseModel

from debussy.kernel.errors import DomainError, invalid, not_found

FILE = "debussy.toml"
ID = re.compile(r"[a-z0-9][a-z0-9-]*")
COMMAND = re.compile(r"[a-z0-9][a-z0-9_-]*(\.[a-z0-9][a-z0-9_-]*)*")  # a command of the console, a dotted id: go.sessions, palette
VERSION = re.compile(r"\d+\.\d+\.\d+")
PRODUCT = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
MODIFIERS = ("ctrl", "alt", "shift", "meta")  # in this order in a shortcut; meta is ⌘ on macOS, Ctrl elsewhere
ARROWS = ("arrowup", "arrowdown", "arrowleft", "arrowright")
BY_POSITION = {"escape", "enter", "tab", "backspace", "delete", *ARROWS, *(f"f{n}" for n in range(1, 13))}  # alt + these: by position
NAMED = BY_POSITION | {"home", "end", "pageup", "pagedown"}


class Instance(BaseModel):
    folder: Path
    id: str
    name: str
    version: str
    icon: str | None = None
    product: str | None = None
    dev: bool = False
    shortcuts: dict[str, list[str]] = {}  # the console's shortcuts the instance chooses, by command id, normalized; []: none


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
    keys = data.get("shortcuts", {})
    if not isinstance(keys, dict):
        raise bad("shortcuts : une table est attendue, [shortcuts]")
    return Instance(
        folder=folder,
        id=fields["id"],
        name=fields["name"],
        version=fields["version"],
        icon=icon,
        product=product,
        dev=bool(dev),
        shortcuts=shortcuts(keys, bad),
    )


def shortcuts(table: dict[str, object], bad: Callable[[str], DomainError]) -> dict[str, list[str]]:
    """The `[shortcuts]` table, by command id (a nested table is a dotted id), each normalized: one key or several, `false` for
    none. A key given to two commands is refused: the instance chooses, it does not leave the console to pick."""
    chosen: dict[str, list[str]] = {}
    for command, value in _flat(table):
        if not COMMAND.fullmatch(command):
            raise bad(f"shortcuts.{command} : un id de commande, en minuscules, chiffres, - et . (go.sessions)")
        if value is False:
            texts: list[str] = []
        elif isinstance(value, str):
            texts = [value]
        elif isinstance(value, list) and all(isinstance(t, str) for t in value):
            texts = value
        else:
            raise bad(f"shortcuts.{command} : un raccourci, une liste de raccourcis, ou false")
        read = [_shortcut(t) for t in texts]
        unread = [repr(t) for t, k in zip(texts, read, strict=True) if k is None]
        if unread:
            raise bad(
                f"shortcuts.{command} : {', '.join(unread)} ne se lit pas ; une touche et ses modificateurs (meta+k, ?, ctrl+alt+b) "
                "ou deux touches l'une après l'autre (g s)"
            )
        chosen[command] = list(dict.fromkeys(k for k in read if k))
    owners: dict[str, str] = {}
    for command, keys in chosen.items():
        for k in keys:
            if k in owners:
                raise bad(f"shortcuts : « {k} » est donné à {owners[k]} et à {command}")
            owners[k] = command
    return chosen


def _flat(table: dict[str, object], prefix: str = "") -> list[tuple[str, object]]:
    return [
        pair
        for key, value in table.items()
        for pair in (_flat(value, f"{prefix}{key}.") if isinstance(value, dict) else [(f"{prefix}{key}", value)])
    ]


def _shortcut(text: str) -> str | None:
    """A shortcut as the console binds it (`meta+k`, `?`, `g s`), or None when the text is none: a key and its modifiers, or two plain
    keys one after the other. Letters have no case (`shift+a` for a capital); with alt, a key is read by its position, so it must be a
    letter, a digit, an F key, an arrow or one of escape, enter, tab, backspace, delete."""
    steps = text.lower().split()
    if len(steps) == 2:
        return " ".join(steps) if all(_plain(s) and s not in "-_" for s in steps) else None
    if len(steps) != 1:
        return None
    *mods, key = steps[0].split("+")
    if len(set(mods)) != len(mods) or not set(mods) <= set(MODIFIERS) or not (_plain(key) or key in NAMED):
        return None
    if "alt" in mods and not (re.fullmatch(r"[a-z0-9]", key) or key in BY_POSITION):
        return None
    return "+".join([*(m for m in MODIFIERS if m in mods), key])


def _plain(key: str) -> bool:
    return len(key) == 1 and key.isprintable() and not key.isspace() and key != "+"


def debussy_version() -> str:
    return version("debussy")
