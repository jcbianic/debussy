"""runner: how a session's run is started on Claude Code, and read back.

The port (`AgentRunner`, four verbs) and its adapter `ClaudeLocal`: `claude -p --output-format stream-json --verbose`, started
detached. The test double is `fake.FakeAgent`: two adapters, a real seam.

  launch(l)          a new Claude session (`--session-id <launch.session>`), in its own process group
  send(session, l)   a new run of an existing session (`--resume <session>`)
  observe(ref, n)    where the run stands: alive, exit code, what it cost and said so far, its last `n` steps
  kill(ref)          SIGTERM the run's process group

What the adapter hides: the run's files (<logs>/<run>.prompt, .jsonl for the stream, .err for stderr, .rc for the exit code) and a
small supervisor (this module run with `-m`) that waits for claude and writes `<run>.rc` once, so a run whose process is gone and
whose `.rc` is missing is a lost one. A launched process gets DEBUSSY_SESSION_ID and DEBUSSY_RUN_ID in its environment.
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

STEP_TEXT_MAX = 2000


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


@dataclass(frozen=True)
class Ref:
    """A run already started: its id, the pid of its supervisor (a process group leader), the session it belongs to."""

    run: str
    pid: int | None = None
    session: str = ""


@dataclass(frozen=True)
class Step:
    """One thing a run did: `kind` is say | tool | result | error."""

    kind: str
    text: str


@dataclass(frozen=True)
class Summary:
    cost: float | None = None
    turns: int | None = None
    error: bool = False
    result: str = ""


@dataclass(frozen=True)
class Events:
    alive: bool
    exit_code: int | None = None  # None: the run has not ended, or left no exit code
    summary: Summary = field(default_factory=Summary)
    steps: tuple[Step, ...] = ()
    transcript: str | None = None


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
    folder, to find a transcript."""

    def __init__(
        self, logs: Path | str, *, claude: str = "claude", claude_dir: Path | str | None = None, permission_mode: str = "bypassPermissions"
    ):
        self._logs = Path(logs)
        self._claude = claude
        self._claude_dir = Path(claude_dir) if claude_dir else Path.home() / ".claude"
        self._permission_mode = permission_mode
        self._procs: dict[str, subprocess.Popen] = {}

    def launch(self, launch: Launch) -> Ref:
        return self._run(launch, ["--session-id", launch.session])

    def send(self, session: str, launch: Launch) -> Ref:
        return self._run(launch, ["--resume", session])

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        proc = self._procs.get(ref.run)
        alive = proc.poll() is None if proc is not None else _alive(ref.pid)
        summary, all_steps = read_stream(self._logs / f"{ref.run}.jsonl")
        return Events(
            alive=alive,
            exit_code=self._exit_code(ref.run),
            summary=summary,
            steps=tuple(all_steps[-steps:]) if steps else (),
            transcript=self._transcript(ref.session),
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
            *which,
        ]
        cfg = {
            "claude": self._claude,
            "cwd": launch.cwd,
            "prompt": str(prompt),
            "out": str(self._logs / f"{launch.run}.jsonl"),
            "err": str(self._logs / f"{launch.run}.err"),
            "rc": str(self._logs / f"{launch.run}.rc"),
            "args": args,
        }
        env = {
            **os.environ,
            "DEBUSSY_SESSION_ID": launch.session,
            "DEBUSSY_RUN_ID": launch.run,
            "PYTHONPATH": os.pathsep.join(filter(None, [str(Path(__file__).resolve().parents[2]), os.environ.get("PYTHONPATH")])),
        }
        try:
            proc = subprocess.Popen(
                [sys.executable, "-m", "debussy.session.runner", json.dumps(cfg)],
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


def read_stream(path: Path) -> tuple[Summary, list[Step]]:
    """What a run's stream-json says: its summary (the `result` event) and its steps (what it said, which tools it called)."""
    summary, steps = Summary(), list[Step]()
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return summary, steps
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        if ev.get("type") == "assistant":
            for block in (ev.get("message") or {}).get("content") or []:
                if block.get("type") == "text" and block.get("text", "").strip():
                    steps.append(Step("say", block["text"].strip()[:STEP_TEXT_MAX]))
                elif block.get("type") == "tool_use":
                    steps.append(Step("tool", f"{block.get('name', '?')} {json.dumps(block.get('input', {}), ensure_ascii=False)}"[:300]))
        elif ev.get("type") == "result":
            summary = Summary(
                cost=ev.get("total_cost_usd"), turns=ev.get("num_turns"), error=bool(ev.get("is_error")), result=str(ev.get("result") or "")
            )
    return summary, steps


def _supervise(cfg: dict) -> int:
    """The supervisor: run claude with the prompt on stdin, then write its exit code."""
    with open(cfg["prompt"], "rb") as stdin, open(cfg["out"], "wb") as out, open(cfg["err"], "wb") as err:
        try:
            rc = subprocess.run([cfg["claude"], *cfg["args"]], stdin=stdin, stdout=out, stderr=err, cwd=cfg["cwd"] or None).returncode
        except OSError as e:
            err.write(str(e).encode())
            rc = 127
    tmp = Path(cfg["rc"] + ".tmp")
    tmp.write_text(str(rc))
    tmp.replace(cfg["rc"])
    return rc


if __name__ == "__main__":
    sys.exit(_supervise(json.loads(sys.argv[1])))
