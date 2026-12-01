"""definition: the plan's horizons, in the order the plan lists them. Pure.

The plan's file (`plans/plan.toml`) says them: `horizons = ["now", "next", "later"]`. Without a file they are those three, which the
console names from its catalogue; the core gives only their keys."""

from __future__ import annotations

import tomllib

DEFAULT = ("now", "next", "later")


def horizons(text: str) -> tuple[str, ...]:
    """The horizons a file says, or a ValueError that says in French what is wrong with it."""
    try:
        found = tomllib.loads(text).get("horizons", list(DEFAULT))
    except tomllib.TOMLDecodeError as e:
        raise ValueError(f"le fichier n'est pas du TOML : {e}") from e
    if not isinstance(found, list) or not found or not all(isinstance(h, str) and h.strip() for h in found):
        raise ValueError("`horizons` est une liste non vide de noms")
    if len(set(found)) != len(found):
        raise ValueError("un horizon n'est déclaré qu'une fois")
    return tuple(found)
