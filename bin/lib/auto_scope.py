"""auto_scope — the files an auto chantier may change (norms/L5-quality.md §
« Branches auto/<date> », Director 2026-10-05, ask 1908e8d7a7 B): those under
AUTO_PATHS (guildery.conf), plus those under the file scope of the objective
it serves (`paths` of its entry in operating/routines.json, which only the
Director sets, Réglages › Routines), never an L5 protected path. Entries are
prefixes when they end in `/`, else exact files. Absent or empty scope:
AUTO_PATHS only.

The one definition of the protected paths: bin/auto-merge refuses them, bin/console
refuses a scope entry that matches them, bin/build and bin/tick name a scope
through `scope` below.

  python3 bin/lib/auto_scope.py scope <objective id>
      the objective's scope, space-separated (protected entries dropped);
      exit 1 when operating/routines.json has no such objective
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent.parent
# The objectives (bin/console routines_save), under INSTANCE_DIR as guildery.conf
# § Instance sets it: instance/ when instance/instance.conf exists, else the home.
CATALOGUE = (HOME / "instance" if (HOME / "instance/instance.conf").exists() else HOME) / "operating/routines.json"
RUNS = HOME / "memory/log/routines.jsonl"      # one line per auto run: date, routine, target, session, issue, pr

# L5 « Protected paths »: auth, billing, migrations, infra, AI prompts. Matched
# anywhere in the path, case-insensitive; `author` is not auth.
PROTECTED = re.compile(r"auth(?!or)|billing|stripe|payment|subscription|migration|alembic"
                       r"|infra|terraform|docker|(^|/)\.github/|prompt", re.I)
SCOPE_MAX, ENTRY_MAX = 20, 200   # entries per objective, characters per entry


def under(path: str, entries: list[str]) -> bool:
    """`path` is one of the exact files or under one of the prefixes (`…/`)."""
    return any(path.startswith(p) if p.endswith("/") else path == p for p in entries)


def clean_scope(raw) -> list[str]:
    """The scope the Director saves: a list of repo-relative paths, each a
    prefix ending in `/` or an exact file, none protected; order kept,
    duplicates dropped, [] for none. Raises ValueError (shown in the console)."""
    if raw is None or raw == "":
        return []
    if not isinstance(raw, list):
        raise ValueError("périmètre : une liste de chemins")
    out: list[str] = []
    for e in raw:
        if not isinstance(e, str):
            raise ValueError("périmètre : une liste de chemins")
        e = e.strip()
        if not e or e in out:
            continue
        if len(e) > ENTRY_MAX or re.search(r"[\s\\*?\[\]]", e):
            raise ValueError(f"périmètre : « {e[:60]} » n'est pas un chemin (pas d'espace, de joker ni de \\, {ENTRY_MAX} caractères au plus)")
        if e.startswith("/") or any(s in ("", ".", "..") for s in e.removesuffix("/").split("/")):
            raise ValueError(f"périmètre : « {e} » doit être relatif à la racine d'inklyne (ni / au début, ni . ou .., ni //)")
        if PROTECTED.search(e):
            raise ValueError(f"périmètre : « {e} » est un chemin protégé (L5 : auth, facturation, migrations, infra, prompts IA), jamais en auto")
        out.append(e)
    if len(out) > SCOPE_MAX:
        raise ValueError(f"périmètre : {SCOPE_MAX} chemins au plus")
    return out


def objective(oid: str) -> dict | None:
    """The objective `oid` of operating/routines.json, None when unknown or the
    catalogue is unreadable."""
    try:
        cat = json.loads(CATALOGUE.read_text()).get("routines")
    except (OSError, ValueError, AttributeError):
        return None
    return next((o for o in cat if isinstance(o, dict) and o.get("id") == oid), None) if isinstance(cat, list) else None


def scope(o: dict) -> list[str]:
    """The objective's scope as the rules apply it: its string entries, the
    protected ones dropped (bin/console never saves one; a hand edit might)."""
    paths = o.get("paths")
    return [p for p in paths if isinstance(p, str) and p and not PROTECTED.search(p)] if isinstance(paths, list) else []


def routine_of(pr: int, issues: list[int]) -> str | None:
    """The objective a PR serves, from memory/log/routines.jsonl: the latest
    line naming this PR, else the latest naming one of its issues; None when
    no line does."""
    by_pr = by_issue = None
    try:
        lines = RUNS.read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict) or not r.get("routine"):
            continue
        if r.get("pr") == pr:
            by_pr = str(r["routine"])
        elif r.get("issue") in issues:
            by_issue = str(r["routine"])
    return by_pr or by_issue


def allowed(pr: int, issues: list[int], auto_paths: list[str]) -> tuple[list[str], str]:
    """The entries a PR's files must fall under (AUTO_PATHS + its objective's
    scope) and the words naming them in a refusal."""
    oid = routine_of(pr, issues)
    if oid is None:
        return auto_paths, f"AUTO_PATHS (no routines.jsonl line for #{pr} or its issues)"
    o = objective(oid)
    if o is None:
        return auto_paths, f"AUTO_PATHS (objective `{oid}` unknown to operating/routines.json)"
    s = scope(o)
    if not s:
        return auto_paths, f"AUTO_PATHS (objective `{oid}` has no file scope)"
    return auto_paths + s, f"AUTO_PATHS + the scope of objective `{oid}` ({' '.join(s)})"


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "scope":
        print(__doc__.strip().split("\n\n")[-1], file=sys.stderr)
        sys.exit(2)
    o = objective(sys.argv[2])
    if o is None:
        print(f"no objective `{sys.argv[2]}` in {CATALOGUE}", file=sys.stderr)
        sys.exit(1)
    print(" ".join(scope(o)))
