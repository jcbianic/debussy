"""units: start, restart or check one Guildery service, whatever the host's service manager (bin/lib/svc, which bin/land,
bin/console and bin/responder call): the verbs of `repository.host.Host`, with the exit code the manager gave.

  start(unit)      start it, don't wait (a no-op when it runs)         -> the manager's exit code
  restart(unit)    restart it                                          -> the manager's exit code
  state(unit)      `active` or the manager's other word (systemd: activating, failed…), `inactive` when it says none

One `Units` runs one command (the exit code it remembers is that command's: svc is a one-shot). A unit launchd has no agent for (a templated `guildery-compact@production`) is never started and is `inactive`; its exit
code is 1. `state` is 0 for `active` on both; 3 otherwise on macOS, systemctl's own code on Linux (`Answer.code`).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from guildery.repository import command
from guildery.repository.host import Host, for_platform


class NoManager(RuntimeError):
    """The system (`uname -s`) is neither Linux nor Darwin: the message is the line for the caller."""


@dataclass(frozen=True)
class Answer:
    state: str
    code: int


def _manager(argv: list) -> "tuple[int, str]":
    a = command.run(argv)
    return a.code, a.out


class Units:
    @classmethod
    def open(cls) -> "Units":
        """The units of this machine: `uname -s` says Linux (systemctl --user) or Darwin (launchctl), else `NoManager`."""
        name = command.run(["uname", "-s"]).out.strip()
        platform = {"Linux": "linux", "Darwin": "darwin"}.get(name)
        if platform is None:
            raise NoManager(f"svc: no service manager known for {name}")
        return cls(platform)

    def __init__(self, platform: str, *, run: Callable[[list], "tuple[int, str]"] = _manager, uid: int | None = None):
        self._platform, self._manage, self.quiet = platform, run, False   # quiet: `is-active --quiet`
        self._code, self._ran = 1, False   # a unit the host maps to no command ran nothing: a failure
        kw = {"uid": uid} if platform == "darwin" else {}
        self._host: Host = for_platform(platform=platform, run=self._run, **kw)

    def _run(self, argv: list) -> "tuple[int, str]":
        """The Host's `run`: only one command goes out (`Host.restart` judges the unit afterwards, which svc never did), and
        `is-active --quiet` asks systemctl for --quiet too, the call it always made."""
        if self._ran:
            return self._code, ""
        self._ran = True
        if self.quiet and argv[:3] == ["systemctl", "--user", "is-active"]:
            argv = [*argv[:3], "--quiet", *argv[3:]]
        self._code, out = self._manage(argv)
        return self._code, out

    def start(self, unit: str) -> int:
        self._host.start(unit)
        return self._code

    def restart(self, unit: str) -> int:
        self._host.restart(unit)
        return self._code

    def state(self, unit: str) -> Answer:
        word = self._host.state(unit)
        if self._platform == "darwin":
            return Answer(word, 0 if word == "active" else 3)
        return Answer(word, self._code)
