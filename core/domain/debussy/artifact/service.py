"""service: `Artifacts`, the module Artefact's table read and written for an owner it knows only as an opaque `<kind>:<ref>`
(ADR 0060). A deposit is written in two steps around its owner's transaction: the owner writes its line, then `add` writes the row
at that line's place, in the same transaction, which `add` never opens itself (`Ledger.transaction` does not nest)."""

from __future__ import annotations

import re

from debussy.artifact.model import Artifact, Deposit
from debussy.artifact.store import ArtifactStore
from debussy.kernel.caller import Caller
from debussy.kernel.sqlite import Ledger

_OWNER = re.compile(r"[a-z][a-z0-9_-]*:\S+")


class Artifacts:
    def __init__(self, ledger: Ledger):
        self._ledger, self._store, self._lock = ledger, ArtifactStore(ledger), ledger.lock

    def add(self, owner: str, place: int, at: str, actor: Caller, name: str, deposit: Deposit) -> Artifact:
        """The row of a deposit, at `place`, the place of its line in `owner`'s journal, written in the transaction the owner holds
        open: written alone, it would say a deposit its owner's journal does not."""
        if not _OWNER.fullmatch(owner):
            raise ValueError(f"an owner is `<kind>:<ref>`, not {owner!r}")
        found = Artifact(place, at, actor, name, deposit)
        with self._lock:
            if not self._ledger.db.in_transaction:
                raise RuntimeError("an artifact's row is written in its owner's transaction, with its line")
            self._store.add(owner, found)
        return found

    def of(self, owner: str) -> dict[int, Artifact]:
        """What `owner` holds, by place."""
        with self._lock:
            return self._store.of(owner)
