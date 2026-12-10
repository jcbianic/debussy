"""extension: the extensions an instance turns on, found by Python entry point and loaded at start (ADR 0057). The core never names an
extension: the instance does, in `debussy.toml`, and a package says it provides one.

    # <the instance's repository>/debussy.toml
    [extensions.<name>]         # present: on; the name is [a-z0-9][a-z0-9-]*
    enabled = false             # optional: off, as if absent (its configuration stays written)
    language = "fr"             # anything else is the extension's own configuration: kept as written, validated by the extension

    # the extension's package, in its pyproject.toml: the entry point's name is the extension's, its value a function `wire(debussy)`
    [project.entry-points."debussy.extensions"]
    <name> = "debussy_<name>:wire"

    Extensions().load(instance, debussy)   at start (`build`): each extension the instance declares is found and wired with `debussy`
    Extensions().report                    each declared extension and how it went: loaded, off, absent or failed, and why
    config(instance, name)                 an extension's own configuration (its table without `enabled`)
    folder(runtime, name)                  the folder an extension keeps its files in, `<runtime>/extensions/<name>/`, made on the way (card 446)
    console_layers(instance)               the console layers the extensions turned on bring, for `debussy start` to build the console with
    named_layers(instance)                 the same, by extension name (to say which layer broke the build)
    condemn / condemned / forgive          `<runtime>/extensions/.console.json`: the layers a build broke, `{for: <fingerprint of the sources
                                           and layers>, failed: {<name>: <cause>}}`; read at start, those extensions are `failed` (C3, 446)

    # its console layer, if it has one (a Nuxt layer, ADR 0057 D10): the folder `console/` of its package, found by a third entry point
    [project.entry-points."debussy.console"]
    <name> = "debussy_<name>"

An extension absent from the environment or at fault stays in the report and stops nothing, as a table of the instance that does not
read does not (ADR 0031, D5): `debussy instance show` says why. One installed and not declared is not loaded."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from importlib.metadata import entry_points
from importlib.util import find_spec
from pathlib import Path
from typing import Any, Literal

from debussy.kernel.instance import ID, Instance
from debussy.kernel.views import View

GROUP = "debussy.extensions"
CONSOLE_GROUP = "debussy.console"
RECORD = ".console.json"  # in `<runtime>/extensions/`: the dot cannot collide with an extension's name

Found = Callable[[], Mapping[str, Callable[[], Any]]]  # what provides extensions: their names, each the loader of its `wire`


class Extension(View):
    """A declared extension and how it went: `loaded`, `off` (`enabled = false`), `absent` (nothing provides it) or `failed`."""

    name: str
    state: Literal["loaded", "off", "absent", "failed"]
    why: str = ""


def discover() -> dict[str, Callable[[], Any]]:
    """The extensions the environment provides: the entry points of the group, by name, each loaded only when asked."""
    return {e.name: e.load for e in entry_points(group=GROUP)}


def discover_layers() -> dict[str, Path]:
    """The console layers the environment provides, by extension name: the folder `console/` of the package each entry point of the
    group names (found without importing it, so that an extension at fault does not stop the build)."""
    found: dict[str, Path] = {}
    for e in entry_points(group=CONSOLE_GROUP):
        try:
            spec = find_spec(e.value)
        except ImportError, ValueError:
            continue
        for place in spec.submodule_search_locations or [] if spec else []:
            if (Path(place) / "console").is_dir():
                found[e.name] = Path(place) / "console"
    return found


def named_layers(instance: Instance | None, found: Callable[[], Mapping[str, Path]] = discover_layers) -> dict[str, Path]:
    """The console layers of the extensions the instance turns on (declared, not `enabled = false`) and whose package brings one, by
    name, in the order the instance declares them."""
    wanted = {n: t for n, t in declared(instance).items() if isinstance(t, dict) and t.get("enabled", True) is not False}
    provided = found() if wanted else {}
    return {n: provided[n] for n in wanted if n in provided}


def console_layers(instance: Instance | None, found: Callable[[], Mapping[str, Path]] = discover_layers) -> tuple[Path, ...]:
    """The folders of `named_layers`. The console is built with these and no other: an extension turned off adds nothing to it."""
    return tuple(named_layers(instance, found).values())


def _record(runtime: Path) -> Path:
    return runtime / "extensions" / RECORD


def condemn(runtime: Path, built_for: str, failed: Mapping[str, str]) -> None:
    """Record that the console built for `built_for` (the fingerprint of its sources and layers) broke, and which extensions' layers did."""
    _record(runtime).parent.mkdir(parents=True, exist_ok=True)
    _record(runtime).write_text(json.dumps({"for": built_for, "failed": dict(failed)}))


def condemned(runtime: Path) -> dict[str, Any]:
    """What `condemn` recorded: `{for, failed}`; nothing recorded, or a record that does not read, is `{}`."""
    try:
        record = json.loads(_record(runtime).read_text())
    except OSError, ValueError:
        return {}
    return record if isinstance(record, dict) and isinstance(record.get("for"), str) and isinstance(record.get("failed"), dict) else {}


def forgive(runtime: Path) -> None:
    """A console built with its layers serves: nothing is condemned any more."""
    _record(runtime).unlink(missing_ok=True)


def declared(instance: Instance | None) -> dict[str, dict[str, Any] | str]:
    """What the instance declares, by name: its table, or why it does not read (a table that does not read is reported, never raised)."""
    raw = instance.extensions if instance else None
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        return {"extensions": "une table est attendue, [extensions.<nom>]"}
    found: dict[str, dict[str, Any] | str] = {}
    for name, table in raw.items():
        if not isinstance(name, str) or not ID.fullmatch(name):
            found[str(name)] = "le nom d'une extension : minuscules, chiffres et -, selon [a-z0-9][a-z0-9-]*"
        elif not isinstance(table, dict):
            found[name] = f"une table est attendue, [extensions.{name}]"
        elif not isinstance(table.get("enabled", True), bool):
            found[name] = "enabled : true ou false"
        else:
            found[name] = table
    return found


def config(instance: Instance | None, name: str) -> dict[str, Any]:
    """An extension's own configuration: its table as written, without `enabled`. Empty when it is not declared."""
    table = declared(instance).get(name)
    return {k: v for k, v in table.items() if k != "enabled"} if isinstance(table, dict) else {}


def folder(runtime: Path, name: str) -> Path:
    """`<runtime>/extensions/<name>/`, made: the one place an extension keeps its files. The core holds the convention, the extension
    keeps to it (writing elsewhere stays possible, ADR 0018: review holds it). A name outside `ID` is refused: no `../`."""
    if not ID.fullmatch(name):
        raise ValueError(f"le nom d'une extension : minuscules, chiffres et -, selon [a-z0-9][a-z0-9-]*, pas {name!r}")
    path = runtime / "extensions" / name
    path.mkdir(parents=True, exist_ok=True)
    return path


class Extensions:
    """The instance's extensions, loaded once at start: `load` fills `report`."""

    def __init__(self) -> None:
        self.report: tuple[Extension, ...] = ()

    def load(self, instance: Instance | None, debussy: object, found: Found = discover, faults: Mapping[str, str] | None = None) -> None:
        """Find and wire each extension the instance declares and turns on, handing it `debussy` (every brick, and the settings).
        Whatever goes wrong with one is its entry in `report`; the others load all the same. One in `faults` (its layer broke the
        console's build, `condemned`) is `failed` with that cause and is not wired."""
        wanted = declared(instance)
        provided = found() if wanted else {}
        report = []
        for name, table in wanted.items():
            if isinstance(table, str):
                report.append(Extension(name=name, state="failed", why=table))
            elif table.get("enabled", True) is False:
                report.append(Extension(name=name, state="off"))
            elif faults and name in faults:
                report.append(Extension(name=name, state="failed", why=faults[name]))
            elif name not in provided:
                why = f"aucun paquet installé n'expose le point d'entrée {name!r} du groupe {GROUP}"
                report.append(Extension(name=name, state="absent", why=why))
            else:
                report.append(self._wire(name, provided[name], debussy))
        self.report = tuple(report)

    @staticmethod
    def _wire(name: str, load: Callable[[], Any], debussy: object) -> Extension:
        try:
            wire = load()
        except Exception as e:  # an extension's own import may fail in any way: it is reported, never fatal
            return Extension(name=name, state="failed", why=f"ne se charge pas : {e}")
        if not callable(wire):
            return Extension(name=name, state="failed", why="son point d'entrée ne désigne pas une fonction wire(debussy)")
        try:
            wire(debussy)
        except Exception as e:
            return Extension(name=name, state="failed", why=f"ne démarre pas : {e}")
        return Extension(name=name, state="loaded")
