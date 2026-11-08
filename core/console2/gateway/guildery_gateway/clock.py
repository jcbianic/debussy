"""Les instants de la v1 en ISO UTC « Z » (le contrat ne parle que cela) : le module du temps du paquet (`guildery.domain.moment`) sous les noms de la passerelle."""
from __future__ import annotations

from datetime import datetime, timezone

from guildery.domain.moment import PARIS, parse, z as iso, z_of as utc

__all__ = ["PARIS", "iso", "parse", "utc", "now_iso"]


def now_iso() -> str:
    return iso(datetime.now(timezone.utc))
