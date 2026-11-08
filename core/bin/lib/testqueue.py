"""The machine's test queue: one bin/test run at a time, whatever worktree it starts from.

Each run of bin/lib/suite.py already spreads its units over every core, so several runs at once (an agent's in its
worktree, a landing's fast gate, the background full suite) only slow each other down (load 136 on a 12-core Mac).
A run takes the queue's flock before its units start and keeps it until it ends; the kernel releases it if the run dies.

Priority (GUILDERY_TEST_PRIORITY): `land` (bin/land's gate, which holds runtime/land.lock while it waits) goes before
`full` (the background suite after a landing), which goes before `normal` (any other run). A run does not take the
lock while a better-placed one is waiting; among equals, whoever the kernel wakes first. A lower class can starve
under a steady stream of higher ones: acceptable, they are short.

GUILDERY_TEST_QUEUE=off: no queue (the tests' own nested bin/test runs: they already run inside a slot).
GUILDERY_TEST_QUEUE_DIR: where the lock lives (default ~/.cache/guildery-test/queue, shared by every worktree).
"""
import fcntl
import os
import sys
import time
from pathlib import Path

PRIORITIES = {"land": 0, "full": 1, "normal": 2}


def queue_dir() -> Path:
    return Path(os.environ.get("GUILDERY_TEST_QUEUE_DIR") or Path.home() / ".cache/guildery-test/queue")


def priority_of(env=os.environ) -> int:
    return PRIORITIES.get(env.get("GUILDERY_TEST_PRIORITY", "normal"), PRIORITIES["normal"])


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _ahead(waiting: Path, prio: int, me: int) -> int:
    """The live waiters with a better priority than `prio` (a dead one's marker is removed)."""
    n = 0
    for f in waiting.glob("*-*"):
        p, _, pid = f.name.partition("-")
        if not (p.isdigit() and pid.isdigit()) or int(pid) == me:
            continue
        if not _alive(int(pid)):
            f.unlink(missing_ok=True)
        elif int(p) < prio:
            n += 1
    return n


class Slot:
    """Holds the queue's lock until `release()` (or the process's end)."""

    def __init__(self, fd):
        self.fd = fd

    def release(self):
        if self.fd is not None:
            self.fd.close()
            self.fd = None


def acquire(prio: int, poll: float = 0.5, say=lambda m: print(m, file=sys.stderr, flush=True)) -> "Slot | None":
    """Wait for the machine's one slot; None when the queue is off."""
    if os.environ.get("GUILDERY_TEST_QUEUE") == "off":
        return None
    d = queue_dir()
    waiting = d / "waiting"
    waiting.mkdir(parents=True, exist_ok=True)
    marker = waiting / f"{prio}-{os.getpid()}"
    marker.touch()
    fd = open(d / "run.lock", "a")
    t0, last = time.monotonic(), -1e9
    try:
        while True:
            if not _ahead(waiting, prio, os.getpid()):
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    pass
            now = time.monotonic()
            if now - last >= 30:
                say(f"bin/test: waiting for the test queue ({now - t0:.0f} s)")
                last = now
            time.sleep(poll)
    except BaseException:
        fd.close()
        raise
    finally:
        marker.unlink(missing_ok=True)
    waited = time.monotonic() - t0
    if waited >= 1:
        say(f"bin/test: test queue slot taken after {waited:.0f} s")
    return Slot(fd)
