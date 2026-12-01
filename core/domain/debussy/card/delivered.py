"""delivered: what a board has delivered, pure (ADR 0111). A card is delivered when its state is a successful end of its board
(`outcome == "success"`), archived or not; one archived before its end is not. These are the rules of the order: the clusters
(a theme and its cards) by size, then by name, the cards without a theme last; the cards from the latest delivery; and the mothers
of the delivered cards that are not delivered themselves."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable

from debussy.card.model import CardEntry, fold


def delivered(cards: Iterable[CardEntry], outcome: Callable[[str], str]) -> list[CardEntry]:
    """The cards at a successful end of their board, the latest delivery first (`state_at`, then the higher number)."""
    won = [c for c in cards if outcome(c.state) == "success"]
    return sorted(won, key=lambda c: (c.state_at, c.id), reverse=True)


def clusters(cards: Iterable[CardEntry]) -> list[tuple[str, int]]:
    """Each theme with its number of cards, the largest first, ties by name (accents and case ignored); no theme (`""`) is last."""
    counted = Counter(c.theme for c in cards)
    return sorted(counted.items(), key=lambda t: (t[0] == "", -t[1], fold(t[0]), t[0]))


def mothers(shown: Iterable[CardEntry], won: Iterable[int], known: dict[int, CardEntry]) -> list[CardEntry]:
    """The mothers of `shown` that are not among `won` (the delivered ones of the whole board), each once, by number; a mother the
    board no longer holds is not there."""
    kept = set(won)
    wanted = {c.parent for c in shown if c.parent and c.parent not in kept}
    return [known[n] for n in sorted(wanted) if n in known]
