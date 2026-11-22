"""service: what records a batch (D4 of ADR 0085): a click on a word the console's sources do not hold is kept with `el: null`, so
that nothing but a word of the code is ever written; the same for the blocks a visit saw."""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING

from debussy_usage import options
from debussy_usage.catalogue import Catalogue, read
from debussy_usage.events import Batch
from debussy_usage.store import Store

if TYPE_CHECKING:
    from debussy.build import Debussy


class Usage:
    """The extension for one Debussy: its configuration, its folder, and the catalogue read once, at the first need."""

    def __init__(self, debussy: Debussy) -> None:
        days, self.board = options(debussy)
        self.settings = debussy.settings
        self.store = Store(self.settings.runtime / "usage", days)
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
            if event["type"] == "click" and event["el"] not in words:
                event["el"] = None
            if event["type"] == "visit" and "blocks" in event:
                event["blocks"] = {name: ms for name, ms in event["blocks"].items() if name in self.catalogue.blocks}
        self.store.add(events)
