"""palette: a palette a library offers, as data (ADR 0092, D3), pure. A palette is a TOML file, `palettes/<word>.toml`, with a `[light]` and
a `[dark]` table that give each colour token of the console (`TOKENS`, `--sk-` left out) a colour, and nothing else: no style, no CSS.
The tokens a style composes from them (`DERIVED`) are the console's to compute, so a file never gives one. A value that is not a colour is
refused, with the key and the mode it is in; `docked` must be opaque in both modes (what is docked hides what scrolls under it).

    parse(text)             (name, light, dark) read from a file, INVALID `BAD_PALETTE` for what is not a palette
    is_color(value)         whether a value is a colour the grammar admits
    checked_word(word)      a word of a palette (the file's stem); INVALID `BAD_PALETTE` otherwise
    PaletteView             what the Director reads of a palette: its tokens by mode, its source, and whether its source moved"""

from __future__ import annotations

import re
import tomllib
from typing import Literal

from pydantic import Field

from debussy.kernel.errors import invalid
from debussy.kernel.views import View

MODES = ("light", "dark")
DERIVED = (
    "accent-fill", "glow", "float", "key-edge", "cast", "hilite", "texture", "aura-a", "aura-b",
)  # fmt: skip  # composed from the colours by the console
TOKENS = (
    "ground", "surface", "sunk", "raised", "docked", "ink", "ink2", "ink3", "line", "line2",
    "accent", "on-accent", "human", "human-bg", "ok", "warn", "bad", "info",
    "rail-bg", "rail-ink", "rail-ink2", "rail-line", "rail-on", "rail-ok", "rail-warn", "rail-bad", "rail-info",
    "human-on", "logo-tile", "bad-solid", "bad-on", "scrim", "shadow", "logo-ring", "drawer-shadow",
    "role-director", "role-none", "role-1", "role-2", "role-3", "role-4", "role-5", "role-6", "role-7",
    "tint-red", "tint-orange", "tint-yellow", "tint-green", "tint-teal", "tint-blue", "tint-violet", "tint-pink", "tint-on",
    "family", "family-2",
)  # fmt: skip  # the colours a palette gives, in each mode
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
LIMIT = 16 * 1024

_NUM = r"[+-]?(?:\d+\.?\d*|\.\d+)"
_HEX = re.compile(r"#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")
_FUNC = re.compile(
    rf"(?P<f>rgba?|hsla?)\(\s*(?P<a>{_NUM}%?)(?P<s>\s*,\s*|\s+)(?P<b>{_NUM}%?)(?P=s)(?P<c>{_NUM}%?)(?:(?:\s*/\s*|(?P=s))(?P<alpha>{_NUM}%?))?\s*\)"
)


def is_color(value: object) -> bool:
    """A hex colour (`#rgb`, `#rgba`, `#rrggbb`, `#rrggbbaa`) or `rgb()`/`rgba()`/`hsl()`/`hsla()` of plain numbers, in the modern
    (spaces, `/ alpha`) or the legacy (commas) syntax: no `var()`, no `url()`, no gradient, no name."""
    return isinstance(value, str) and bool(_HEX.fullmatch(value) or _FUNC.fullmatch(value))


def is_opaque(value: str) -> bool:
    """Whether a colour (`is_color`) hides what is under it: no alpha, or an alpha of 1 (or 100 %)."""
    if value.startswith("#"):
        digits = value[1:]
        return len(digits) in (3, 6) or digits[-1 if len(digits) == 4 else -2 :].lower() in ("f", "ff")
    alpha = (_FUNC.fullmatch(value) or {"alpha": None})["alpha"]
    return alpha is None or float(alpha.rstrip("%")) / (100 if alpha.endswith("%") else 1) >= 1


def checked_word(word: str) -> str:
    if not WORD.fullmatch(word):
        raise invalid("BAD_PALETTE", f"{word!r} n'est pas un mot de palette (minuscules, chiffres, - et _, sans dossier)")
    return word


def parse(text: str) -> tuple[str, dict[str, str], dict[str, str]]:
    """(name, light, dark) of a palette's file; the name is optional (empty). INVALID `BAD_PALETTE`, naming the key and the mode, for a
    TOML that does not read, a table or a key unknown (a composed token among them), a token missing, a value that is no colour, or a
    `docked` that is not opaque."""
    try:
        table = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_PALETTE", f"la palette n'est pas du TOML : {e}") from None
    name = table.pop("name", "")
    if not isinstance(name, str) or len(name) > 60:
        raise invalid("BAD_PALETTE", "name : un texte de 60 caractères au plus")
    unknown = sorted(set(table) - set(MODES))
    if unknown:
        raise invalid("BAD_PALETTE", f"{', '.join(unknown)} : une palette n'a que name, [light] et [dark]")
    modes: list[dict[str, str]] = []
    for mode in MODES:
        given = table.get(mode)
        if not isinstance(given, dict):
            raise invalid("BAD_PALETTE", f"[{mode}] : la table manque")
        for key in given:
            if key in DERIVED:
                raise invalid("BAD_PALETTE", f"{key} ({mode}) : ce jeton est composé par la console, une palette ne le donne pas")
            if key not in TOKENS:
                raise invalid("BAD_PALETTE", f"{key} ({mode}) : jeton inconnu")
        if absent := [k for k in TOKENS if k not in given]:
            raise invalid("BAD_PALETTE", f"{absent[0]} ({mode}) : jeton absent ({len(absent)} manquent)")
        for key, value in given.items():
            if not is_color(value):
                raise invalid(
                    "BAD_PALETTE", f"{key} ({mode}) : {value!r} n'est pas une couleur (hexadécimal, rgb(), rgba(), hsl(), hsla())"
                )
        if not is_opaque(given["docked"]):
            raise invalid("BAD_PALETTE", f"docked ({mode}) : une couleur opaque est attendue, pas {given['docked']!r}")
        modes.append({k: given[k] for k in TOKENS})
    return name, modes[0], modes[1]


class PaletteView(View):
    """A palette by its `word`: `to_pull` (offered by `source`), or `pulled` (the file `palettes/<word>.toml` of the instance, from `source`).
    Its colour tokens by mode, `--sk-` left out; `version` the short id of the source's commit; `update` the short id of the source's
    version when the file there differs from the one pulled (information only); `problem` why a pulled file no longer reads."""

    word: str
    source: str
    state: Literal["to_pull", "pulled"]
    name: str = ""
    version: str = ""
    update: str = ""
    problem: str = ""
    light: dict[str, str] = Field(default_factory=dict)
    dark: dict[str, str] = Field(default_factory=dict)
