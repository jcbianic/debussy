"""build: the composition root. It opens the one ledger and asks each brick to wire itself on it; it knows a brick only by its
interface (its package), never by its files or its adapters. The CLI and the gateway are handed what it builds; nothing else in
Debussy builds a brick.

    debussy = build()        # Debussy(sessions=…, boards=…, cards=…): every brick, on the ledger and on the real adapters the environment names
    debussy.sweep()          # the engine's pass, every brick's, in order
    debussy.about()          # which Debussy runs, and for which instance (`kernel.instance`, ADR 0015)
    debussy.updates.check()  # the versions of Debussy published above the running one (`debussy.update`)
    init_ledger()            # the ledger created and migrated (`debussy start`)

Adding a brick: its field on `Debussy`, its `wire(ledger, settings)` call in `build`, its pass in `sweep`, its migrations in `schema`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from debussy import board, card, session, update
from debussy.kernel.instance import About, Instance, about
from debussy.kernel.settings import Settings
from debussy.schema import open_ledger


@dataclass(frozen=True)
class Debussy:
    """The bricks, wired on one ledger (`sessions`; `boards` above them: a board owns its master; `cards` above both: a card reads the
    sessions it owns and asks its board which state it may enter), the instance they run for (None: bare), and its updates."""

    sessions: session.Sessions
    boards: board.Boards
    cards: card.Cards
    updates: update.Updates
    instance: Instance | None = None

    def sweep(self) -> dict[str, session.Swept | board.Synced]:
        """The engine's pass over every brick, in order. Idempotent. A card has none yet."""
        return {"sessions": self.sessions.sweep(), "boards": self.boards.sync()}

    def about(self) -> About:
        return about(self.instance)


def build(settings: Settings | None = None) -> Debussy:
    s = settings or Settings.from_env()
    ledger = open_ledger(s.ledger)
    sessions = session.wire(ledger, s)
    boards = board.wire(ledger, s, sessions)
    cards = card.wire(ledger, s, sessions, boards)
    return Debussy(sessions=sessions, boards=boards, cards=cards, updates=update.wire(s), instance=s.instance)


@dataclass(frozen=True)
class LedgerState:
    """What `init_ledger` found and did: the file, its schema version, the version it came from (0: created now)."""

    path: Path
    version: int
    migrated_from: int

    @property
    def what(self) -> str:
        if self.migrated_from == 0:
            return "created"
        return "up to date" if self.migrated_from == self.version else f"migrated v{self.migrated_from} -> v{self.version}"


def init_ledger(settings: Settings | None = None) -> LedgerState:
    """Create the ledger if it is not there, apply the migrations it lacks. Idempotent."""
    s = settings or Settings.from_env()
    ledger = open_ledger(s.ledger)
    return LedgerState(s.ledger, ledger.version, ledger.migrated_from)
