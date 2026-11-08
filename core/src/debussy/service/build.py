"""build: the session module wired on the real adapters (ledger file, Claude on this machine), for the CLI and the gateway."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from debussy.repository.agent_runner import ClaudeLocal
from debussy.repository.session_store import SqliteSessionStore
from debussy.repository.settings import Settings
from debussy.service.sessions import Sessions


@dataclass(frozen=True)
class Ledger:
    """What `init_ledger` found and did: the file, its schema version, the version it came from (0: created now)."""
    path: Path
    version: int
    migrated_from: int

    @property
    def what(self) -> str:
        if self.migrated_from == 0:
            return "created"
        return "up to date" if self.migrated_from == self.version else f"migrated v{self.migrated_from} -> v{self.version}"


def init_ledger(settings: Optional[Settings] = None) -> Ledger:
    """Create the ledger if it is not there, apply the migrations it lacks. Idempotent."""
    s = settings or Settings.from_env()
    store = SqliteSessionStore(s.db)
    return Ledger(s.db, store.version, store.migrated_from)


def sessions(settings: Optional[Settings] = None) -> Sessions:
    s = settings or Settings.from_env()
    return Sessions(SqliteSessionStore(s.db),
                    ClaudeLocal(s.logs, claude=s.claude, claude_dir=s.claude_dir, permission_mode=s.permission_mode),
                    model=s.model, cap=s.cap, paused=s.paused)
