"""_auto_scope: the readers of the routines' objectives and of their file scope (private helper; bin/lib/auto_scope and
`_build` import from here): the catalogue (core/etc/routines.json), the objective a PR serves (memory/log/routines.jsonl), the
entries its files must fall under."""
from __future__ import annotations

import json
from pathlib import Path

from guildery.domain.auto_scope import PROTECTED, objective_scope as _scope, under as _under   # noqa: F401  (what bin/lib/auto_scope and _build import from here)


def _objective(catalogue: Path, oid: str) -> dict | None:
    """The objective `oid` of core/etc/routines.json, None when unknown or the catalogue is unreadable."""
    try:
        cat = json.loads(catalogue.read_text()).get("routines")
    except (OSError, ValueError, AttributeError):
        return None
    return next((o for o in cat if isinstance(o, dict) and o.get("id") == oid), None) if isinstance(cat, list) else None


def _routine_of(runs: Path, pr: int, issues: list[int]) -> str | None:
    """The objective a PR serves, from memory/log/routines.jsonl: the latest line naming this PR, else the
    latest naming one of its issues; None when no line does."""
    by_pr = by_issue = None
    try:
        lines = runs.read_text().splitlines()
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


def _allowed(catalogue: Path, runs: Path, pr: int, issues: list[int], auto_paths: list[str]) -> tuple[list[str], str]:
    """The entries a PR's files must fall under (AUTO_PATHS + its objective's scope) and the words naming them
    in a refusal."""
    oid = _routine_of(runs, pr, issues)
    if oid is None:
        return auto_paths, f"AUTO_PATHS (no routines.jsonl line for #{pr} or its issues)"
    o = _objective(catalogue, oid)
    if o is None:
        return auto_paths, f"AUTO_PATHS (objective `{oid}` unknown to core/etc/routines.json)"
    s = _scope(o)
    if not s:
        return auto_paths, f"AUTO_PATHS (objective `{oid}` has no file scope)"
    return auto_paths + s, f"AUTO_PATHS + the scope of objective `{oid}` ({' '.join(s)})"
