"""Les contextes de production d'une instance (MAPPING.md § 25) : `$INSTANCE_DIR/contexts/<id>.json`, lus en LECTURE SEULE.

Ce que la passerelle en tire, rien d'autre : le contexte (`id`, `label`), son workflow (`workflow.steps`, fusionné aux étapes de « self » :
le contrat n'a qu'une liste `steps` pour tout le snapshot) et, du dépôt `repo.github`, des cartes lues sur GitHub : issue ouverte ->
`framing` ; PR ouverte vers `branches.pr_target` -> `review` ; PR fusionnée vers cette base (14 jours) -> `delivered` ; PR fermée non
fusionnée (14 jours) -> `rejected`. Une carte n'est posée que si son étape figure au workflow du contexte.

Aucune écriture sur GitHub : seulement `gh issue list` et `gh pr list` (v1.load().gh, la fonction de la v1), chacun borné (--limit, délai).
La lecture se fait HORS du recalcul du snapshot (un fil, un à la fois) et se garde TTL_S secondes : le snapshot ne lit que le cache.
gh absent, en erreur, hors ligne : pas de carte de ce contexte et UNE ligne de journal par échec, jamais une exception.
Un fichier de contexte invalide est ignoré (une ligne de journal), jamais une erreur du snapshot.
"""
from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from . import journal, v1
from .clock import utc
from .models import CardView, Context, StepView

TTL_S = 120.0          # durée de vie d'une lecture GitHub (la période de `gh` dans loops.py)
WINDOW_DAYS = 14       # fusionnées / fermées : les 14 derniers jours
MAX_CARDS = 60         # par contexte
GH_TIMEOUT_S = 30
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH = re.compile(r"^[A-Za-z0-9._/-]{1,100}$")
STEP_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
MARK = ("framing", "review", "delivered", "rejected")   # les étapes que posent les cartes


@dataclass
class ProdContext:
    id: str
    label: str
    repo: str | None
    pr_target: str | None
    steps: list[StepView]
    cards: list[CardView] = field(default_factory=list)


_lock = threading.Lock()
_cache: dict[str, tuple[float, list[CardView]]] = {}   # id du contexte -> (instant de la lecture, cartes)
_busy: set[str] = set()
_logged: set[str] = set()   # une ligne de journal par fichier invalide (tant qu'il ne change pas)
_version = 0                # +1 à chaque lecture GitHub terminée : le jeton du snapshot


def version() -> int:
    return _version


def forget() -> None:
    """Les tests : oublier le cache et les journaux déjà dits."""
    global _version
    with _lock:
        _cache.clear(), _busy.clear(), _logged.clear()
        _version = 0


def _once(key: str, what: str, **fields) -> None:
    with _lock:
        if key in _logged:
            return
        _logged.add(key)
    journal.emit("warn", "production", what=what, **fields)


def _parse(path, doc) -> ProdContext | None:
    """Un contexte d'un fichier lu, ou None (invalide : dit une fois dans le journal)."""
    def bad(why: str):
        _once(f"{path}:{why}", "context-ignored", file=path.name, why=why)
    if not isinstance(doc, dict):
        return bad("objet attendu")
    cid, label = doc.get("id"), doc.get("label")
    if not isinstance(cid, str) or not ID.match(cid) or cid == "self":
        return bad("id invalide")
    if not isinstance(label, str) or not label.strip():
        return bad("label manquant")
    wf = doc.get("workflow")
    raw_steps = wf.get("steps") if isinstance(wf, dict) else None
    if not isinstance(raw_steps, list) or not raw_steps:
        return bad("workflow.steps manquant")
    steps: list[StepView] = []
    for s in raw_steps:
        if not isinstance(s, dict) or not isinstance(s.get("id"), str) or not STEP_ID.match(s["id"]) or not isinstance(s.get("label"), str) or not s["label"].strip():
            return bad("étape invalide")
        wc = s.get("waitCause")
        if wc is not None and not isinstance(wc, str):
            return bad("waitCause invalide")
        if any(x.id == s["id"] for x in steps):
            return bad("étape en double")
        steps.append(StepView(id=s["id"], label=s["label"].strip(), **({"waitCause": wc} if wc else {})))
    repo = (doc.get("repo") or {}).get("github") if isinstance(doc.get("repo"), dict) else None
    repo = repo if isinstance(repo, str) and REPO.match(repo) else None
    target = (doc.get("branches") or {}).get("pr_target") if isinstance(doc.get("branches"), dict) else None
    target = target if isinstance(target, str) and BRANCH.match(target) and not target.startswith("-") else None
    return ProdContext(id=cid, label=label.strip(), repo=repo, pr_target=target, steps=steps)


def declared() -> list[ProdContext]:
    """Les contextes déclarés par `$INSTANCE_DIR/contexts/*.json` (ordre des noms de fichier). Sans dossier : []. Un fichier invalide : ignoré."""
    root = v1.load().INSTANCE_DIR / "contexts"
    try:
        files = sorted(p for p in root.iterdir() if p.suffix == ".json" and p.is_file())
    except OSError:
        return []
    out: list[ProdContext] = []
    for p in files:
        try:
            ctx = _parse(p, json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            _once(f"{p}:read", "context-ignored", file=p.name, why=f"illisible ({type(e).__name__})")
            continue
        if ctx and all(ctx.id != x.id for x in out):
            out.append(ctx)
    return out


def merge_steps(base: list[StepView], contexts: list[ProdContext]) -> list[StepView]:
    """Les étapes de « self » puis celles des contextes : une étape inconnue se place après l'étape qui la précède dans le workflow du
    contexte (sinon à la fin) ; une étape déjà connue garde son libellé. Sans contexte : `base` tel quel."""
    out = list(base)
    for ctx in contexts:
        prev: str | None = None
        for s in ctx.steps:
            if all(s.id != x.id for x in out):
                at = next((i + 1 for i, x in enumerate(out) if x.id == prev), len(out))
                out.insert(at, s)
            prev = s.id
    return out


# ── lecture de GitHub ──
def _since(t: str | None) -> str:
    return utc(t) or ""


def _card(ctx: ProdContext, row: dict, step: str, at: str | None, *, pr: bool) -> CardView | None:
    n = row.get("number")
    title = row.get("title")
    if not isinstance(n, int) or isinstance(n, bool) or not isinstance(title, str) or not _since(at):
        return None
    url = row.get("url") if isinstance(row.get("url"), str) and row["url"].startswith("https://") else None
    kind = "PR" if pr else "issue"
    return CardView(context=ctx.id, task=f"gh-{n}", step=step, since=_since(at), title=title.strip()[:200] or f"#{n}",
                    description=f"{kind} {ctx.repo}#{n}" + (f" · {url}" if url else ""),
                    **({"publishPr": {"url": url}} if pr and url else {}))


def _fetch(ctx: ProdContext) -> list[CardView]:
    """Les cartes d'un contexte, lues sur GitHub (lecture seule). Lève à la première erreur de gh."""
    gh = v1.load().gh
    since = (datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%d")
    lim = str(MAX_CARDS)
    steps = {s.id for s in ctx.steps}
    out: list[CardView] = []

    def add(step: str, rows, stamp: str, pr: bool):
        if step in steps:
            out.extend(c for r in (rows or []) if isinstance(r, dict) and (c := _card(ctx, r, step, r.get(stamp), pr=pr)))
    add("framing", gh("issue", "list", "-R", ctx.repo, "--state", "open", "--limit", lim, "--json", "number,title,createdAt,url", timeout=GH_TIMEOUT_S), "createdAt", False)
    base = ["--base", ctx.pr_target] if ctx.pr_target else []
    add("review", gh("pr", "list", "-R", ctx.repo, "--state", "open", *base, "--limit", lim, "--json", "number,title,createdAt,url", timeout=GH_TIMEOUT_S), "createdAt", True)
    add("delivered", gh("pr", "list", "-R", ctx.repo, "--state", "merged", *base, "--search", f"merged:>={since}", "--limit", lim, "--json", "number,title,mergedAt,url", timeout=GH_TIMEOUT_S), "mergedAt", True)
    add("rejected", gh("pr", "list", "-R", ctx.repo, "--state", "closed", *base, "--search", f"closed:>={since}", "--limit", lim, "--json", "number,title,closedAt,url", timeout=GH_TIMEOUT_S), "closedAt", True)
    seen: set[str] = set()
    uniq = [c for c in out if not (c.task in seen or seen.add(c.task))]
    return sorted(uniq, key=lambda c: c.since, reverse=True)[:MAX_CARDS]


def _read(ctx: ProdContext) -> None:
    global _version
    try:
        cards = _fetch(ctx)
    except Exception as e:   # noqa: BLE001 : gh absent, hors ligne, non authentifié, sortie illisible : pas de carte, une ligne
        cards = []
        journal.emit("warn", "production", what="gh-failed", context=ctx.id, exc=f"{type(e).__name__}: {e}"[:160])
    with _lock:
        _cache[ctx.id] = (time.monotonic(), cards)
        _busy.discard(ctx.id)
        _version += 1


def cards_of(ctx: ProdContext, wait: bool = False) -> list[CardView]:
    """Les cartes en cache d'un contexte ; une lecture périmée (ou jamais faite) est lancée en arrière-plan, ou attendue si `wait`.
    Sans dépôt déclaré : aucune carte, aucun appel."""
    if not ctx.repo:
        return []
    with _lock:
        hit = _cache.get(ctx.id)
        stale = hit is None or time.monotonic() - hit[0] >= TTL_S
        start = stale and ctx.id not in _busy
        if start:
            _busy.add(ctx.id)
    if start:
        if wait:
            _read(ctx)
        else:
            threading.Thread(target=_read, args=(ctx,), name=f"production-{ctx.id}", daemon=True).start()
    with _lock:
        hit = _cache.get(ctx.id)
    return list(hit[1]) if hit else []


def context_views(contexts: list[ProdContext]) -> list[Context]:
    return [Context(id=c.id, label=c.label) for c in contexts]
