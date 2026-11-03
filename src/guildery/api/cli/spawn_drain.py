"""bin/spawn-drain: start the oldest chantier waiting in runtime/spawn-queue/, at most one (the queue: guildery.conf
SPAWN_GAP_S, `bin/guildery spawn`). bin/tick runs it at the start of each pass, after the PAUSE and quota checks, and from
its « skip: previous tick still running » branch. The rules are `Control.drain` (service/_spawn_queue.py); the bash
script is kept as bin/spawn-drain.bash.

  spawn-drain            start the oldest entry if it may, else leave it
  spawn-drain --dry-run  what it would do, nothing written, no lock, no gh nor quota fetch: a `spawn-queue: <guard>` line,
                         then the acts and log lines indented (bin/tick --dry-run's format; the tick prints it as its step 4)

Exit 0 whatever the entry's fate.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Mapping, Sequence, TextIO

from guildery.service.sessions import Sessions


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, sessions: Sessions | None = None, usage_rc=None, spawn=None) -> int:
    out, err = out or sys.stdout, err or sys.stderr
    dry = False
    for a in argv:
        if a != "--dry-run":
            err.write("usage: spawn-drain [--dry-run]\n")
            return 2
        dry = True
    env = dict(os.environ if environ is None else environ)
    code_root = Path(home)
    svc = sessions or Sessions.for_tree(code_root, env, warn=lambda text: print(text, file=err))

    def check() -> int:
        # In a dry run on the cache alone: no credentials file, so no fetch.
        e = {**env, "CLAUDE_CREDENTIALS": "/nonexistent/spawn-drain-dry-run"} if dry else env
        return subprocess.run([str(code_root / "bin/usage"), "check"], env=e, stdin=subprocess.DEVNULL).returncode

    def start(argv: list) -> "tuple[int, str]":
        p = subprocess.run([str(code_root / "bin/guildery"), "spawn", *argv], env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        return p.returncode, p.stdout

    svc.control.drain(dry=dry, usage_rc=usage_rc or check, spawn=spawn or start, say=lambda line: out.write(line + "\n"))
    return 0
