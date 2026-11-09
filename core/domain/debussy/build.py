"""build: the composition root. It opens the one ledger and asks each brick to wire itself on it; it knows a brick only by its
interface (its package), never by its files or its adapters. The CLI and the gateway are handed what it builds; nothing else in
Debussy builds a brick.

    debussy = build()        # Debussy(sessions=…, boards=…, cards=…, host=…): every brick, on the ledger and on the real adapters the environment names
    debussy.sweep()          # the engine's pass, every brick's, in order
    debussy.instance.about()  # which Debussy runs, for which instance; its versions, its session, its restart (`debussy.instance`)
    debussy.account.show()    # the Claude Code account the sessions run under; its login, its logout, its quota, the one expected (`debussy.account`)
    init_ledger()            # the ledger created and migrated (`debussy start`)

Adding a brick: its field on `Debussy`, its `wire(ledger, settings)` call in `build`, its pass in `sweep`, its migrations in `schema`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from debussy import account, board, card, host, instance, session
from debussy.account import QuotaSampled
from debussy.host import Host, Sampled  # by name: on `Debussy`, `host` is the field
from debussy.kernel.settings import Settings
from debussy.schema import open_ledger


@dataclass(frozen=True)
class Debussy:
    """The bricks, wired on one ledger (`sessions`; `boards` above them: a board owns its master; `cards` above both: a card reads the
    sessions it owns and asks its board which state it may enter; `host` beside them: the machine they run on; `account` above the
    sessions: the Claude Code account they run under, and its quota), and the instance they run for (`debussy.instance`: what runs, its
    versions, its session, its restart)."""

    sessions: session.Sessions
    boards: board.Boards
    cards: card.Cards
    host: Host
    instance: instance.Keeper
    account: account.Accounts

    def sweep(self) -> dict[str, session.Swept | board.Synced | Sampled | QuotaSampled]:
        """The engine's pass over every brick, in order. Idempotent. A card has none yet."""
        return {
            "sessions": self.sessions.sweep(),
            "boards": self.boards.sync(),
            "host": self.host.sample(),
            "quota": self.account.sample(),
        }


def build(settings: Settings | None = None) -> Debussy:
    s = settings or Settings.from_env()
    ledger = open_ledger(s.ledger)
    sessions = session.wire(ledger, s)
    boards = board.wire(ledger, s, sessions, cards=card.commands_on_board)  # a board's master is told of its cards in Card's words
    return Debussy(
        sessions=sessions,
        boards=boards,
        cards=card.wire(ledger, s, sessions, boards),
        host=host.wire(ledger, s),
        instance=instance.wire(s, sessions),
        account=account.wire(ledger, s, sessions),
    )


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
