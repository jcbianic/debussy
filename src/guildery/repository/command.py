"""command: run a program of the machine and say what it answered, the one door the services' real `run` goes through
(openssl, launchctl, lsof, uname, systemctl, gh…).

    r = run(["uname", "-s"])        # r.code, r.out, r.err; r.text is out then err

A command that cannot start (not installed, not executable) is code 127 with an empty answer, one that takes longer than
`timeout` seconds is 124: never an exception, as with a shell.
"""
from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional


@dataclass(frozen=True)
class Answer:
    code: int
    out: str = ""
    err: str = ""

    @property
    def text(self) -> str:
        return self.out + self.err


def run(argv: "list[str]", *, input: Optional[str] = None, timeout: Optional[float] = None, cwd: Optional[str] = None,
        env: Optional[Mapping[str, str]] = None, log: "Path | str | None" = None, capture: bool = True) -> Answer:
    """`argv` run with its stdin closed (or `input`), stdout and stderr captured as text. `log`: both appended to that file
    instead (the answer's text is empty). `capture=False`: they go to the caller's own (the answer holds the code only)."""
    handle = None
    out = err = None
    try:
        if log is not None:
            handle = open(log, "a")
            out, err = handle, subprocess.STDOUT
        elif capture:
            out = err = subprocess.PIPE
        p = subprocess.run(argv, stdout=out, stderr=err, text=True, errors="replace", input=input, timeout=timeout, cwd=cwd,
                           env=None if env is None else dict(env), stdin=None if input is not None else subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return Answer(124)
    except OSError:
        return Answer(127)
    finally:
        if handle:
            handle.close()
    return Answer(p.returncode, p.stdout or "", p.stderr or "")


def race(argvs: "list[dict]", *, log: "Path | str", poll: float = 0.5) -> int:
    """Start every command (each `{"argv", "cwd", "env"}`, its output appended to `log`) and wait for the FIRST to end: the
    others are then stopped, and the exit code is 1 (what a unit of two processes means: either one dying fails the unit)."""
    procs = []
    with open(log, "a") as out:
        try:
            for spec in argvs:
                procs.append(subprocess.Popen(spec["argv"], cwd=spec.get("cwd"), env=dict(spec["env"]) if spec.get("env") else None,
                                              stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT))
            while all(p.poll() is None for p in procs):
                time.sleep(poll)
        finally:
            for p in procs:
                if p.poll() is None:
                    p.terminate()
            for p in procs:
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()
    return 1
