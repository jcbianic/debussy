"""runner: how a session's run is started on Claude Code, and read back.

The port (`AgentRunner`, four verbs) and its adapter `ClaudeLocal`: `claude -p --output-format stream-json --verbose`, started
detached. The test double is `fake.FakeAgent`: two adapters, a real seam.

  launch(l)          a new Claude session (`--session-id <launch.session>`), in its own process group
  send(session, l)   a new run of an existing session (`--resume <session>`)
  observe(ref, n)    where the run stands: alive, exit code, what it cost and said so far, its last `n` steps, and once it has
                     ended, the transcript of its session (the one `ref` carries, when the ledger knows it already)
  kill(ref)          SIGTERM the run's process group

What the adapter hides: the run's files (<logs>/<run>.prompt, .jsonl for the stream, .err for stderr, .rc for the exit code) and a
small supervisor (`_supervise.py`, started by its path) that waits for claude and writes `<run>.rc` once, so a run whose process is
gone and whose `.rc` is missing is a lost one. A launched process runs in the work's environment (`kernel.work`, ADR 0075: no context of the
instance, its launcher first on the PATH), with DEBUSSY_SESSION_ID and DEBUSSY_RUN_ID.
The stream is read by `stream.parse_stream` (the same parse the fake's runs go through), again only when it has changed (its size or its time), so a run that ended is parsed once, and Claude Code's
transcript is looked for only once the run has ended, and not again once the ledger keeps it (`Ref.transcript`).
"""

from __future__ import annotations

import contextlib
import functools
import json
import os
import signal
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from debussy.kernel.work import Work
from debussy.session.stream import Step, Summary, parse_stream
from debussy.session.trace import RunTrace

SUPERVISOR = Path(__file__).with_name("_supervise.py")


@dataclass(frozen=True)
class Launch:
    """One run. `session`: the ledger's session uuid (`--session-id` of a new Claude session); `run`: the run's id, which names
    its files. `prompt`: what the run is told (the batch of pending messages)."""

    session: str
    run: str
    prompt: str
    cwd: str
    model: str
    effort: str = ""
    args: tuple[str, ...] = ()  # what the session's starter adds to each run's command line, as it gave it


@dataclass(frozen=True)
class Ref:
    """A run already started: its id, the pid of its supervisor (a process group leader), the session it belongs to, and where Claude
    Code keeps that session's transcript, once the ledger knows it."""

    run: str
    pid: int | None = None
    session: str = ""
    transcript: str | None = None


@dataclass(frozen=True)
class Events:
    alive: bool
    exit_code: int | None = None  # None: the run has not ended, or left no exit code
    summary: Summary = field(default_factory=Summary)
    steps: tuple[Step, ...] = ()
    transcript: str | None = None
    trace: RunTrace = field(default_factory=RunTrace)


class LaunchError(Exception):
    """A launch that started nothing: `why` is the one line that says so."""

    def __init__(self, why: str):
        super().__init__(why)
        self.why = why


class AgentRunner(Protocol):
    def launch(self, launch: Launch) -> Ref: ...
    def send(self, session: str, launch: Launch) -> Ref: ...
    def observe(self, ref: Ref, steps: int = 0) -> Events: ...
    def kill(self, ref: Ref) -> None: ...


class ClaudeLocal:
    """`claude -p` runs on this machine. `logs`: where the run's files go; `claude`: the executable; `claude_dir`: Claude Code's own
    folder, the instance's (its login, its transcripts): the runs get it as CLAUDE_CONFIG_DIR, made if missing; `work`: the environment
    a run gets, its launcher among it."""

    def __init__(
        self,
        logs: Path | str,
        *,
        work: Work,
        claude: str = "claude",
        claude_dir: Path | str,
        permission_mode: str = "bypassPermissions",
    ):
        self._logs = Path(logs)
        self._work = work
        self._claude = claude
        self._claude_dir = Path(claude_dir)
        self._permission_mode = permission_mode
        self._procs: dict[str, subprocess.Popen[bytes]] = {}

    def launch(self, launch: Launch) -> Ref:
        return self._run(launch, ["--session-id", launch.session])

    def send(self, session: str, launch: Launch) -> Ref:
        return self._run(launch, ["--resume", session])

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        proc = self._procs.get(ref.run)
        alive = proc.poll() is None if proc is not None else _alive(ref.pid)
        summary, all_steps, trace = read_stream(self._logs / f"{ref.run}.jsonl")
        return Events(
            alive=alive,
            exit_code=self._exit_code(ref.run),
            summary=summary,
            steps=all_steps[-steps:] if steps else (),
            transcript=None if alive else ref.transcript or self._transcript(ref.session),
            trace=trace,
        )

    def kill(self, ref: Ref) -> None:
        if ref.pid:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(ref.pid, signal.SIGTERM)

    # --------------------------------------------------------------- internal

    def _run(self, launch: Launch, which: list[str]) -> Ref:
        self._logs.mkdir(parents=True, exist_ok=True)
        (self._logs / f"{launch.run}.rc").unlink(missing_ok=True)
        prompt = self._logs / f"{launch.run}.prompt"
        prompt.write_text(launch.prompt)
        args = [
            "-p",
            "--output-format",
            "stream-json",
            "--verbose",
            "--model",
            launch.model,
            "--permission-mode",
            self._permission_mode,
            *(["--effort", launch.effort] if launch.effort else []),
            *launch.args,
            *which,
        ]
        cfg: dict[str, Any] = {
            "claude": self._claude,
            "cwd": launch.cwd,
            "prompt": str(prompt),
            "out": str(self._logs / f"{launch.run}.jsonl"),
            "err": str(self._logs / f"{launch.run}.err"),
            "rc": str(self._logs / f"{launch.run}.rc"),
            "args": args,
        }
        self._claude_dir.mkdir(parents=True, exist_ok=True)
        try:
            env = {
                **self._work.env(os.environ),  # its launcher written, or nothing starts
                "CLAUDE_CONFIG_DIR": str(self._claude_dir),
                "DEBUSSY_SESSION_ID": launch.session,
                "DEBUSSY_RUN_ID": launch.run,
            }
            proc = subprocess.Popen(
                [sys.executable, str(SUPERVISOR), json.dumps(cfg)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                start_new_session=True,
                close_fds=True,
            )
        except OSError as e:
            raise LaunchError(str(e)) from e
        self._procs[launch.run] = proc
        return Ref(launch.run, proc.pid, launch.session)

    def _exit_code(self, run: str) -> int | None:
        try:
            return int((self._logs / f"{run}.rc").read_text().strip())
        except OSError, ValueError:
            return None

    def _transcript(self, session: str) -> str | None:
        hits = list((self._claude_dir / "projects").glob(f"*/{session}.jsonl"))
        return str(max(hits, key=lambda p: p.stat().st_mtime)) if hits else None


def _alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read_stream(path: Path) -> tuple[Summary, tuple[Step, ...], RunTrace]:
    """What a run's stream-json says: its summary (the `result` event), its steps (what it said, which tools it called) and its trace
    (the tools with their outputs, the edits, the skills, how it was set up, how full its context was). Parsed again only when the
    file changed."""
    try:
        st = path.stat()
    except OSError:
        return Summary(), (), RunTrace()
    return _parsed(str(path), st.st_mtime_ns, st.st_size)


@functools.lru_cache(maxsize=256)
def _parsed(path: str, mtime_ns: int, size: int) -> tuple[Summary, tuple[Step, ...], RunTrace]:
    """The parse of one version of a stream (`mtime_ns` and `size` say which): what `read_stream` keeps."""
    try:
        lines = Path(path).read_text(errors="replace").splitlines()
    except OSError:
        return Summary(), (), RunTrace()
    summary, steps, trace = parse_stream(lines)
    return summary, tuple(steps), trace
