"""Les contextes de production d'une instance (MAPPING.md § 25) : `$INSTANCE_DIR/contexts/<id>.json`, lus en LECTURE SEULE.

Ce que la passerelle en tire, rien d'autre : le contexte (`id`, `label`), son workflow (`workflow.steps`, fusionné aux étapes de « self » :
le contrat n'a qu'une liste `steps` pour tout le snapshot) et, du dépôt `repo.github`, des cartes lues sur GitHub : issue ouverte ->
`framing` ; PR ouverte vers `branches.pr_target` -> `review` ; PR fusionnée vers cette base (14 jours) -> `delivered` ; PR fermée non
fusionnée (14 jours) -> `rejected`. Une carte n'est posée que si son étape figure au workflow du contexte.

Aucune écriture sur GitHub : seulement des lectures (ProposalFlow.read_context : `gh api` des issues, `gh pr list`), chacune bornée (--limit, délai).
Les contextes et la lecture sont ceux du service (guildery.service.proposal_flow) ; ce module en fait des vues (cartes, ligne de la page Releases) et garde le cache.
La lecture se fait HORS du recalcul du snapshot (un fil, un à la fois) et se garde TTL_S secondes : le snapshot ne lit que le cache.
gh absent, en erreur, hors ligne : pas de carte de ce contexte et UNE ligne de journal par échec, jamais une exception.
Un fichier de contexte invalide est ignoré (une ligne de journal), jamais une erreur du snapshot.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from . import flow, journal
from .models import CardView, Context, StepView
from .release_models import ProductionLineView, ProductionStepView

TTL_S = 120.0          # durée de vie d'une lecture GitHub (la période de `gh` dans loops.py)
WINDOW_DAYS = 14       # fusionnées / fermées : les 14 derniers jours
MAX_CARDS = 60         # par contexte
SYNC = False           # les tests : la lecture GitHub est faite et attendue par l'appelant, jamais en fil
MARK = ("framing", "review", "landing", "delivered", "rejected")   # les étapes que posent les cartes


@dataclass
class ProdContext:
    id: str
    label: str
    repo: str | None
    pr_target: str | None
    steps: list[StepView]
    train: list[dict] = field(default_factory=list)   # [{id, label, kind, manual?, reason?}] : voir train_of
    merge: str | None = None


@dataclass(frozen=True)
class Pr:
    """Une PR du contexte lue sur GitHub, avec sa branche : ce qui rattache une carte native (une idée cadrée dans ce contexte) à sa PR."""
    task: str       # la carte gh-<n> qu'elle fait aussi
    head: str       # sa branche de tête
    step: str       # l'étape qu'elle donne à la carte native : landing (ouverte), delivered (fusionnée), rejected (fermée)
    at: str
    url: str | None


_lock = threading.Lock()
_cache: dict[str, tuple[float, list[CardView], bool]] = {}   # id du contexte -> (instant de la lecture, cartes, lecture réussie)
_prs: dict[str, list[Pr]] = {}                               # id du contexte -> ses PR avec leur branche (même lecture que le cache)
PR_STEP = {"review": "landing", "landing": "landing", "delivered": "delivered", "rejected": "rejected"}   # étape de la carte gh-<n> -> étape de la carte native
_busy: set[str] = set()
_version = 0                # +1 à chaque lecture GitHub terminée : le jeton du snapshot


def version() -> int:
    return _version


def forget() -> None:
    """Les tests : oublier le cache et les journaux déjà dits (le service avec eux)."""
    global _version
    flow.reset()
    with _lock:
        _cache.clear(), _prs.clear(), _busy.clear()
        _version = 0


def declared() -> list[ProdContext]:
    """Les contextes déclarés par `$INSTANCE_DIR/contexts/*.json` (ordre des noms de fichier), lus par le service. Sans dossier : []. Un fichier invalide : ignoré
    (une ligne de journal)."""
    return [ProdContext(id=c.id, label=c.label, repo=c.repo, pr_target=c.pr_target, merge=c.merge, train=[dict(t) for t in c.train],
                        steps=[StepView(id=s.id, label=s.label, **({"waitCause": c.wait_causes[s.id]} if s.id in c.wait_causes else {})) for s in c.steps])
            for c in flow.get().contexts()]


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
def _card(ctx: ProdContext, c) -> CardView:
    kind = "PR" if c.pr else "issue"
    return CardView(context=ctx.id, task=f"gh-{c.number}", step=c.step, since=c.since, title=c.title,
                    description=f"{kind} {ctx.repo}#{c.number}" + (f" · {c.url}" if c.url else ""),
                    **({"publishPr": {"url": c.url}} if c.pr and c.url else {}))


def _fetch(ctx: ProdContext) -> tuple[list[CardView], list[Pr]]:
    """Les cartes d'un contexte, lues sur GitHub (lecture seule) par le service, et ses PR avec leur branche. Lève à la première erreur de gh."""
    r = flow.get().read_context(ctx.id)
    return [_card(ctx, c) for c in r.cards], [Pr(p.task, p.head, p.step, p.at, p.url) for p in r.prs]


def _read(ctx: ProdContext) -> None:
    global _version
    ok = True
    try:
        cards, prs = _fetch(ctx)
    except Exception as e:   # noqa: BLE001 : gh absent, hors ligne, non authentifié, sortie illisible : pas de carte, une ligne
        cards, prs, ok = [], [], False
        journal.emit("warn", "production", what="gh-failed", context=ctx.id, exc=f"{type(e).__name__}: {e}"[:160])
    with _lock:
        _cache[ctx.id] = (time.monotonic(), cards, ok)
        _prs[ctx.id] = prs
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


def _matches(head: str, task: str) -> bool:
    return head == task or head.startswith(task + "-")


def adopted(task: str, context: str) -> Pr | None:
    """La PR d'une carte native du contexte : celle dont la branche est l'id de la carte (`<id>` ou `<id>-…`, la convention de bin/build),
    la plus récente. Rien tant que la lecture GitHub n'a pas eu lieu, ou si l'étape cible n'est pas au workflow du contexte."""
    with _lock:
        recs = [r for r in _prs.get(context, ()) if _matches(r.head, task)]
    return max(recs, key=lambda r: r.at, default=None)


def adopts(gh_task: str, natives: set[str]) -> bool:
    """La carte gh-<n> est la PR d'une carte native : elle ne s'affiche pas deux fois."""
    with _lock:
        return any(r.task == gh_task and any(_matches(r.head, n) for n in natives) for recs in _prs.values() for r in recs)


def read_ok(ctx: ProdContext) -> bool | None:
    """La dernière lecture GitHub du contexte : True, False (échec), None (pas encore faite)."""
    with _lock:
        hit = _cache.get(ctx.id)
    return None if hit is None else hit[2]


# ── la ligne du contexte sur la page Releases ──
def _when(c: CardView) -> str:
    return c.since[:10]


def line_of(ctx: ProdContext, wait: bool = False) -> ProductionLineView:
    """Une ligne par contexte : son train, chaque étape dite par les cartes lues (`cards_of`) ; jamais simulée. Une étape que GitHub ne dit pas
    (lecture pas faite ou en échec) est `locked` avec sa raison ; une promotion est `locked` avec la raison que déclare le fichier."""
    cards = cards_of(ctx, wait or SYNC)
    ok = read_ok(ctx)
    by = {step: [c for c in cards if c.step == step] for step in MARK}
    steps: list[ProductionStepView] = []
    for t in ctx.train:
        n, st, reason, at, waiting = 0, "locked", t.get("reason"), None, None
        if t["kind"] == "promotion":
            st, reason = "locked", t.get("reason") or "promotion manuelle"
        elif not ctx.repo:
            reason = "aucun dépôt déclaré"
        elif ok is not True:
            reason = "lecture GitHub en cours" if ok is None else "lecture GitHub indisponible"
        else:
            if t["kind"] == "work":
                lst = by["framing"]
                n, st, reason = len(lst), "active" if lst else "locked", f"{len(lst)} issue(s) ouverte(s)" if lst else "aucune issue ouverte"
            elif t["kind"] == "pr":
                lst = by["landing"] + by["review"]
                manual = t.get("manual") or ctx.merge == "manual"
                n, st = len(lst), ("you" if manual else "active") if lst else "locked"
                waiting = n if st == "you" else None
                reason = (f"{n} PR ouverte(s)" + (", fusion manuelle" if manual else "")) if lst else "aucune PR ouverte"
            else:
                lst = sorted(by["delivered"], key=lambda c: c.since, reverse=True)
                n, st = len(lst), "done" if lst else "locked"
                at = lst[0].since if lst else None
                reason = f"{n} PR fusionnée(s) en {WINDOW_DAYS} j, la dernière {lst[0].task} le {_when(lst[0])}" if lst else f"aucune PR fusionnée en {WINDOW_DAYS} j"
        steps.append(ProductionStepView(id=t["id"], label=t["label"], kind=t["kind"], status=st, done=n if st == "done" else 0, total=n,
                                        progress=1.0 if st == "done" else 0.0, waiting=waiting, reason=reason, at=at, manual=True if t.get("manual") else None))
    return ProductionLineView(id=f"ctx-{ctx.id}", context=ctx.id, label=ctx.label, repo=ctx.repo, base=ctx.pr_target, steps=steps,
                              waiting=sum(x.waiting or 0 for x in steps))


def context_views(contexts: list[ProdContext]) -> list[Context]:
    return [Context(id=c.id, label=c.label) for c in contexts]
