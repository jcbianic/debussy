"""Les releases du produit : la lecture, par ReleaseFlow (src/guildery/service/release_flow.py), jamais simulé.

La passerelle ne garde ici que ce que le service ne sait pas encore faire seul :
- la vue vivante de chaque release (`release_view` de la v1, bin/console), mémorisée 20 s : c'est le `Live` de ReleaseFlow (`V1Live`) ;
- les modèles Pydantic du contrat, qui valident ce que le service rend ;
- le diff d'une PR (`pr_diff` de la v1).
Le reste (liste, ordre, portes, fiche d'une release et d'une PR, plan, archives) est ReleaseFlow.

Sources (console2/MAPPING.md § 20) :
- la liste : le dernier cache GitHub de la v1, `runtime/console-gh.json` (écrit par la boucle de bin/console, rechargé ici par
  `gh_cache_load`) : AUCUN appel réseau de la passerelle ; sans ce fichier, `releases` n'est pas annoncé ;
- les fusionnées : les archives `bridge/archives/<v>.release.json` ; le plan : `operating/release-plan.json`.
Les commandes d'écriture sont servies par release_commands.py (qui pose `served`) : ce module ne l'importe pas.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path

from guildery.domain.policy import Policy
from guildery.repository.github import GhCli
from guildery.repository.state_store import StateStore
from guildery.service.release_flow import Board, ReleaseFlow, ReleaseRefused

from . import pr_stage, production, v1
from .clock import now_iso
from .commands import Refused, refusal
from .release_models import ReleaseDetailView, ReleasePullDetailView, ReleasesView

# Ce que l'extension ne sait pas dire, nommé comme `unavailable` du snapshot. `budget` et `commands` : voir le contrat.
UNAVAILABLE = ["scope-priorities", "scope-estimates", "budget", "publish", "incidents", "commands"]
TTL_S = 20.0            # une liste calcule release_view de chaque release (le grill de 1.6.0 pèse 58 questions) : pas à chaque requête
served = lambda: []     # noqa: E731  les kinds de commande servis : release_commands y pose list(HANDLERS) à son import (ReleasesView.commands)
STATUS = {"invalid": 400, "conflict": 409, "unavailable": 503, "unsupported": 501}   # le code d'un refus du service -> son statut
_lock = threading.Lock()
_memo: dict = {"at": 0.0, "key": None, "board": None, "ctx": None, "list": None}
_flows: dict[str, ReleaseFlow] = {}
_diff_lock = threading.Lock()   # un diff à la fois : git sur le checkout du produit
DIFF_CTX = ("3", "fn", "all")  # = DIFF_CTX de bin/console
DIFF_CAP = 2_000_000            # octets de JSON au plus par réponse de diff


def gh_file() -> Path:
    return v1.state_home() / "runtime/console-gh.json"


def plan_file() -> Path:
    return v1.state_home() / "operating/release-plan.json"


def available() -> bool:
    """`releases` est annoncé quand le cache GitHub de la v1 est lisible et porte sa liste, ou dès qu'un contexte de production est déclaré."""
    if production.declared():
        return True
    try:
        d = json.loads(gh_file().read_text())
    except (OSError, ValueError):
        return False
    return isinstance(d, dict) and isinstance(d.get("gh"), list)


def _mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


# ── le service ──

class V1Live:
    """Ce que ReleaseFlow demande à la v1 : le tableau des releases ouvertes, et relire GitHub."""

    def board(self) -> Board:
        return _fresh()[0]

    def refresh(self) -> None:
        m = v1.load()
        with m.GH_LOCK:   # une lecture en cours finit d'abord
            pass
        m.refresh_gh()


def flow() -> ReleaseFlow:
    """Le ReleaseFlow de l'état courant (un par dossier d'état : sa garde de doublons vit dans l'instance)."""
    home = v1.state_home()
    key = str(home)
    with _lock:
        if key not in _flows:
            m = v1.load()
            _flows[key] = ReleaseFlow(
                StateStore(home), GhCli(m.REPO, ttl=0), V1Live(), home=home, repo=m.REPO, policy=Policy.from_docs(m.WF),
                departments=lambda: {r["id"] for r in v1.load().roster()}, wake=lambda: v1.load().wake(),
                monotonic=lambda: time.monotonic())
        return _flows[key]


def flow_command(kind: str, raw: dict) -> dict:
    """Une commande de release par le service ; ses refus deviennent des Refused (statut et reçu)."""
    try:
        return flow().command(kind, raw)
    except ReleaseRefused as e:
        raise Refused(STATUS.get(e.code, 409), refusal(e.code, e.message, e.field))


def reset() -> None:
    """Oublie les services construits (tests : un état neuf, une garde de doublons vide)."""
    with _lock:
        _flows.clear()


# ── la vue vivante, mémorisée ──

def _talk(msgs: list[dict], versions: set, m) -> dict[str, list[dict]]:
    """La conversation libre du grill de chaque release (threads `grill-<version>[-YYYYmmdd-HHMMSS]`, ceux de la v1), du plus ancien au plus récent."""
    out: dict[str, list[dict]] = {}
    tail = m.IDEA_TAIL
    for x in msgs:
        subj = m.subject(x.get("thread") or "")
        if not subj.startswith("grill-") or subj[6:] not in versions:
            continue
        body = (x.get("body") or "").split(tail)[0].strip()
        if body:
            me = x.get("who") == "director"
            out.setdefault(subj[6:], []).append({"from": "director" if me else x.get("from") or x.get("to") or "", "at": x.get("at") or "",
                                                 "text": body if len(body) <= 2000 else body[:2000].rstrip() + "…", "me": me})
    return out


def _compute() -> tuple[Board, dict]:
    m = v1.load()
    m.gh_cache_load()
    raw = m.CACHE.get("gh") or []
    msgs, sess, stks = m.messages(), m.sessions(), m.stacks()
    running = {s["role"] for s in sess if s["status"] == "running"}
    views: dict[str, dict] = {}
    for rel in raw:
        try:
            view = m.release_view(rel, msgs, stks, running, sess)
        except Exception:   # une release dont la vue échoue ne retire pas les autres : elle est absente, la v1 la montre en erreur
            continue
        views[view["version"]] = view
    # Les sources de pr_stage, celles de S.running, S.verdicts et des démos de la v1, appelées et non copiées.
    ctx = {"running": [s for s in sess if s["status"] == "running"], "verdicts": m.pr_verdicts(msgs)[0], "demos": m.demos()}

    def facts(p: dict) -> dict:
        stage, key, args = pr_stage.pr_stage(p, ctx["running"], ctx["verdicts"], ctx["demos"])
        keys = pr_stage.pr_keys(p)
        return {"stage": stage, "key": key, "args": args, "verdict": pr_stage.live_verdict(p, ctx["verdicts"]),
                "sessions": pr_stage.sessions_on(keys, ctx["running"], p),
                "demos": [d for d in ctx["demos"] if d.get("num") in keys and d.get("kind") != "md"]}

    board = Board(views=views, proposals=(m.CACHE.get("newrel") or {}).get("proposals") or None, talk=_talk(msgs, set(views), m),
                  stage=lambda p: pr_stage.pr_stage(p, ctx["running"], ctx["verdicts"], ctx["demos"])[0], pull_facts=facts)
    return board, ctx


def _ctx_stamp() -> tuple:
    """Les contextes déclarés (les fichiers), pour que la liste soit recalculée quand l'un change."""
    try:
        return tuple(sorted((p.name, p.stat().st_mtime_ns) for p in (v1.load().INSTANCE_DIR / "contexts").glob("*.json")))
    except OSError:
        return ()


def _fresh() -> tuple[Board, dict]:
    key = (_mtime(gh_file()), _mtime(plan_file()), production.version(), _ctx_stamp())
    with _lock:
        if _memo["board"] is not None and _memo["key"] == key and time.time() - _memo["at"] < TTL_S:
            return _memo["board"], _memo["ctx"]
    board, ctx = _compute()
    with _lock:
        _memo.update(at=time.time(), key=key, board=board, ctx=ctx, list=None)
    return board, ctx


def unavailable() -> list[str]:
    """UNAVAILABLE, moins « commands » dès que la passerelle sert au moins une commande de release."""
    return [f for f in UNAVAILABLE if f != "commands" or not served()]


def listing() -> ReleasesView:
    _fresh()
    with _lock:
        if _memo["list"] is not None:
            return _memo["list"]
    d = flow().list()
    prod = [production.line_of(c) for c in production.declared()]
    body = ReleasesView.model_validate({"rev": "", "at": now_iso(), **d, "unavailable": unavailable(), "commands": served() or None,
                                        "production": prod or None})
    body.rev = hashlib.sha1(json.dumps(body.model_dump(mode="json", exclude={"rev", "at"} | ({"production"} if not prod else set())),
                                       sort_keys=True, default=str).encode()).hexdigest()[:12]
    with _lock:
        _memo["list"] = body
    return body


def forget() -> None:
    """Oublie le calcul (tests, et une commande d'écriture)."""
    with _lock:
        _memo.update(at=0.0, key=None, board=None, ctx=None, list=None)


# ── détail ──

def detail(ident: str) -> ReleaseDetailView | None:
    listing_ = listing()
    d = flow().view(ident)
    if d is None:
        return None
    return ReleaseDetailView.model_validate({"rev": listing_.rev, "at": now_iso(), "unavailable": unavailable(), **d})


# ── la fiche d'une PR et son diff ──

def _pr_row(ident: str, n: int) -> tuple[ReleasesView, dict, dict, dict] | None:
    """(liste, vue de la release, contexte, PR) : la PR doit appartenir à la release vivante `ident`, sinon None."""
    listing_ = listing()
    board, ctx = _fresh()
    view = board.views.get(ident)
    pr = next((p for p in (view or {}).get("prs") or [] if p.get("number") == n), None)
    return (listing_, view, ctx, pr) if pr else None


def pull_detail(ident: str, n: int) -> ReleasePullDetailView | None:
    """Ce que la v1 montre d'une PR au clic : son étape et sa raison (pr_stage), CI, TL;DR, revue, verdict du Directeur, sessions,
    démos, empilement, « Pourquoi ? ». Lu dans la vue mémorisée : aucun appel réseau."""
    listing_ = listing()
    d = flow().pull(ident, n)
    if d is None:
        return None
    return ReleasePullDetailView.model_validate({"rev": listing_.rev, "at": now_iso(), "unavailable": unavailable(), **d})


def pull_diff(ident: str, n: int, ctx: str) -> dict | None:
    """`pr_diff` de la v1 en processus (mêmes contextes `3|fn|all`, même cache par sha), un à la fois, plafonné à DIFF_CAP octets :
    les fichiers au-delà sont omis (`truncated`, `omitted`). None : PR hors de la release ; {"error"} : la v1 ne peut pas le lire."""
    if not _pr_row(ident, n):
        return None
    m = v1.load()
    with _diff_lock:
        d = m.pr_diff(n, ctx)
    if "error" in d:
        return d
    size, keep = 0, []
    for f in d["files"]:
        size += len(json.dumps(f, ensure_ascii=False))
        if size > DIFF_CAP and keep:
            break
        keep.append(f)
    return d if len(keep) == len(d["files"]) else {**d, "files": keep, "truncated": True, "omitted": len(d["files"]) - len(keep)}
