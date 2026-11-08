"""layout: where the instance's own files sit (instance/<id>/…), as opposed to the engine's.

Pure paths, no I/O beyond `is_file`/`exists`. The instance is INSTANCE_DIR when guildery.conf exported it, else
instance/<GUILDERY_INSTANCE>, else the home itself (a throwaway home in a test, the legacy layout). The files an instance owns
(its departments and charters, its norms, its constitution, its release priorities, summaries and moves, its auto mode and grill
calibration) are looked for there first, then at the home, then in the Guildery's own instance (instance/guildery/), the default of
this repository: a script run by hand, with no instance chosen, still finds them.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping

OWNED = ("departments/", "norms/", "constitution.md",
         "operating/auto-mode.json", "operating/release-moves.json", "operating/release-priorities.json",
         "operating/release-summaries.json", "operating/grill-calibration.md")
DEFAULT_INSTANCE = "guildery"


def instance_dir(home: Path | str, environ: Mapping[str, str] | None = None) -> Path:
    env = os.environ if environ is None else environ
    home = Path(home)
    if env.get("INSTANCE_DIR"):
        return Path(env["INSTANCE_DIR"])
    chosen = env.get("GUILDERY_INSTANCE")
    if chosen and (home / "instance" / chosen / "instance.conf").is_file():
        return home / "instance" / chosen
    return home


def owned(rel: str) -> bool:
    return any(rel == p or (p.endswith("/") and rel.startswith(p)) for p in OWNED)


def where(home: Path | str, rel: str, environ: Mapping[str, str] | None = None) -> Path:
    """The path of the instance-owned file `rel` (relative to the home, as it used to be named): the first of the instance's, the
    home's, the Guildery's instance's that exists; when none does, where it would be written. A path that is not instance-owned
    is the home's, unchanged."""
    home = Path(home)
    if not owned(rel):
        return home / rel
    ind = instance_dir(home, environ)
    default = home / "instance" / DEFAULT_INSTANCE
    candidates = [ind / rel, home / rel, default / rel]
    for c in candidates:
        if c.exists():
            return c
    if ind != home:
        return ind / rel
    return default / rel if default.is_dir() else home / rel
