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

from guildery.service.ledger import DEFAULT_TARGET_MIN, STATS_WINDOW_DAYS

from .models import StatsDelivered, StatsView
from .quota import ledger

WINDOW_DAYS = STATS_WINDOW_DAYS


def target_min() -> int:
    """La cible de délai de l'instance (minutes) : `delivery_target_min` de operating/improvement-themes.json (voir guildery.service.ledger)."""
    return ledger().stats([], {}, {}).target_ms // 60_000


def stats_view(cards: list[dict], views: dict, lands: dict[str, list[dict]]) -> StatsView:
    """`cards` : improvements() de la v1 ; `views` : {id: CardView} ; `lands` : landing.by_slug(). Le calcul est celui du grand livre."""
    d = ledger().stats(cards, {cid: v.deliveryMs for cid, v in views.items() if v is not None}, lands)
    out = dict(windowDays=d.window_days,
               delivered=StatsDelivered(count=d.delivered, meanMs=d.delivered_mean_ms, medianMs=d.delivered_median_ms),
               targetDeliveryMs=d.target_ms, rejected=d.rejected, reverted=d.reverted,
               waitingMs={} if d.waiting_verdict_ms is None else {"verdict": d.waiting_verdict_ms})
    if d.unpublished is not None:
        out["unpublished"] = d.unpublished
    return StatsView(**out)
