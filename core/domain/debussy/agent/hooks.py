"""hooks: the hooks the instance defines, `hooks.toml` at its root (ADR 0118; an adapter: it reads a file and checks the scripts it names).
One table per hook, named by `identity.SERVER`'s grammar, defined by three keys and no other, all required. An agent's file names a hook, never
defines one. It is read again only when its `stat` moves (`Catalogue`), so a hook added there is given at the next launch with no restart.

    [no-full-tests]                              # the name
    event   = "PreToolUse"                       # PreToolUse | PostToolUse
    matcher = "Bash"                             # the tools it watches, one line; "*" for all
    command = "instance:hooks/no-full-tests.py"  # a key of place under `instance:`: an executable script, run by its shebang, no arguments, no shell

    Hooks(root).read()           (the hooks by name, why the file is unreadable): a file that is unreadable defines nothing, as a whole,
                                 and says why; no file defines nothing and says nothing
    Hooks(root).resolve(names)   (the hooks `names` give, why a launch with them is refused): a name that is not defined, a file that is
                                 unreadable, a script that is absent or not executable each refuse; no name reads nothing at all"""

from __future__ import annotations

import os
import tomllib
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from debussy.agent.catalogue import Catalogue
from debussy.agent.identity import SERVER
from debussy.session import Hook

FILE = "hooks.toml"  # at the root of the instance
ROOT = "instance"  # the root of place a hook's command is under
EVENTS = ("PreToolUse", "PostToolUse")
KEYS = ("event", "matcher", "command")


class Hooks:
    """The hooks `hooks.toml` of the instance `root` defines (None: no instance, none defined)."""

    def __init__(self, root: Path | None):
        self._root = root
        self._hooks = Catalogue(root / FILE if root is not None else None, _parse)

    def read(self) -> tuple[dict[str, Hook], str]:
        return self._hooks.read()

    def resolve(self, names: Iterable[str]) -> tuple[tuple[Hook, ...], str]:
        """The hooks `names` give, in their order, and why a launch with them is refused (empty: it is not). `names` empty: nothing is read."""
        asked = tuple(dict.fromkeys(names))
        if not asked:
            return (), ""
        defined, unreadable = self.read()
        if unreadable:
            return (), unreadable
        found: list[Hook] = []
        for name in asked:
            hook = defined.get(name)
            if hook is None:
                return (), f"le hook {name!r} n'est pas défini dans {FILE}"
            if why := self._unfit(hook.command):
                return (), f"le hook {name!r} : {why}"
            found.append(hook)
        return tuple(found), ""

    def _unfit(self, key: str) -> str:
        """Why the script `key` cannot run (empty: it can): it is absent, or not executable (Claude Code would fail on it without blocking anything)."""
        if self._root is None:
            return "pas d'instance"
        path = self._root / key.partition(":")[2]
        if not path.is_file():
            return f"le script {key} est absent"
        if not os.access(path, os.X_OK):
            return f"le script {key} n'est pas exécutable"
        return ""


def _parse(path: Path) -> tuple[dict[str, Hook], str]:
    try:
        table = tomllib.loads(path.read_text())
    except (OSError, tomllib.TOMLDecodeError) as e:
        return {}, f"{FILE} : {e}"
    hooks: dict[str, Hook] = {}
    for name, value in table.items():
        try:
            hooks[name] = _hook(name, value)
        except ValueError as e:
            return {}, f"{FILE}.{name} : {e}"
    return hooks, ""


def _hook(name: str, value: Any) -> Hook:
    if not SERVER.fullmatch(name):
        raise ValueError("un nom de hook est en minuscules, chiffres et -, 40 caractères au plus")
    if not isinstance(value, dict):
        raise ValueError("une table est attendue")
    if unknown := sorted(set(value) - set(KEYS)):
        raise ValueError(f"clé inconnue {unknown[0]!r} ; un hook connaît {', '.join(KEYS)}")
    if missing := [k for k in KEYS if k not in value]:
        raise ValueError(f"{missing[0]} : obligatoire")
    event, matcher, command = value["event"], value["matcher"], value["command"]
    if event not in EVENTS:
        raise ValueError(f"event : {' ou '.join(EVENTS)} est attendu")
    if not isinstance(matcher, str) or not matcher.strip() or "\n" in matcher.strip():
        raise ValueError("matcher : un texte d'une ligne est attendu (* pour tous les outils)")
    try:
        if not isinstance(command, str) or not command.startswith(f"{ROOT}:") or not command[len(ROOT) + 1 :]:
            raise ValueError
        return Hook(event=event, matcher=matcher.strip(), command=command)
    except ValueError:  # a key that climbs or starts with `/` is refused by the Hook itself
        raise ValueError(f"command : une clé de lieu sous {ROOT}: est attendue ({ROOT}:hooks/x.py)") from None
