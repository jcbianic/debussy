"""bin/compact: turn the event log (bin/observe) into reviews the Guildery learns from. The messages and the exit codes are the bash
script's (bin/compact.bash, kept for a way back); the work is `Control.compact` (service/_compact.py), which documents the passes.

  compact daily  [YYYY-MM-DD]       that day (default today, Paris)       -> memory/log/daily/<day>.md
  compact weekly [YYYY-MM-DD]       the 7 days ending there               -> memory/log/weekly/<day>.md + memory/log/proposals/<day>.json
  compact production [YYYY-MM-DD]   the production analyst, 7 days ending there -> memory/log/production/<day>-p<n>.md + proposals

Timers: daily 23:40 Paris, weekly Thursday 23:55, production every night at 00:30 (its cadence: operating/production.json).
stdout: the session id, or « skipped: <why> » (exit 0: a skipped pass is not a failed unit).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Mapping, Sequence, TextIO

from guildery.service.sessions import Sessions

USAGE = "usage: compact daily|weekly|production [YYYY-MM-DD]"


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, sessions: Sessions | None = None, run=None, stdout=None, spawn=None) -> int:
    out, err = out or sys.stdout, err or sys.stderr
    if not argv or not argv[0]:
        err.write(USAGE + "\n")
        return 1
    env = dict(os.environ if environ is None else environ)
    code_root = Path(home)
    svc = sessions or Sessions.for_tree(code_root, env, warn=lambda text: print(text, file=err))

    def _run(argv: list) -> "tuple[int, str]":
        try:
            p = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
        except OSError as e:
            return 127, str(e)
        return p.returncode, p.stdout + p.stderr

    def _stdout(argv: list) -> "tuple[int, str]":
        try:
            p = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
        except OSError as e:
            return 127, ""
        return p.returncode, p.stdout

    def _spawn(args: list) -> "tuple[int, str]":
        p = subprocess.run([str(code_root / "bin/guildery"), *args], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           text=True, errors="replace")   # stderr is the caller's
        return p.returncode, p.stdout

    return svc.control.compact(argv[0], argv[1] if len(argv) > 1 else "", run=run or _run, stdout=stdout or _stdout,
                               spawn=spawn or _spawn, out=lambda text: out.write(text + "\n"), err=lambda text: err.write(text + "\n"))
