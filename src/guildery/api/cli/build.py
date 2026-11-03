"""bin/build: start one builder, a worktree on a release branch and a builder session. The options, the messages and the exit
codes are the bash script's (bin/build.bash, kept for a way back); the work is `Chantiers.build` (service/_build.py).

  bin/build <issue#> <branch> <specialist> [--release release/<id>|auto/<YYYY-MM-DD>[-<n>] [--routine <objective id>]] [spawn opts…]
  bin/build --deps <YYYY-MM> [spawn opts…]
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Mapping, Sequence, TextIO

from guildery.api.cli._chantiers import open_chantiers


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, **kw) -> int:
    out, err = out or sys.stdout, err or sys.stderr
    return open_chantiers(home, environ, out, err, **kw).build(list(argv))
