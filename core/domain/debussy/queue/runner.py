"""runner: how a job's command runs, behind `Executor` (the real one here, `fake.FakeExecutor` for tests).

`Local` runs it on this machine: a supervisor (`_supervise.py`, started by its path) in its own process group, which writes
`<jobs>/<job>.out` (the command's output and errors), `<jobs>/<job>.mem` (the peak of the job's tree, MiB, and `stopped_by`) and, once and
last, `<jobs>/<job>.rc` (its return code). Every `every` seconds the supervisor weighs the job's tree: the command's descendants (by parent),
its process group, and every process it has seen (a pid and its start time) even once handed to init, by the sum of their RSS read with `ps`;
past the job's `mem_mib` it SIGKILLs the whole tree (a failed read kills nothing) and writes 137. A process that was never seen and left the
group escapes it: this is a line, not a sandbox; one that left it is stopped with the job once the supervisor has seen it. `stop` sends SIGTERM to
the group; the supervisor, told by it, stops the tree it knows (SIGTERM, `grace` seconds, SIGKILL), and `stop` waits up to `grace` + 2 seconds for the group
to be gone (a zombie of ours is reaped first). Only if it is not (a supervisor dead or stuck) does `stop` SIGKILL the group itself. The job runs in the environment it was asked in (its caller's), else the sweeping process's, as the work's
(`kernel.work`, ADR 0075: no context of the instance, its launcher first on the PATH), plus DEBUSSY_JOB_ID."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from debussy.kernel.work import Work
from debussy.queue.model import JOB_ENV

SUPERVISOR = Path(__file__).with_name("_supervise.py")
NICE = 10  # how much nicer than its caller a job's command runs (CPU priority); the supervisor keeps its own


@dataclass(frozen=True)
class Ending:
    """What a job's supervisor wrote: the command's return code (None while it has not written one), the most its tree weighed in MiB
    (None: never measured, as with a supervisor of before the peak) and `stopped_by`, `memory` when it killed the tree for it."""

    rc: int | None
    peak_mib: int | None
    stopped_by: str


class Executor(Protocol):
    def start(self, job: int, command: str, cwd: str, env: Mapping[str, str] | None, mem_mib: int) -> int:
        """Start the job's command in `env` (None: the executor's own), in its own process group, its tree held to `mem_mib` (0: no limit);
        its pid. OSError: nothing started."""
        ...

    def alive(self, pid: int) -> bool: ...
    def ending(self, job: int) -> Ending:
        """What the job's supervisor wrote so far: its return code (None until it ends), its peak and its cause."""
        ...

    def output(self, job: int, offset: int | None, limit: int | None) -> tuple[bytes, int, int]:
        """A window of the job's output as `(data, start, size)`: from byte `offset` (None: the last `limit` bytes) by at most `limit`
        (None: to the end), `start` the byte it begins at and `size` the file's size when read. No file: `(b"", offset or 0, 0)`."""
        ...

    def stop(self, pid: int) -> bool:
        """Stop the job's whole process group; True when it is gone."""
        ...


class Local:
    def __init__(self, jobs: Path | str, *, work: Work, grace: float = 5.0, every: float = 1.0):
        self._jobs = Path(jobs)
        self._work = work
        self._grace = grace
        self._every = every
        self._procs: dict[int, subprocess.Popen[bytes]] = {}

    def start(self, job: int, command: str, cwd: str, env: Mapping[str, str] | None, mem_mib: int) -> int:
        self._jobs.mkdir(parents=True, exist_ok=True)
        (self._jobs / f"{job}.rc").unlink(missing_ok=True)
        (self._jobs / f"{job}.mem").unlink(missing_ok=True)
        cfg = {
            "command": command,
            "cwd": cwd,
            "out": str(self._jobs / f"{job}.out"),
            "rc": str(self._jobs / f"{job}.rc"),
            "mem": str(self._jobs / f"{job}.mem"),
            "mem_mib": mem_mib,
            "every": self._every,
            "grace": self._grace,
            "nice": NICE,
        }
        proc = subprocess.Popen(
            [sys.executable, str(SUPERVISOR), json.dumps(cfg)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**self._work.env(env if env is not None else os.environ), JOB_ENV: str(job)},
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

    def ending(self, job: int) -> Ending:
        try:
            rc: int | None = int((self._jobs / f"{job}.rc").read_text().strip())
        except OSError, ValueError:
            rc = None
        try:
            mem = json.loads((self._jobs / f"{job}.mem").read_text())
            return Ending(rc, int(mem["peak_mib"]), str(mem["stopped_by"]))
        except OSError, ValueError, KeyError, TypeError:
            return Ending(rc, None, "")  # no `.mem`: a supervisor of before the peak, or one that has not read yet

    def output(self, job: int, offset: int | None, limit: int | None) -> tuple[bytes, int, int]:
        try:
            with open(self._jobs / f"{job}.out", "rb") as f:
                size = os.fstat(f.fileno()).st_size
                start = max(0, size - limit) if offset is None and limit is not None else offset or 0
                f.seek(start)
                return f.read() if limit is None else f.read(limit), start, size
        except OSError:
            return b"", offset or 0, 0

    def stop(self, pid: int) -> bool:
        for sig, within in ((signal.SIGTERM, self._grace + 2.0), (signal.SIGKILL, 2.0)):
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
