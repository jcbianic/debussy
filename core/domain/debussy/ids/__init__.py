"""The module Ids (ADR 0076): the registry of the ids the system emits. A module of the domain, not a brick: it has no command, no
route and no screen of its own, and it names no brick: an id is of a **kind** it knows as a word (`board`, `agent`: the owner's), and it
reads nothing else. The kernel has no table, and an id is drawn, checked and inscribed in one transaction: the registry is here.

    ids = Ids(ledger)                            # its table, `ids` (SCHEMA_V1): an id, its kind, when it was inscribed
    ids.emit("thing", avoid={"k7m2qx"})          # a new id (`is_issued`), inscribed as it is born; drawn again on a doublon or an avoided id
    ids.known("k7m2qx", "thing")                 # whether it was inscribed for this kind: the only proof an id was emitted
    ids.adopt(["ravel"], "thing")                # ids a caller holds, inscribed whatever their form (a fixture, a machine's files, a migration)
    ids.admits("k7m2qx", "thing")                # whether a file's id is one: held, or at the format and inscribed now (a ledger restored or new)
    is_issued("k7m2qx")                          # the form of an id, which a hand can imitate: never the proof of an emission

Behind it: model.py (the format and `draw`, pure), store.py (its table), service.py (`Ids`)."""

from debussy.ids.model import is_issued
from debussy.ids.service import Ids
from debussy.ids.store import SCHEMA_V1, SCHEMA_V2
from debussy.kernel.sqlite import Ledger


def wire(ledger: Ledger) -> Ids:
    """The module on the ledger."""
    return Ids(ledger)


__all__ = ["SCHEMA_V1", "SCHEMA_V2", "Ids", "is_issued", "wire"]
