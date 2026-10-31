"""Snapshot.quota (contract/instance.ts QuotaView) : lecture de caches, jamais d'actualisation.

Sources (MAPPING.md § 9) :
- la mesure : `quota()` de la v1, c'est-à-dire `runtime/usage.json` tel que `bin/usage` l'a laissé. Ce module n'appelle PAS `bin/usage`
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
import time
from datetime import datetime, timezone

from . import v1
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


def fetch_account_cli() -> dict:
    """`claude auth status --json`, lu par conn_run de la v1 (30 s au plus, stdin fermé). {"error": ...} sans détail de sortie."""
    rc, out, err = v1.load().conn_run(["claude", "auth", "status", "--json"], 30)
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


def _iso(epoch) -> str | None:
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z") if isinstance(epoch, (int, float)) else None


def _window(w: dict) -> tuple[QuotaWindowView | None, bool]:
    """(la fenêtre, périmée ?) d'après le cache de la v1. Une fenêtre dont la réinitialisation est passée ne dit plus rien
    (bin/usage `fresh` la tient pour périmée de même) ; une fenêtre sans date de réinitialisation n'a pas commencé."""
    u, at = w.get("utilization"), v1.load().parse_ts(w.get("resets_at")) if w.get("resets_at") else None
    if not isinstance(u, (int, float)) or isinstance(u, bool):
        return None, False
    if at is None:
        return None, False
    if at <= datetime.now(timezone.utc):
        return None, True
    return QuotaWindowView(percent=round(float(u), 1), resetsAt=at.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")), False


def quota_view() -> QuotaView | None:
    """None quand ni la mesure ni le compte ne sont connus (la console annonce alors que le cœur ne mesure pas le quota)."""
    q = v1.load().quota()
    acct = account_view()
    five, five_stale = _window(q.get("five_hour") or {})
    week, week_stale = _window(q.get("week") or {})
    probed = _iso(q.get("fetched_at"))
    error = None
    if probed is None:
        error = "aucune mesure du quota en cache (runtime/usage.json)"
    elif five_stale or week_stale:
        error = "mesure périmée : une fenêtre a été réinitialisée depuis la dernière sonde"
    if probed is None and not acct.known:
        return None
    pairs = ((q.get("week") or {}, week), (q.get("five_hour") or {}, five))
    raw, win = next(((r, v) for r, v in pairs if isinstance(r.get("locked_reason"), str) and r["locked_reason"].strip()), ({}, None))
    limit = QuotaLimitView(message=raw["locked_reason"].strip()[:300], resetsAt=win.resetsAt if win else None) if raw else None
    return QuotaView(account=acct, fiveHour=five, sevenDay=week, probedAt=probed, error=error, limit=limit)
