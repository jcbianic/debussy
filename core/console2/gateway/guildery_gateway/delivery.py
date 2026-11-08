"""La livraison d'une carte : l'événement `card.delivered` de memory/log/events (`{card, slug: "improve-<id>", ref}`), écrit quand l'agent de la carte dit
`card <id> delivered`, lu sans rien écrire. Les anciens `land.ok` (livraison de l'ancien lanceur) comptent aussi ; `land.refused`, `land.held` et `land.approved`
(plus écrits) restent lisibles et ne comptent pas (`guildery.domain.delivered`).
Le slug est `improve-<id de la carte>`. Les événements sont lus par le service (ProposalFlow.landings)."""
from __future__ import annotations

from guildery.domain import delivered

from . import flow
from .clock import parse as ts


def by_slug() -> dict[str, list[dict]]:
    """Les événements de chaque slug, du plus ancien au plus récent."""
    return flow.get().landings()


def events_of(pid: str) -> list[dict]:
    return flow.get().landings(pid)[f"improve-{pid}"]


def forget() -> None:
    flow.reset()


def is_success(e: dict) -> bool:
    return delivered.is_delivered(e)
