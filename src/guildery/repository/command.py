"""command: run a program of the machine and say what it answered, the one door the services' real `run` goes through
(openssl, launchctl, lsof, uname, systemctl, gh…).

    r = run(["uname", "-s"])        # r.code, r.out, r.err; r.text is out then err

A command that cannot start (not installed, not executable) is code 127 with an empty answer, one that takes longer than
`timeout` seconds is 124: never an exception, as with a shell.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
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
        env: Optional[Mapping[str, str]] = None) -> Answer:
    """`argv` run with its stdin closed (or `input`), stdout and stderr captured as text."""
    try:
        p = subprocess.run(argv, capture_output=True, text=True, errors="replace", input=input, timeout=timeout, cwd=cwd,
                           env=None if env is None else dict(env), stdin=None if input is not None else subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return Answer(124)
    except OSError:
        return Answer(127)
    return Answer(p.returncode, p.stdout or "", p.stderr or "")
