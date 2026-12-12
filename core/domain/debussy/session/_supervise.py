"""_supervise: the small process that runs one harness's CLI (`claude -p`, `vibe -p`) and writes its exit code, once, when it ends.

`local.py` starts it by its path (`SUPERVISOR`: `python _supervise.py <config json>`), in its own process group, so it imports nothing of
Debussy: a run's start pays for the standard library only. A run whose supervisor is gone and whose `.rc` is missing is a lost one."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

SUPERVISOR = Path(__file__)


def _clocks() -> tuple[Callable[[], float], Callable[[], float]] | None:
    """(the clock that runs through sleep, the one that stops in it), or None where the platform gives no pair."""
    if sys.platform == "darwin" and hasattr(time, "CLOCK_UPTIME_RAW"):
        return (lambda: time.clock_gettime(time.CLOCK_MONOTONIC), lambda: time.clock_gettime(time.CLOCK_UPTIME_RAW))
    if sys.platform.startswith("linux") and hasattr(time, "CLOCK_BOOTTIME"):
        return (lambda: time.clock_gettime(time.CLOCK_BOOTTIME), lambda: time.clock_gettime(time.CLOCK_MONOTONIC))
    return None


def supervise(cfg: dict[str, Any], clocks: tuple[Callable[[], float], Callable[[], float]] | None = None) -> int:
    """Run the CLI with the prompt on stdin, its stream and its errors into their files, then write how long the machine slept meanwhile
    (`slept`, seconds, where the platform measures it) and its exit code (127: no such CLI), in that order."""
    pair = clocks or _clocks()
    t0 = (pair[0](), pair[1]()) if pair else None
    with open(cfg["prompt"], "rb") as stdin, open(cfg["out"], "wb") as out, open(cfg["err"], "wb") as err:
        try:
            rc = subprocess.run([cfg["exe"], *cfg["args"]], stdin=stdin, stdout=out, stderr=err, cwd=cfg["cwd"] or None).returncode
        except OSError as e:
            err.write(str(e).encode())
            rc = 127
    if pair and t0 and cfg.get("slept"):
        Path(cfg["slept"]).write_text(str(max(0.0, (pair[0]() - t0[0]) - (pair[1]() - t0[1]))))
    tmp = Path(cfg["rc"] + ".tmp")
    tmp.write_text(str(rc))
    tmp.replace(cfg["rc"])
    return rc


if __name__ == "__main__":
    sys.exit(supervise(json.loads(sys.argv[1])))
