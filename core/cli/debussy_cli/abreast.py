"""abreast: the steps of a `debussy test` that has the machine to itself (run from a checkout, for no instance), several at once.

    Step                  one step: what to run, where, and the steps it comes `after`
    at_once(cores, ram)   how many steps run at once (pure)
    run(steps, env, ...)  run them all: a step starts once those it comes after have passed; the first that fails stops the rest

An instance's `debussy test` does not come here: its heavy steps are jobs of the queue, which shares the machine between its sessions (ADR 0052)."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO

GRACE = 60.0  # what a step asked to end has to put away what it started, an e2e its instances, before it is killed
STEP_BYTES = 3 << 30  # the console's type check, the heaviest: some have to wait on a small machine


@dataclass(frozen=True)
class Step:
    """One step of `debussy test`: what to run, where, and whether it is heavy (a job of the queue, for an instance) or light (run here)."""

    id: str
    argv: tuple[str, ...]
    cwd: Path
    heavy: bool = False
    report: Path | None = None  # a report of named numbers for the measure (ADR 0072); its failure fails nothing
    after: tuple[str, ...] = ()  # the steps whose work it needs, or whose company it cannot bear; one that is not run is waited for by none


@dataclass
class _Running:
    step: Step
    process: subprocess.Popen[bytes]
    out: IO[bytes] | None  # what it writes, when another runs beside it
    began: float


def at_once(cores: int, ram: int) -> int:
    """As many as the memory holds and as there are cores, one always."""
    return max(1, min(cores, ram // STEP_BYTES))


def run(
    steps: Sequence[Step], env: Mapping[str, str], most: int, say: Callable[[str], None], timeout: float | None = None, grace: float = GRACE
) -> str:
    """Run `steps` in `env` alone, `most` at once: why it failed, empty when all passed. What a step writes is said whole when it ends, or as it
    comes when nothing can run beside it. `timeout`: the most seconds a heavy step may last. Whatever ends this ends the steps that run."""
    waiting, running, passed = list(steps), list[_Running](), set[str]()
    known = {x.id for x in steps}
    with _killed_as_interrupted():
        try:
            while waiting or running:
                ready = [x for x in waiting if known.isdisjoint(set(x.after) - passed)]
                for x in ready[: most - len(running)]:
                    waiting.remove(x)
                    say(f"{x.id}…")
                    out = None if not running and 1 in (most, len(ready)) else tempfile.TemporaryFile()  # noqa: SIM115  read, then closed, when the step ends
                    try:
                        process = subprocess.Popen(
                            x.argv,
                            cwd=x.cwd,
                            env=dict(env),
                            stdin=subprocess.DEVNULL,
                            stdout=out,
                            stderr=out and subprocess.STDOUT,
                            process_group=0,
                        )
                    except OSError as e:
                        return f"{x.id}: {e}"
                    running.append(_Running(x, process, out, time.monotonic()))
                time.sleep(0.05)
                for r in list(running):
                    lasted = time.monotonic() - r.began
                    late = timeout is not None and r.step.heavy and lasted > timeout
                    if r.process.poll() is None and not late:
                        continue
                    running.remove(r)
                    if late:
                        _stop([r], grace)
                    _told(r, say)
                    if code := 124 if late else r.process.returncode:
                        say(f"{r.step.id}: failed in {lasted:.0f} s")
                        if not r.step.report:
                            return f"{r.step.id} failed (exit {code})"
                    else:
                        say(f"{r.step.id}: passed in {lasted:.0f} s")
                    passed.add(r.step.id)
        finally:
            _stop(running, grace)
    return ""


def _told(r: _Running, say: Callable[[str], None]) -> None:
    if r.out is not None:
        r.out.seek(0)
        say(f"── {r.step.id}\n{r.out.read().decode(errors='replace').rstrip()}")
        r.out.close()


def _stop(running: Sequence[_Running], grace: float) -> None:
    """End these steps with all they started, each in a group of its own."""
    for r in running:
        _signal(r, signal.SIGTERM)
    end = time.monotonic() + grace
    for r in running:
        with contextlib.suppress(subprocess.TimeoutExpired):
            r.process.wait(max(0.0, end - time.monotonic()))
        _signal(r, signal.SIGKILL)
        r.process.wait()


def _signal(r: _Running, number: int) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):  # gone; or, on macOS, a group of zombies
        os.killpg(r.process.pid, number)


@contextlib.contextmanager
def _killed_as_interrupted() -> Iterator[None]:
    """A SIGTERM or a SIGHUP ends this as Ctrl-C does: the steps, in groups of their own, do not hear them."""

    def interrupt(number: int, frame: object) -> None:
        raise KeyboardInterrupt

    kept = {n: signal.signal(n, interrupt) for n in (signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for n, handler in kept.items():
            signal.signal(n, handler)
