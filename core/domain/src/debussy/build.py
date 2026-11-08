"""build: the composition root. The bricks wired on the real adapters (the ledger files, Claude on this machine), for the CLI and the
gateway; nothing else in Debussy builds a brick.

    debussy = build()                 # Debussy(sessions=…): what the CLI and the gateway are handed
    debussy.sweep()                   # the engine's pass, every brick's
    init_ledgers()                    # every brick's ledger created and migrated (`debussy start`)

Adding a brick: its field on `Debussy`, its line in `build`, its pass in `sweep`, its store in `LEDGERS`."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.session.runner import ClaudeLocal
from debussy.session.service import Sessions
from debussy.session.store import SqliteSessionStore
from debussy.session.views import Swept

# Each brick's ledger: its file's name under the runtime folder, and the store that opens (and migrates) it.
LEDGERS: dict[str, Callable[[Path], Ledger]] = {"sessions": SqliteSessionStore}


@dataclass(frozen=True)
class Debussy:
    """The bricks, wired. Today one: `sessions`."""
    sessions: Sessions

    def sweep(self) -> dict[str, Swept]:
        """The engine's pass over every brick, in order. Idempotent."""
        return {"sessions": self.sessions.sweep()}


def build(settings: Optional[Settings] = None) -> Debussy:
    s = settings or Settings.from_env()
    sessions = Sessions(SqliteSessionStore(s.ledger("sessions")),
                        ClaudeLocal(s.logs, claude=s.claude, claude_dir=s.claude_dir, permission_mode=s.permission_mode),
                        model=s.model, cap=s.cap, paused=s.paused)
    return Debussy(sessions=sessions)


@dataclass(frozen=True)
class LedgerState:
    """What `init_ledgers` found and did for one brick: the file, its schema version, the version it came from (0: created now)."""
    brick: str
    path: Path
    version: int
    migrated_from: int

    @property
    def what(self) -> str:
        if self.migrated_from == 0:
            return "created"
        return "up to date" if self.migrated_from == self.version else f"migrated v{self.migrated_from} -> v{self.version}"


def init_ledgers(settings: Optional[Settings] = None) -> list[LedgerState]:
    """Create every brick's ledger that is not there, apply the migrations each lacks. Idempotent."""
    s = settings or Settings.from_env()
    out = []
    for brick, open_ in LEDGERS.items():
        store = open_(s.ledger(brick))
        out.append(LedgerState(brick, s.ledger(brick), store.version, store.migrated_from))
    return out
