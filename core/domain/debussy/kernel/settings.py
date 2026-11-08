"""settings: where Debussy keeps its state, read from the environment. Only what every brick shares; a brick reads its own variables
from `env` where it wires itself (`debussy.session.wire`), an edge reads its own where it starts (the ports: `debussy_cli.stack`).

DEBUSSY_HOME      the checkout (default: the repository this file lives in)
DEBUSSY_RUNTIME   the host's state (default: <home>/runtime): the ledger (debussy.sqlite), the logs
operating/PAUSE   under the home: while this file exists, nothing new starts (a hard gate)
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


def checkout(start: Path | None = None) -> Path:
    """The repository this code lives in: the first folder above it that holds Debussy's workspace (`core/pyproject.toml`), counted
    from the file, never by `parents[n]`, so moving a file does not move the home."""
    here = (start or Path(__file__)).resolve()
    for p in here.parents:
        if (p / "core" / "pyproject.toml").is_file():
            return p
    raise RuntimeError(f"no checkout above {here}: set DEBUSSY_HOME")


@dataclass(frozen=True)
class Settings:
    home: Path
    runtime: Path
    env: Mapping[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = dict(os.environ if env is None else env)
        home = Path(env.get("DEBUSSY_HOME") or checkout())
        return cls(home=home, runtime=Path(env.get("DEBUSSY_RUNTIME") or home / "runtime"), env=env)

    @property
    def ledger(self) -> Path:
        """Debussy's one ledger: every brick's tables (see `debussy.schema`)."""
        return self.runtime / "debussy.sqlite"

    @property
    def logs(self) -> Path:
        return self.runtime / "logs"

    def paused(self) -> bool:
        return (self.home / "operating" / "PAUSE").exists()
