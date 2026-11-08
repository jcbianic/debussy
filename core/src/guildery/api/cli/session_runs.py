"""bin/lib/session-runs: the runner's reports (ADR 0013 D8), a plain entry: a run's start and end do not pay for typer.

  session-runs started RUN PID              the run's process is up (PID: its runner, the process group leader)
  session-runs ended RUN RC RUNNER_PID      claude exited with RC and what it left running was stopped; sent once
  session-runs cloud-watch RUN              the watcher of a cloud run (detached by agent_cloud.ClaudeCloud): until its end

Called by the runner (`agent_runner` supervisor, `agent_cloud`), never by an agent. The work is
`service/session_runs.SessionRuns` (`started(run, pid)`, `ended(run, rc, runner_pid)`, `cloud_watch(run)`), opened by
`SessionRuns.open(home, environ=…)` unless one is handed in.

Exit: 0 done; 1 the service failed or is not there; 2 invalid arguments.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

USAGE = "usage: session-runs started RUN PID | ended RUN RC RUNNER_PID | cloud-watch RUN"
_ARITY = {"started": 2, "ended": 3, "cloud-watch": 1}


def main(argv: Sequence[str], *, home: Path | str, environ: Optional[Mapping[str, str]] = None, runs: Any = None) -> int:
    args = list(argv)
    verb = args[0] if args else ""
    if verb not in _ARITY or len(args) != 1 + _ARITY[verb] or not args[1]:
        print(USAGE, file=sys.stderr)
        return 2
    run, numbers = args[1], args[2:]
    try:
        ints = [int(n) for n in numbers]
    except ValueError:
        print(f"session-runs {verb}: not a number in {' '.join(numbers)}\n{USAGE}", file=sys.stderr)
        return 2
    if verb != "ended" and any(n <= 0 for n in ints) or verb == "ended" and ints[1] <= 0:
        print(f"session-runs {verb}: a pid is a positive number\n{USAGE}", file=sys.stderr)
        return 2
    if runs is None:
        try:
            from guildery.service.session_runs import SessionRuns
        except ImportError as e:
            print(f"session-runs: service/session_runs.py is not there ({e})", file=sys.stderr)
            return 1
        try:
            runs = SessionRuns.open(Path(home), environ=dict(os.environ if environ is None else environ))
        except Exception as e:   # noqa: BLE001  (a runner's report: one line, never a traceback)
            print(f"session-runs: {e}", file=sys.stderr)
            return 1
    try:
        if verb == "started":
            runs.started(run, ints[0])
        elif verb == "ended":
            runs.ended(run, ints[0], ints[1])
        else:
            runs.cloud_watch(run)
    except Exception as e:   # noqa: BLE001
        print(f"session-runs {verb} {run}: {e}", file=sys.stderr)
        return 1
    return 0
