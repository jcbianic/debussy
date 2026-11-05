"""`services-restart` (extension Guildery, contract-guildery/releases.ts) : redémarrer la console v2 et/ou la passerelle depuis Instance › Machine.

Les unités sont une liste blanche (UNITS : console2, gateway) ; le tick n'en fait pas partie, il se réveille par `wake` (« Réveiller »). La passerelle part
toujours la dernière : elle porte la requête, son redémarrage coupe la connexion. Le redémarrage ne se fait jamais dans la requête : le reçu revient
d'abord, `_later` lance le redémarrage une seconde après (un Timer daemon ; les tests y mettent un appel direct). C'est le Host des interrupteurs
(`release_cmd_switch.HOST`, sinon celui de la machine) qui redémarre : systemd ou launchd, jamais ce module. Un échec après le reçu se journalise sur stderr.
Deux gardes, rien n'est écrit sur un refus : 409 tant qu'un atterrissage tient runtime/land.lock (la même sonde que Land.status ; un bin/land n'est jamais
coupé), 409 pour un second clic dans les DUPLICATE_S (la garde des interrupteurs, quelles que soient les unités). Un succès laisse l'événement `services.restart`.
"""
from __future__ import annotations

import sys
import threading
import time
from typing import Callable

from guildery.repository.state_store import StateStore

from . import host, release_cmd_switch
from .commands import Refused, refusal

UNITS = {"console2": "guildery-console2", "gateway": "guildery-gateway"}   # l'ordre est celui du redémarrage : la passerelle en dernier
SETTLE_S = 3   # LAND_SETTLE_S de bin/land : l'attente avant de juger les unités
DELAY_S = 1.0

LAND_LOCK = "runtime/land.lock"


def _timer(fn: Callable[[], None]) -> None:
    t = threading.Timer(DELAY_S, fn)
    t.daemon = True
    t.start()


_later: Callable[[Callable[[], None]], None] = _timer


def _restart(units: tuple[str, ...]) -> None:
    try:
        down = (release_cmd_switch.HOST or host.machine()).restart(*units, settle=SETTLE_S)
        if down:
            print(f"services-restart : inactives après le redémarrage : {', '.join(down)}", file=sys.stderr, flush=True)
    except Exception as e:   # le reçu est déjà parti : rien à remonter
        print(f"services-restart : {type(e).__name__} : {e}", file=sys.stderr, flush=True)


def services_restart(raw: dict) -> dict:
    release_cmd_switch._only(raw, ("units",))
    units = raw.get("units")
    if not isinstance(units, list) or not units:
        raise Refused(400, refusal("invalid", "units : console2 et/ou gateway", "units"))
    if "tick" in units:
        raise Refused(400, refusal("invalid", "units : le tick se réveille par « Réveiller » (wake), il ne redémarre pas", "units"))
    if any(not isinstance(u, str) or u not in UNITS for u in units):
        raise Refused(400, refusal("invalid", "units : console2 et/ou gateway", "units"))
    if len(set(units)) != len(units):
        raise Refused(400, refusal("invalid", "units : sans doublon", "units"))
    ordered = tuple(UNITS[u] for u in UNITS if u in units)
    sw = release_cmd_switch
    with sw._lock:
        store = StateStore(sw._home())
        with store.lock(LAND_LOCK, wait=False) as free:   # la sonde de Land.status : relâchée aussitôt, le redémarrage ne tient pas le verrou
            if not free:
                raise Refused(409, refusal("conflict", "un atterrissage est en cours : la relance attend qu'il finisse"))
        sig = ("services-restart",)
        sw._duplicate(sig)
        store.log("services.restart", units=[u for u in UNITS if u in units], by="director via console2")
        sw._recent[sig] = time.monotonic()
    _later(lambda: _restart(ordered))
    return {"task": "services"}


HANDLERS: dict[str, Callable[[dict], dict]] = {"services-restart": services_restart}
