"""local: a harness's CLI run on this machine, once for every adapter that runs one (`ClaudeLocal`, `VibeLocal`).

What a harness does not decide: a run is a supervised process (`_supervise.py`, started by its path) in its own process group, its
files `<logs>/<run>.prompt`, `.jsonl` (the stream), `.err` (stderr) and `.slept` (seconds the machine slept meanwhile) and `.rc` (the exit code, written once, at its end).

  Supervised(logs, work)   the runs an adapter starts, their files in `logs`, their environment the work's (`kernel.work`, ADR 0075), the keys of place a launch carries read at `roots`
    start(launch, exe=, args=, env=)   the run's process, started detached: its pid. `env` makes the harness's environment of the
                                       work's (what it adds, what it strips); the run's token (`DEBUSSY_TOKEN`) is added here
    alive(ref)                         whether the run's process is there (its own child, or a pid a former Debussy started)
    exit_code(run)                     what its `.rc` says, or None: gone with none, the run is lost
    slept(run)                         seconds the machine slept during the run (its `.slept`), or None: not measured
    stop(ref)                          SIGTERM its process group
    file(run, suffix)                  one of the run's files
  skill_set(folders, root, ...)        a folder holding these skills alone, kept under `root` by what it holds

An adapter keeps what is its harness's: the command line the Kit is translated into, when it is ready, how its stream and its
transcript are read."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import NamedTuple

from debussy.kernel.work import Work
from debussy.session._supervise import SUPERVISOR
from debussy.session.places import Roots
from debussy.session.runner import Launch, LaunchError, Ref, at
from debussy.session.stream import Step, Summary
from debussy.session.trace import RunTrace

type LightReader = Callable[[Path], tuple[Summary, tuple[Step, ...], RunTrace]]
type WholeReader = Callable[[Path], RunTrace | None]
type SkillsReader = Callable[[Path], tuple[str, ...]]


class StreamReader(NamedTuple):
    """What a harness's adapter says of a run's stream file: `light` its summary, its steps and its abridged trace (kept while the file
    is unchanged), `whole` its trace in full, read again at each call and never kept (None: no file), `skills` the skills it called, never
    kept either. The adapter reads its own run's file with them, and the Hub reads the file a runner pushed with the same ones
    (`remote.Remote`): one parse, here and there."""

    light: LightReader
    whole: WholeReader
    skills: SkillsReader


def holding(stream: Path, text: str) -> list[str]:
    """The lines of a run's stream that hold `text`, in order (none: no file). What only they can say is parsed from them alone: a stream
    weighs hundreds of kilobytes, and to read it costs a tenth of what to parse it does."""
    wanted = text.encode()
    try:
        with stream.open("rb") as lines:
            return [line.decode(errors="replace") for line in lines if wanted in line]
    except OSError:
        return []


SKIPPED = {"node_modules"}  # and every hidden folder


class Supervised:
    """The runs of one adapter on this machine. `logs`: where their files go; `work`: the environment a run gets, its launcher among it."""

    def __init__(self, logs: Path, work: Work, roots: Roots | None = None):
        self._logs = logs
        self._work = work
        self._roots = roots or {}
        self._procs: dict[str, subprocess.Popen[bytes]] = {}

    def file(self, run: str, suffix: str) -> Path:
        return self._logs / f"{run}.{suffix}"

    def start(self, launch: Launch, *, exe: str, args: list[str], env: Callable[[dict[str, str]], dict[str, str]]) -> int:
        """Start `exe args` for this run, its prompt on stdin, and say its pid. What cannot be written or started is a `LaunchError`."""
        self._logs.mkdir(parents=True, exist_ok=True)
        self.file(launch.run, "rc").unlink(missing_ok=True)
        self.file(launch.run, "slept").unlink(missing_ok=True)
        cfg = {
            "exe": exe,
            "cwd": at(launch.cwd, self._roots),
            "prompt": str(self.file(launch.run, "prompt")),
            "out": str(self.file(launch.run, "jsonl")),
            "err": str(self.file(launch.run, "err")),
            "rc": str(self.file(launch.run, "rc")),
            "slept": str(self.file(launch.run, "slept")),
            "args": args,
        }
        try:
            self.file(launch.run, "prompt").write_text(launch.text(lambda k: at(k, self._roots)))
            proc = subprocess.Popen(
                [sys.executable, str(SUPERVISOR), json.dumps(cfg)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env={
                    **env(self._work.env(os.environ)),  # its launcher written, or nothing starts
                    "DEBUSSY_TOKEN": launch.token,
                },
                start_new_session=True,
                close_fds=True,
            )
        except OSError as e:
            raise LaunchError(str(e)) from e
        self._procs[launch.run] = proc
        return proc.pid

    def alive(self, ref: Ref) -> bool:
        proc = self._procs.get(ref.run)
        return proc.poll() is None if proc is not None else _there(ref.pid)

    def exit_code(self, run: str) -> int | None:
        try:
            return int(self.file(run, "rc").read_text().strip())
        except OSError, ValueError:
            return None

    def slept(self, run: str) -> float | None:
        """Seconds the machine slept during the run, as its supervisor measured them; None: not measured (an earlier supervisor, another platform)."""
        try:
            return float(self.file(run, "slept").read_text().strip())
        except OSError, ValueError:
            return None

    def stop(self, ref: Ref) -> None:
        if ref.pid:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(ref.pid, signal.SIGTERM)


def _there(pid: int | None) -> bool:
    """Whether a process of that pid is there: what is asked of a run this process did not start."""
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def skill_set(folders: Mapping[str, str], root: Path, *, under: str = "", files: Mapping[str, str] | None = None) -> Path:
    """A folder of `root` holding these skills alone, a subfolder each (below `under`), kept by what they hold: a session started later
    finds the same one. `files`: what the harness wants beside them (a manifest), by path; not counted in what names the folder."""
    digest = hashlib.sha256()
    for name, folder in sorted(folders.items()):
        for p in sorted(Path(folder).rglob("*")):
            if p.is_file() and not _hidden(p.relative_to(folder)):
                digest.update(f"{name}/{p.relative_to(folder).as_posix()}".encode() + p.read_bytes())
    target = root / digest.hexdigest()[:16]
    if not target.is_dir():
        building = target.with_suffix(".building")
        shutil.rmtree(building, ignore_errors=True)
        building.mkdir(parents=True)
        for path, text in (files or {}).items():
            (building / path).parent.mkdir(parents=True, exist_ok=True)
            (building / path).write_text(text)
        for name, folder in folders.items():
            shutil.copytree(folder, building / under / name, ignore=shutil.ignore_patterns(*SKIPPED, ".*"))
        building.rename(target)
    return target


def _hidden(rel: Path) -> bool:
    return bool(SKIPPED & set(rel.parts)) or any(x.startswith(".") for x in rel.parts)
