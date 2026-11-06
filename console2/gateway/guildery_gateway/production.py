"""Les contextes de production d'une instance (MAPPING.md § 25) : `$INSTANCE_DIR/contexts/<id>.json`, lus en LECTURE SEULE.

Ce que la passerelle en tire, rien d'autre : le contexte (`id`, `label`), son workflow (`workflow.steps`, fusionné aux étapes de « self » :
le contrat n'a qu'une liste `steps` pour tout le snapshot) et, du dépôt `repo.github`, des cartes lues sur GitHub : issue ouverte ->
`framing` ; PR ouverte vers `branches.pr_target` -> `review` ; PR fusionnée vers cette base (14 jours) -> `delivered` ; PR fermée non
fusionnée (14 jours) -> `rejected`. Une carte n'est posée que si son étape figure au workflow du contexte.

Aucune écriture sur GitHub : seulement des lectures (ProposalFlow.read_context : `gh api` des issues, `gh pr list`), chacune bornée (--limit, délai).
Les contextes et la lecture sont ceux du service (guildery.service.proposal_flow) ; ce module en fait des vues (cartes, ligne de la page Releases) et garde le cache.
La lecture se fait HORS du recalcul du snapshot (un fil, un à la fois) et se garde TTL_S secondes : le snapshot ne lit que le cache.
Une lecture qui échoue sur un délai, un 5xx ou le réseau est retentée une fois après RETRY_S secondes avant de conclure ; en échec, le contexte GARDE les dernières cartes
lues avec succès (périmées) et UNE ligne de journal par échec, jamais une exception. L'état de la lecture (ok, périmé depuis, en échec et sa
raison) est servi avec le contexte (`read`), et ses étapes (`steps`) avec lui : le board de production les prend pour colonnes.
Un fichier de contexte invalide est ignoré (une ligne de journal), jamais une erreur du snapshot.

Un contexte peut avoir plusieurs dépôts (`repo.github` une liste : une carte y est gh-<dépôt>-<n>), ne poser aucune issue sur son board
(`board.issues: false`) et n'y garder que les PR d'un login (`board.prs_of`). Ses issues entrent alors par ses ENTRÉES (`intake`, MAPPING.md § 28) :
les issues ouvertes qui lui sont assignées sur un projet GitHub, rangées par leur statut au projet, lues à la demande (`intake_view`, la modale
« Entrées » du board, GET /api/context/<id>/intake) et gardées TTL_S secondes ; un Go (commande `problem` dont la description est la référence
<propriétaire>/<dépôt>#<n> de l'entrée, commands.send_idea) en fait une idée du contexte (ContextIntakes.go), qui suit le flow de self.
"""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import flow, journal
from guildery.service.proposal_flow import FlowRefused

from .models import CardView, Context, ContextReadView, StepView, View
from .release_models import ProductionLineView, ProductionStepView

TTL_S = 120.0          # durée de vie d'une lecture GitHub (la période de `gh` dans loops.py)
WINDOW_DAYS = 14       # fusionnées / fermées : les 14 derniers jours
MAX_CARDS = 60         # par contexte
RETRY_S = 5.0          # une lecture en échec est retentée une fois après ce délai (un 504 ou un délai passager de GitHub)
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
    intake: bool = False                               # le contexte a des entrées (`intake`) : le bouton « Entrées » de son board
    cards: str | None = None                           # câblé : comment naissent les cartes de son board (classic | orchestrated, ProposalFlow.modes) ; sinon None
    tag: str = ""                                      # `branches.tag` : le tag de l'instance dans ses branches de travail (<carte>-<tag>-…), "" sans


# ── les entrées d'un contexte (contract-guildery/production.ts : ContextIntakeView) ──
class IntakeItemView(View):
    ref: str                 # <propriétaire>/<dépôt>#<n> : l'id de l'entrée, ce qu'envoie son Go
    repo: str
    number: int
    title: str
    url: str | None = None
    status: str              # son statut au projet
    updatedAt: str
    card: str | None = None  # la carte qu'un Go en a déjà faite


class IntakeGroupView(View):
    id: str
    label: str               # « À cadrer », « À reprendre »
    go: str                  # le libellé de son Go
    statuses: list[str]
    items: list[IntakeItemView]


class ContextIntakeView(View):
    context: str
    label: str
    project: str             # <propriétaire>/<numéro> du projet GitHub, "" sans projet (toutes les issues ouvertes des dépôts, hors bots)
    read: ContextReadView    # ok, ou en échec (`stale` : les entrées sont celles de `at` ; `failed` : aucune) et pourquoi
    pending: int             # les entrées qu'aucun Go n'a encore lancées : le (n) du bouton
    groups: list[IntakeGroupView]


@dataclass(frozen=True)
class Pr:
    """Une PR du contexte lue sur GitHub, avec sa branche : ce qui rattache une carte native (une idée cadrée dans ce contexte) à sa PR."""
    task: str       # la carte gh-<n> qu'elle fait aussi
    head: str       # sa branche de tête
    step: str       # l'étape qu'elle donne à la carte native : landing (ouverte), delivered (fusionnée), rejected (fermée)
    at: str
    url: str | None
    tag: str = ""   # le tag de l'instance du contexte : avec lui, seule une branche `<carte>-<tag>-…` est celle d'une carte native


_lock = threading.Lock()
_cache: dict[str, tuple[float, list[CardView], bool]] = {}   # id du contexte -> (instant de la lecture, cartes, lecture réussie)
_state: dict[str, ContextReadView] = {}                      # id du contexte -> l'état de sa dernière lecture (ce que dit le bandeau du board)
_prs: dict[str, list[Pr]] = {}                               # id du contexte -> ses PR avec leur branche (même lecture que le cache)
PR_STEP = {"review": "landing", "landing": "landing", "delivered": "delivered", "rejected": "rejected"}   # étape de la carte gh-<n> -> étape de la carte native
_busy: set[str] = set()
_intake: dict[str, tuple[float, list, ContextReadView]] = {}   # id du contexte -> (instant de la lecture, entrées lues, état de la lecture)
_version = 0                # +1 à chaque lecture GitHub terminée : le jeton du snapshot


def version() -> int:
    return _version


def forget() -> None:
    """Les tests : oublier le cache et les journaux déjà dits (le service avec eux)."""
    global _version
    flow.reset()
    with _lock:
        _cache.clear(), _prs.clear(), _busy.clear(), _state.clear(), _intake.clear()
        _version = 0


def declared() -> list[ProdContext]:
    """Les contextes déclarés par `$INSTANCE_DIR/contexts/*.json` (ordre des noms de fichier), lus par le service. Sans dossier : []. Un fichier invalide : ignoré
    (une ligne de journal)."""
    modes = flow.get().modes
    return [ProdContext(id=c.id, label=c.label, repo=c.repo, pr_target=c.pr_target, merge=c.merge, train=[dict(t) for t in c.train], intake=c.intake is not None, tag=c.tag,
                        cards=m.cards if c.wired and (m := modes.get(c.id)) else None,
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
    return CardView(context=ctx.id, task=c.task or f"gh-{c.number}", step=c.step, since=c.since, title=c.title,
                    description=f"{kind} {c.repo or ctx.repo}#{c.number}" + (f" · {c.url}" if c.url else ""),
                    **({"publishPr": {"url": c.url}} if c.pr and c.url else {}))


def _fetch(ctx: ProdContext) -> tuple[list[CardView], list[Pr]]:
    """Les cartes d'un contexte, lues sur GitHub (lecture seule) par le service, et ses PR avec leur branche. Lève à la première erreur de gh."""
    r = flow.get().read_context(ctx.id)
    return [_card(ctx, c) for c in r.cards], [Pr(p.task, p.head, p.step, p.at, p.url, ctx.tag) for p in r.prs]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def reason_of(e: Exception) -> str:
    """Pourquoi la lecture a échoué, en quelques mots pour le bandeau du board (le détail est dans la ligne de journal)."""
    text = str(e)
    if "read:project" in text:   # avant « HTTP 4xx » : gh le dit dans une réponse 403 ou une erreur GraphQL
        return "gh n'a pas le scope read:project (gh auth refresh -s read:project)"
    if isinstance(e, FileNotFoundError) or "No such file" in text:
        return "gh introuvable sur cette machine"
    if m := re.search(r"HTTP (\d{3})", text):   # avant le délai : « HTTP 504: Gateway Timeout » est une réponse de GitHub
        return f"GitHub répond {m.group(1)}"
    if "timed out" in text or "timeout" in text.lower():
        return "GitHub n'a pas répondu en 30 s"
    if "error connecting" in text or "internet connection" in text:
        return "GitHub injoignable (réseau)"
    if "auth login" in text or "not logged" in text:
        return "gh n'est pas authentifié"
    return "lecture de GitHub en erreur"


def transient(e: Exception) -> bool:
    """Un échec qui peut passer d'un instant à l'autre (délai, 5xx, réseau) : il vaut une nouvelle tentative ; gh absent, non authentifié ou une
    sortie illisible, non."""
    r = reason_of(e)
    return r.startswith(("GitHub n'a pas répondu", "GitHub injoignable")) or bool(re.match(r"GitHub répond 5\d\d", r))


def _read(ctx: ProdContext) -> None:
    global _version
    err: Exception | None = None
    for attempt in range(2):   # une nouvelle tentative après RETRY_S avant de conclure à l'échec
        try:
            cards, prs = _fetch(ctx)
            err = None
            break
        except Exception as e:   # noqa: BLE001 : gh absent, hors ligne, non authentifié, sortie illisible
            err = e
            if attempt == 1 or not transient(e):
                break
            if RETRY_S > 0:
                time.sleep(RETRY_S)
    with _lock:
        prev = _cache.get(ctx.id)
        last = _state.get(ctx.id)
        if err is None:
            _cache[ctx.id] = (time.monotonic(), cards, True)
            _prs[ctx.id] = prs
            _state[ctx.id] = ContextReadView(state="ok", at=_now())
        else:
            # Les dernières cartes lues avec succès sont gardées (périmées), jamais remplacées par rien.
            ok_at = last.at if last is not None else None
            _cache[ctx.id] = (time.monotonic(), prev[1] if prev else [], False)
            _state[ctx.id] = ContextReadView(state="stale" if ok_at else "failed", at=ok_at, failedAt=_now(), reason=reason_of(err))
        _busy.discard(ctx.id)
        _version += 1
    if err is not None:
        journal.emit("warn", "production", what="gh-failed", context=ctx.id, exc=f"{type(err).__name__}: {err}"[:160])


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


def _matches(head: str, task: str, tag: str = "") -> bool:
    """La branche `head` est celle de la carte `task` : `<id>` ou `<id>-…` ; avec le tag de l'instance du contexte, seulement `<id>-<tag>-…`
    (les branches du Guildery lui-même, aux mêmes ids de carte dans le même dépôt, ne sont jamais prises)."""
    return head.startswith(f"{task}-{tag}-") if tag else head == task or head.startswith(task + "-")


def adopted(task: str, context: str) -> Pr | None:
    """La PR d'une carte native du contexte : celle dont la branche est l'id de la carte (`<id>` ou `<id>-…`, la convention de bin/build ; `<id>-<tag>-…` si le contexte a un tag),
    la plus récente. Rien tant que la lecture GitHub n'a pas eu lieu, ou si l'étape cible n'est pas au workflow du contexte."""
    with _lock:
        recs = [r for r in _prs.get(context, ()) if _matches(r.head, task, r.tag)]
    return max(recs, key=lambda r: r.at, default=None)


def adopts(gh_task: str, natives: set[str]) -> bool:
    """La carte gh-<n> est la PR d'une carte native : elle ne s'affiche pas deux fois."""
    with _lock:
        return any(r.task == gh_task and any(_matches(r.head, n, r.tag) for n in natives) for recs in _prs.values() for r in recs)


def read_view(ctx: ProdContext) -> ContextReadView | None:
    """L'état de la lecture GitHub du contexte, pour le snapshot : `pending` (pas encore faite), `ok`, `stale` (en échec, les cartes sont celles
    de `at`), `failed` (jamais réussie). Sans dépôt déclaré : None (rien à lire)."""
    if not ctx.repo:
        return None
    with _lock:
        return _state.get(ctx.id) or ContextReadView(state="pending")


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
    """Chaque contexte avec les étapes de son workflow (les colonnes de son board) et l'état de sa lecture GitHub."""
    return [Context(id=c.id, label=c.label, steps=c.steps, read=read_view(c), cards=c.cards) for c in contexts]


# ── les entrées d'un contexte (MAPPING.md § 28) ──
def intake_view(context: str, fresh: bool = False) -> ContextIntakeView | None:
    """Les entrées d'un contexte déclaré, groupées comme le dit son `intake` : relues sur GitHub (ContextIntakes.items) quand la lecture a plus
    de TTL_S secondes ou si `fresh`, sinon celles du cache. En échec : les dernières lues (périmées) et une ligne de journal, jamais une
    exception. None : contexte inconnu ou sans entrées."""
    ctx = next((c for c in flow.get().contexts() if c.id == context), None)
    if ctx is None or ctx.intake is None or not ctx.repos:
        return None
    with _lock:
        hit = _intake.get(context)
    if fresh or hit is None or time.monotonic() - hit[0] >= TTL_S:
        try:
            items = list(flow.get().intakes.items(context))
            hit = (time.monotonic(), items, ContextReadView(state="ok", at=_now()))
        except FlowRefused as e:
            last = hit[2] if hit else None
            ok_at = last.at if last is not None else None
            hit = (time.monotonic(), hit[1] if hit else [], ContextReadView(state="stale" if ok_at else "failed", at=ok_at, failedAt=_now(), reason=reason_of(e)))
            journal.emit("warn", "production", what="intake-failed", context=context, exc=str(e)[:160])
        with _lock:
            _intake[context] = hit
    _, items, read = hit
    groups = [IntakeGroupView(id=g.id, label=g.label, go=g.go, statuses=list(g.statuses),
                              items=[IntakeItemView(ref=i.ref, repo=i.repo, number=i.number, title=i.title, url=i.url, status=i.status,
                                                    updatedAt=i.updated, card=i.card) for i in items if i.group == g.id])
              for g in ctx.intake.groups]
    return ContextIntakeView(context=ctx.id, label=ctx.label, project=ctx.intake.project, read=read,
                             pending=sum(1 for i in items if not i.card), groups=groups)


def has_intake(context: str) -> bool:
    return any(c.id == context and c.intake for c in declared())


def forget_intake(context: str) -> None:
    """Après un Go : la prochaine lecture des entrées repasse par GitHub (l'entrée lancée y porte sa carte)."""
    with _lock:
        _intake.pop(context, None)
