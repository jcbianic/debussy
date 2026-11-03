"""Snapshot.quota (contract/instance.ts QuotaView) : lecture de caches, jamais d'actualisation.

Sources (MAPPING.md § 9) :
- la mesure : `Ledger.quota()` (guildery.service.ledger), c'est-à-dire `runtime/usage.json` tel que `bin/usage` l'a laissé. Ce module n'appelle PAS `bin/usage`
  (même sans `refresh`, il va chercher la mesure au réseau quand son cache est périmé) : c'est la v1 (watcher) ou le tick qui le fait, ou,
  avec GATEWAY_LOOPS=auto et la v1 arrêtée, loops.py (tâche `pace`, toutes les 300 s) ;
- le compte : `claude auth status --json` (le compte local de Claude Code, un seul), lancé par `conn_run` de la v1,
  mis en cache `ACCOUNT_TTL_S` secondes. Ni login, ni logout, ni jeton lu : seuls `loggedIn`, `subscriptionType`,
  `orgName` et `email` sont gardés ; l'identifiant d'organisation, le répertoire de config et la méthode ne passent pas.

Le snapshot est partagé (cache de la passerelle, flux unique du hub Nuxt) et la console Nuxt n'a aucun login :
l'email est donc MASQUÉ (j***@gmail.com) sauf si GATEWAY_SHOW_EMAIL=1. L'interrupteur :
"""
from __future__ import annotations

import json
import os
import re
import threading
import subprocess
import time
from datetime import datetime, timezone

from guildery.repository.git import Git
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.ledger import Ledger

from .paths import state_home
from .models import QuotaAccountView, QuotaLimitView, QuotaView, QuotaWindowView

SHOW_EMAIL = os.environ.get("GATEWAY_SHOW_EMAIL") == "1"   # <- l'interrupteur : "1" montre l'email en clair à tout le LAN
ACCOUNT_TTL_S = 60.0
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

_lock = threading.Lock()
_cache: tuple[float, dict] | None = None


def mask_email(s: str) -> str:
    """j***@gmail.com : la première lettre et le domaine ; rien d'autre."""
    return EMAIL.sub(lambda m: f"{m[0][0]}***@{m[0].partition('@')[2]}", s)


def shown(s: str | None) -> str | None:
    """Un texte du compte tel qu'il part dans le snapshot : tout email y est masqué (le nom d'organisation de Claude Code
    est souvent « <email>'s Organization »)."""
    if not s:
        return None
    return s if SHOW_EMAIL else mask_email(s)


def _run(args: list[str], timeout: int) -> tuple[int | None, str, str]:
    """(code de sortie, stdout, erreur) d'un CLI, stdin fermé ; l'erreur, sans sa sortie, quand il n'a pas pu tourner."""
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=state_home(), stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout, ""
    except FileNotFoundError:
        return None, "", f"{args[0]} introuvable sur le PATH de la console"
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "", f"{' '.join(args[:3])} : {type(e).__name__}"


def fetch_account_cli() -> dict:
    """`claude auth status --json` (30 s au plus, stdin fermé). {"error": ...} sans détail de sortie."""
    rc, out, err = _run(["claude", "auth", "status", "--json"], 30)
    try:
        d = json.loads(out) if out.strip() else None
    except ValueError:
        d = None
    if not isinstance(d, dict) or "loggedIn" not in d:
        return {"error": "claude auth status --json indisponible" if err or rc else "claude auth status --json : sortie illisible"}
    return {k: d.get(k) for k in ("loggedIn", "subscriptionType", "orgName", "email")}


def fetch_account() -> dict:
    """Le point d'entrée du compte (les tests le remplacent : jamais le vrai `claude`)."""
    return fetch_account_cli()


def account() -> dict:
    global _cache
    with _lock:
        if _cache is None or time.monotonic() - _cache[0] >= ACCOUNT_TTL_S:
            _cache = (time.monotonic(), fetch_account())
        return _cache[1]


def forget() -> None:
    """Oublie le compte en cache (tests)."""
    global _cache
    with _lock:
        _cache = None


def account_view() -> QuotaAccountView:
    d = account()
    if "error" in d:
        return QuotaAccountView(known=False, reason=d["error"])
    logged = d.get("loggedIn") is True
    one = lambda v, n: (str(v).strip()[:n] or None) if isinstance(v, str) else None   # noqa: E731
    return QuotaAccountView(known=True, loggedIn=logged, email=shown(one(d.get("email"), 200)),
                            organization=shown(one(d.get("orgName"), 200)), subscription=one(d.get("subscriptionType"), 40))


def ledger() -> Ledger:
    """Le grand livre de l'état lu (guildery.service.ledger) : quota, statistiques ; reconstruit à chaque appel, la conf et les budgets se relisent."""
    home = state_home()
    return Ledger(StateStore(home), Settings.load(home), home=home, git=Git(home, timeout=10))


def _iso(d: datetime | None) -> str | None:
    return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z") if d is not None else None


def quota_view() -> QuotaView | None:
    """None quand ni la mesure ni le compte ne sont connus (la console annonce alors que le cœur ne mesure pas le quota)."""
    q = ledger().quota()
    acct = account_view()
    probed = _iso(q.fetched_at)
    error = None
    if probed is None:
        error = "aucune mesure du quota en cache (runtime/usage.json)"
    elif q.five_hour_stale or q.week_stale:
        error = "mesure périmée : une fenêtre a été réinitialisée depuis la dernière sonde"
    if probed is None and not acct.known:
        return None
    window = lambda w: QuotaWindowView(percent=w.percent, resetsAt=_iso(w.resets_at)) if w else None   # noqa: E731
    limit = QuotaLimitView(message=q.locked.message, resetsAt=_iso(q.locked.resets_at)) if q.locked else None
    return QuotaView(account=acct, fiveHour=window(q.five_hour), sevenDay=window(q.week), probedAt=probed, error=error, limit=limit)
