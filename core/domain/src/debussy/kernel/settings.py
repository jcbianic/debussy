"""settings: where Debussy keeps its state and how it runs Claude, read from the environment.

    DEBUSSY_HOME      the checkout (default: the repository this file lives in)
    DEBUSSY_RUNTIME   the host's state (default: <home>/runtime): the ledgers (<brick>.sqlite) and the runs' files
    DEBUSSY_CLAUDE    the `claude` executable (default: claude)
    DEBUSSY_MODEL     the model of a session started without one (default: sonnet)
    DEBUSSY_CAP       the most runs live at once (default: 4)
    DEBUSSY_GATEWAY_PORT  the gateway's port on 127.0.0.1 (default: 3151)
    DEBUSSY_CONSOLE_PORT  the console's port (default: 3150)
    DEBUSSY_PERMISSION_MODE   Claude Code's `--permission-mode` (default: bypassPermissions, as the sessions are autonomous)
    CLAUDE_DIR         Claude Code's own folder, where it keeps transcripts (default: ~/.claude)
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional


def checkout(start: Optional[Path] = None) -> Path:
    """The repository this code lives in: the first folder above it that holds `core/console` (counted from the file, never by
    `parents[n]`, so moving a file does not move the home)."""
    here = (start or Path(__file__)).resolve()
    for p in here.parents:
        if (p / "core" / "console").is_dir():
            return p
    raise RuntimeError(f"no checkout above {here}: set DEBUSSY_HOME")


@dataclass(frozen=True)
class Settings:
    home: Path
    runtime: Path
    claude: str = "claude"
    claude_dir: Path = Path.home() / ".claude"
    model: str = "sonnet"
    cap: int = 4
    permission_mode: str = "bypassPermissions"
    gateway_port: int = 3151
    console_port: int = 3150

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "Settings":
        env = os.environ if env is None else env
        home = Path(env.get("DEBUSSY_HOME") or checkout())
        return cls(home=home,
                   runtime=Path(env.get("DEBUSSY_RUNTIME") or home / "runtime"),
                   claude=env.get("DEBUSSY_CLAUDE", "claude"),
                   claude_dir=Path(env.get("CLAUDE_DIR") or Path.home() / ".claude"),
                   model=env.get("DEBUSSY_MODEL", "sonnet"),
                   cap=int(env.get("DEBUSSY_CAP", "4")),
                   permission_mode=env.get("DEBUSSY_PERMISSION_MODE", "bypassPermissions"),
                   gateway_port=int(env.get("DEBUSSY_GATEWAY_PORT", "3151")),
                   console_port=int(env.get("DEBUSSY_CONSOLE_PORT", "3150")))

    def ledger(self, brick: str) -> Path:
        """The ledger file of a brick: `<runtime>/<brick>.sqlite` (`sessions`, later `cards`, `boards`)."""
        return self.runtime / f"{brick}.sqlite"

    @property
    def console_dir(self) -> Path:
        return self.home / "core" / "console"

    @property
    def gateway_url(self) -> str:
        return f"http://127.0.0.1:{self.gateway_port}"

    @property
    def console_url(self) -> str:
        return f"http://127.0.0.1:{self.console_port}"

    @property
    def logs(self) -> Path:
        return self.runtime / "logs"

    @property
    def pause_flag(self) -> Path:
        return self.home / "operating" / "PAUSE"

    def paused(self) -> bool:
        return self.pause_flag.exists()
