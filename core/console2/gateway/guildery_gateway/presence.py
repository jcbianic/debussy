"""POST /api/presence (SUP-4) : le battement de présence du Directeur, envoyé par usePresence.ts de la console tant que la page est visible
et qu'une saisie a eu lieu dans les 120 s. La règle est celle du paquet (guildery.domain.presence) ; ici, la lecture du corps et l'écriture :
runtime/presence.json (le dernier état, remplacé d'un coup) et, quand un écart de plus de PRESENCE_GAP_S (guildery.conf, 300 s par défaut)
entre deux battements actifs ou un battement inactif ferme une plage, un événement `presence.span` {start, end, minutes, device} du journal
d'événements. Le corps n'admet que {route, active} : un nom de route (jamais un chemin, un id ni un texte) et un drapeau ; tout autre champ
est refusé, rien n'est écrit. `device` est l'adresse du navigateur, déjà journalisée par login.ok."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from guildery.domain import presence as rule
from guildery.repository.state_store import StateStore

from . import conf
from .commands import Refused, refusal
from .paths import state_home

FILE = "runtime/presence.json"
LOCK = "runtime/presence.lock"
MAX_BODY = 512
ROUTE = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def parse(raw: bytes) -> tuple[str, bool]:
    """(route, active) d'un corps `{route, active}`, rien d'autre. Refused(400) sinon."""
    try:
        d = json.loads(raw)
    except ValueError:
        d = None
    if not isinstance(d, dict) or set(d) != {"route", "active"}:
        raise Refused(400, refusal("invalid", "présence : {route, active} attendus, rien d'autre"))
    if not isinstance(d["route"], str) or not ROUTE.fullmatch(d["route"]):
        raise Refused(400, refusal("invalid", "présence : un nom de route (a-z, 0-9, -) attendu", "route"))
    if not isinstance(d["active"], bool):
        raise Refused(400, refusal("invalid", "présence : active vrai ou faux", "active"))
    return d["route"], d["active"]


def record(route: str, active: bool, device: str) -> dict | None:
    """Le battement plié dans runtime/presence.json ; la plage qu'il ferme, journalisée et rendue (None sinon). Sous verrou : deux onglets
    qui battent ensemble ne ferment pas deux fois la même plage."""
    store, now = StateStore(state_home()), _now()
    gap = conf.settings().number("PRESENCE_GAP_S", rule.GAP_S)
    with store.lock(LOCK):
        state, closed = rule.beat(store.read(FILE), now, active=active, route=route, device=device, gap_s=gap)
        store.write(FILE, state)
        if closed:
            store.log(rule.SPAN_EVENT, when=now, **closed)
    return closed
