"""Le login de la console v2 (côté passerelle) : les règles sont celles de `guildery.api.access` (hôtes, appareils, coupure, session, essais), construites
sur guildery.conf et l'état ; rien n'est copié de la v1. Le cookie `guildery_console2` porte la même valeur signée que celui de la v1
(`<user>.<expiry>.<hmac>`, secret de runtime/console.auth) : `bin/console passwd` le fait tourner, donc un mot de passe changé déconnecte tous les
appareils. La session dure CONSOLE_SESSION_H heures (6 par défaut) ; un cookie signé pour plus longtemps est refusé.

Seule la console Nuxt, depuis cette machine, parle à ces fonctions (app.py : pair loopback exigé) ; le navigateur ne voit que le cookie.
Reste à la v1 : l'avis au Directeur (`login_notice` : bin/notify détaché).
"""
from __future__ import annotations

import dataclasses
import os
import re
import socket
import subprocess
import threading
import time

from guildery.api import access as rules_api
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore

from . import journal, v1

_bind: str | None = None
_lock = threading.Lock()
_ctx: tuple | None = None   # (Rules, Session) : guildery.conf est lu une fois, comme la v1 (un nom d'hôte ajouté demande un redémarrage)


class Refused(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _lan_ip() -> str:
    """L'adresse LAN de cette machine, la source de sa route par défaut ; "" sans (comme `lan_ip()` de la v1)."""
    try:
        out = subprocess.run(["ip", "-4", "route", "get", "1.1.1.1"], capture_output=True, text=True).stdout
    except OSError:
        return ""
    m = re.search(r"\bsrc (\S+)", out)
    return m.group(1) if m else ""


def _settings() -> Settings:
    """Le guildery.conf du code, évalué pour l'état (ce que faisait `v1.conf`)."""
    return Settings.load(v1.CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(v1.state_home())})


def _context() -> tuple:
    global _ctx
    with _lock:
        if _ctx is None:
            home, state = v1.state_home(), StateStore(v1.state_home())
            rules = rules_api.Rules.from_state(_settings(), state, home, hostname=socket.gethostname(), lan_ip=_lan_ip())
            _ctx = (rules, rules_api.Session(rules, state))
        return _ctx


def ports() -> frozenset[str]:
    """Les ports sous lesquels la console v2 répond : GATEWAY_CONSOLE_PORTS (liste), à défaut CONSOLE2_PORT de guildery.conf (3150)."""
    raw = os.environ.get("GATEWAY_CONSOLE_PORTS")
    return frozenset(p for p in re.split(r"[\s,]+", raw) if p.isdigit()) if raw else _context()[0].ports


def rules() -> rules_api.Rules:
    """Les règles d'accès, avec le port et l'exemption loopback du moment (GATEWAY_CONSOLE_PORTS, CONSOLE2_BIND)."""
    return dataclasses.replace(_context()[0], ports=ports(), loopback_exempt=bind() == "127.0.0.1")


def session() -> rules_api.Session:
    return _context()[1]


def bind() -> str:
    """CONSOLE2_BIND (env, à défaut guildery.conf : 0.0.0.0), lu une fois."""
    global _bind
    with _lock:
        if _bind is None:
            _bind = (os.environ.get("CONSOLE2_BIND") or _settings().get("CONSOLE2_BIND") or "0.0.0.0").strip()
        return _bind


def exempt(ip: str) -> bool:
    """Pas de login : un client loopback quand la console n'écoute que sur 127.0.0.1 (comme `authorized()` de la v1)."""
    return rules().exempt(ip)


def session_ok(value: str | None) -> bool:
    """Signature, identifiant, échéance, secret courant."""
    return bool(value) and session().valid(value)


def level(ip: str, session_value: str | None) -> str:
    """`ok` (exempté ou session valide) ou `required`."""
    return "ok" if exempt(ip) or session_ok(session_value) else "required"


def login(user: str, password: str, ip: str = "") -> tuple[str, int]:
    """(valeur du cookie, durée en secondes) ; Refused(409) sans fichier d'identifiants, Refused(401) sinon, Refused(429)
    quand l'adresse a raté 5 logins en 15 min (proposition 2026-11-01-d7). Un login vérifié à la fois, l'essai compté avant le hash, effacé au
    login.ok ; une adresse bloquée est refusée sans hash ni attente, un échec attend 1 s comme la v1.
    Un login.ok distant et chaque blocage, une fois, préviennent le Directeur (`login_notice` de la v1 : bin/notify détaché)."""
    s = session()
    if s.credentials() is None:
        raise Refused(409, "Aucun identifiant enregistré : lance bin/console passwd.")
    ip = (ip or "").strip()
    outcome, wait = s.login((user or "").strip(), password or "", ip)
    if outcome == "wait":
        raise Refused(429, rules_api.login_refusal(wait))
    if outcome == "ok":
        journal.emit("login.ok", ip=ip or None)
        v1.load().login_notice(outcome, ip)
        return s.cookie(), rules().session_s
    time.sleep(1)   # LAN, mais pas d'essais gratuits
    journal.emit("login.failed", ip=ip or None)
    if outcome == "locked":
        journal.emit("login.locked", ip=ip or None, wait=wait)
        v1.load().login_notice(outcome, ip, wait)
        raise Refused(401, "Identifiant ou mot de passe incorrect. " + rules_api.login_refusal(wait))
    raise Refused(401, "Identifiant ou mot de passe incorrect.")
