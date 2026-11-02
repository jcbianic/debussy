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
from .release_models import ProductionLineView, ProductionStepView

TTL_S = 120.0          # durée de vie d'une lecture GitHub (la période de `gh` dans loops.py)
WINDOW_DAYS = 14       # fusionnées / fermées : les 14 derniers jours
MAX_CARDS = 60         # par contexte
GH_TIMEOUT_S = 30
SYNC = False           # les tests : la lecture GitHub est faite et attendue par l'appelant, jamais en fil
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH = re.compile(r"^[A-Za-z0-9._/-]{1,100}$")
STEP_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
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
_logged: set[str] = set()   # une ligne de journal par fichier invalide (tant qu'il ne change pas)
_version = 0                # +1 à chaque lecture GitHub terminée : le jeton du snapshot


def version() -> int:
    return _version


def forget() -> None:
    """Les tests : oublier le cache et les journaux déjà dits."""
    global _version
    with _lock:
        _cache.clear(), _prs.clear(), _busy.clear(), _logged.clear()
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
    ctx = ProdContext(id=cid, label=label.strip(), repo=repo, pr_target=target, steps=steps,
                      merge=doc["merge"] if isinstance(doc.get("merge"), str) else None)
    ctx.train = train_of(path, ctx, doc.get("train"))
    return ctx


TRAIN_KINDS = ("work", "pr", "base", "promotion")


def train_of(path, ctx: ProdContext, raw) -> list[dict]:
    """Le train du contexte : `train` du fichier, liste ordonnée d'étapes {id, label, kind: work|pr|base|promotion, manual?, reason?} ; absent ou
    invalide (dit une fois dans le journal), un train par défaut sans promotion : travail, PR vers la base, base."""
    base = ctx.pr_target or "base"
    default = [{"id": "work", "label": "Travail", "kind": "work"}, {"id": "pr", "label": f"PR vers {base}", "kind": "pr"}, {"id": "base", "label": base, "kind": "base"}]
    if raw is None:
        return default
    ok = isinstance(raw, list) and raw
    out: list[dict] = []
    for x in raw if ok else []:
        if not (isinstance(x, dict) and isinstance(x.get("id"), str) and STEP_ID.match(x["id"]) and isinstance(x.get("label"), str) and x["label"].strip()
                and x.get("kind") in TRAIN_KINDS and all(x["id"] != y["id"] for y in out)):
            ok = False
            break
        out.append({"id": x["id"], "label": x["label"].strip(), "kind": x["kind"], "manual": x.get("manual") is True,
                    "reason": x["reason"].strip()[:300] if isinstance(x.get("reason"), str) and x["reason"].strip() else None})
    if not ok:
        _once(f"{path}:train", "train-ignored", file=path.name, why="train invalide : train par défaut")
        return default
    return out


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


def _fetch(ctx: ProdContext) -> tuple[list[CardView], list[Pr]]:
    """Les cartes d'un contexte, lues sur GitHub (lecture seule), et ses PR avec leur branche. Lève à la première erreur de gh."""
    gh = v1.load().gh
    since = (datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%d")
    lim = str(MAX_CARDS)
    steps = {s.id for s in ctx.steps}
    out: list[CardView] = []
    prs: list[Pr] = []

    def add(step: str, rows, stamp: str, pr: bool):
        if step in steps:
            out.extend(c for r in (rows or []) if isinstance(r, dict) and (c := _card(ctx, r, step, r.get(stamp), pr=pr)))
            # La branche d'une PR rattache à sa carte l'idée native qui l'a fait naître ; l'étape cible doit être au workflow du contexte.
            if pr and PR_STEP[step] in steps:
                prs.extend(Pr(f"gh-{r['number']}", r["headRefName"], PR_STEP[step], _since(r.get(stamp)), r.get("url"))
                           for r in (rows or []) if isinstance(r, dict) and isinstance(r.get("number"), int) and isinstance(r.get("headRefName"), str) and _since(r.get(stamp)))
    add("framing", gh("issue", "list", "-R", ctx.repo, "--state", "open", "--limit", lim, "--json", "number,title,createdAt,url", timeout=GH_TIMEOUT_S), "createdAt", False)
    base = ["--base", ctx.pr_target] if ctx.pr_target else []
    # Une PR ouverte vers la base est « PR vers staging » (landing) quand le workflow du contexte a cette étape ; sinon « review » comme avant.
    add("landing" if "landing" in steps else "review", gh("pr", "list", "-R", ctx.repo, "--state", "open", *base, "--limit", lim, "--json", "number,title,createdAt,url,headRefName", timeout=GH_TIMEOUT_S), "createdAt", True)
    add("delivered", gh("pr", "list", "-R", ctx.repo, "--state", "merged", *base, "--search", f"merged:>={since}", "--limit", lim, "--json", "number,title,mergedAt,url,headRefName", timeout=GH_TIMEOUT_S), "mergedAt", True)
    add("rejected", gh("pr", "list", "-R", ctx.repo, "--state", "closed", *base, "--search", f"closed:>={since}", "--limit", lim, "--json", "number,title,closedAt,url,headRefName", timeout=GH_TIMEOUT_S), "closedAt", True)
    seen: set[str] = set()
    uniq = [c for c in out if not (c.task in seen or seen.add(c.task))]
    return sorted(uniq, key=lambda c: c.since, reverse=True)[:MAX_CARDS], prs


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
