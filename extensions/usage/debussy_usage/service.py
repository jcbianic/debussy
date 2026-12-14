"""service: what records a batch (D4 of ADR 0086): a click keeps the nearest of its names the console's sources hold, else `el: null`, so
that nothing but a word of the code is ever written; the same for the blocks a visit saw. And what reads the trace back: the digest,
« Effacer », and « Analyser », which hands a card to the configured board with the digest the Director saw (ADR 0080)."""

from __future__ import annotations

import threading
from datetime import timedelta
from typing import TYPE_CHECKING

from debussy.card import NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, refused
from debussy.kernel.extension import folder
from debussy.session import Attachment
from debussy_usage import NAME, options
from debussy_usage.catalogue import Catalogue, read
from debussy_usage.digest import digest, figures, markdown
from debussy_usage.events import Batch
from debussy_usage.store import Store
from debussy_usage.views import UsageDigest

if TYPE_CHECKING:
    from debussy.build import Debussy


class Usage:
    """The extension for one Debussy: its configuration, its folder, and the catalogue read once, at the first need."""

    def __init__(self, debussy: Debussy) -> None:
        days, self.board = options(debussy)
        self.debussy, self.settings = debussy, debussy.settings
        self.days = days
        self.store = Store(folder(self.settings.runtime, NAME), days)
        self.lock = threading.Lock()
        self._catalogue: Catalogue | None = None

    @classmethod
    def of(cls, debussy: Debussy) -> Usage:
        return cls(debussy)

    @property
    def catalogue(self) -> Catalogue:
        with self.lock:
            if self._catalogue is None:
                self._catalogue = read(self.settings)
            return self._catalogue

    def record(self, batch: Batch) -> None:
        """Write the batch's events, in their order, to today's file."""
        words = self.catalogue.elements.keys() | self.catalogue.blocks
        events = [e.model_dump(exclude_unset=True) for e in batch.events]
        for event in events:
            if event["type"] == "click":
                named = [event["el"], *(event.pop("up", None) or [])]
                event["el"] = next((word for word in named if word in words), None)
            if event["type"] == "visit" and "blocks" in event:
                event["blocks"] = {name: ms for name, ms in event["blocks"].items() if name in self.catalogue.blocks}
        self.store.add(events)

    def _check(self, days: int) -> None:
        if not 1 <= days <= self.days:
            raise invalid("USAGE_DAYS", f"une fenêtre de 1 à {self.days} jours")

    def _board(self) -> tuple[str, str]:
        """The configured board's name, and why none can be had (empty when one can): the page says it before the click."""
        if not self.board:
            return "", 'aucun board configuré : `[extensions.usage] board = "…"`'
        try:
            return self.debussy.boards.get(self.board).board.name, ""
        except DomainError:
            return "", f"le board configuré ({self.board}) n'existe pas"

    def digest(self, days: int) -> UsageDigest:
        """The last `days` days said in Markdown, with the board « Analyser » would write to; files past retention go first."""
        self._check(days)
        self.store.purge()
        d = digest(self.store.read(days), self.catalogue, days, self.store.today())
        name, why = self._board()
        return UsageDigest(
            days=days,
            kept=self.days,
            since=str(self.store.first() or ""),
            events=d.events,
            board=name,
            why=why,
            markdown=markdown(d),
            figures=figures(d),
        )

    def clear(self) -> None:
        """« Effacer »: every file of the trace is deleted."""
        self.store.clear()

    def analyse(self, days: int, text: str, caller: Caller) -> int:
        """« Analyser »: a card on the configured board, born from the hand of `caller`, the Director who clicked, with `text` (the preview, byte for byte) joined to
        its brief. Refused without a board; an unknown one is Card's own 404. Returns the card's number."""
        self._check(days)
        if not self.board:
            raise refused("USAGE_BOARD", self._board()[1])
        today = self.store.today()
        name = f"usage-{days}j.md"
        card = self.debussy.cards.create(
            NewCard(
                title=f"Analyse de l'usage de la console ({days} jours)",
                brief=f"Digest de l'usage de la console sur {days} jours (UTC, du {today - timedelta(days=days - 1)} au {today}), "
                f"confié par le Directeur ; joint : {name}",
                board=self.board,
                files=[Attachment(name=name, data=text.encode())],
            ),
            caller,
        )
        return int(card.id)
