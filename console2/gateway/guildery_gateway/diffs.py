"""Le diff d'une carte livrée (contract/detail.ts DiffView), lu dans git, jamais écrit : les commits que `bin/land` a atterris
(`land.ok.commits`, memory/log/events) sont dans l'historique de main du dépôt de l'état. Un `git show` par commit, les fichiers
fusionnés par chemin. Borné comme le contrat : 200 Ko, 60 fichiers, 2000 lignes par fichier ; `truncated` quand une borne coupe.
Une carte sans commit connu (livrée avant que bin/land journalise, ou pas encore atterrie) n'a pas de diff : jamais deviné.
"""
from __future__ import annotations

import re
import subprocess
from collections import OrderedDict

from . import landing
from .paths import state_home
from .models import DiffFileView, DiffHunkView, DiffLineView, DiffView

MAX_BYTES, MAX_FILES, MAX_LINES = 200_000, 60, 2000
TIMEOUT_S = 15
HASH = re.compile(r"[0-9a-f]{7,40}")
_CACHE: OrderedDict[tuple, DiffView | None] = OrderedDict()   # un commit atterri ne change plus
_CACHE_MAX = 64


def _git_show(commit: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(state_home()), "-c", "core.quotepath=off", "show", "--format=", "--no-color", "--no-ext-diff", "-M", "--unified=3", commit],
                           capture_output=True, text=True, errors="replace", timeout=TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def parse(text: str) -> list[DiffFileView]:
    """Un diff unifié de git en fichiers, hunks, lignes. Un fichier binaire n'a pas de hunk."""
    files: list[DiffFileView] = []
    cur: DiffFileView | None = None
    hunk: DiffHunkView | None = None
    for line in text.split("\n"):
        if line.startswith("diff --git "):
            m = re.match(r"diff --git a/(.*) b/(.*)$", line)
            cur = DiffFileView(path=(m[2] if m else line[11:]), status="modified", added=0, removed=0, hunks=[])
            files.append(cur)
            hunk = None
        elif cur is None:
            continue
        elif hunk is None and line.startswith("new file mode"):
            cur.status = "added"
        elif hunk is None and line.startswith("deleted file mode"):
            cur.status = "deleted"
        elif hunk is None and line.startswith("rename to "):
            cur.status = "renamed"
        elif line.startswith("@@"):
            hunk = DiffHunkView(header=line, lines=[])
            cur.hunks.append(hunk)
        elif hunk is not None and line[:1] in ("+", "-", " "):
            t = {"+": "add", "-": "del", " ": "ctx"}[line[0]]
            hunk.lines.append(DiffLineView(t=t, text=line[1:]))
            cur.added += t == "add"
            cur.removed += t == "del"
    return files


def _merge(files: list[DiffFileView]) -> list[DiffFileView]:
    """Un fichier touché par plusieurs commits : ses hunks s'ajoutent ; ajouté puis modifié reste « ajouté »."""
    by: OrderedDict[str, DiffFileView] = OrderedDict()
    for f in files:
        g = by.get(f.path)
        if g is None:
            by[f.path] = f
            continue
        g.hunks += f.hunks
        g.added += f.added
        g.removed += f.removed
        if f.status == "deleted" or (g.status != "added" and f.status != "modified"):
            g.status = f.status
    return list(by.values())


def _bound(files: list[DiffFileView]) -> tuple[list[DiffFileView], bool]:
    """Les bornes du contrat : 60 fichiers, 2000 lignes par fichier, 200 Ko au total ; coupe au plus tôt, dit `truncated`."""
    truncated, budget, out = False, MAX_BYTES, []
    for f in files:
        if len(out) >= MAX_FILES or budget <= 0:
            return out, True
        kept, n = [], 0
        for h in f.hunks:
            room = min(MAX_LINES - n, max(0, budget))
            lines, size = [], 0
            for ln in h.lines:
                if len(lines) >= room or size + len(ln.text) + 1 > budget:
                    truncated = True
                    break
                lines.append(ln)
                size += len(ln.text) + 1
            h.lines = lines
            n += len(lines)
            budget -= size
            if lines:
                kept.append(h)
            if truncated:
                break
        f.hunks = kept
        out.append(f)
    return out, truncated


def commits_of(pid: str) -> list[str]:
    """Les commits du dernier atterrissage réussi de la carte, dans l'ordre journalisé, sans doublon ; seulement des empreintes."""
    ok = [e for e in landing.events_of(pid) if landing.is_success(e)]
    seen: list[str] = []
    for c in (ok[-1].get("commits") or []) if ok else []:
        if isinstance(c, str) and HASH.fullmatch(c) and c not in seen:
            seen.append(c)
    return seen


def landed_diff(pid: str) -> DiffView | None:
    commits = commits_of(pid)
    if not commits:
        return None
    key = tuple(commits)
    if key in _CACHE:
        return _CACHE[key]
    texts = [_git_show(c) for c in commits]
    view = None
    if all(t is not None for t in texts):
        files, truncated = _bound(_merge([f for t in texts for f in parse(t)]))
        view = DiffView(source="landed", ref=", ".join(c[:7] for c in commits), files=files, truncated=True if truncated else None)
    if view is not None:   # un échec de git (dépôt occupé, délai) n'est pas gardé : la fiche réessaiera
        _CACHE[key] = view
        while len(_CACHE) > _CACHE_MAX:
            _CACHE.popitem(last=False)
    return view
