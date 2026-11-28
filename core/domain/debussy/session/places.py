"""places: the keys of a place, pure. A session's folder crosses the runner's seam as a key, never as an absolute path, so that
the machine that runs it may be another than the one that decided it (T4.1 of the workshop).

A key is `<root>:<relative>`: the root is a name (`instance`, `runtime`, or `local`, a folder under no root, read on the machine
that runs), the relative part never starts with `/` and never climbs (`..`). `keyed` makes a key of a path, `located` makes a path of
a key; both are given the roots, `{name: folder}`, at the wiring. `local:` is an absolute path in disguise: T4.2 must refuse it for a
session at the atelier, or the guard against absolute paths lets through what it forbids. Interface: `PlaceKey`, `keyed`, `located`, `is_key`, `well_formed`."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Mapping
from typing import NewType

from debussy.kernel.errors import invalid

PlaceKey = NewType("PlaceKey", str)

LOCAL = "local"
_KEY = re.compile(r"^([a-z][a-z0-9_-]*):(.*)$", re.S)


def _split(key: str) -> tuple[str, str] | None:
    m = _KEY.match(key)
    return (m.group(1), m.group(2)) if m else None


def is_key(text: str) -> bool:
    """Whether `text` is written as a key (`racine:relatif`, the root a lowercase name) and not as a path: a relative path that holds a
    colon says so with `./`."""
    return _split(text) is not None


def well_formed(key: str) -> bool:
    """Whether `key` is empty or a key whose relative part holds no `/` in head, no `..`, no empty step."""
    if not key:
        return True
    parts = _split(key)
    if parts is None:
        return False
    rel = parts[1]
    return not rel or (not rel.startswith("/") and all(step not in ("", "..") for step in rel.split("/")))


type Roots = Mapping[str, str]
"""Where each root of a key is on this machine, an absolute path."""


def _under(where: str, base: str) -> bool:
    return where == base or where.startswith(base.rstrip("/") + "/")


def keyed(path: str, roots: Roots) -> PlaceKey:
    """The key of `path`: the longest root that holds it wins, a path under none is `local:`; a key is returned as it is (invalid
    `PLACE` if it climbs), `""` as `""`; `path` is absolute (the caller makes a relative one so, where it is told)."""
    if not path:
        return PlaceKey(path)
    if _split(path) is not None:
        if not well_formed(path):
            raise invalid("PLACE", f"lieu {path!r} : un chemin relatif ne remonte pas et ne commence pas par « / »")
        return PlaceKey(path)
    where = posixpath.normpath(path)
    best = ""
    for name, root in roots.items():
        base = posixpath.normpath(root)
        if _under(where, base) and (not best or len(base) > len(posixpath.normpath(roots[best]))):
            best = name
    if not best:
        return PlaceKey(f"{LOCAL}:{where.lstrip('/')}")
    rel = posixpath.relpath(where, posixpath.normpath(roots[best]))
    return PlaceKey(f"{best}:{'' if rel == '.' else rel}")


def located(key: str, roots: Roots) -> str:
    """The path of `key` on this machine. What is no key (an absolute path a former row kept, `""`) is returned as it is; a root nobody
    gave, or a relative part that climbs, is invalid (`PLACE`)."""
    parts = _split(key) if key else None
    if parts is None:
        return key
    name, rel = parts
    if not well_formed(key):
        raise invalid("PLACE", f"lieu {key!r} : un chemin relatif ne remonte pas et ne commence pas par « / »")
    if name == LOCAL:
        return "/" + rel
    if name not in roots:
        raise invalid("PLACE", f"lieu {key!r} : pas de racine {name!r} sur cette machine")
    return posixpath.join(roots[name], rel) if rel else roots[name]
