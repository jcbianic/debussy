"""definition: the plan's horizons, in the order the plan lists them, and its team. Pure.

The plan's file (`plans/plan.toml`) says the horizons: `horizons = ["now", "next", "later"]`, and the team: `recruits = ["satie"]`. Without a file they are those three, which the
console names from its catalogue; the core gives only their keys."""

from __future__ import annotations

import tomllib

DEFAULT = ("now", "next", "later")
LIVE = "live"  # the key of the column of the armed intakes, read from their cards: no horizon may bear it


def horizons(text: str) -> tuple[str, ...]:
    """The horizons a file says, or a ValueError that says in French what is wrong with it."""
    try:
        found = tomllib.loads(text).get("horizons", list(DEFAULT))
    except tomllib.TOMLDecodeError as e:
        raise ValueError(f"le fichier n'est pas du TOML : {e}") from e
    if not isinstance(found, list) or not found or not all(isinstance(h, str) and h.strip() for h in found):
        raise ValueError("`horizons` est une liste non vide de noms")
    if LIVE in found:
        raise ValueError(f"« {LIVE} » est la colonne des cartes armées : ce n'est pas un horizon")
    if len(set(found)) != len(found):
        raise ValueError("un horizon n'est déclaré qu'une fois")
    return tuple(found)


def recruits(text: str) -> tuple[str, ...]:
    """The agents a file lists as the plan's team, in its order: none without the key. A ValueError that says in French what is wrong."""
    try:
        found = tomllib.loads(text).get("recruits", [])
    except tomllib.TOMLDecodeError as e:
        raise ValueError(f"le fichier n'est pas du TOML : {e}") from e
    if not isinstance(found, list) or not all(isinstance(a, str) and a.strip() for a in found):
        raise ValueError("`recruits` est une liste d'identifiants d'agents")
    if len(set(found)) != len(found):
        raise ValueError("une recrue n'est déclarée qu'une fois")
    return tuple(found)
