"""delivered: what a board has delivered, pure (ADR 0111). A card is delivered when its state is a successful end of its board
(`outcome == "success"`), archived or not; one archived before its end is not. These are the rules of the order: the clusters
(a theme and its cards) by size, then by name, the cards without a theme last; the cards from the latest delivery; and the mothers
of the delivered cards that are not delivered themselves. The cards are read through what they hold (`Delivering`), so this file
imports nothing: the entry is the model's."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from typing import Protocol


class Delivering(Protocol):
    """What these rules read of a card: its number, its state and when it reached it, its theme, its mother (0: none)."""

    @property
    def id(self) -> int: ...
    @property
    def state(self) -> str: ...
    @property
    def state_at(self) -> str: ...
    @property
    def theme(self) -> str: ...
    @property
    def parent(self) -> int: ...


def delivered[C: Delivering](cards: Iterable[C], outcome: Callable[[str], str]) -> list[C]:
    """The cards at a successful end of their board, the latest delivery first (`state_at`, then the higher number)."""
    won = [c for c in cards if outcome(c.state) == "success"]
    return sorted(won, key=lambda c: (c.state_at, c.id), reverse=True)


def clusters(cards: Iterable[Delivering], fold: Callable[[str], str]) -> list[tuple[str, int]]:
    """Each theme with its number of cards, the largest first, ties by name as `fold` reads it (accents and case ignored); no theme
    (`""`) is last."""
    counted = Counter(c.theme for c in cards)
    return sorted(counted.items(), key=lambda t: (t[0] == "", -t[1], fold(t[0]), t[0]))


def mothers[C: Delivering](shown: Iterable[Delivering], won: Iterable[int], known: dict[int, C]) -> list[C]:
    """The mothers of `shown` that are not among `won` (the delivered ones of the whole board), each once, by number; a mother the
    board no longer holds is not there."""
    kept = set(won)
    wanted = {c.parent for c in shown if c.parent and c.parent not in kept}
    return [known[n] for n in sorted(wanted) if n in known]
