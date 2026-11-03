"""Le login de la console v2 (côté passerelle) : les règles sont celles de `guildery.api.access` (hôtes, appareils, coupure, session, essais), construites
sur guildery.conf et l'état ; les règles ne sont copiées de personne. Le cookie `guildery_console2` porte la valeur signée de l'ancienne console
(`<user>.<expiry>.<hmac>`, secret de runtime/console.auth) : `bin/console passwd` le fait tourner, donc un mot de passe changé déconnecte tous les
appareils. La session dure CONSOLE_SESSION_H heures (6 par défaut) ; un cookie signé pour plus longtemps est refusé.

Seule la console Nuxt, depuis cette machine, parle à ces fonctions (app.py : pair loopback exigé) ; le navigateur ne voit que le cookie.
L'avis au Directeur d'une connexion (`login_notice`) part par le canal Discord (Notify.channels de guildery.service.notify), dans un fil à part : un envoi lent ne retient pas le login.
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
from guildery.repository.state_store import StateStore
from guildery.service.notify import Notify

from . import conf, journal
from .paths import CODE_ROOT, state_home

_bind: str | None = None
_lock = threading.Lock()
_ctx: tuple | None = None   # (Rules, Session) : guildery.conf est lu une fois (un nom d'hôte ajouté demande un redémarrage)


class Refused(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _lan_ip() -> str:
    """L'adresse LAN de cette machine, la source de sa route par défaut ; "" sans ."""
    try:
        out = subprocess.run(["ip", "-4", "route", "get", "1.1.1.1"], capture_output=True, text=True).stdout
    except OSError:
        return ""
    m = re.search(r"\bsrc (\S+)", out)
    return m.group(1) if m else ""


def _context() -> tuple:
    global _ctx
    with _lock:
        if _ctx is None:
            home, state = state_home(), StateStore(state_home())
            rules = rules_api.Rules.from_state(conf.settings(), state, home, hostname=socket.gethostname(), lan_ip=_lan_ip())
            _ctx = (rules, rules_api.Session(rules, state))
        return _ctx


def _detach(fn) -> None:
    """Lance `fn` dans un fil démon (les tests le remplacent par un appel direct)."""
    threading.Thread(target=fn, daemon=True, name="login-notice").start()


def director_channel():
    """Le canal Discord du Directeur (ce que bin/notify poste ; Web Push exclu : l'avis ne passe que par Discord), de guildery.conf, du fichier d'environnement du bot
    et du fichier de secrets : relu à chaque appel."""
    return Notify.open(CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(state_home())}).channels()[0]


def login_notice(outcome: str, ip: str, wait: int = 0) -> None:
    """Le Directeur apprend chaque login.ok distant (sans ping) et chaque blocage, une fois, au moment où il est posé (avec ping) : les connexions
    qu'il n'a pas faites se voient. Le message part sur le canal Discord, sans que le login l'attende ni n'en échoue."""
    addr, remote = rules().client(ip)   # l'adresse du socket telle quelle (::ffff:a.b.c.d) : Rules la ramène à IPv4
    if outcome == "ok" and remote:
        name = rules().devices().get(addr, "")
        text = f"---\nping: false\n---\nConsole : connexion distante depuis {addr}{f' ({name})' if name else ''}."
    elif outcome == "locked":
        text = (f"Console : {rules_api.LOGIN_FAILS} logins ratés en {rules_api.LOGIN_WINDOW_S // 60} min depuis {addr}, "
                f"cette adresse attend {-(-wait // 60)} min (login.locked). Si ce n'est pas toi : REMOTE OFF.")
    else:
        return

    def send() -> None:
        try:
            director_channel().send(text)
        except Exception as e:   # noqa: BLE001 : un avis perdu ne défait pas un login
            journal.emit("warn", "login", what=f"avis non envoyé : {type(e).__name__}")
    _detach(send)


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
            _bind = (os.environ.get("CONSOLE2_BIND") or conf.settings().get("CONSOLE2_BIND") or "0.0.0.0").strip()
        return _bind


def exempt(ip: str) -> bool:
    """Pas de login : un client loopback quand la console n'écoute que sur 127.0.0.1 ."""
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
    login.ok ; une adresse bloquée est refusée sans hash ni attente, un échec attend 1 s.
    Un login.ok distant et chaque blocage, une fois, préviennent le Directeur (`login_notice`)."""
    s = session()
    if s.credentials() is None:
        raise Refused(409, "Aucun identifiant enregistré : lance bin/console passwd.")
    ip = (ip or "").strip()
    outcome, wait = s.login((user or "").strip(), password or "", ip)
    if outcome == "wait":
        raise Refused(429, rules_api.login_refusal(wait))
    if outcome == "ok":
        journal.emit("login.ok", ip=ip or None)
        login_notice(outcome, ip)
        return s.cookie(), rules().session_s
    time.sleep(1)   # LAN, mais pas d'essais gratuits
    journal.emit("login.failed", ip=ip or None)
    if outcome == "locked":
        journal.emit("login.locked", ip=ip or None, wait=wait)
        login_notice(outcome, ip, wait)
        raise Refused(401, "Identifiant ou mot de passe incorrect. " + rules_api.login_refusal(wait))
    raise Refused(401, "Identifiant ou mot de passe incorrect.")
