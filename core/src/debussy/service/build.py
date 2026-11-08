"""build: the session module wired on the real adapters (ledger file, Claude on this machine), for the CLI and the gateway."""
from __future__ import annotations

from typing import Optional

from debussy.repository.agent_runner import ClaudeLocal
from debussy.repository.session_store import SqliteSessionStore
from debussy.repository.settings import Settings
from debussy.service.sessions import Sessions


def sessions(settings: Optional[Settings] = None) -> Sessions:
    s = settings or Settings.from_env()
    return Sessions(SqliteSessionStore(s.db),
                    ClaudeLocal(s.logs, claude=s.claude, claude_dir=s.claude_dir, permission_mode=s.permission_mode),
                    model=s.model, cap=s.cap, paused=s.paused)
