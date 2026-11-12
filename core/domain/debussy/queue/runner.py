"""runner: how a job's command runs, behind `Executor` (the real one here, `fake.FakeExecutor` for tests).

`Local` runs it on this machine: a supervisor (`_supervise.py`, started by its path) in its own process group, which writes
`<jobs>/<job>.out` (the command's output and errors) and, once, `<jobs>/<job>.rc` (its return code). A process that leaves the group
escapes it: this is a line, not a sandbox. The job runs in the environment of the process that sweeps, plus DEBUSSY_JOB_ID."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Protocol

SUPERVISOR = Path(__file__).with_name("_supervise.py")


class Executor(Protocol):
    def start(self, job: int, command: str, cwd: str) -> int:
        """Start the job's command, in its own process group; its pid. OSError: nothing started."""
        ...

    def alive(self, pid: int) -> bool: ...
    def exit_code(self, job: int) -> int | None:
        """The command's return code, None while it has not written one."""
        ...

    def output(self, job: int, offset: int) -> tuple[str, int]:
        """The output from byte `offset` on, and the offset to read from next."""
        ...


class Local:
    def __init__(self, jobs: Path | str):
        self._jobs = Path(jobs)
        self._procs: dict[int, subprocess.Popen[bytes]] = {}

    def start(self, job: int, command: str, cwd: str) -> int:
        self._jobs.mkdir(parents=True, exist_ok=True)
        (self._jobs / f"{job}.rc").unlink(missing_ok=True)
        cfg = {"command": command, "cwd": cwd, "out": str(self._jobs / f"{job}.out"), "rc": str(self._jobs / f"{job}.rc")}
        proc = subprocess.Popen(
            [sys.executable, str(SUPERVISOR), json.dumps(cfg)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "DEBUSSY_JOB_ID": str(job)},
            start_new_session=True,
            close_fds=True,
        )
        self._procs[proc.pid] = proc
        return proc.pid

    def alive(self, pid: int) -> bool:
        if (proc := self._procs.get(pid)) is not None:
            return proc.poll() is None
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    def exit_code(self, job: int) -> int | None:
        try:
            return int((self._jobs / f"{job}.rc").read_text().strip())
        except OSError, ValueError:
            return None

    def output(self, job: int, offset: int) -> tuple[str, int]:
        try:
            with open(self._jobs / f"{job}.out", "rb") as f:
                f.seek(offset)
                data = f.read()
        except OSError:
            return "", offset
        return data.decode(errors="replace"), offset + len(data)
