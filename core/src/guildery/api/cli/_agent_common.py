"""What the two session CLIs (`bin/guildery`, `bin/debussy agent`) print and do the same way: the `ps` header and the quota refresh
that precedes a spawn."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Mapping

_HEADER = "%-8s %-10s %-9s %-7s %-8s %-19s %-16s %s"


def _refresh_quota(code_root: Path, env: Mapping[str, str]) -> None:
    """`bin/usage` reads the quota, and fetches it when its cache is stale (what `usage check` did for the bash spawn)."""
    try:
        subprocess.run([str(code_root / "bin/usage"), "--json"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60, env=dict(env))
    except (OSError, subprocess.SubprocessError):
        pass
