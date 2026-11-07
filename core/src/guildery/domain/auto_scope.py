"""auto_scope: which files an auto chantier may touch, as pure rules (norms/L5-quality.md § Branches auto/<date>).

Public interface: under, objective_scope; constant PROTECTED.
"""
from __future__ import annotations

import re

# L5 « Protected paths »: auth, billing, migrations, infra, AI prompts. Matched anywhere in the path,
# case-insensitive; `author` is not auth. The one definition: bin/lib/auto_scope (the console's scope
# check) reads it through service/_auto_scope.
PROTECTED = re.compile(r"auth(?!or)|billing|stripe|payment|subscription|migration|alembic"
                       r"|infra|terraform|docker|(^|/)\.github/|prompt", re.I)


def under(path: str, entries: list[str]) -> bool:
    """`path` is one of the exact files or under one of the prefixes (`…/`)."""
    return any(path.startswith(p) if p.endswith("/") else path == p for p in entries)


def objective_scope(o: dict) -> list[str]:
    """The objective's scope as the rules apply it: its string entries, the protected ones dropped
    (the console never saves one; a hand edit might)."""
    paths = o.get("paths")
    return [p for p in paths if isinstance(p, str) and p and not PROTECTED.search(p)] if isinstance(paths, list) else []
