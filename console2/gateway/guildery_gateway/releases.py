"""Les releases du produit : la lecture, par ReleaseFlow (src/guildery/service/release_flow.py), jamais simulé.

La passerelle ne garde ici que la fabrique du service (ses ports sur l'état lu), la mémoire de la liste servie, les modèles Pydantic du contrat
(qui valident ce que le service rend), le plafond de la réponse d'un diff de PR et `refresh()` (la relecture de GitHub, que les boucles et « Actualiser » lancent).
Le reste (liste, ordre, portes, vues de chaque release, fiche d'une release et d'une PR, plan, archives, commandes) est ReleaseFlow.

Sources (console2/MAPPING.md § 20) :
- la liste : le dernier cache GitHub, `runtime/console-gh.json` (écrit par `ReleaseFlow.refresh`, que loops.py lance, relu ici) :
  AUCUN appel réseau ici ; sans ce fichier, `releases` n'est pas annoncé ;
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
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.release_flow import ReleaseFlow, ReleaseRefused
from guildery.service.sessions import Sessions

from . import conf, production
from .paths import state_home
from . import sessions as sessions_gw
from .clock import now_iso
from .commands import Refused, refusal
from .release_models import ReleaseDetailView, ReleasePullDetailView, ReleasesView

# Ce que l'extension ne sait pas dire, nommé comme `unavailable` du snapshot. `budget` et `commands` : voir le contrat.
UNAVAILABLE = ["scope-priorities", "scope-estimates", "budget", "publish", "incidents", "commands"]
TTL_S = 20.0            # la liste servie est gardée tant que ni le cache GitHub, ni le plan, ni les contextes ne changent
served = lambda: []     # noqa: E731  les kinds de commande servis : release_commands y pose list(HANDLERS) à son import (ReleasesView.commands)
STATUS = {"invalid": 400, "conflict": 409, "unavailable": 503, "unsupported": 501}   # le code d'un refus du service -> son statut
GH_TIMEOUT_S = 30
_lock = threading.Lock()
_memo: dict = {"at": 0.0, "key": None, "list": None}
_flows: dict[str, ReleaseFlow] = {}
_diff_lock = threading.Lock()   # un diff à la fois : git sur le checkout du produit
DIFF_CTX = ("3", "fn", "all")  # = DIFF_CTX de bin/console
DIFF_CAP = 2_000_000            # octets de JSON au plus par réponse de diff


def gh_file() -> Path:
    return state_home() / "runtime/console-gh.json"


def plan_file() -> Path:
    return state_home() / "operating/release-plan.json"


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

def _settings() -> Settings:
    """guildery.conf du code, évalué pour l'état (comme flow.py) : INKLYNE_REPO, INKLYNE_DIR, INSTANCE_DIR, ROSTER."""
    return conf.settings()


def _wake() -> None:
    """Le tick maintenant (le Host de la passerelle, release_cmd_switch) ; importé ici, à l'appel : release_cmd_switch importe ce module."""
    from . import release_cmd_switch
    release_cmd_switch.wake_tick()


def refresh(wait: bool = True) -> str:
    """Relire GitHub (ReleaseFlow.refresh : les releases, les lots, la feuille de route, le cache `runtime/console-gh.json`, l'archive des fusionnées), puis
    oublier la liste servie ; l'erreur de la lecture, "" si elle a réussi. `wait` : suivre une lecture en cours au lieu de la laisser muette."""
    try:
        return flow().refresh(wait)
    finally:
        forget()


def ports() -> tuple[StateStore, Settings, GhCli]:
    """Les ports de l'état lu sur lesquels les services de release sont construits : son stockage, guildery.conf et le GitHub du produit (jamais en cache : ttl 0).
    Les boucles (loops.py) en bâtissent les portes et les résumés."""
    settings = _settings()
    return StateStore(state_home()), settings, GhCli(settings.get("INKLYNE_REPO"), timeout=GH_TIMEOUT_S, ttl=0)


def flow() -> ReleaseFlow:
    """Le ReleaseFlow de l'état courant (un par dossier d'état : sa garde de doublons vit dans l'instance)."""
    home = state_home()
    key = str(home)
    with _lock:
        if key not in _flows:
            store, settings, github = ports()
            workflows = store.read("operating/workflows.json") or settings.operating("workflows")
            policy = Policy.from_docs(workflows, settings.operating("model-policy") or {}, store.read("operating/proofs.json") or settings.operating("proofs"))
            roster = lambda: (store.read(settings.get("ROSTER")) if settings.get("ROSTER") else None) or {}   # relu à chaque demande
            _flows[key] = ReleaseFlow(
                store, settings, github, sessions_gw.service(), home=home,
                repo=settings.get("INKLYNE_REPO"), policy=policy,
                departments=lambda: {d["id"] for d in roster().get("departments", []) if isinstance(d, dict) and d.get("id")},
                wake=_wake, monotonic=lambda: time.monotonic())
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


# ── la liste servie, mémorisée ──

def _ctx_stamp() -> tuple:
    """Les contextes déclarés (les fichiers), pour que la liste soit recalculée quand l'un change."""
    try:
        return tuple(sorted((p.name, p.stat().st_mtime_ns) for p in (Path(_settings().get("INSTANCE_DIR")) / "contexts").glob("*.json")))
    except OSError:
        return ()


def _mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def unavailable() -> list[str]:
    """UNAVAILABLE, moins « commands » dès que la passerelle sert au moins une commande de release."""
    return [f for f in UNAVAILABLE if f != "commands" or not served()]


def listing() -> ReleasesView:
    key = (_mtime(gh_file()), _mtime(plan_file()), production.version(), _ctx_stamp())
    with _lock:
        if _memo["list"] is not None and _memo["key"] == key and time.time() - _memo["at"] < TTL_S:
            return _memo["list"]
    d = flow().list()
    prod = [production.line_of(c) for c in production.declared()]
    body = ReleasesView.model_validate({"rev": "", "at": now_iso(), **d, "unavailable": unavailable(), "commands": served() or None,
                                        "production": prod or None})
    body.rev = hashlib.sha1(json.dumps(body.model_dump(mode="json", exclude={"rev", "at"} | ({"production"} if not prod else set())),
                                       sort_keys=True, default=str).encode()).hexdigest()[:12]
    with _lock:
        _memo.update(at=time.time(), key=key, list=body)
    return body


def forget() -> None:
    """Oublie le calcul (tests, et une commande d'écriture) : la liste servie et ce que chaque service avait calculé."""
    with _lock:
        _memo.update(at=0.0, key=None, list=None)
        for f in _flows.values():
            f.forget()


# ── détail ──

def detail(ident: str) -> ReleaseDetailView | None:
    listing_ = listing()
    d = flow().view(ident)
    if d is None:
        return None
    return ReleaseDetailView.model_validate({"rev": listing_.rev, "at": now_iso(), "unavailable": unavailable(), **d})


# ── la fiche d'une PR et son diff ──

def pull_detail(ident: str, n: int) -> ReleasePullDetailView | None:
    """Ce que la v1 montre d'une PR au clic : son étape et sa raison (pr_stage), CI, TL;DR, revue, verdict du Directeur, sessions,
    démos, empilement, « Pourquoi ? ». Lu dans la vue mémorisée : aucun appel réseau."""
    listing_ = listing()
    d = flow().pull(ident, n)
    if d is None:
        return None
    return ReleasePullDetailView.model_validate({"rev": listing_.rev, "at": now_iso(), "unavailable": unavailable(), **d})


def pull_diff(ident: str, n: int, ctx: str) -> dict | None:
    """Le diff d'une PR de la release par le service (contextes `3|fn|all`, un cache par sha), un à la fois, plafonné à DIFF_CAP octets : les fichiers au-delà
    sont omis (`truncated`, `omitted`). None : PR hors de la release ; {"error"} : le service ne peut pas le lire."""
    with _diff_lock:
        d = flow().pull(ident, n, diff=ctx)
    if d is None or "error" in d:
        return d
    size, keep = 0, []
    for f in d["files"]:
        size += len(json.dumps(f, ensure_ascii=False))
        if size > DIFF_CAP and keep:
            break
        keep.append(f)
    return d if len(keep) == len(d["files"]) else {**d, "files": keep, "truncated": True, "omitted": len(d["files"]) - len(keep)}
