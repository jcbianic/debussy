"""runner: how a session's run is started on Claude Code, and read back.

The port (`AgentRunner`, four verbs) and its adapter `ClaudeLocal`: `claude -p --output-format stream-json --verbose`, started
detached. The test double is `fake.FakeAgent`: two adapters, a real seam.

  launch(l)          a new Claude session (`--session-id <launch.session>`), in its own process group
  send(session, l)   a new run of an existing session (`--resume <session>`)
  observe(ref, n)    where the run stands: alive, exit code, what it cost and said so far, its last `n` steps
  kill(ref)          SIGTERM the run's process group

What the adapter hides: the run's files (<logs>/<run>.prompt, .jsonl for the stream, .err for stderr, .rc for the exit code) and a
small supervisor (`_supervise.py`, started by its path) that waits for claude and writes `<run>.rc` once, so a run whose process is
gone and whose `.rc` is missing is a lost one. A launched process gets DEBUSSY_SESSION_ID and DEBUSSY_RUN_ID in its environment.
A stream is read again only when it has changed (its size or its time), so a run that ended is parsed once, and Claude Code's
transcript is looked for only once the run has ended.
"""

from __future__ import annotations

import contextlib
import functools
import json
import os
import signal
import subprocess
import sys
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from debussy.session.model import RateWindow
from debussy.session.trace import Call, Edit, Init, RunTrace, Usage

STEP_TEXT_MAX = 2000
OUTPUT_MAX = 2000  # what one tool answered, kept
ARG_MAX = 300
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
    rate_limits: tuple[RateWindow, ...] = ()  # the last ones the run reported; () none yet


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
    folder, to find a transcript."""

    def __init__(
        self, logs: Path | str, *, claude: str = "claude", claude_dir: Path | str | None = None, permission_mode: str = "bypassPermissions"
    ):
        self._logs = Path(logs)
        self._claude = claude
        self._claude_dir = Path(claude_dir) if claude_dir else Path.home() / ".claude"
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
            transcript=None if alive else self._transcript(ref.session),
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
        env = {**os.environ, "DEBUSSY_SESSION_ID": launch.session, "DEBUSSY_RUN_ID": launch.run}
        try:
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


def parse_stream(lines: list[str]) -> tuple[Summary, list[Step], RunTrace]:
    summary, steps = Summary(), list[Step]()
    says: list[str] = []
    calls: list[Call] = []
    order: list[str] = []  # `s` a say, `t` a call, as the stream gives them
    edits: list[Edit] = []
    where: dict[str, int] = {}  # tool_use id -> index in calls, to attach the tool's result
    init, used, window = Init(), 0, 0
    limits: tuple[RateWindow, ...] = ()
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        kind = ev.get("type")
        if kind == "system" and ev.get("subtype") == "init":
            servers = tuple((str(m.get("name", "?")), str(m.get("status", ""))) for m in ev.get("mcp_servers") or [] if isinstance(m, dict))
            init = Init(
                mode=str(ev.get("permissionMode") or ""),
                model=str(ev.get("model") or ""),
                tools=tuple(str(t) for t in ev.get("tools") or []),
                servers=servers,
            )
        elif kind == "assistant":
            message = ev.get("message") or {}
            for block in message.get("content") or []:
                if block.get("type") == "text" and block.get("text", "").strip():
                    text = block["text"].strip()
                    steps.append(Step("say", text[:STEP_TEXT_MAX]))
                    says.append(text[:STEP_TEXT_MAX])
                    order.append("s")
                elif block.get("type") == "tool_use":
                    name, given = str(block.get("name", "?")), block.get("input") or {}
                    steps.append(Step("tool", f"{name} {json.dumps(given, ensure_ascii=False)}"[:ARG_MAX]))
                    where[str(block.get("id", ""))] = len(calls)
                    calls.append(Call(name, _arg(name, given), skill=str(given.get("skill", "")) if name == "Skill" else ""))
                    order.append("t")
                    edits += _edits(name, given)
            usage = message.get("usage") or {}
            if usage:
                used = sum(
                    int(usage.get(k) or 0)
                    for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")
                )
        elif kind == "user":
            for block in (ev.get("message") or {}).get("content") or []:
                if (
                    isinstance(block, dict)
                    and block.get("type") == "tool_result"
                    and (i := where.get(str(block.get("tool_use_id", "")))) is not None
                ):
                    c = calls[i]
                    calls[i] = Call(c.name, c.arg, _text(block.get("content"))[:OUTPUT_MAX], not block.get("is_error"), c.skill)
        elif kind == "rate_limit_event":
            limits = rate_windows(ev.get("rate_limit_info")) or limits
        elif kind == "result":
            summary = Summary(
                cost=ev.get("total_cost_usd"), turns=ev.get("num_turns"), error=bool(ev.get("is_error")), result=str(ev.get("result") or "")
            )
            models = ev.get("modelUsage") or {}
            window = max((int(m.get("contextWindow") or 0) for m in models.values() if isinstance(m, dict)), default=0)
    summary = replace(summary, rate_limits=limits)
    return (
        summary,
        steps,
        RunTrace(says=tuple(says), calls=tuple(calls), edits=tuple(edits), init=init, usage=Usage(used, window), order="".join(order)),
    )


def rate_windows(info: Any) -> tuple[RateWindow, ...]:
    """The windows a `rate_limit_event` reports: every one of `unifiedWindows`, else the one it is about (`rateLimitType`). A window
    without a share used is left out."""
    if not isinstance(info, dict):
        return ()
    given = info.get("unifiedWindows")
    if not isinstance(given, dict) or not given:
        given = {info.get("rateLimitType") or "": info}
    found = []
    for kind, w in given.items():
        if isinstance(w, dict) and isinstance(w.get("utilization"), int | float) and kind:
            resets = w.get("resetsAt")
            at = datetime.fromtimestamp(resets, UTC).strftime("%Y-%m-%dT%H:%M:%SZ") if isinstance(resets, int | float) else ""
            found.append(RateWindow(str(kind), float(w["utilization"]), at, str(w.get("status") or info.get("status") or "")))
    return tuple(sorted(found, key=lambda w: w.kind))


def _arg(name: str, given: dict[str, Any]) -> str:
    """The short line of what a tool was given: the file, the command, the pattern; else its input as JSON."""
    for key in ("file_path", "path", "command", "pattern", "skill", "url", "query"):
        if given.get(key):
            return str(given[key])[:ARG_MAX]
    return json.dumps(given, ensure_ascii=False)[:ARG_MAX] if given else ""


def _text(content: Any) -> str:
    """A tool result's content: a string, or a list of text blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) for b in content if isinstance(b, dict))
    return ""


def _edits(name: str, given: dict[str, Any]) -> list[Edit]:
    path = str(given.get("file_path") or "")
    if not path:
        return []
    if name == "Edit":
        return [Edit(path, str(given.get("old_string", "")), str(given.get("new_string", "")))]
    if name == "MultiEdit":
        return [
            Edit(path, str(e.get("old_string", "")), str(e.get("new_string", ""))) for e in given.get("edits") or [] if isinstance(e, dict)
        ]
    if name == "Write":
        return [Edit(path, "", str(given.get("content", "")))]
    return []
