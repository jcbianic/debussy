"""_wait: what `debussy start` becomes while everything is up and nothing is asked: a process of the standard library alone, which waits
on the services it started. The start that only waited kept every brick it imported to start (~70 MB); the waiter holds ~13 MB.

`Stack.wait` hands the waiting over (`become`: an `exec`, so the same pid, which `debussy.pid` and `debussy stop` know, the same terminal,
the services still its children) with the hand-over, a JSON object: `version` (`HAND_OVER`), `pids` (each service's name and pid, the
leader of its own process group), `watch` (the files whose change asks for the full start: a restart, an update, a publication) and
`seen` (where they stood when it found nothing to do, `look`), `site` (where the services run, for the start that adopts them),
`pidfile`, `said` (what to say once everything is stopped: `""` for a stop asked, a service's name for that service ended), `every`
(seconds between two looks).

The waiter stops everything itself, as the start would (`down`, the pid file removed, `said`), on a stop (Ctrl-C, `debussy stop`, a
closed terminal: exit 0) or on a service that ended (exit 1). On a change of a watched file it runs the same `debussy start` again in
this process (`back`), the hand-over in its environment (`ADOPT`, which `adopted` takes out): that start adopts the services and acts.
The stops are blocked across each exec, both ways, and unblocked where they are handled: one asked meanwhile waits, never lost, never fatal.

    become(cfg)       the start's side: this process becomes the waiter
    adopted()         the start's side: the hand-over the waiter woke it with, or None for a start of its own
    let_go(cfg)       the start's side: a hand-over of another version, which it cannot take: what it names stopped, said, 1
    look(paths)       where each file stands, by `stat` alone
    Child(pid)        a service known by its pid alone, polled as a `Popen`
    down(procs)       every service stopped: SIGTERM to its group, SIGKILL after a grace; what `Stack.down` does too
    main(cfg)         the waiter

Started by its path, `python -I -S _wait.py <hand-over>`: it imports nothing of Debussy, nor `typing` at run time."""

from __future__ import annotations

import contextlib
import json
import os
import signal
import stat
import sys
import time

TYPE_CHECKING = False  # typing is not imported at run time: its weight is part of what this process exists to shed
if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Sequence
    from typing import Any, Protocol

    class Polled(Protocol):
        pid: int

        def poll(self) -> int | None: ...


ADOPT = "DEBUSSY_START_ADOPT"  # the hand-over, in the environment of the start the waiter runs again
STOPS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)  # what stops `debussy start`; blocked across each exec
HAND_OVER = 1  # the hand-over's version: the packages may change under a running start (an update that failed after its sync, a pull)


class Stopped(Exception):
    """A stop asked of the waiter: raised by its handler, so that a sleep does not delay it."""


def become(cfg: dict[str, Any], *, run: Callable[[str, list[str]], object] = os.execv) -> None:
    """This process becomes the waiter: the same pid and children, none of the modules it imported. The stops stay blocked until the
    waiter's handlers are set."""
    cfg = {**cfg, "version": HAND_OVER, "exe": sys.executable, "argv": list(sys.orig_argv)}
    sys.stdout.flush()
    sys.stderr.flush()
    signal.pthread_sigmask(signal.SIG_BLOCK, STOPS)
    run(sys.executable, [sys.executable, "-I", "-S", os.path.abspath(__file__), json.dumps(cfg)])


def adopted() -> dict[str, Any] | None:
    """The hand-over the waiter woke this start with, taken out of the environment so that nothing it starts inherits it; None for a
    start of its own."""
    raw = os.environ.pop(ADOPT, None)
    return json.loads(raw) if raw else None


def let_go(cfg: dict[str, Any], said: str) -> int:
    """A hand-over of another version (`HAND_OVER`), which this start cannot take: the services it names stopped as far as it can be read,
    the pid file removed, `said`; 1. Never a crash that would leave them running with nobody to stop them."""
    children: dict[str, Child] = {}
    with contextlib.suppress(AttributeError, TypeError, ValueError):
        children = {str(name): Child(int(pid)) for name, pid in cfg["pids"].items()}
    return _end(cfg, children, said, 1)


def look(paths: Sequence[str]) -> list[list[int] | None]:
    """Where each file stands, by `stat` alone: its inode, time and size; None while it is not a file. The waiter wakes when this moves,
    not while a file is there: a request the start could not take does not wake it again and again."""
    seen: list[list[int] | None] = []
    for p in paths:
        try:
            st = os.stat(p)
        except OSError:
            seen.append(None)
            continue
        seen.append([st.st_ino, st.st_mtime_ns, st.st_size] if stat.S_ISREG(st.st_mode) else None)
    return seen


class Child:
    """A service of this process known by its pid alone (an exec keeps the pid and the children), polled as a `Popen` would be."""

    def __init__(self, pid: int) -> None:
        self.pid: int = pid
        self.returncode: int | None = None

    def poll(self) -> int | None:
        if self.returncode is None:
            try:
                done, status = os.waitpid(self.pid, os.WNOHANG)
            except ChildProcessError:  # not a child of this process any more: it is gone
                done, status = self.pid, 0
            if done:
                self.returncode = os.waitstatus_to_exitcode(status)
        return self.returncode


def down(
    procs: Collection[Polled],
    *,
    kill: Callable[[int, int], None] = os.killpg,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    grace: float = 5.0,
) -> None:
    """Stop every service: SIGTERM to its process group, SIGKILL for what is still there after `grace` seconds."""
    for p in procs:
        _signal(kill, p.pid, signal.SIGTERM)
    deadline = clock() + grace
    for p in procs:
        while p.poll() is None and clock() < deadline:
            sleep(0.1)
        if p.poll() is None:
            _signal(kill, p.pid, signal.SIGKILL)


def _signal(kill: Callable[[int, int], None], pid: int, sig: int) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        kill(pid, sig)


def main(cfg: dict[str, Any], *, run: Callable[[str, list[str]], object] = os.execv, sleep: Callable[[float], None] = time.sleep) -> int:
    """Wait until a stop, a service that ended (both done here: the exit code) or a watched file that moved (`back`: never returns)."""

    def stop(signum: int, frame: object) -> None:
        signal.pthread_sigmask(signal.SIG_BLOCK, STOPS)  # one stop is enough: a second one does not cut it short
        raise Stopped

    children = {name: Child(pid) for name, pid in cfg["pids"].items()}
    try:
        for n in STOPS:
            signal.signal(n, stop)
        signal.pthread_sigmask(signal.SIG_UNBLOCK, STOPS)  # a stop asked during the exec is taken now
        while True:
            for name, child in children.items():
                if child.poll() is not None:
                    return _end(cfg, children, cfg["said"][name], 1)
            if look(cfg["watch"]) != cfg["seen"]:
                signal.pthread_sigmask(signal.SIG_BLOCK, STOPS)  # until the start that adopts the services waits on them
                os.environ[ADOPT] = json.dumps(cfg)
                try:
                    run(cfg["exe"], cfg["argv"])
                except OSError as e:
                    return _end(cfg, children, f"START: debussy start could not run again ({e}); everything is stopped", 1)
            sleep(cfg["every"])
    except Stopped:
        return _end(cfg, children, cfg["said"][""], 0)


def _end(cfg: dict[str, Any], children: dict[str, Child], said: str, code: int) -> int:
    """Everything stopped, as the start stops it: the services, then the pid file; said on stdout, or stderr when it failed."""
    signal.pthread_sigmask(signal.SIG_BLOCK, STOPS)  # a Ctrl-C does not cut the stop short
    down(children.values())
    with contextlib.suppress(FileNotFoundError, KeyError, TypeError):
        os.unlink(cfg["pidfile"])
    print(said, file=sys.stderr if code else sys.stdout, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main(json.loads(sys.argv[1])))
