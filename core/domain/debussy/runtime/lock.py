"""lock: the lock of a pin moved in the draft, `uv lock` run in the draft's folder (ADR 0064 D4 amended, card 331). It resolves the tag, so it
asks the network; a failure is refused (`LOCK_FAILED`) with what `uv` said, and the caller puts the draft back (`Runtime.repin`)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from debussy.kernel.errors import refused

LOCK_TIMEOUT = 300.0


def locked(folder: Path) -> None:
    try:
        done = subprocess.run(["uv", "lock"], cwd=folder, capture_output=True, text=True, timeout=LOCK_TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise refused("LOCK_FAILED", f"`uv lock` n'a pas pu tourner : {e}") from None
    if done.returncode != 0:
        raise refused("LOCK_FAILED", f"`uv lock` a échoué : {(done.stderr or done.stdout).strip() or 'sans un mot'}")
