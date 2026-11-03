"""Les releases du produit : la lecture, par ReleaseFlow (src/guildery/service/release_flow.py), jamais simulé.

La passerelle ne garde ici que la fabrique du service (ses ports sur l'état lu), la mémoire de la liste servie, les modèles Pydantic du contrat
(qui valident ce que le service rend) et le diff d'une PR (`pr_diff` de la v1, bin/console : pas encore porté).
Le reste (liste, ordre, portes, vues de chaque release, fiche d'une release et d'une PR, plan, archives, commandes) est ReleaseFlow.

Sources (console2/MAPPING.md § 20) :
- la liste : le dernier cache GitHub de la v1, `runtime/console-gh.json` (écrit par la boucle de bin/console, relu par la passerelle, loops.py) :
  AUCUN appel réseau ici ; sans ce fichier, `releases` n'est pas annoncé ;
- les fusionnées : les archives `bridge/archives/<v>.release.json` ; le plan : `operating/release-plan.json`.
Les commandes d'écriture sont servies par release_commands.py (qui pose `served`) : ce module ne l'importe pas.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import threading
import time
from pathlib import Path

from guildery.domain.policy import Policy
from guildery.repository.github import GhCli
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.release_flow import ReleaseFlow, ReleaseRefused
from guildery.service.sessions import Sessions

from . import production, v1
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
_archive_threads = threading.Lock()
_installed = threading.Lock()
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

def _settings() -> Settings:
    """guildery.conf du code, évalué pour l'état (comme flow.py) : INKLYNE_REPO, INKLYNE_DIR, INSTANCE_DIR, ROSTER."""
    return Settings.load(v1.CODE_ROOT, environ={**os.environ, "GUILDERY_HOME": str(v1.state_home())})


def guard(m, original):
    """`original` (l'archive() de la v1) rendue idempotente : verrou de thread + verrou de fichier (runtime/archive.lock, le même que celui de la
    v1), puis « déjà rangée : rien » (ni `.request` redéposé, ni wake). Deux processus, un cache (risque O5) : la v1 (sa boucle) et cette
    passerelle lisent et archivent GitHub chacune de son côté, `GH_LOCK` est par processus : celui qui voit la release fusionnée en premier
    la range, l'autre, sur une lecture faite avant, la rangerait aussi. Reste, hors de portée sans toucher à la v1, la fenêtre de quelques
    millisecondes où l'autre processus écrit au même instant (tests/test_release_cmd_ship.py)."""
    original = getattr(original, "unlocked", original)   # l'archive() de la v1 prend déjà ce verrou : ici on le tient, on appelle son corps

    def archive(rel: dict) -> None:
        lock = m.RUNTIME / "archive.lock"
        record = m.RS.ARCHIVES / f"{rel['version']}.release.json"
        with _archive_threads:
            lock.parent.mkdir(parents=True, exist_ok=True)
            with open(lock, "a") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                try:
                    if record.exists():   # rangée par l'autre processus (ou par un refresh précédent) : ni `.request` redéposé, ni wake
                        return
                    original(rel)
                finally:
                    fcntl.flock(fh, fcntl.LOCK_UN)

    archive._ship_guard = True   # type: ignore[attr-defined]
    archive.__wrapped__ = original   # type: ignore[attr-defined]
    return archive


def guard_archive(m) -> None:
    """Pose la garde sur `m.archive` (refresh_gh cherche `archive` dans les globales du module à chaque appel). Une seule fois."""
    with _installed:
        if not getattr(m.archive, "_ship_guard", False):
            m.archive = guard(m, m.archive)


def _refresh() -> str:
    """Relire GitHub (la v1 : fetch des releases, archive des fusionnées sous la garde, cache runtime/console-gh.json) ; l'erreur de la lecture,
    "" si elle a réussi. `gh_cache_load` n'y est pas : c'est le service qui lit le fichier."""
    m = v1.load()
    guard_archive(m)
    with m.GH_LOCK:   # une lecture en cours finit d'abord
        pass
    m.refresh_gh()
    return m.CACHE["gh_error"]


def flow() -> ReleaseFlow:
    """Le ReleaseFlow de l'état courant (un par dossier d'état : sa garde de doublons vit dans l'instance)."""
    home = v1.state_home()
    key = str(home)
    with _lock:
        if key not in _flows:
            settings, store = _settings(), StateStore(home)
            workflows = store.read("operating/workflows.json") or settings.operating("workflows")
            policy = Policy.from_docs(workflows, settings.operating("model-policy") or {}, store.read("operating/proofs.json") or settings.operating("proofs"))
            roster = lambda: (store.read(settings.get("ROSTER")) if settings.get("ROSTER") else None) or {}   # relu à chaque demande
            _flows[key] = ReleaseFlow(
                store, settings, GhCli(settings.get("INKLYNE_REPO"), timeout=GH_TIMEOUT_S, ttl=0), sessions_gw.service(), home=home,
                repo=settings.get("INKLYNE_REPO"), policy=policy,
                departments=lambda: {d["id"] for d in roster().get("departments", []) if isinstance(d, dict) and d.get("id")},
                wake=lambda: v1.load().wake(), refresh=_refresh, monotonic=lambda: time.monotonic())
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
    """`pr_diff` de la v1 en processus (mêmes contextes `3|fn|all`, même cache par sha), un à la fois, plafonné à DIFF_CAP octets :
    les fichiers au-delà sont omis (`truncated`, `omitted`). None : PR hors de la release ; {"error"} : la v1 ne peut pas le lire."""
    if flow().pull(ident, n) is None:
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
