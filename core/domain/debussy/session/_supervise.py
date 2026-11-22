"""_supervise: the small process that runs one harness's CLI (`claude -p`, `vibe -p`) and writes its exit code, once, when it ends.

An adapter starts it by its path (`SUPERVISOR`: `python _supervise.py <config json>`), in its own process group, so it imports nothing of
Debussy: a run's start pays for the standard library only. A run whose supervisor is gone and whose `.rc` is missing is a lost one.
`alive(pid)`: whether a process of that pid is there, which an adapter asks of a run it did not start."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SUPERVISOR = Path(__file__)


def alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def supervise(cfg: dict[str, Any]) -> int:
    """Run the CLI with the prompt on stdin, its stream and its errors into their files, then write its exit code (127: no such CLI)."""
    with open(cfg["prompt"], "rb") as stdin, open(cfg["out"], "wb") as out, open(cfg["err"], "wb") as err:
        try:
            rc = subprocess.run([cfg["exe"], *cfg["args"]], stdin=stdin, stdout=out, stderr=err, cwd=cfg["cwd"] or None).returncode
        except OSError as e:
            err.write(str(e).encode())
            rc = 127
    tmp = Path(cfg["rc"] + ".tmp")
    tmp.write_text(str(rc))
    tmp.replace(cfg["rc"])
    return rc


if __name__ == "__main__":
    sys.exit(supervise(json.loads(sys.argv[1])))
