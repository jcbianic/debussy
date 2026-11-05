"""Ce qu'une carte orchestrée attend du Director (SUP-5, `CardView.waitingDirector`, LOCAL-PATCHES.md n° 13) : lu du scan du superviseur
(guildery.service.supervision.Supervision.scan, en lecture seule), jamais recalculé ici, pour que la console et le superviseur disent toujours la
même chose. Une carte de classe `awaiting-director` ou `director-overdue` attend ; `overdue` est la seconde (attendue depuis SUP_WAIT_MIN alors que
le Director était présent à la console après la question). Le bouton de la console ne fait que mener au geste : rien ici ne relance ni ne répond.

`view()` : GET /api/supervision (SUP-12, contract-guildery/supervision.ts `SupervisionView`), la lecture de
guildery.service.supervision_board.SupervisionBoard mise sur le fil : clés en camelCase, instants en ISO UTC « Z », jamais un âge (la
console le calcule de `at` : la réponse ne change pas d'une minute à l'autre). Rien n'est écrit."""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone

from guildery.service.supervision import Supervision
from guildery.service.supervision_board import SupervisionBoard

from . import exchanges
from .clock import iso
from .models import SupervisionView, WaitingDirectorView
from .paths import CODE_ROOT, state_home

WAITING = ("awaiting-director", "director-overdue")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _env() -> dict:
    return {**os.environ, "GUILDERY_HOME": str(state_home())}


def board() -> SupervisionBoard:
    return SupervisionBoard.for_tree(CODE_ROOT, _env(), clock=_now)


def wire(v):
    """La lecture du paquet sur le fil : clés snake_case en camelCase, datetimes en ISO « Z », valeurs None retirées (récursif)."""
    if isinstance(v, dict):
        return {re.sub(r"_([a-z])", lambda m: m[1].upper(), k): wire(x) for k, x in v.items() if x is not None}
    if isinstance(v, (list, tuple)):
        return [wire(x) for x in v]
    if isinstance(v, datetime):
        return iso(v)
    return v


def view() -> SupervisionView:
    return SupervisionView.model_validate(wire(board().overview()))


def scan() -> list:
    """Le scan du superviseur sur l'état lu (GUILDERY_HOME = state_home())."""
    return Supervision.for_tree(CODE_ROOT, _env()).scan()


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
