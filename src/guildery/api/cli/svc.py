"""bin/lib/svc: start, restart or check a Guildery service, whatever the host's service manager (the bash script's
arguments, outputs and exit codes; the work is `guildery.repository.host.Host`).

  svc start <unit>               start it, don't wait (a no-op when it runs)
  svc restart <unit>             restart it
  svc is-active [--quiet] <unit> 0 when it runs, 3 when not; prints active|inactive (systemctl's own word) unless --quiet

The exit code of start and restart is the service manager's (systemctl's, launchctl's), 1 for a unit launchd has no agent for.
The operating system is `uname -s` (found in PATH, so a test can say another); exit 1 when it is neither Linux nor Darwin.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence

from guildery.repository.host import for_platform

USAGE = "usage: svc start|restart <unit> | svc is-active [--quiet] <unit>"


class _Recorder:
    """The Host's `run`, remembering the exit code of the command (the bash script exec'd the manager: its code was ours).
    Only one command runs: `Host.restart` judges the unit afterwards, which `svc restart` never did."""

    def __init__(self, quiet: bool = False) -> None:
        self.quiet = quiet   # `is-active --quiet` asks systemctl for --quiet too: the same call as before
        self.code = 1   # a unit the host maps to no command ran nothing: a failure
        self._ran = False

    def __call__(self, argv: list) -> "tuple[int, str]":
        if self._ran:
            return self.code, ""
        self._ran = True
        if self.quiet and argv[:3] == ["systemctl", "--user", "is-active"]:
            argv = [*argv[:3], "--quiet", *argv[3:]]
        try:
            r = subprocess.run(argv, stdout=subprocess.PIPE, text=True)
        except OSError as e:
            print(f"svc: {e}", file=sys.stderr)
            self.code = 127
            return 127, ""
        self.code = r.returncode
        return r.returncode, r.stdout


def _platform() -> Optional[str]:
    try:
        name = subprocess.run(["uname", "-s"], capture_output=True, text=True).stdout.strip()
    except OSError:
        name = ""
    return {"Linux": "linux", "Darwin": "darwin"}.get(name)


def main(argv: Sequence[str], *, home: Path | str | None = None) -> int:
    args = list(argv)
    cmd = args.pop(0) if args else ""
    quiet = cmd == "is-active" and args[:1] == ["--quiet"]
    if quiet:
        args.pop(0)
    if len(args) != 1 or not args[0] or cmd not in ("start", "restart", "is-active"):
        print(USAGE, file=sys.stderr)
        return 2
    unit = args[0]
    platform = _platform()
    if platform is None:
        print("svc: no service manager known for " + (subprocess.run(["uname", "-s"], capture_output=True, text=True).stdout.strip() or "?"),
              file=sys.stderr)
        return 1
    run = _Recorder(quiet)
    host = for_platform(platform=platform, run=run)
    if cmd == "start":
        host.start(unit)
        return run.code
    if cmd == "restart":
        host.restart(unit)
        return run.code
    state = host.state(unit)
    if not quiet:
        print(state)
    if platform == "darwin":
        return 0 if state == "active" else 3
    return run.code
