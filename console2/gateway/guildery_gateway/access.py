"""La décision d'accès de la console v2 (MAPPING.md § 17) : la console Nuxt demande, pour CHAQUE requête qu'elle reçoit (pages, /api/*,
flux), si ce client peut lire. Les règles sont celles de `guildery.api.access` (garde anti DNS-rebinding, loopback ou LAN_NET = local, appareil
autorisé hors coupure operating/REMOTE_HOLD, login) ; ce module n'en traduit que le verdict. Seule la console, depuis cette machine, peut poser
la question (GET /api/access) : la passerelle n'écoute que 127.0.0.1.

Clients DISTANTS : la comptabilité de l'accès est `RemoteAudit` (guildery.service.remote_audit, l'ancien `Remote` de la v1) : le journal `remote.refused` (par `Ledger.record`),
l'usage de l'appareil et le panneau « Accès distant » (`runtime/remote.json`, par `StateStore`). Elle est appelée pour chaque client distant jugé et
vidée par loops.py (`flush`). Clients LAN et loopback : jamais d'écriture.
"""
from __future__ import annotations

import threading

from guildery.api.access import Refused, Request, admit
from guildery.repository.state_store import StateStore
from guildery.service.ledger import Ledger
from guildery.service.remote_audit import RemoteAudit

from . import auth, conf
from .paths import state_home

_audit: RemoteAudit | None = None
_lock = threading.Lock()


def audit() -> RemoteAudit:
    """L'Audit de la passerelle, construit au premier besoin sur l'état lu (un seul objet, un seul verrou, pour `decide` et pour loops.py)."""
    global _audit
    with _lock:
        if _audit is None:
            home = state_home()
            store = StateStore(home)
            _audit = RemoteAudit(store, Ledger(store, conf.settings(), home=home), auth.rules, home)
        return _audit


def reset() -> None:
    """Oublie l'Audit (les tests : un état neuf)."""
    global _audit
    with _lock:
        _audit = None


def host_ok(host: str | None) -> bool:
    return auth.rules().host_ok(host)


def decide(ip: str, host: str | None, session: str | None = None) -> dict:
    """{allow: True, remote, login} ou {allow: False, status, reason, message} ; `reason` : host | unknown | closed (coupure). L'ordre est celui de la
    v1 : nom d'hôte, appareil (hors coupure), puis login : `login` vaut `ok` (client exempté ou cookie de session valide) ou `required`."""
    verdict = admit(Request(ip, host, session), auth.rules(), auth.session())
    if isinstance(verdict, Refused):
        if verdict.reason in ("unknown", "closed"):
            audit().admit(ip)   # distant refusé : journalise le refus
        return {"allow": False, "status": verdict.code, "reason": verdict.reason, "message": verdict.message}
    if verdict.remote:
        audit().admit(ip)   # distant admis : compte l'usage de l'appareil
    return {"allow": True, "remote": verdict.remote, "login": verdict.login}
