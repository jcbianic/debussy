"""settings: where Debussy keeps its state, read from the environment. Only what every brick shares; a brick reads its own variables
from `env` where it wires itself (`debussy.session.wire`), an edge reads its own where it starts (the ports: `debussy_cli.stack`).

DEBUSSY_HOME      Debussy's checkout, where its console is (default: the repository this file lives in)
DEBUSSY_INSTANCE  the instance's folder, its repository, which holds `debussy.toml` (`kernel.instance`; default: the first folder from
                  the working folder up that holds one; none: Debussy runs bare, for no instance, as for its own tests)
DEBUSSY_RUNTIME   the instance's state: the ledger (debussy.sqlite), the logs. Default: out of the instance's repository, so that no
                  agent working there reaches it by accident (ADR 0015), `$XDG_STATE_HOME/debussy/<id>` (`~/.local/state/debussy/<id>`);
                  without an instance, <home>/runtime
operating/PAUSE   under the home: while this file exists, nothing new starts (a hard gate)
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from debussy.kernel import instance as _instance
from debussy.kernel.instance import Instance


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
    instance: Instance | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None, *, cwd: Path | None = None) -> Settings:
        env = dict(os.environ if env is None else env)
        home = Path(env.get("DEBUSSY_HOME") or checkout())
        named = env.get("DEBUSSY_INSTANCE")
        folder = Path(named) if named else _instance.find((cwd or Path.cwd()).resolve())
        inst = _instance.read(folder) if folder else None
        return cls(home=home, runtime=Path(env.get("DEBUSSY_RUNTIME") or default_runtime(home, inst, env)), env=env, instance=inst)

    @property
    def ledger(self) -> Path:
        """Debussy's one ledger: every brick's tables (see `debussy.schema`)."""
        return self.runtime / "debussy.sqlite"

    @property
    def logs(self) -> Path:
        return self.runtime / "logs"

    def paused(self) -> bool:
        return (self.home / "operating" / "PAUSE").exists()


def default_runtime(home: Path, inst: Instance | None, env: Mapping[str, str]) -> Path:
    if inst is None:
        return home / "runtime"
    state = Path(env.get("XDG_STATE_HOME") or Path(env.get("HOME") or Path.home()) / ".local" / "state")
    return state / "debussy" / inst.id
