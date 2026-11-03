"""bin/launchd's entry point: the engine's services as launchd user agents on macOS (the work is
`guildery.service.launch_agents.LaunchAgents`; the arguments, lines and exit codes are the bash script's).

  bin/launchd install [tick|console|responder|sync|gateway|console2…]   render the agents (default: tick and console) to
                     ~/Library/LaunchAgents and (re)load them
  bin/launchd uninstall [<service>…]   unload and remove them
  bin/launchd status [<service>…]      one line each: loaded / not loaded

GUILDERY_INSTANCE, when set in the environment of `install`, is written into the environment of every agent it renders.
Off macOS, or with GUILDERY_LAUNCHD_OFF=1 (the tests), it says so and does nothing. LAUNCH_AGENTS_DIR overrides
~/Library/LaunchAgents. Exit 0 done (status: every one loaded); 1 a load failed (status: one is not loaded); 2 usage."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

from guildery.service.launch_agents import LaunchAgents

USAGE = "usage: bin/launchd install|uninstall|status [tick|console|responder|sync|gateway|console2…]"


def main(argv: Sequence[str], *, home: Path | str, agents: Optional[LaunchAgents] = None) -> int:
    if not argv or argv[0] not in ("install", "uninstall", "status"):
        print(USAGE, file=sys.stderr)
        return 2
    cmd, services = argv[0], list(argv[1:])
    if not all(LaunchAgents.known(s) for s in services):
        print(USAGE, file=sys.stderr)
        return 2
    agents = agents or LaunchAgents.open(home)
    if agents is None:
        print("launchd: not macOS (or GUILDERY_LAUNCHD_OFF), nothing done: the systemd units of ops/systemd/ run the engine there")
        return 0
    lines = getattr(agents, cmd)(services)
    for line in lines:
        print(line.text)
    return 0 if all(line.ok for line in lines) else 1
