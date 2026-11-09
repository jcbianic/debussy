"""settings: where Debussy keeps its state, read from the environment. Only what every brick shares; a brick reads its own variables
from `env` where it wires itself (`debussy.session.wire`), an edge reads its own where it starts (the ports: `debussy_cli.stack`).

DEBUSSY_HOME      Debussy's checkout, where its console's sources are (default: the repository this file lives in; none when Debussy
                  is installed as a dependency of an instance, ADR 0015: its console's sources then come in its wheel)
DEBUSSY_INSTANCE  the instance's folder, its repository, which holds `debussy.toml` (`kernel.instance`; default: the first folder from
                  the working folder up that holds one; none: Debussy runs bare, for no instance, as for its own tests)
DEBUSSY_RUNTIME   the instance's state: the ledger (debussy.sqlite), the logs. Default: out of the instance's repository, so that no
                  agent working there reaches it by accident (ADR 0015), `$XDG_STATE_HOME/debussy/<id>` (`~/.local/state/debussy/<id>`);
                  without an instance, <home>/runtime, and installed without one, nothing: NOT_FOUND
<runtime>/PAUSE   while this file exists, nothing new starts (a hard gate)
<runtime>/director.key  the Director's key, which the gateway asks of whoever reaches it (ADR 0023): made at first need, readable by
                  its user alone; the Director may write their own, and deleting it makes a new one (every browser presents it again)
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from debussy.kernel import instance as _instance
from debussy.kernel.errors import not_found
from debussy.kernel.instance import Instance


def checkout(start: Path | None = None) -> Path | None:
    """The repository this code lives in: the first folder above it that holds Debussy's workspace (`core/pyproject.toml`), counted
    from the file, never by `parents[n]`, so moving a file does not move the home. None: Debussy is installed, not checked out."""
    here = (start or Path(__file__)).resolve()
    for p in here.parents:
        if (p / "core" / "pyproject.toml").is_file():
            return p
    return None


@dataclass(frozen=True)
class Settings:
    home: Path | None
    runtime: Path
    env: Mapping[str, str] = field(default_factory=dict)
    instance: Instance | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None, *, cwd: Path | None = None) -> Settings:
        env = dict(os.environ if env is None else env)
        named_home = env.get("DEBUSSY_HOME")
        home = Path(named_home) if named_home else checkout()
        named = env.get("DEBUSSY_INSTANCE")
        here = (cwd or Path.cwd()).resolve()
        folder = Path(named) if named else _instance.find(here)
        inst = _instance.read(folder) if folder else None
        named_runtime = env.get("DEBUSSY_RUNTIME")
        runtime = Path(named_runtime) if named_runtime else default_runtime(home, inst, env, here)
        return cls(home=home, runtime=runtime, env=env, instance=inst)

    @property
    def ledger(self) -> Path:
        """Debussy's one ledger: every brick's tables (see `debussy.schema`)."""
        return self.runtime / "debussy.sqlite"

    @property
    def logs(self) -> Path:
        return self.runtime / "logs"

    def paused(self) -> bool:
        return (self.runtime / "PAUSE").exists()

    def director_key(self) -> str:
        """The Director's key (ADR 0023): read from the runtime, or made there if it is missing or empty (an empty key opens nothing).
        It makes it harder for a session to speak to the gateway as the Director, never impossible: a session runs as the same user."""
        path = self.runtime / "director.key"
        if path.is_file() and (key := path.read_text().strip()):
            return key
        self.runtime.mkdir(parents=True, exist_ok=True)
        key = secrets.token_urlsafe(32)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write(key + "\n")
        return key


def default_runtime(home: Path | None, inst: Instance | None, env: Mapping[str, str], here: Path) -> Path:
    if inst is None:
        if home is None:
            raise not_found(
                "NO_INSTANCE",
                f"pas de {_instance.FILE} de {here} vers le haut, et DEBUSSY_INSTANCE n'est pas défini : lancez Debussy dans le dossier d'une instance",
            )
        return home / "runtime"
    state = Path(env.get("XDG_STATE_HOME") or Path(env.get("HOME") or Path.home()) / ".local" / "state")
    return state / "debussy" / inst.id
