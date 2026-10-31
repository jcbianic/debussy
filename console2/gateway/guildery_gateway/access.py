"""La décision d'accès de la console v2 (MAPPING.md § 17) : la console Nuxt demande, pour CHAQUE requête qu'elle reçoit (pages, /api/*,
flux), si ce client peut lire. Les règles sont celles de la v1 (bin/console), appelées en processus, aucune copiée :
`console_hosts()` (garde anti DNS-rebinding), `client(ip)` (loopback ou LAN_NET = local), `devices()` et `REMOTE` (appareil autorisé +
operating/REMOTE_ON). Seule la console, depuis cette machine, peut poser la question (GET /api/access) : la passerelle n'écoute que 127.0.0.1.

Clients DISTANTS admis ou refusés : `REMOTE.admit()` (comme `remote_ok()` de la v1) : il journalise le refus (`remote.refused`, l'audit
normal) et compte l'usage de l'appareil. Clients LAN et loopback : jamais d'écriture. Limite : l'usage compté l'est dans CE processus ;
le minuteur d'inactivité (REMOTE_IDLE_MIN) tourne dans la console v1, qui ne le voit pas (voir § 17).
"""
from __future__ import annotations

import os
import re
import threading

from . import auth, v1

_names: frozenset[str] | None = None
_lock = threading.Lock()


def ports() -> frozenset[str]:
    """Les ports sous lesquels la console v2 répond : GATEWAY_CONSOLE_PORTS (liste), à défaut CONSOLE2_PORT de guildery.conf (3150)."""
    raw = os.environ.get("GATEWAY_CONSOLE_PORTS") or v1.conf("CONSOLE2_PORT").get("CONSOLE2_PORT") or "3150"
    return frozenset(p for p in re.split(r"[\s,]+", raw) if p.isdigit())


def names() -> frozenset[str]:
    """Les noms d'hôte admis par la v1 (localhost, 127.0.0.1, [::1], le nom de la machine et <nom>.local, l'IP du LAN, STACK_HOST,
    CONSOLE_HOSTS), sans leur port : `console_hosts()` de la v1, lue une fois (un nom ajouté demande un redémarrage, comme là-bas)."""
    global _names
    with _lock:
        if _names is None:
            _names = frozenset(h.rsplit(":", 1)[0] for h in v1.load().console_hosts())
        return _names


def host_ok(host: str | None) -> bool:
    h = (host or "").strip().lower()
    name, _, port = h.rpartition(":")
    return bool(name) and name in names() and port in ports()


def decide(ip: str, host: str | None, session: str | None = None) -> dict:
    """{allow: True, login} ou {allow: False, status, reason, message} ; `reason` : host | unknown | closed. L'ordre est celui de la v1 :
    nom d'hôte, appareil (REMOTE_ON), puis login : `login` vaut `ok` (client exempté ou cookie de session valide) ou `required`."""
    if not host_ok(host):
        return {"allow": False, "status": 403, "reason": "host",
                "message": "Nom d'hôte non admis par la console : l'ajouter à CONSOLE_HOSTS, puis redémarrer la console."}
    m = v1.load()
    addr, remote = m.client(ip)
    if not remote:
        return {"allow": True, "remote": False, "login": auth.level(ip, session)}
    why = m.REMOTE.admit(ip)   # distant : journalise le refus, compte l'usage (la v1 fait de même)
    if not why:
        return {"allow": True, "remote": True, "login": auth.level(ip, session)}
    msg = "Accès distant fermé : ouvre-le sur Discord (REMOTE ON)." if why == "closed" else \
        f"Appareil non autorisé ({addr}) : à autoriser depuis la console du desktop, État › Accès distant."
    return {"allow": False, "status": 403, "reason": why, "message": msg}
