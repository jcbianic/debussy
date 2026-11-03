"""La décision d'accès de la console v2 (MAPPING.md § 17) : la console Nuxt demande, pour CHAQUE requête qu'elle reçoit (pages, /api/*,
flux), si ce client peut lire. Les règles sont celles de `guildery.api.access` (garde anti DNS-rebinding, loopback ou LAN_NET = local, appareil
autorisé hors coupure operating/REMOTE_HOLD, login) ; ce module n'en traduit que le verdict. Seule la console, depuis cette machine, peut poser
la question (GET /api/access) : la passerelle n'écoute que 127.0.0.1.

Clients DISTANTS : la comptabilité de l'accès (journal `remote.refused`, l'audit normal, usage de l'appareil, panneau « Accès distant ») reste
l'objet `Remote` de la v1 (`REMOTE.admit()`, flush par loops.py) : elle est appelée pour chaque client distant jugé. Clients LAN et loopback :
jamais d'écriture.
"""
from __future__ import annotations

from guildery.api.access import Refused, Request, admit

from . import auth, v1


def host_ok(host: str | None) -> bool:
    return auth.rules().host_ok(host)


def decide(ip: str, host: str | None, session: str | None = None) -> dict:
    """{allow: True, remote, login} ou {allow: False, status, reason, message} ; `reason` : host | unknown | closed (coupure). L'ordre est celui de la
    v1 : nom d'hôte, appareil (hors coupure), puis login : `login` vaut `ok` (client exempté ou cookie de session valide) ou `required`."""
    verdict = admit(Request(ip, host, session), auth.rules(), auth.session())
    if isinstance(verdict, Refused):
        if verdict.reason in ("unknown", "closed"):
            v1.load().REMOTE.admit(ip)   # distant refusé : journalise le refus (la v1 fait de même)
        return {"allow": False, "status": verdict.code, "reason": verdict.reason, "message": verdict.message}
    if verdict.remote:
        v1.load().REMOTE.admit(ip)   # distant admis : compte l'usage de l'appareil
    return {"allow": True, "remote": verdict.remote, "login": verdict.login}
