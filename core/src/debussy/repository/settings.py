"""settings: where the Guildery keeps its state and how it runs Claude, read from the environment.

    GUILDERY_HOME      the checkout (default: the repository this file lives in)
    GUILDERY_RUNTIME   the host's state (default: <home>/runtime): the ledger and the runs' files
    GUILDERY_CLAUDE    the `claude` executable (default: claude)
    GUILDERY_MODEL     the model of a session started without one (default: sonnet)
    GUILDERY_CAP       the most runs live at once (default: 4)
    GUILDERY_PERMISSION_MODE   Claude Code's `--permission-mode` (default: bypassPermissions, as the sessions are autonomous)
    CLAUDE_DIR         Claude Code's own folder, where it keeps transcripts (default: ~/.claude)
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional


@dataclass(frozen=True)
class Settings:
    home: Path
    runtime: Path
    claude: str = "claude"
    claude_dir: Path = Path.home() / ".claude"
    model: str = "sonnet"
    cap: int = 4
    permission_mode: str = "bypassPermissions"

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "Settings":
        env = os.environ if env is None else env
        home = Path(env.get("GUILDERY_HOME") or Path(__file__).resolve().parents[4])
        return cls(home=home,
                   runtime=Path(env.get("GUILDERY_RUNTIME") or home / "runtime"),
                   claude=env.get("GUILDERY_CLAUDE", "claude"),
                   claude_dir=Path(env.get("CLAUDE_DIR") or Path.home() / ".claude"),
                   model=env.get("GUILDERY_MODEL", "sonnet"),
                   cap=int(env.get("GUILDERY_CAP", "4")),
                   permission_mode=env.get("GUILDERY_PERMISSION_MODE", "bypassPermissions"))

    @property
    def db(self) -> Path:
        return self.runtime / "sessions.sqlite"

    @property
    def logs(self) -> Path:
        return self.runtime / "logs"

    @property
    def pause_flag(self) -> Path:
        return self.home / "operating" / "PAUSE"

    def paused(self) -> bool:
        return self.pause_flag.exists()
