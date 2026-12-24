"""process: whether a group of processes still runs, for what stops one (a job of the queue, a server of a worksite).

A member that is a zombie runs nothing: it holds no port and no file, and waits only to be reaped. One whose parent died before it is
the machine's init's to reap, which may take a second (a sandbox's init) or never come (a container's shell as its first process):
counted as running, it made every stop wait that long, then kill a group already ended."""

from __future__ import annotations

import os
from pathlib import Path

PROC = Path("/proc")


def runs(pgid: int, proc: Path = PROC) -> bool:
    """Whether a process of the group `pgid` still runs: the group is there and, where `proc` lists the processes (Linux), one of its
    members is no zombie, its leader asked first. Elsewhere, unreadable, or showing none of the group (another namespace's), its being there
    is all that is known."""
    if not _there(pgid):
        return False
    if _state_in(proc / str(pgid) / "stat", pgid) not in ("", "Z", "X"):
        return True  # what lives is asked about often: a file, not one for each process of the machine
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return True
    states = [state for p in pids if (state := _state_in(proc / p / "stat", pgid))]
    if states:
        return any(s not in ("Z", "X") for s in states)
    return _there(pgid)  # none listed: another namespace's, or its last zombie reaped while `proc` was read, the group gone with it


def _there(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def _state_in(stat: Path, pgid: int) -> str:
    """The state of the process `stat` describes (`pid (comm) state ppid pgrp …`, the command's name may hold anything) when it is a member
    of `pgid`, else empty."""
    try:
        state, _ppid, pgrp = stat.read_text().rpartition(")")[2].split()[:3]
        return state if int(pgrp) == pgid else ""
    except OSError, ValueError:
        return ""  # gone meanwhile, or no line of a process
