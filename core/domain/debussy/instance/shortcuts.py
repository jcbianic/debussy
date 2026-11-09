"""shortcuts: the console's shortcuts the instance chooses (ADR 0028), tables of its `debussy.toml` that are not its definition: they
are read at each ask, so that a change applies at once, without a restart, and a table that does not read leaves the console's own keys
acting, rather than stopping Debussy.

    [shortcuts]                 # by command id: a shortcut, several, or false for none
    palette = ["meta+k", "?"]
    "go.account" = false
    [shortcuts.go]              # a nested table is a dotted id: go.instance
    instance = "g d"

A shortcut is a key and its modifiers (`meta+k`, `?`, `ctrl+alt+b`: ctrl, alt, shift, meta, in this order; meta is ⌘ on macOS and Ctrl
elsewhere) or two plain keys one after the other (`g s`). The commands are the console's: it alone knows them, and says them to a
session that edits the table (`brief`).

    read(folder)                Shortcuts: what the file chooses now, normalized, or why it does not read (`problem`; nothing chosen)
    write(folder, chosen)       the tables written over the former ones, as `read` gives them back; INVALID for a key that is no
                                shortcut or one given to two commands, REFUSED when the file chooses them elsewhere than in its tables
    brief(commands, now)        what a session of the instance is told to edit them: the grammar, the console's commands, their keys"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from pydantic import BaseModel, Field

from debussy.kernel.errors import DomainError, invalid, refused
from debussy.kernel.instance import FILE
from debussy.kernel.views import View

COMMAND = re.compile(r"[a-z0-9][a-z0-9_-]*(\.[a-z0-9][a-z0-9_-]*)*")  # a dotted id: go.sessions, palette
MODIFIERS = ("ctrl", "alt", "shift", "meta")  # in this order in a shortcut
ARROWS = ("arrowup", "arrowdown", "arrowleft", "arrowright")
BY_POSITION = {"escape", "enter", "tab", "backspace", "delete", *ARROWS, *(f"f{n}" for n in range(1, 13))}  # alt + these: by position
NAMED = BY_POSITION | {"home", "end", "pageup", "pagedown"}
TABLE = re.compile(r"\s*\[\s*shortcuts\s*(\.[^\]]*)?\]\s*(#.*)?")  # a table of the shortcuts: [shortcuts], [shortcuts.go]
HEADER = re.compile(r"\s*\[")


class Shortcuts(View):
    chosen: dict[str, list[str]] = Field(default_factory=dict)  # by command id, the keys the instance chooses; []: none
    problem: str = ""  # why the tables do not read: the console's own keys act meanwhile


class ConsoleCommand(BaseModel):
    """A command of the console, as it says it to a session that edits the shortcuts: its id, its label, the page it acts on (none:
    every page), and its own keys."""

    id: str
    label: str
    page: str = ""
    keys: list[str] = Field(default_factory=list)


def read(folder: Path) -> Shortcuts:
    try:
        return Shortcuts(chosen=table(tomllib.loads((folder / FILE).read_text()).get("shortcuts", {})))
    except (OSError, tomllib.TOMLDecodeError) as e:
        return Shortcuts(problem=f"{FILE} : {e}")
    except DomainError as e:
        return Shortcuts(problem=f"{FILE} : {e.why}")


def write(folder: Path, chosen: dict[str, list[str]]) -> Shortcuts:
    keys = table(chosen)
    path = folder / FILE
    before = path.read_text()
    try:
        tomllib.loads(before)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_INSTANCE_FILE", f"{path} : {e}") from None
    after = with_table(before, keys)
    try:
        same = table(tomllib.loads(after).get("shortcuts", {})) == keys
    except tomllib.TOMLDecodeError, DomainError:
        same = False
    if not same:
        raise refused(
            "SHORTCUTS_ELSEWHERE",
            f"{FILE} choisit ses raccourcis ailleurs que dans ses tables [shortcuts] : éditez-le à la main, ou demandez-le à la session de "
            "l'instance",
        )
    path.write_text(after)
    return read(folder)


def table(value: object) -> dict[str, list[str]]:
    """The `[shortcuts]` table, by command id (a nested table is a dotted id), each normalized: one shortcut or several, `false` for
    none. A key given to two commands is refused: the instance chooses, it does not leave the console to pick."""
    if not isinstance(value, dict):
        raise _bad("shortcuts : une table est attendue, [shortcuts]")
    chosen: dict[str, list[str]] = {}
    for command, v in _flat(value):
        if not COMMAND.fullmatch(command):
            raise _bad(f"shortcuts.{command} : un id de commande, en minuscules, chiffres, - et . (go.sessions)")
        if v is False:
            texts: list[str] = []
        elif isinstance(v, str):
            texts = [v]
        elif isinstance(v, list) and all(isinstance(t, str) for t in v):
            texts = v
        else:
            raise _bad(f"shortcuts.{command} : un raccourci, une liste de raccourcis, ou false")
        read = [shortcut(t) for t in texts]
        unread = [repr(t) for t, k in zip(texts, read, strict=True) if k is None]
        if unread:
            raise _bad(
                f"shortcuts.{command} : {', '.join(unread)} ne se lit pas ; une touche et ses modificateurs (meta+k, ?, ctrl+alt+b) "
                "ou deux touches l'une après l'autre (g s)"
            )
        chosen[command] = list(dict.fromkeys(k for k in read if k))
    owners: dict[str, str] = {}
    for command, keys in chosen.items():
        for k in keys:
            if k in owners:
                raise _bad(f"shortcuts : « {k} » est donné à {owners[k]} et à {command}")
            owners[k] = command
    return chosen


def shortcut(text: str) -> str | None:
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


def with_table(text: str, chosen: dict[str, list[str]]) -> str:
    """The file's text, its `[shortcuts]` tables (and their keys) taken out, then one written at its end with `chosen` (none when
    nothing is chosen). The rest of the file is kept as it is."""
    kept, inside = [], False
    for line in text.splitlines(keepends=True):
        if HEADER.match(line):
            inside = bool(TABLE.fullmatch(line.rstrip("\r\n")))
        if not inside:
            kept.append(line)
    body = "".join(kept).rstrip("\n")
    if not chosen:
        return body + "\n"
    lines = [f"{_string(command)} = {_value(keys)}" for command, keys in chosen.items()]
    return f"{body}\n\n[shortcuts]\n" + "\n".join(lines) + "\n"


def brief(commands: list[ConsoleCommand], now: Shortcuts) -> str:
    """The subject of a session of the instance that edits its shortcuts: where they are, their grammar, how to check them, and the
    console's commands with their own keys and those the instance chooses now."""
    rows = [
        f"- `{c.id}` — {c.label}{f' (page {c.page})' if c.page else ''} — par défaut : {_said(c.keys)}"
        + (f" — choisi par l'instance : {_said(now.chosen[c.id])}" if c.id in now.chosen else "")
        for c in commands
    ]
    known = {c.id for c in commands}
    parts = [
        f"Le sujet : les raccourcis clavier de la console. L'instance les choisit dans `{FILE}`, tables `[shortcuts]`, par id de "
        "commande : un raccourci, une liste de raccourcis, ou `false` pour aucun ; une table imbriquée vaut un id pointé "
        '(`[shortcuts.go]` puis `instance = "g d"` choisit `go.instance`). Une commande que l\'instance ne nomme pas garde ses touches '
        "par défaut ; une touche que l'instance donne à une commande est retirée aux autres.",
        "Un raccourci : une touche et ses modificateurs, `ctrl`, `alt`, `shift`, `meta` joints par `+` (`meta+k`, `?`, `ctrl+alt+b` ; "
        "`meta` est ⌘ sur macOS et Ctrl ailleurs), ou deux touches sans modificateur l'une après l'autre, séparées par une espace "
        "(`g s`). Une touche est un caractère (`?`, `/`, `é`) ou un nom (`escape`, `enter`, `tab`, `backspace`, `delete`, `arrowup`, "
        "`arrowdown`, `arrowleft`, `arrowright`, `home`, `end`, `pageup`, `pagedown`, `f1` à `f12`) ; les lettres n'ont pas de casse "
        "(`shift+a` pour une capitale). Avec `alt`, seulement une lettre, un chiffre, une touche F, une flèche, ou `escape`, `enter`, "
        "`tab`, `backspace`, `delete`. Une suite ne prend ni `-` ni `_`. Une touche ne va qu'à une commande. Évite les chiffres et les "
        "crochets seuls : sur un clavier AZERTY, ils demandent Maj ou AltGr.",
        "Ils s'appliquent sans redémarrage : la console relit ces tables à chaque page. Vérifie ton édition avec `debussy instance "
        "show` (sa ligne `shortcuts` dit ce que les tables choisissent, ou pourquoi elles ne se lisent pas), puis committe-la. Le "
        "Directeur les voit et les édite aussi sur la page Raccourcis de la console (depuis la page Instance), et la palette (⌘K ou ?) "
        "les liste.",
        "Les commandes de la console, et leurs touches :\n" + "\n".join(rows),
    ]
    if unknown := [f"`{c}`" for c in now.chosen if c not in known]:
        parts.append(f"Des ids que la console ne connaît pas (une faute de frappe ?) : {', '.join(unknown)}.")
    if now.problem:
        parts.append(f"Les tables ne se lisent pas aujourd'hui : {now.problem}")
    return "\n\n".join(parts)


def _flat(table: dict[str, object], prefix: str = "") -> list[tuple[str, object]]:
    return [
        pair
        for key, value in table.items()
        for pair in (_flat(value, f"{prefix}{key}.") if isinstance(value, dict) else [(f"{prefix}{key}", value)])
    ]


def _plain(key: str) -> bool:
    return len(key) == 1 and key.isprintable() and not key.isspace() and key != "+"


def _bad(why: str) -> DomainError:
    return invalid("BAD_SHORTCUTS", why)


def _string(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)  # a TOML basic string: JSON's escapes are TOML's


def _value(keys: list[str]) -> str:
    if not keys:
        return "false"
    return _string(keys[0]) if len(keys) == 1 else "[" + ", ".join(_string(k) for k in keys) + "]"


def _said(keys: list[str]) -> str:
    return ", ".join(f"`{k}`" for k in keys) or "aucun"
