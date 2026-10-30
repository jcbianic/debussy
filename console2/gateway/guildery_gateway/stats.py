"""`Snapshot.stats` (contract/instance.ts StatsView) : le résumé du board sur les 30 derniers jours, tiré de ce que Guildery journalise.
Lecture seule. Ce que Guildery ne sait pas mesurer reste absent ; aucune valeur n'est inventée (MAPPING.md § 13).

- `delivered` : les cartes `landed` dont l'atterrissage (`done_at`) tombe dans la fenêtre ; `deliveryMs` d'une carte = du Go à l'atterrissage
  (state.card_view) ; moyenne et médiane sur celles qui l'ont, `null` sinon.
- `targetDeliveryMs` : la cible de l'INSTANCE, `delivery_target_min` de operating/improvement-themes.json (DEFAULT_TARGET_MIN sans elle).
- `rejected` : cartes fermées par un `close` du Director dans la fenêtre (une fermeture par expiration, sans Go, n'est pas un rejet).
- `reverted` : atterrissages annulés par bin/land (`land.refused`, raison `inactive`, « reverted by <commit> » : un service n'est pas reparti).
- `unpublished` : livraisons de la fenêtre dont un commit atterri est sur main et pas sur `origin/main` (références locales, sans réseau) ;
  absent sans dépôt git ou sans `origin/main`.
- `waitingMs` : `verdict` = temps cumulé d'attente du verdict des cadrages tranchés dans la fenêtre (du cadrage à la réponse). Les attentes en
  cours n'y sont pas : elles grandissent à chaque seconde et le snapshot changerait de `rev` sans cesse.
"""
from __future__ import annotations

import json
import statistics
import subprocess
from datetime import datetime, timedelta, timezone

from . import landing, v1
from .models import StatsDelivered, StatsView

WINDOW_DAYS = 30
DEFAULT_TARGET_MIN = 120   # 2 h : voir MAPPING.md § 13
MAX_TARGET_MIN = 60 * 24 * 30
CONFIG_KEY = "delivery_target_min"


def target_min() -> int:
    """La cible de délai de l'instance (minutes) : `delivery_target_min` de operating/improvement-themes.json si c'est un nombre
    entier positif et raisonnable, sinon la valeur par défaut (même tolérance que les autres lecteurs de ce fichier dans la v1)."""
    try:
        d = json.loads(v1.load().THEMES.read_text())
    except (OSError, ValueError):
        return DEFAULT_TARGET_MIN
    v = d.get(CONFIG_KEY) if isinstance(d, dict) else None
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 < v <= MAX_TARGET_MIN else DEFAULT_TARGET_MIN


def _unpublished_commits() -> set[str] | None:
    """Les commits de main absents de origin/main (références locales) ; None quand git ne peut pas le dire."""
    try:
        r = subprocess.run(["git", "-C", str(v1.load().HOME), "rev-list", "main", "^origin/main"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return set(r.stdout.split()) if r.returncode == 0 else None


def _is_revert(e: dict) -> bool:
    return e.get("kind") == "land.refused" and e.get("reason") == "inactive" and "reverted by" in str(e.get("detail") or "")


def stats_view(cards: list[dict], views: dict, lands: dict[str, list[dict]], now: datetime | None = None) -> StatsView:
    """`cards` : improvements() de la v1 ; `views` : {id: CardView} ; `lands` : landing.by_slug()."""
    t = v1.load().parse_ts
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=WINDOW_DAYS)
    inside = lambda s: (d := t(s)) is not None and since <= d <= now   # noqa: E731
    delivered, rejected, waits, shipped = [], 0, 0, []
    wait_seen = False
    for c in cards:
        reply = c.get("reply") or {}
        if c["stage"] == "landed" and inside(c.get("done_at")):
            v = views.get(c["id"])
            delivered.append(v.deliveryMs if v is not None else None)
            shipped.append(c["id"])
        elif c["stage"] == "closed" and reply.get("answer") == "close" and inside(c.get("done_at")):
            rejected += 1
        a, f = t(reply.get("at")), t(c.get("framed_at"))
        if a and f and a >= f and inside(reply.get("at")):
            waits, wait_seen = waits + int((a - f).total_seconds() * 1000), True
    measured = [ms for ms in delivered if ms is not None]
    reverted = sum(1 for evs in lands.values() for e in evs if _is_revert(e) and inside(e.get("ts")))
    out = dict(
        windowDays=WINDOW_DAYS,
        delivered=StatsDelivered(count=len(delivered), meanMs=int(statistics.fmean(measured)) if measured else None,
                                 medianMs=int(statistics.median(measured)) if measured else None),
        targetDeliveryMs=target_min() * 60_000, rejected=rejected, reverted=reverted,
        waitingMs={"verdict": waits} if wait_seen else {},
    )
    if (unpub := _unpublished_commits()) is not None:
        out["unpublished"] = sum(
            1 for pid in shipped
            if any(c in unpub for e in lands.get(f"improve-{pid}", []) if landing.is_success(e) for c in (e.get("commits") or []) if isinstance(c, str)))
    return StatsView(**out)
