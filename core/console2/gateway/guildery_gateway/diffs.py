"""Le diff d'une carte (contract/detail.ts DiffView), lu dans git, jamais écrit, et les retours du Director sur ce diff.

Livrée (`source: "delivered"`) : les commits de la livraison (`commits` de `card.delivered` ou `land.ok`, memory/log/events, quand l'événement les porte) sont dans l'historique de
main du dépôt de l'état. Un `git show` par commit, les fichiers fusionnés par chemin.
Avant la livraison (`source: "branch"`, proposition 2026-11-03-d10) : `git diff main...improve-<id>`, la branche de la carte (son
worktree est sous .worktrees/, ses refs dans le dépôt de l'état), dès qu'elle a des commits en avance sur main ; `ref` = la branche
et sa tête. Une branche absente, supprimée ou sans commit en avance n'a pas de diff : jamais deviné.
Les deux sont bornés comme le contrat : 200 Ko, 60 fichiers, 2000 lignes par fichier ; `truncated` quand une borne coupe.
Une carte livrée sans commit connu (livrée sans commit journalisé) n'a pas de diff.

Les retours (`card-comments`) : chaque lot envoyé par la commande `comment` est gardé en runtime/diff-comments/improve-<id>.jsonl, un
retour par ligne, ancré sur le diff de branche du moment (fichier, hunk, ligne dans le hunk, et la ligne citée). Un retour est
« envoyé », puis « pris en compte » quand une session de la carte partie après lui est finie (son itération).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from collections import OrderedDict

from . import delivery
from .paths import state_home
from .clock import parse as ts, utc
from .models import DiffCommentView, DiffFileView, DiffHunkView, DiffLineView, DiffView

MAX_BYTES, MAX_FILES, MAX_LINES = 200_000, 60, 2000
TIMEOUT_S = 15
HASH = re.compile(r"[0-9a-f]{7,40}")
PID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")   # un id de carte qu'on peut nommer à git (jamais une option, jamais une plage)
MAIN = "main"
COMMENTS_DIR = "runtime/diff-comments"
_CACHE: OrderedDict[tuple, DiffView | None] = OrderedDict()   # un commit livré ne change plus
_CACHE_MAX = 64


def _git(*args: str) -> str | None:
    """La sortie d'une commande git en lecture sur le dépôt de l'état ; None si elle échoue (dépôt occupé, délai, ref absente)."""
    try:
        r = subprocess.run(["git", "-C", str(state_home()), "-c", "core.quotepath=off", *args],
                           capture_output=True, text=True, errors="replace", timeout=TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def _git_show(commit: str) -> str | None:
    return _git("show", "--format=", "--no-color", "--no-ext-diff", "-M", "--unified=3", commit)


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
    """Les commits du dernier livraison réussi de la carte, dans l'ordre journalisé, sans doublon ; seulement des empreintes."""
    ok = [e for e in delivery.events_of(pid) if delivery.is_success(e)]
    seen: list[str] = []
    for c in (ok[-1].get("commits") or []) if ok else []:
        if isinstance(c, str) and HASH.fullmatch(c) and c not in seen:
            seen.append(c)
    return seen


def delivered_diff(pid: str) -> DiffView | None:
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
        view = DiffView(source="delivered", ref=", ".join(c[:7] for c in commits), files=files, truncated=True if truncated else None)
    if view is not None:   # un échec de git (dépôt occupé, délai) n'est pas gardé : la fiche réessaiera
        _CACHE[key] = view
        while len(_CACHE) > _CACHE_MAX:
            _CACHE.popitem(last=False)
    return view


def branch_of(pid: str) -> str:
    return f"improve-{pid}"


def branch_diff(pid: str) -> DiffView | None:
    """Le diff de la branche de la carte contre main (`main...improve-<id>`, depuis leur ancêtre commun), tant qu'elle n'est pas livrée.
    None : id illisible, branche absente, aucun commit en avance, diff vide, ou git en échec (non gardé : la fiche réessaiera)."""
    if not PID.fullmatch(pid or ""):
        return None
    slug = branch_of(pid)
    heads = (_git("rev-parse", "--verify", "-q", f"refs/heads/{MAIN}^{{commit}}") or "").strip(), (_git("rev-parse", "--verify", "-q", f"refs/heads/{slug}^{{commit}}") or "").strip()
    if not all(HASH.fullmatch(h) for h in heads):
        return None
    key = ("branch", *heads)   # deux têtes : la même paire donne le même diff
    if key in _CACHE:
        return _CACHE[key]
    ahead = (_git("rev-list", "--count", f"refs/heads/{MAIN}..refs/heads/{slug}") or "").strip()
    if not ahead.isdigit():
        return None
    view = None
    if int(ahead) > 0:
        text = _git("diff", "--no-color", "--no-ext-diff", "-M", "--unified=3", f"refs/heads/{MAIN}...refs/heads/{slug}")
        if text is None:
            return None
        files, truncated = _bound(parse(text))
        view = DiffView(source="branch", ref=f"{slug} @ {heads[1][:7]}", files=files, truncated=True if truncated else None) if files else None
    _CACHE[key] = view
    while len(_CACHE) > _CACHE_MAX:
        _CACHE.popitem(last=False)
    return view


def anchor(view: DiffView, file: str, hunk: int, line: int) -> dict | None:
    """Ce qu'un retour (fichier, hunk, ligne dans le hunk) désigne dans `view` : l'en-tête du hunk, la ligne citée et son numéro (côté
    nouveau, côté ancien pour une suppression, comme DiffPane les numérote) ; None si le diff n'a pas cette ligne (il a changé depuis)."""
    f = next((f for f in view.files if f.path == file), None)
    if f is None or not 0 <= hunk < len(f.hunks) or not 0 <= line < len(f.hunks[hunk].lines):
        return None
    h = f.hunks[hunk]
    m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", h.header)
    old, new = (int(m[1]), int(m[2])) if m else (1, 1)
    for ln in h.lines[:line]:
        old += ln.t != "add"
        new += ln.t != "del"
    ln = h.lines[line]
    return {"header": h.header, "t": ln.t, "quote": ln.text[:300], "n": old if ln.t == "del" else new}


def _comments_file(pid: str):
    return state_home() / COMMENTS_DIR / f"{branch_of(pid)}.jsonl"


def record_comments(pid: str, rows: list[dict]) -> None:
    """Ajoute un lot de retours au fichier de la carte, d'une seule écriture (O_APPEND : deux lots ne s'entremêlent pas). OSError sinon."""
    path = _comments_file(pid)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode())
    finally:
        os.close(fd)


def comments_of(pid: str, runs: list[dict]) -> list[DiffCommentView] | None:
    """Les retours envoyés sur le diff de la carte, du plus ancien au plus récent. `considered` (itération n) dès qu'une session de la carte
    partie à l'instant du lot ou après est finie : la reprise qui les a reçus. None sans retour (ou fichier illisible : rien n'est deviné)."""
    if not PID.fullmatch(pid or ""):
        return None
    try:
        text = _comments_file(pid).read_text(errors="replace")
    except OSError:
        return None
    ended = [(i, ts(r.get("started_at"))) for i, r in enumerate(runs, 1) if r.get("status") != "running" and r.get("ended_at")]
    out = []
    for raw in text.splitlines():
        try:
            c = json.loads(raw)
            at = ts(c["at"])
            view = DiffCommentView(id=str(c["id"]), file=str(c["file"]), hunk=int(c["hunk"]), line=int(c["line"]), text=str(c["text"]), at=utc(c["at"]) or "", status="sent")
        except (ValueError, KeyError, TypeError):
            continue
        it = next((i for i, t0 in ended if t0 and at and t0 >= at), None)
        if it is not None:
            view.status, view.consumedIteration = "considered", it
        out.append(view)
    return out or None
