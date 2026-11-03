"""bin/sweep: one pass over the open PRs of every release/* branch, run by each tick (ADR 0009 D25 extension). The messages
and the exit codes are the bash script's (bin/sweep.bash, kept for a way back); the work is `Chantiers.sweep`
(service/_work.py), which documents the jobs: the size box, the stalls, the ready ones, the tidy, the Director's feedback."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Mapping, Sequence, TextIO

from guildery.api.cli._chantiers import open_chantiers


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, **kw) -> int:
    out, err = out or sys.stdout, err or sys.stderr
    return open_chantiers(home, environ, out, err, **kw).sweep()
