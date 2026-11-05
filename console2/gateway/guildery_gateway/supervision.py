"""Ce qu'une carte orchestrée attend du Director (SUP-5, `CardView.waitingDirector`, LOCAL-PATCHES.md n° 16) : lu du scan du superviseur
(guildery.service.supervision.Supervision.scan, en lecture seule), jamais recalculé ici, pour que la console et le superviseur disent toujours la
même chose. Une carte de classe `awaiting-director` ou `director-overdue` attend ; `overdue` est la seconde (attendue depuis SUP_WAIT_MIN alors que
le Director était présent à la console après la question). Le bouton de la console ne fait que mener au geste : rien ici ne relance ni ne répond."""
from __future__ import annotations

import os

from guildery.service.supervision import Supervision

from . import exchanges
from .clock import iso
from .models import WaitingDirectorView
from .paths import CODE_ROOT, state_home

WAITING = ("awaiting-director", "director-overdue")


def scan() -> list:
    """Le scan du superviseur sur l'état lu (GUILDERY_HOME = state_home())."""
    return Supervision.for_tree(CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(state_home())}).scan()


def waits() -> dict[str, WaitingDirectorView]:
    """{carte: ce qu'elle attend du Director} ; {} sur toute erreur (le board reste lisible sans)."""
    try:
        scans = scan()
    except Exception:   # noqa: BLE001 : une source illisible ne coupe pas le snapshot
        return {}
    out: dict[str, WaitingDirectorView] = {}
    for s in scans:
        c = s.card_class
        if c.cls not in WAITING or c.since is None:
            continue
        since = iso(c.since)
        gesture, cta = exchanges.pending(c.card, exchanges.thread_of(c.card) or [], c.key, since)
        out[c.card] = WaitingDirectorView(since=since, item=c.key, gesture=gesture, cta=cta, overdue=True if c.cls == "director-overdue" else None)
    return out
