"""runner: how a job's command runs, behind `Executor` (the real one here, `fake.FakeExecutor` for tests).

`Local` runs it on this machine: a supervisor (`_supervise.py`, started by its path) in its own process group, which writes
`<jobs>/<job>.out` (the command's output and errors) and, once, `<jobs>/<job>.rc` (its return code). A process that leaves the group
escapes it: this is a line, not a sandbox. `stop` sends SIGTERM to the group, then SIGKILL after `grace` seconds if any member is left, and
checks that the group is gone (a zombie of ours is reaped first). The job runs in the environment it was asked in (its caller's), else the sweeping process's, plus DEBUSSY_JOB_ID."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from debussy.queue.model import JOB_ENV

SUPERVISOR = Path(__file__).with_name("_supervise.py")


class Executor(Protocol):
    def start(self, job: int, command: str, cwd: str, env: Mapping[str, str] | None) -> int:
        """Start the job's command in `env` (None: the executor's own), in its own process group; its pid. OSError: nothing started."""
        ...

    def alive(self, pid: int) -> bool: ...
    def exit_code(self, job: int) -> int | None:
        """The command's return code, None while it has not written one."""
        ...

    def output(self, job: int, offset: int) -> tuple[str, int]:
        """The output from byte `offset` on, and the offset to read from next."""
        ...

    def stop(self, pid: int) -> bool:
        """Stop the job's whole process group; True when it is gone."""
        ...


class Local:
    def __init__(self, jobs: Path | str, *, grace: float = 5.0):
        self._jobs = Path(jobs)
        self._grace = grace
        self._procs: dict[int, subprocess.Popen[bytes]] = {}

    def start(self, job: int, command: str, cwd: str, env: Mapping[str, str] | None) -> int:
        self._jobs.mkdir(parents=True, exist_ok=True)
        (self._jobs / f"{job}.rc").unlink(missing_ok=True)
        cfg = {"command": command, "cwd": cwd, "out": str(self._jobs / f"{job}.out"), "rc": str(self._jobs / f"{job}.rc")}
        proc = subprocess.Popen(
            [sys.executable, str(SUPERVISOR), json.dumps(cfg)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**(env if env is not None else os.environ), JOB_ENV: str(job)},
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

    def stop(self, pid: int) -> bool:
        for sig, within in ((signal.SIGTERM, self._grace), (signal.SIGKILL, 2.0)):
            try:
                os.killpg(pid, sig)
            except ProcessLookupError:
                return True
            except PermissionError:
                pass
            if self._gone(pid, within):
                return True
        return False

    def _gone(self, pgid: int, within: float) -> bool:
        deadline = time.monotonic() + within
        while True:
            if (proc := self._procs.get(pgid)) is not None:
                proc.poll()  # reaps the supervisor, which the group would otherwise keep as a zombie
            try:
                os.killpg(pgid, 0)
            except ProcessLookupError:
                return True
            except PermissionError:
                pass
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.02)
