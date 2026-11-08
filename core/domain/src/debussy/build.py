"""build: the composition root. The bricks wired on the real adapters (the ledger, Claude on this machine), for the CLI and the
gateway; nothing else in Debussy builds a brick.

    debussy = build()                 # Debussy(sessions=…): what the CLI and the gateway are handed
    debussy.sweep()                   # the engine's pass, every brick's
    init_ledger()                     # the ledger created and migrated (`debussy start`)

Adding a brick: its field on `Debussy`, its store on the shared ledger in `build`, its pass in `sweep`, its migrations in `schema`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from debussy.kernel.settings import Settings
from debussy.schema import open_ledger
from debussy.session.runner import ClaudeLocal
from debussy.session.service import Sessions
from debussy.session.store import SqliteSessionStore
from debussy.session.views import Swept


@dataclass(frozen=True)
class Debussy:
    """The bricks, wired on one ledger. Today one: `sessions`."""

    sessions: Sessions

    def sweep(self) -> dict[str, Swept]:
        """The engine's pass over every brick, in order. Idempotent."""
        return {"sessions": self.sessions.sweep()}


def build(settings: Settings | None = None) -> Debussy:
    s = settings or Settings.from_env()
    ledger = open_ledger(s.ledger)
    sessions = Sessions(
        SqliteSessionStore(ledger),
        ClaudeLocal(s.logs, claude=s.claude, claude_dir=s.claude_dir, permission_mode=s.permission_mode),
        model=s.model,
        cap=s.cap,
        paused=s.paused,
    )
    return Debussy(sessions=sessions)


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
