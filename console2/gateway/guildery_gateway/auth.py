"""Le login de la console v2 (côté passerelle) : les fonctions de la v1 (bin/console : auth, pw_hash, session_cookie, cookie_ok), appelées en
processus, aucune copiée. Le cookie `guildery_console2` porte la même valeur signée que celui de la v1 (`<user>.<expiry>.<hmac>`, secret de
runtime/console.auth) : `bin/console passwd` le fait tourner, donc un mot de passe changé déconnecte tous les appareils. La session dure
CONSOLE_SESSION_H heures (SESSION_S de la v1, 6 par défaut) ; un cookie signé pour plus longtemps est refusé par cookie_ok.

Seule la console Nuxt, depuis cette machine, parle à ces fonctions (app.py : pair loopback exigé) ; le navigateur ne voit que le cookie.
"""
from __future__ import annotations

import ipaddress
import os
import threading
import time

from . import journal, v1

_bind: str | None = None
_lock = threading.Lock()


class Refused(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def bind() -> str:
    """CONSOLE2_BIND (env, à défaut guildery.conf : 0.0.0.0), lu une fois."""
    global _bind
    with _lock:
        if _bind is None:
            _bind = (os.environ.get("CONSOLE2_BIND") or v1.conf("CONSOLE2_BIND").get("CONSOLE2_BIND") or "0.0.0.0").strip()
        return _bind


def exempt(ip: str) -> bool:
    """Pas de login : un client loopback quand la console n'écoute que sur 127.0.0.1 (comme `authorized()` de la v1)."""
    if bind() != "127.0.0.1":
        return False
    try:
        a = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return False
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    return a.is_loopback


def session_ok(value: str | None) -> bool:
    """`cookie_ok` de la v1 : signature, identifiant, échéance, secret courant."""
    return bool(value) and v1.load().cookie_ok(value)


def level(ip: str, session: str | None) -> str:
    """`ok` (exempté ou session valide) ou `required`."""
    return "ok" if exempt(ip) or session_ok(session) else "required"


def login(user: str, password: str, ip: str = "") -> tuple[str, int]:
    """(valeur du cookie, durée en secondes : SESSION_S de la v1) ; Refused(409) sans fichier d'identifiants, Refused(401) sinon, Refused(429)
    quand l'adresse a raté 5 logins en 15 min (proposition 2026-11-01-d7). Le verdict est `login_check` de la v1 : un login vérifié à la fois,
    l'essai compté avant le hash, effacé au login.ok ; une adresse bloquée est refusée sans hash ni attente, un échec attend 1 s comme la v1.
    Un login.ok distant et chaque blocage, une fois, préviennent le Directeur (`login_notice` : bin/notify détaché)."""
    m = v1.load()
    a = m.auth()
    if not a:
        raise Refused(409, "Aucun identifiant enregistré : lance bin/console passwd.")
    ip = (ip or "").strip()
    outcome, wait = m.login_check(a, (user or "").strip(), password or "", ip)
    if outcome == "wait":
        raise Refused(429, m.login_refusal(wait))
    if outcome == "ok":
        journal.emit("login.ok", ip=ip or None)
        m.login_notice(outcome, ip)
        return m.session_cookie(a), m.SESSION_S
    time.sleep(1)   # LAN, mais pas d'essais gratuits
    journal.emit("login.failed", ip=ip or None)
    if outcome == "locked":
        journal.emit("login.locked", ip=ip or None, wait=wait)
        m.login_notice(outcome, ip, wait)
        raise Refused(401, "Identifiant ou mot de passe incorrect. " + m.login_refusal(wait))
    raise Refused(401, "Identifiant ou mot de passe incorrect.")
