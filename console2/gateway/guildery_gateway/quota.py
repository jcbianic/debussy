"""Snapshot.quota (contract/instance.ts QuotaView) : lecture de caches, jamais d'actualisation.

Sources (MAPPING.md § 9) :
- la mesure : `Ledger.quota()` (guildery.service.ledger), c'est-à-dire `runtime/usage.json` tel que `bin/usage` l'a laissé. Ce module ne rafraîchit PAS la mesure
  (`Ledger.usage` va la chercher au réseau quand son cache est périmé) : c'est la v1 (watcher) ou le tick qui le fait, ou,
  avec GATEWAY_LOOPS=auto et la v1 arrêtée, loops.py (tâche `pace`, toutes les 300 s) ;
- le compte : `Accounts.read()` (guildery.service.account : `claude auth status --json`, le compte local de Claude Code, un seul, gardé 60 s). Ni login,
  ni logout, ni jeton lu : seuls `loggedIn`, `subscriptionType`, `orgName` et `email` sont gardés ; l'identifiant d'organisation, le répertoire de config et la
  méthode ne passent pas.

Le snapshot est partagé (cache de la passerelle, flux unique du hub Nuxt) et la console Nuxt n'a aucun login :
l'email est donc MASQUÉ (j***@gmail.com) sauf si GATEWAY_SHOW_EMAIL=1. L'interrupteur :
"""
from __future__ import annotations

import os
import threading
from datetime import datetime

from guildery.service.account import Accounts
from guildery.service.ledger import Ledger

from .clock import iso
from .paths import state_home
from .models import QuotaAccountView, QuotaLimitView, QuotaView, QuotaWindowView

SHOW_EMAIL = os.environ.get("GATEWAY_SHOW_EMAIL") == "1"   # <- l'interrupteur : "1" montre l'email en clair à tout le LAN

_lock = threading.Lock()
_accounts: Accounts | None = None


def accounts() -> Accounts:
    """Le compte de la machine, un lecteur par processus (son cache est celui de tous les snapshots). Les tests le remplacent : jamais le vrai `claude`."""
    global _accounts
    with _lock:
        if _accounts is None:
            _accounts = Accounts.open(state_home())
        return _accounts


def forget() -> None:
    """Oublie le compte en cache (tests)."""
    global _accounts
    with _lock:
        _accounts = None


def account_view() -> QuotaAccountView:
    a = accounts().read(reveal_email=SHOW_EMAIL)
    if not a.known:
        return QuotaAccountView(known=False, reason=a.reason)
    return QuotaAccountView(known=True, loggedIn=a.logged_in, email=a.email, organization=a.organization, subscription=a.subscription)


def ledger() -> Ledger:
    """Le grand livre de l'état lu (guildery.service.ledger) : quota, statistiques ; reconstruit à chaque appel, la conf et les budgets se relisent."""
    home = state_home()
    return Ledger.for_tree(home, {**os.environ, "GUILDERY_HOME": str(home)})


def _iso(d: datetime | None) -> str | None:
    return iso(d) if d is not None else None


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
