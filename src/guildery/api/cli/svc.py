"""bin/lib/svc: start, restart or check a Guildery service, whatever the host's service manager (the bash script's
arguments, outputs and exit codes; the work is `guildery.service.units.Units`).

  svc start <unit>               start it, don't wait (a no-op when it runs)
  svc restart <unit>             restart it
  svc is-active [--quiet] <unit> 0 when it runs, 3 when not; prints active|inactive (systemctl's own word) unless --quiet

The exit code of start and restart is the service manager's (systemctl's, launchctl's), 1 for a unit launchd has no agent for.
The operating system is `uname -s` (found in PATH, so a test can say another); exit 1 when it is neither Linux nor Darwin.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

from guildery.service.units import NoManager, Units

USAGE = "usage: svc start|restart <unit> | svc is-active [--quiet] <unit>"


def main(argv: Sequence[str], *, home: Path | str | None = None, units: Optional[Units] = None) -> int:
    args = list(argv)
    cmd = args.pop(0) if args else ""
    quiet = cmd == "is-active" and args[:1] == ["--quiet"]
    if quiet:
        args.pop(0)
    if len(args) != 1 or not args[0] or cmd not in ("start", "restart", "is-active"):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        units = units or Units.open()
    except NoManager as e:
        print(e, file=sys.stderr)
        return 1
    units.quiet = quiet
    if cmd == "start":
        return units.start(args[0])
    if cmd == "restart":
        return units.restart(args[0])
    answer = units.state(args[0])
    if not quiet:
        print(answer.state)
    return answer.code
