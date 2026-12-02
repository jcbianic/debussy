"""style: a style a library offers, as data (ADR 0093, D12), pure. A style is a TOML file, `styles/<word>.toml`, with a `base`, one of the
console's styles (`BASES`), and values taken from a white list (`KEYS`), each typed and bounded: the fonts, named among those the console
knows (`FONTS`), the radii, the size, weight and case of the titles, the tracking of titles and labels, the labels' font (`ui` or `mono`), the stroke, the round of the pills, the density, the elevation, the
glass, the texture and its size. No
CSS string is admitted: an unknown key, a type or a value out of its bounds or its list is refused (`BAD_STYLE`), naming the key. The
console checks each value again before it writes it on `<html>`.

    parse(text)     (name, base, values) read from a file, INVALID `BAD_STYLE` for what is not a style
    fields(text)    the same, as the fields of a `StyleView`
    StyleView       what the Director reads of a style: its base and its values, its source, and whether its source moved"""

from __future__ import annotations

import math
import tomllib
from typing import Any, Literal

from pydantic import Field

from debussy.kernel.errors import invalid
from debussy.kernel.views import View

BASES = ("strip", "partition", "orbite", "estampe", "contraste", "clavier")  # the console's styles (`STYLES` of appearance.ts)
FONTS = (
    "Schibsted Grotesk", "JetBrains Mono", "Newsreader", "Space Grotesk", "Unbounded", "Big Shoulders", "Archivo", "Rubik",
)  # fmt: skip  # the families the console declares (nuxt.config.ts)


def _ints(low: int, high: int, step: int = 1) -> tuple[type, Any, str]:
    return (
        int,
        lambda v: low <= v <= high and (v - low) % step == 0,
        f"un entier de {low} à {high}" + (f" par pas de {step}" if step > 1 else ""),
    )


def _one(*words: str) -> tuple[type, Any, str]:
    return str, lambda v: v in words, "l'un de " + ", ".join(words)


KEYS: dict[str, tuple[type, Any, str]] = {  # by key: its type, its rule, and the rule said
    "font-ui": _one(*FONTS),
    "font-display": _one(*FONTS),
    "radius": _ints(0, 24),
    "panel-radius": _ints(0, 32),
    "title-size": _ints(14, 40),
    "title-weight": _ints(300, 800, 100),
    "title-case": _one("none", "uppercase"),
    "density": (float, lambda v: 0.8 <= v <= 1.4, "un nombre de 0,8 à 1,4"),
    "title-tracking": (float, lambda v: -0.05 <= v <= 0.1, "un nombre de -0,05 à 0,1 (em)"),
    "label-tracking": (float, lambda v: 0 <= v <= 0.3, "un nombre de 0 à 0,3 (em)"),
    "font-label": _one("ui", "mono"),
    "stroke": _ints(1, 3),
    "round": _ints(0, 99),
    "elevation": _one("flat", "soft", "hard", "print", "lip"),
    "glass": (bool, lambda v: True, "un booléen"),
    "texture": _one("none", "grid", "dots", "grain", "aura", "aura-grid"),
    "texture-size": _ints(8, 64),
}


def _typed(value: object, kind: type) -> bool:
    if isinstance(value, bool):
        return kind is bool  # a boolean is no number, whatever Python says
    if kind is float:
        return isinstance(value, int | float) and math.isfinite(value)
    return isinstance(value, kind)


def parse(text: str) -> tuple[str, str, dict[str, Any]]:
    """(name, base, values) of a style's file; the name is optional (empty), the base is not. INVALID `BAD_STYLE`, the key first, for a
    TOML that does not read, a key unknown (a table among them), a value of another type or out of its bounds or its list."""
    try:
        table = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_STYLE", f"le style n'est pas du TOML : {e}") from None
    name = table.pop("name", "")
    if not isinstance(name, str) or len(name) > 60:
        raise invalid("BAD_STYLE", "name : un texte de 60 caractères au plus")
    base = table.pop("base", None)
    if base not in BASES:
        raise invalid("BAD_STYLE", f"base : l'un des styles de la console ({', '.join(BASES)}), pas {base!r}")
    for key, value in table.items():
        if key not in KEYS:
            raise invalid("BAD_STYLE", f"{key} : clé inconnue ; un style n'a que name, base, {', '.join(KEYS)}")
        kind, rule, said = KEYS[key]
        if not _typed(value, kind) or not rule(value):
            raise invalid("BAD_STYLE", f"{key} : {said}, pas {value!r}")
    return name, base, table


def fields(text: str) -> dict[str, Any]:
    name, base, values = parse(text)
    return {"name": name, "base": base, "values": values}


class StyleView(View):
    """A style by its `word`: `to_pull` (offered by `source`), or `pulled` (the file `styles/<word>.toml` of the instance, from `source`).
    Its `base` and its `values` by key, as the file gives them; `version` the short id of the source's commit; `update` the short id of the
    source's version when the file there differs from the one pulled (information only); `problem` why a pulled file no longer reads."""

    word: str
    source: str
    state: Literal["to_pull", "pulled"]
    name: str = ""
    version: str = ""
    update: str = ""
    problem: str = ""
    base: str = ""
    values: dict[str, bool | int | float | str] = Field(default_factory=dict)
