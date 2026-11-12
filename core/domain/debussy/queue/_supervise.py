"""_supervise: the small process that runs one job's command and writes its return code, once, when it ends.

`Local` starts it by its path (`python _supervise.py <config json>`), in its own process group, so it imports nothing of Debussy: a job's
start pays for the standard library only. A job whose supervisor is gone and whose `.rc` is missing is a lost one."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any


def supervise(cfg: dict[str, Any]) -> int:
    """Run the command with its output and its errors into one file, then write its return code (127: no such command)."""
    with open(cfg["out"], "wb") as out:
        try:
            rc = subprocess.run(
                shlex.split(cfg["command"]), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, cwd=cfg["cwd"] or None
            ).returncode
        except OSError as e:
            out.write(f"{e}\n".encode())
            rc = 127
    tmp = Path(cfg["rc"] + ".tmp")
    tmp.write_text(str(rc))
    tmp.replace(cfg["rc"])
    return rc


if __name__ == "__main__":
    sys.exit(supervise(json.loads(sys.argv[1])))
