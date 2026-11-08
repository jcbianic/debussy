"""delivered: the event that says a card's change reached its destination. Pure.

`card.delivered` is the one now: the card journal logs it when the card's agent says `card <id> delivered [ref]`, with `card` (the id),
`slug` (improve-<id>, the key the readers group by) and `ref`. `land.ok` is the old lander's (and `land.approved` with `landed: true`):
the logs still hold them, and a card delivered back then still counts as delivered.
"""
from __future__ import annotations

from typing import Mapping

KIND = "card.delivered"
LEGACY = ("land.ok",)   # + land.approved with landed true (see is_delivered)
KINDS = (KIND, *LEGACY)


def is_delivered(e: Mapping) -> bool:
    """Whether the event `e` (a dict of the event log) says a card was delivered."""
    kind = e.get("kind")
    return kind in KINDS or (kind == "land.approved" and e.get("landed") is True)
