"""launch_agents: the engine's services on macOS, as launchd user agents (systemd's core/ops/systemd/ on Linux;
docs/operating/instances.md § 4). Without them nothing runs by itself on a Mac: no tick, so no conversation, no landing, no drive.

  install(services)     render each agent (default: tick, gateway and console2) to the agents folder
                        and (re)load it.
  uninstall(services)   unload and remove them
  status(services)      one line each: loaded / not loaded

Each reports a `Line` per service (the text, and whether it went well); the caller prints and exits 1 when one did not.
The agents are the services `repository.host.LAUNCHD_SERVICES` names; their plists are core/ops/launchd/ templates rendered by
`repository/_launchd_render`. Nothing here is real until a `run` is: `run(argv) -> (exit code, output)` runs launchctl,
a test gives its own and a folder of its own for the agents.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from guildery.repository import _launchd_render as plist
from guildery.repository import command
from guildery.repository.host import LAUNCHD_SERVICES
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore

DEFAULT = ("tick", "gateway", "console2")
BOOTSTRAP_TRIES = 10   # bootout returns before the old job is gone: bootstrap fails (5) until it is
Run = Callable[[list], "tuple[int, str]"]   # argv -> (exit code, stdout and stderr)


@dataclass(frozen=True)
class Line:
    text: str
    ok: bool = True


def _launchctl(argv: list) -> "tuple[int, str]":
    a = command.run(argv)
    return a.code, a.text


class LaunchAgents:
    @classmethod
    def open(cls, home: Path | str, environ: Mapping[str, str] | None = None) -> "LaunchAgents | None":
        """The agents of this home, `home` being the code tree (core/ops/launchd/ is its own) and the state GUILDERY_HOME's.
        None where there is no launchd to talk to: not macOS (`uname -s`), or GUILDERY_LAUNCHD_OFF=1 (the tests)."""
        env = os.environ if environ is None else environ
        if command.run(["uname", "-s"]).out.strip() != "Darwin" or env.get("GUILDERY_LAUNCHD_OFF") == "1":
            return None
        settings = Settings.load(home, env)
        state = settings.get("GUILDERY_HOME") or str(home)
        return cls(templates=Path(home) / "core/ops/launchd", agents=env.get("LAUNCH_AGENTS_DIR") or Path.home() / "Library/LaunchAgents",
                   logs=settings.get("LOGS") or Path(state) / "runtime/logs", home=state, path=env.get("PATH", ""),
                   run=_launchctl, instance=env.get("GUILDERY_INSTANCE", ""))

    def __init__(self, *, templates: Path | str, agents: Path | str, logs: Path | str, home: str, path: str,
                 run: Run, instance: str = "", uid: int | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self._templates, self._agents, self._logs = Path(templates), Path(agents), Path(logs)
        self._home, self._path, self._run, self._instance = home, path, run, instance
        self._domain = f"gui/{os.getuid() if uid is None else uid}"
        self._sleep = sleep

    @staticmethod
    def known(service: str) -> bool:
        return service in LAUNCHD_SERVICES

    def install(self, services: "tuple[str, ...] | list[str]" = ()) -> "list[Line]":
        return [self._install(s) for s in services or DEFAULT]

    def uninstall(self, services: "tuple[str, ...] | list[str]" = ()) -> "list[Line]":
        out = []
        for s in services or DEFAULT:
            self._run(["launchctl", "bootout", f"{self._domain}/{plist.label(s)}"])
            (self._agents / f"{plist.label(s)}.plist").unlink(missing_ok=True)
            out.append(Line(f"{s}: removed ({plist.label(s)})"))
        return out

    def status(self, services: "tuple[str, ...] | list[str]" = ()) -> "list[Line]":
        return [Line(f"{s}: {'loaded' if self._loaded(s) else 'not loaded'} ({plist.label(s)})", self._loaded(s))
                for s in services or DEFAULT]

    def _loaded(self, service: str) -> bool:
        return self._run(["launchctl", "print", f"{self._domain}/{plist.label(service)}"])[0] == 0

    def _install(self, s: str) -> Line:
        label, file = plist.label(s), self._agents / f"{plist.label(s)}.plist"
        self._agents.mkdir(parents=True, exist_ok=True)
        self._logs.mkdir(parents=True, exist_ok=True)
        text = plist.render(plist.template(self._templates, s), home=self._home, path=self._path, instance=self._instance)
        StateStore(self._agents).write(file, text)
        self._run(["launchctl", "bootout", f"{self._domain}/{label}"])
        err = ""
        for _ in range(BOOTSTRAP_TRIES):
            code, err = self._run(["launchctl", "bootstrap", self._domain, str(file)])
            if code == 0:
                return Line(f"{s}: loaded ({label})")
            self._sleep(0.5)
        return Line(f"{s}: launchctl bootstrap failed ({file}): {err.rstrip()}", False)
