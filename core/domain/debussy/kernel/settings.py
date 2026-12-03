"""settings: where Debussy keeps its state, read from the environment. Only what every brick shares; a brick reads its own variables
from `env` where it wires itself (`debussy.session.wire`), an edge reads its own where it starts (the ports: `debussy_cli.stack`).

DEBUSSY_HOME      Debussy's checkout, where its console's sources are (default: the repository this file lives in; none when Debussy
                  is installed as a dependency of an instance, ADR 0015: its console's sources then come in its wheel)
DEBUSSY_INSTANCE  the instance's folder, its repository, which holds `debussy.toml` (`kernel.instance`; default: the first folder from
                  the working folder up that holds one; none: Debussy runs bare, for no instance, as for its own tests)
DEBUSSY_RUNTIME   the instance's state: the ledger (debussy.sqlite), the logs. Default: out of the instance's repository, so that no
                  agent working there reaches it by accident (ADR 0015), `$XDG_STATE_HOME/debussy/<id>` (`~/.local/state/debussy/<id>`);
                  without an instance, <home>/runtime, and installed without one, nothing: NOT_FOUND
DEBUSSY_TOKEN     a run's token (ADR 0075, amended): the Debussy of a run's work, not told its runtime (DEBUSSY_RUNTIME), finds none: not by the folder it
                  runs in when that folder is under an instance, nor by a DEBUSSY_INSTANCE it names (NOT_FOUND `IN_THE_WORK`); a checkout with no instance above it keeps its own
<instance>/.env.local   this machine's settings for the instance, git-ignored (`kernel.instance.read_local`): DEBUSSY_GATEWAY_PORT,
                  DEBUSSY_CONSOLE_PORT, DEBUSSY_CLAUDE_DIR, DEBUSSY_VIBE_DIR and DEBUSSY_VIBE; the shell's environment comes first, then this file, then
                  `debussy.toml`, then the defaults. It is merged into `env`, so every command, `debussy start` and the sessions it runs have it
DEBUSSY_CLAUDE_DIR  Claude Code's folder for this instance (`Settings.claude_dir`), handed to its sessions, its `auth` commands and its quota
                  probe as CLAUDE_CONFIG_DIR: its login and its transcripts, one account per instance (ADR 0020). Default: `.claude-instance/`
                  at the instance's root (git-ignored); a relative one is read from there; bare, `<runtime>/.claude-instance`. Never `~/.claude`
DEBUSSY_MANAGED_DIR  the folder of the harness `managed` (`Settings.managed_dir`): the Anthropic key, in `.env` (card 334). Default: `.managed-instance/`
                  at the instance's root (git-ignored); bare, `<runtime>/.managed-instance`
DEBUSSY_VIBE_DIR  Mistral Vibe's folder for this instance (`Settings.vibe_dir`), handed to its Vibe sessions as VIBE_HOME: its key (`.env`) and its
                  session logs (ADR 0090). Default: `.vibe-instance/` at the instance's root (git-ignored); bare, `<runtime>/.vibe-instance`. Never `~/.vibe`
DEBUSSY_VIBE      the Vibe executable (default: `vibe` on the PATH)
<runtime>/PAUSE   while this file exists, nothing new starts (a hard barrier)
<runtime>/director.key, directors.json   the Directors' key and logins, which the gateway asks of whoever reaches it (`directors`,
                  `kernel.director`, ADR 0027)
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from debussy.kernel import instance as _instance
from debussy.kernel.director import Directors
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
        if env.get("DEBUSSY_TOKEN") and not env.get("DEBUSSY_RUNTIME") and folder:
            raise not_found(
                "IN_THE_WORK",
                f"ce Debussy tourne dans le travail d'un run (DEBUSSY_TOKEN) et ne nomme pas son runtime (DEBUSSY_RUNTIME) : "
                f"il ne le cherche pas dans {folder}, l'instance d'un clone (trouvée ou nommée par DEBUSSY_INSTANCE) ; le `debussy` du travail est celui du lanceur",
            )
        inst = _instance.read(folder) if folder else None
        if folder:
            env = {**_instance.read_local(folder), **env}  # the shell comes first
        named_runtime = env.get("DEBUSSY_RUNTIME")
        runtime = Path(named_runtime) if named_runtime else default_runtime(home, inst, env, here)
        return cls(home=home, runtime=runtime, env=env, instance=inst)

    @property
    def ledger(self) -> Path:
        """Debussy's one ledger: every brick's tables (see `debussy.schema`)."""
        return self.runtime / "debussy.sqlite"

    @property
    def claude_dir(self) -> Path:
        """Claude Code's folder for this instance: DEBUSSY_CLAUDE_DIR (relative: from the instance's root), else `.claude-instance/` at
        the instance's root, else, bare, `<runtime>/.claude-instance`. Not made here: whoever starts Claude Code makes it."""
        base = self.instance.folder if self.instance else self.runtime
        named = self.env.get("DEBUSSY_CLAUDE_DIR")
        if named:
            return base / Path(named).expanduser()
        return base / _instance.CLAUDE_FOLDER

    @property
    def vibe_dir(self) -> Path:
        """Mistral Vibe's folder for this instance (its `VIBE_HOME`): DEBUSSY_VIBE_DIR (relative: from the instance's root), else
        `.vibe-instance/` at the instance's root, else, bare, `<runtime>/.vibe-instance`. Never `~/.vibe`. Not made here."""
        base = self.instance.folder if self.instance else self.runtime
        named = self.env.get("DEBUSSY_VIBE_DIR")
        if named:
            return base / Path(named).expanduser()
        return base / _instance.VIBE_FOLDER

    @property
    def managed_dir(self) -> Path:
        """The folder of the harness `managed` for this instance (card 334, ADR 0115): the Anthropic key (`.env`) and what the pump keeps.
        DEBUSSY_MANAGED_DIR (relative: from the instance's root), else `.managed-instance/` at its root, else, bare,
        `<runtime>/.managed-instance`. Not made here."""
        base = self.instance.folder if self.instance else self.runtime
        named = self.env.get("DEBUSSY_MANAGED_DIR")
        if named:
            return base / Path(named).expanduser()
        return base / _instance.MANAGED_FOLDER

    @property
    def benches(self) -> Path:
        """Where each card has its bench, `<runtime>/benches`: in the instance's runtime, outside any repository (bare: `<home>/runtime`, in
        the checkout but ignored by git). Not made here: the module Chantier makes a bench."""
        return self.runtime / "benches"

    @property
    def logs(self) -> Path:
        return self.runtime / "logs"

    def paused(self) -> bool:
        return (self.runtime / "PAUSE").exists()

    @property
    def directors(self) -> Directors:
        """The Directors' key and logins (ADR 0027, 0107): what the gateway asks of whoever reaches it."""
        return Directors(self.runtime, exposed=bool(self.env.get("DEBUSSY_LISTEN_EXPOSED")))


def console_dir(home: Path | None, runtime: Path) -> Path:
    """Where the console's sources are: the checkout's `core/console`, or, Debussy installed, the instance's `<runtime>/console`."""
    return home / "core" / "console" if home else runtime / "console"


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
