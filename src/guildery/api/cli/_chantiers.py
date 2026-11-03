"""The shared start of bin/pr-review, bin/sweep and bin/build: the service on the real adapters, and the way a command of the
Guildery (a spawn, the grill gate) is run with the caller's own stdout and stderr."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Mapping, TextIO

from guildery.repository.settings import Settings
from guildery.service.pull_requests import PullRequests


def open_chantiers(home: Path | str, environ: Mapping[str, str] | None, out: TextIO, err: TextIO, pull_requests: PullRequests | None = None, call=None):
    env = dict(os.environ if environ is None else environ)

    def run_inherited(argv: list) -> int:
        out.flush()
        err.flush()
        return subprocess.run(argv, env=env).returncode

    prs = pull_requests or PullRequests.open(home, env)
    return prs.chantiers(Settings.load(Path(home), env), call=call or run_inherited,
                         out=lambda text: out.write(text + "\n"), err=lambda text: err.write(text + "\n"))
