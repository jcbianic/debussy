"""_supervise: the small process that runs one harness's CLI (`claude -p`, `vibe -p`) and writes its exit code, once, when it ends.

`local.py` starts it by its path (`SUPERVISOR`: `python _supervise.py <config json>`), in its own process group, so it imports nothing of
Debussy: a run's start pays for the standard library only. A run whose supervisor is gone and whose `.rc` is missing is a lost one.

It lives as long as its run and waits on one child, so it imports no more than that takes: no subprocess (a fork and an exec, what
subprocess does in C, the supervisor having no thread), no pathlib, no typing (its annotations, never evaluated, are the checker's)."""

import json
import os
import signal
import sys
import time

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

SUPERVISOR = __file__


def _clocks() -> tuple[Callable[[], float], Callable[[], float]] | None:
    """(the clock that runs through sleep, the one that stops in it), or None where the platform gives no pair."""
    if sys.platform == "darwin" and hasattr(time, "CLOCK_UPTIME_RAW"):
        return (lambda: time.clock_gettime(time.CLOCK_MONOTONIC), lambda: time.clock_gettime(time.CLOCK_UPTIME_RAW))
    if sys.platform.startswith("linux") and hasattr(time, "CLOCK_BOOTTIME"):
        return (lambda: time.clock_gettime(time.CLOCK_BOOTTIME), lambda: time.clock_gettime(time.CLOCK_MONOTONIC))
    return None


def _run(exe: str, args: list[str], cwd: str, files: tuple[int, int, int]) -> int:
    """The exit code of `exe args`, run in `cwd` with `files` as its stdin, stdout and stderr; 127 when it cannot start, the reason
    written to its stderr. The child gets back the default of the signals Python ignores (SIGPIPE, SIGXFSZ), as subprocess gives it."""
    pid = os.fork()
    if pid == 0:
        try:
            for fd, f in enumerate(files):
                os.dup2(f, fd)
            if cwd:
                os.chdir(cwd)
            signal.signal(signal.SIGPIPE, signal.SIG_DFL)
            signal.signal(signal.SIGXFSZ, signal.SIG_DFL)
            os.execvp(exe, [exe, *args])
        except OSError as e:
            os.write(2, f"{e.strerror}: {e.filename or exe!r}".encode())
        os._exit(127)
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])


def supervise(cfg: dict[str, Any], clocks: tuple[Callable[[], float], Callable[[], float]] | None = None) -> int:
    """Run the CLI with the prompt on stdin, its stream and its errors into their files, then write how long the machine slept meanwhile
    (`slept`, seconds, where the platform measures it) and its exit code (127: no such CLI), in that order."""
    pair = clocks or _clocks()
    t0 = (pair[0](), pair[1]()) if pair else None
    with open(cfg["prompt"], "rb") as stdin, open(cfg["out"], "wb") as out, open(cfg["err"], "wb") as err:
        rc = _run(cfg["exe"], cfg["args"], cfg["cwd"], (stdin.fileno(), out.fileno(), err.fileno()))
    if pair and t0 and cfg.get("slept"):
        with open(cfg["slept"], "w") as f:
            f.write(str(max(0.0, (pair[0]() - t0[0]) - (pair[1]() - t0[1]))))
    with open(cfg["rc"] + ".tmp", "w") as f:
        f.write(str(rc))
    os.replace(cfg["rc"] + ".tmp", cfg["rc"])
    return rc


if __name__ == "__main__":
    sys.exit(supervise(json.loads(sys.argv[1])))
