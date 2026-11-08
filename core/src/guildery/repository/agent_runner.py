"""agent_runner: how the Guildery runs an agent, and reads what it did.

The port (`AgentRunner`, eight verbs) and its production adapter, `ClaudeCli`: Claude Code's
`claude -p --output-format stream-json --verbose` as bin/guildery spawns it today. The test double
is `agent_fake.FakeAgent`.

  start(launch)         a new session (`--session-id <launch.id>`), detached, in its own process group
  send(session, launch) a message to an existing session: a new run of it (`--resume <session>`)
  events(ref, steps)    where the run stands: alive, exit code, the session and its transcript, what
                        it cost and said so far, how full its context is, its last `steps` steps and
                        its native subagents (<session>/subagents/, via domain/run_reading.subagent)
  stop(ref)             SIGTERM the run's process group
  reap(id, runner_pid)  stop what the session left running once its run is over
  cloud_launch(...)     a builder in Claude Code's cloud (`claude --cloud`, under a pty): its session and URL
  cloud_send(...)       a message queued into a cloud session (`claude -p --cloud <session>`)
  watch_cloud(id)       the detached watcher of a cloud session's end

A resident run (`Launch.resident`, a FIFO path) stays open between messages: its first user line is the prompt, and the
module-level `feed(fifo, text)` writes the next ones (False when nobody reads). It is no port verb.

What the adapter hides: the stream-json (runtime/logs/<id>.jsonl, stderr in <id>.err), where Claude
Code keeps transcripts (<CLAUDE_DIR>/projects/<slug>/<session>.jsonl; omp's, for the records
from before 2026-10-31, under ~/.omp/agent/sessions), the options every session gets, and how a run's end is
recorded: a small supervisor (this module run with `-m`) waits for claude and writes `<id>.rc` with its exit
code, so that a record whose process is gone and whose `.rc` is missing is a lost one. Given `control`
(the command that reaches the Guildery's own control plane: bin/guildery), the supervisor also runs
`<control> _watch <id> <claude pid>` next to claude, and `<control> _finish <id> <rc> <its pid>` once
claude has exited: the end of a run is settled by the supervisor, with no reader needed.

What a stream and a transcript say (the summary and price of a run, MODEL_PRICES of guildery.conf, its context, its
steps) is read from their lines by the pure `domain/run_reading`; `Summary`, `Context`, `Step` and `Subagent` are its types.
"""
from __future__ import annotations

import json
import os
import pty
import re
import select
import signal
import stat
import subprocess
import sys
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Optional, Protocol, Sequence

from guildery.domain import run_reading
from guildery.domain.run_reading import Context, Step, Subagent, Summary  # noqa: F401  (crossing the port; Step is imported from here)

CACHE_MAX = 128               # transcripts and streams kept parsed: re-read only when their size or mtime moves
SUBAGENTS_MAX = 50            # subagents of a session kept (the latest started)
SUBAGENT_STEPS = 20           # steps kept per subagent, at most
SUBAGENT_BYTES = 8_000_000    # a subagent's file read whole up to this, else its head and tail
TAIL_BYTES = 400_000          # what a transcript read keeps by default (bin/lib/factory.py)
SESSION_ID = re.compile(r"[0-9a-f-]{36}")
# The Claude Code settings every session gets: no auto-memory, no hook (the project's own included).
SETTINGS = '{"autoMemoryEnabled": false, "disableAllHooks": true}'
_TOOL_NAMES = {"read": "Read", "write": "Write", "edit": "Edit", "bash": "Bash", "grep": "Grep", "find": "Glob",
               "glob": "Glob", "fetch": "WebFetch", "web_search": "WebSearch", "agent": "Agent", "task": "Task"}


# ---------------------------------------------------------------- what crosses the port

@dataclass(frozen=True)
class Launch:
    """One run. `id`: the record's id, which names the run's files. `home`: `--add-dir`. `tools`:
    a comma-separated list in the Guildery's words (read,write) or Claude's; None: all, "": none."""
    id: str
    prompt_file: Path
    cwd: str
    model: str
    home: str
    effort: str = ""
    budget_usd: Optional[float] = None
    tools: Optional[str] = None
    permissions: Optional[dict] = None   # merged into --settings (deny rules, additionalDirectories)
    resident: Optional[str] = None   # path of a FIFO: the run stays open, reading stream-json user lines from it (see `feed`)


@dataclass(frozen=True)
class Ref:
    """A run already started: its record's id, the pid of its runner (a process group leader), the
    session it belongs to, and the transcript the record already knows (a hint)."""
    id: str
    pid: Optional[int] = None
    session: str = ""
    transcript: Optional[str] = None


@dataclass(frozen=True)
class Events:
    alive: bool
    exit_code: Optional[int] = None      # None: the run has not ended, or left no exit code
    session: str = ""
    transcript: Optional[str] = None
    summary: Summary = field(default_factory=Summary)
    context: Optional[Context] = None
    last_event: str = ""                 # the type of the last stream-json event written
    steps: tuple = ()
    subagents: tuple = ()                # one Subagent per Agent call, from <session>/subagents/ (only when steps > 0)


class CloudError(Exception):
    """A cloud call that did not go through: `why` is the one line that says so; `text` what the CLI printed."""

    def __init__(self, why: str, text: str = ""):
        super().__init__(why)
        self.why, self.text = why, text


class AgentRunner(Protocol):
    def start(self, launch: Launch) -> Ref: ...
    def send(self, session: str, launch: Launch) -> Ref: ...
    def events(self, ref: Ref, steps: int = 0, tail_bytes: int = TAIL_BYTES) -> Events: ...
    def stop(self, ref: Ref) -> None: ...
    def reap(self, id: str, runner_pid: int) -> list[dict]: ...
    def cloud_launch(self, id: str, cwd: str, prompt_file: Path) -> tuple[str, str]: ...
    def cloud_send(self, session: str, message: str) -> None: ...
    def watch_cloud(self, id: str) -> int: ...


# ---------------------------------------------------------------- Claude Code

class ClaudeCli:
    """`claude -p` runs, started detached. `logs`: runtime/logs; `claude_dir`: Claude Code's own
    folder (CLAUDE_DIR); `prices`: MODEL_PRICES parsed; `omp_dir`: where omp's old transcripts are."""

    def __init__(self, logs: Path | str, claude_dir: Path | str, prices: Mapping[str, Mapping[str, float]],
                 *, claude: str = "claude", omp_dir: Path | str | None = None, control: Sequence[str] | None = None):
        self._control = list(control) if control else None
        self._logs = Path(logs)
        self._claude_dir = Path(claude_dir)
        self._prices = prices
        self._claude = claude
        self._omp_dir = Path(omp_dir) if omp_dir else None
        self._procs: dict[str, subprocess.Popen] = {}
        self._cache: OrderedDict[tuple, Any] = OrderedDict()
        self._lock = threading.Lock()

    def start(self, launch: Launch) -> Ref:
        return self._run(launch, ["--session-id", launch.id], launch.id)

    def send(self, session: str, launch: Launch) -> Ref:
        return self._run(launch, ["--resume", session], session)

    def events(self, ref: Ref, steps: int = 0, tail_bytes: int = TAIL_BYTES) -> Events:
        proc = self._procs.get(ref.id)
        alive = proc.poll() is None if proc is not None else _alive(ref.pid)
        summary, context, init, last = self._cached(self._logs / f"{ref.id}.jsonl", (),
                                                    lambda p: run_reading.summarize(_read_lines(p), self._prices))
        session = init or ref.session or ref.id
        transcript = self._transcript(session, ref.transcript)
        return Events(alive=alive, exit_code=self._exit_code(ref.id), session=session, transcript=transcript,
                      summary=summary, context=context, last_event=last,
                      steps=tuple(self._cached(Path(transcript), (steps, tail_bytes), lambda p: run_reading.steps(_tail_lines(p, tail_bytes), steps)))
                      if steps and transcript else (),
                      subagents=self._subagents(transcript, min(steps, SUBAGENT_STEPS)) if steps and transcript else ())

    def stop(self, ref: Ref) -> None:
        if ref.pid:
            try:
                os.killpg(ref.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass

    def reap(self, id: str, runner_pid: int) -> list[dict]:
        """Stop what the run left running (detached servers, make qa, an MCP server): the processes that carry
        GUILDERY_SESSION_ID=<id> in the runner's own cgroup, its lineage spared. [{pid, cmd, signal}] killed."""
        return _reap(id, runner_pid)

    def cloud_launch(self, id: str, cwd: str, prompt_file: Path) -> tuple[str, str]:
        """`claude --cloud "<task>"` from `cwd`: the session's id and URL. It starts a cloud session only from a
        terminal: under a pty it prints the session's View: URL and exits within seconds. The task is the
        first message, verbatim (one argument: ~120 kB at most). A folder Claude Code does not trust stops it on a
        dialog: refused, never answered; a branch missing on GitHub would start the session elsewhere: refused too.
        What the CLI printed goes to the run's stderr file; CloudError when no session started."""
        self._logs.mkdir(parents=True, exist_ok=True)
        err = self._logs / f"{id}.err"
        try:
            session, url = _cloud_launch(self._claude, cwd, Path(prompt_file).read_text(encoding="utf-8"), err)
        except CloudError as e:
            with open(err, "a", encoding="utf-8") as f:
                f.write(e.why + "\n")
            raise
        return session, url

    def cloud_send(self, session: str, message: str) -> None:
        """Queue `message` into a cloud session (`claude -p --cloud <session> --output-format json`, which returns
        at once). CloudError with what the CLI said when it was not taken."""
        try:
            p = subprocess.run([self._claude, "-p", "--cloud", session, "--output-format", "json"], input=message,
                               capture_output=True, text=True, timeout=120)
            out = (p.stdout or "") + (p.stderr or "")
            ok = p.returncode == 0 and json.loads(p.stdout or "null").get("ok") is True
        except (OSError, subprocess.SubprocessError, ValueError, AttributeError) as e:
            raise CloudError(f"cloud session {session}: message not sent: {e}") from e
        if not ok:
            raise CloudError(f"cloud session {session}: message not sent: {' '.join(out.split())[:300]}")

    def watch_cloud(self, id: str) -> int:
        """Detach the watcher of a cloud session (`<control> _cloudwatch <id>`, its own process group, the run's
        stderr file for its output): its pid, which the record keeps."""
        if not self._control:
            raise CloudError("no control command: the watcher of a cloud session cannot be started")
        self._logs.mkdir(parents=True, exist_ok=True)
        with open(self._logs / f"{id}.err", "ab") as err:
            proc = subprocess.Popen([*self._control, "_cloudwatch", id], stdin=subprocess.DEVNULL, stdout=err, stderr=err,
                                    env={**os.environ, "GUILDERY_SESSION_ID": id}, start_new_session=True, close_fds=True)
        return proc.pid

    # --------------------------------------------------------------- internal

    def _run(self, launch: Launch, which: list[str], session: str) -> Ref:
        self._logs.mkdir(parents=True, exist_ok=True)
        (self._logs / f"{launch.id}.rc").unlink(missing_ok=True)
        cfg = {"claude": self._claude, "cwd": launch.cwd, "prompt": str(launch.prompt_file),
               "out": str(self._logs / f"{launch.id}.jsonl"), "err": str(self._logs / f"{launch.id}.err"),
               "rc": str(self._logs / f"{launch.id}.rc"), "args": _arguments(launch) + which,
               "id": launch.id, "control": self._control, "fifo": launch.resident}
        env = {**os.environ, "GUILDERY_SESSION_ID": launch.id,
               "PYTHONPATH": os.pathsep.join(filter(None, [str(Path(__file__).resolve().parents[2]), os.environ.get("PYTHONPATH")]))}
        proc = subprocess.Popen([sys.executable, "-m", "guildery.repository.agent_runner", json.dumps(cfg)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env=env, start_new_session=True, close_fds=True)
        self._procs[launch.id] = proc
        return Ref(launch.id, proc.pid, session, None)

    def _cached(self, path: Path, params: tuple, read):
        """read(path), kept while the file's (size, mtime) and the read's parameters stay: a session going
        is polled every few seconds, a finished one is read once."""
        try:
            st = path.stat()
        except OSError:
            return read(path)
        key, sig = (str(path), params), (st.st_size, st.st_mtime_ns)
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] == sig:
                self._cache.move_to_end(key)
                return hit[1]
        value = read(path)
        with self._lock:
            self._cache[key] = (sig, value)
            self._cache.move_to_end(key)
            while len(self._cache) > CACHE_MAX:
                self._cache.popitem(last=False)
        return value

    def _subagents(self, transcript: str, n: int) -> tuple:
        """The native subagents of a session: <transcript without .jsonl>/subagents/agent-<id>.{jsonl,meta.json}.
        Never raises: no folder, no subagents."""
        try:
            d = Path(transcript).with_suffix("") / "subagents"
            if not d.is_dir():
                return ()
            ids = {m.group(1) for f in d.iterdir() if (m := re.fullmatch(r"agent-(.+?)\.(?:meta\.json|jsonl)", f.name))}
            found = []
            for aid in ids:
                meta, msig = {}, None
                try:
                    mp = d / f"agent-{aid}.meta.json"
                    st = mp.stat()
                    msig = (st.st_size, st.st_mtime_ns)
                    loaded = json.loads(mp.read_text(errors="replace"))
                    meta = loaded if isinstance(loaded, dict) else {}
                except (OSError, ValueError):
                    pass
                jp = d / f"agent-{aid}.jsonl"
                if jp.is_file():
                    def read(p: Path, aid=aid, meta=meta) -> Subagent:
                        lines, partial = _head_and_tail(p, SUBAGENT_BYTES)
                        return run_reading.subagent(aid, meta, lines, n, partial=partial, prices=self._prices)
                    found.append(self._cached(jp, (n, SUBAGENT_BYTES, msig), read))
                else:
                    found.append(run_reading.subagent(aid, meta, [], n))
            found.sort(key=lambda a: (a.started_at is None, a.started_at or "", a.agent_id))
            return tuple(found[-SUBAGENTS_MAX:])
        except OSError:
            return ()

    def _exit_code(self, run_id: str) -> Optional[int]:
        try:
            return int((self._logs / f"{run_id}.rc").read_text().strip())
        except (OSError, ValueError):
            return None

    def _transcript(self, session: str, hint: Optional[str]) -> Optional[str]:
        """The record's own transcript if it is still there, else the newest file of that session."""
        if hint and Path(hint).is_file():
            return hint
        if not SESSION_ID.fullmatch(session or ""):
            return None
        hits = list((self._claude_dir / "projects").glob(f"*/{session}.jsonl"))
        if self._omp_dir:
            hits += list((self._omp_dir / "sessions").glob(f"*/*_{session}.jsonl"))
        return str(max(hits, key=lambda p: p.stat().st_mtime)) if hits else None


def _arguments(launch: Launch) -> list[str]:
    """The command line, as bin/guildery spawn builds it (the Director's own Claude Code layer stays
    out: his settings, CLAUDE.md, MCP servers and auto-memory; the login stays Claude Code's)."""
    args = ["-p", "--output-format", "stream-json", "--verbose", "--model", launch.model,
            "--permission-mode", "bypassPermissions", "--add-dir", launch.home,
            "--setting-sources", "project,local", "--strict-mcp-config", "--settings",
            json.dumps(json.loads(SETTINGS) | {"permissions": launch.permissions}) if launch.permissions else SETTINGS]
    if launch.resident:
        args += ["--input-format", "stream-json"]
    if launch.effort:
        args += ["--effort", launch.effort]
    if launch.tools is not None:
        args += ["--tools", _tools(launch.tools)]
    if launch.budget_usd is not None:
        args += ["--max-budget-usd", f"{launch.budget_usd:g}"]
    return args


def _tools(spec: str) -> str:
    names = [t.strip() for t in spec.split(",")]
    return ",".join(_TOOL_NAMES.get(t, t) for t in names if t)


def _alive(pid: Optional[int]) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _supervise(cfg: dict) -> int:
    """The runner: claude in its own folder, its stream and stderr in files, then `<id>.rc`. A TERM
    sent to the group is taken by claude, not by this process, which waits for it to end. With a
    `control` command, the watcher runs next to claude, and `_finish` settles the record once it has
    exited (the runner stays alive until then: a reader sees a run still going, never a half-settled one)."""
    signal.signal(signal.SIGTERM, lambda *_: None)
    rc, control, run_id = 1, cfg.get("control"), cfg.get("id", "")
    watcher, fifo, fd = None, cfg.get("fifo"), None
    try:
        os.chdir(cfg["cwd"])
        if fifo:   # a resident: this process holds the FIFO open both ways, so claude never reads an end of input
            Path(fifo).parent.mkdir(parents=True, exist_ok=True)   # runtime/supervision/resident/ may not exist yet
            Path(fifo).unlink(missing_ok=True)
            os.mkfifo(fifo, 0o600)
            fd = os.open(fifo, os.O_RDWR)
        with open(cfg["prompt"], "rb") as prompt, open(cfg["out"], "wb") as out, open(cfg["err"], "ab") as err:
            claude = subprocess.Popen([cfg["claude"], *cfg["args"]], stdin=fd if fd is not None else prompt, stdout=out, stderr=err)
            if fd is not None:
                _write_line(fd, prompt.read().decode("utf-8", "replace"), 60)
            if control:
                try:
                    watcher = subprocess.Popen([*control, "_watch", run_id, str(claude.pid)], stdin=subprocess.DEVNULL,
                                               stdout=err, stderr=err)
                except OSError:
                    watcher = None
            while True:   # a TERM taken by this process cuts no wait short
                try:
                    rc = claude.wait()
                    break
                except InterruptedError:
                    continue
    except OSError as e:
        with open(cfg["err"], "a") as err:
            err.write(f"agent_runner: {e}\n")
        rc = 127
    if fd is not None:
        os.close(fd)
    if fifo:
        Path(fifo).unlink(missing_ok=True)
    tmp = cfg["rc"] + ".part"
    Path(tmp).write_text(f"{rc}\n")
    os.replace(tmp, cfg["rc"])
    if control:
        with open(cfg["err"], "ab") as err:
            try:
                subprocess.run([*control, "_finish", run_id, str(rc), str(os.getpid())], stdin=subprocess.DEVNULL,
                               stdout=err, stderr=err)
            except OSError as e:
                err.write(f"agent_runner: _finish: {e}\n".encode())
    if watcher is not None:
        try:
            watcher.wait(timeout=15)
        except subprocess.TimeoutExpired:
            watcher.kill()
    return rc


def _write_line(fd: int, text: str, timeout_s: float) -> None:
    """`text` as one stream-json user line on `fd` (an open FIFO end): OSError, or TimeoutError past `timeout_s`."""
    data = (json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": text}]}}) + "\n").encode()
    end = time.monotonic() + timeout_s
    while data:
        left = end - time.monotonic()
        if left <= 0 or not select.select([], [fd], [], left)[1]:
            raise TimeoutError("the FIFO took no more")
        data = data[os.write(fd, data):]


def feed(fifo: str, text: str, *, timeout_s: float = 5) -> bool:
    """`text` as the next user turn of a resident run, through its FIFO. False, nothing written, when `fifo` is not a
    FIFO, nobody reads it (the run is over) or it takes nothing within `timeout_s`. Writers hold the caller's lock:
    a line over PIPE_BUF (4 KB) is not written atomically."""
    try:
        if not stat.S_ISFIFO(os.stat(fifo).st_mode):
            return False
        fd = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)   # ENXIO: no reader
    except OSError:
        return False
    try:
        _write_line(fd, text, timeout_s)
        return True
    except (OSError, TimeoutError):
        return False
    finally:
        os.close(fd)


# ---------------------------------------------------------------- cloud, reaping

_ANSI = re.compile(rb"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[]P][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][A-Z0-9]")
_CLOUD_URL = re.compile(r"https://claude\.ai/code/((?:session|cse)_[A-Za-z0-9]+)")
CLOUD_PROMPT_MAX = 120_000
CLOUD_WAIT_S = 120


def _cloud_launch(claude: str, cwd: str, prompt: str, err: Path) -> tuple[str, str]:
    size = len(prompt.encode())
    if size > CLOUD_PROMPT_MAX:
        raise CloudError(f"prompt of {size} bytes: over the 120 kB one argument holds")
    pid, fd = pty.fork()
    if pid == 0:
        try:
            os.chdir(cwd)
            os.execvp(claude, [claude, "--cloud", prompt])
        finally:
            os._exit(127)
    buf, end, url, why = b"", time.time() + CLOUD_WAIT_S, None, ""
    while time.time() < end:
        if select.select([fd], [], [], 0.5)[0]:
            try:
                chunk = os.read(fd, 65536)
            except OSError:   # EIO: the CLI has exited
                chunk = b""
            if not chunk:
                break
            buf += chunk
        text = _ANSI.sub(b" ", buf).decode("utf-8", "replace")
        if "trust this folder" in text:
            why = f"{cwd} is not a folder Claude Code trusts: open claude there once and trust it"
            break
        if url is None and (m := _CLOUD_URL.search(text)):
            url, end = m, min(end, time.time() + 15)   # the CLI's last lines, then it exits
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    os.waitpid(pid, 0)
    os.close(fd)
    lines: list[str] = []
    for line in _ANSI.sub(b" ", buf).decode("utf-8", "replace").replace("\r", "\n").split("\n"):
        line = " ".join(line.split())
        if line and line not in lines:
            lines.append(line)
    text = "\n".join(lines)
    with open(err, "a", encoding="utf-8") as f:
        f.write(text + "\n")
    if not why and (m := re.search(r"Branch \S+ is not on GitHub", text)):
        why = f"{m[0]}: the session started elsewhere" + (f", archive it: {url[0]}" if url else "")
    if why or not url:
        raise CloudError(why or "no cloud session URL in the CLI's output", text)
    return url[1], url[0]


def _read(path: str) -> bytes | None:
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def _ppid(pid: int) -> int | None:
    stat = _read(f"/proc/{pid}/stat")
    if not stat:
        return None
    try:
        return int(stat.rsplit(b")", 1)[1].split()[1])   # after "(comm)": state, ppid
    except (IndexError, ValueError):
        return None


def _carries(pid: int, var: bytes) -> bool:
    env = _read(f"/proc/{pid}/environ")
    return bool(env) and var in env.split(b"\0")


def _reap_candidates(sid: str, runner: int) -> list[int]:
    """Pids carrying the session's id in the runner's cgroup, the runner's lineage (ancestors, itself,
    descendants) left out. [] when the runner's cgroup can't be read: no reference, no kill."""
    own = _read(f"/proc/{runner}/cgroup")
    if not own:
        return []
    var = f"GUILDERY_SESSION_ID={sid}".encode()
    pids = [int(n) for n in os.listdir("/proc") if n.isdigit()]
    parent = {p: _ppid(p) for p in pids}
    spared, p = set(), runner
    while p and p not in spared:   # the runner and its ancestors
        spared.add(p)
        p = parent.get(p) or _ppid(p)
    out = []
    for p in pids:
        if p in spared or not _carries(p, var) or _read(f"/proc/{p}/cgroup") != own:
            continue
        q, seen = parent.get(p), set()
        while q and q not in seen and q != runner:   # a descendant of the runner?
            seen.add(q)
            q = parent.get(q)
        if q != runner:
            out.append(p)
    return out


def _reap(sid: str, runner: int, grace: float = 5) -> list[dict]:
    """What a session left running is stopped (Security, 2026-10-06): a process is killed when it carries
    GUILDERY_SESSION_ID=<sid>, shares the runner's cgroup (what runs in a unit of its own is spared) and is
    neither the runner, one of its ancestors nor one of its descendants. Never by name, never by port. SIGTERM,
    then SIGKILL to whoever is still there after `grace` s, through a pidfd taken while the match was checked
    (a pid reused meanwhile is never hit). No /proc (macOS): nothing."""
    if not hasattr(os, "pidfd_open"):
        return []
    var = f"GUILDERY_SESSION_ID={sid}".encode()
    own = _read(f"/proc/{runner}/cgroup")
    held: dict[int, tuple[int, str]] = {}
    for p in _reap_candidates(sid, runner):
        try:
            fd = os.pidfd_open(p)
        except OSError:
            continue
        if not _carries(p, var) or _read(f"/proc/{p}/cgroup") != own:   # still the process that matched
            os.close(fd)
            continue
        cmd = (_read(f"/proc/{p}/cmdline") or b"").replace(b"\0", b" ").decode(errors="replace").strip()[:200]
        try:
            signal.pidfd_send_signal(fd, signal.SIGTERM)
        except OSError:
            os.close(fd)
            continue
        held[p] = (fd, cmd)
    poll = select.poll()
    for fd, _ in held.values():
        poll.register(fd, select.POLLIN)   # a pidfd reads ready once its process has exited
    gone, end = set(), time.monotonic() + grace
    while len(gone) < len(held) and (left := end - time.monotonic()) > 0:
        for fd, _ in poll.poll(left * 1000):
            gone.add(fd)
            poll.unregister(fd)
    killed = []
    for p, (fd, cmd) in held.items():
        sig = "TERM"
        if fd not in gone:
            try:
                signal.pidfd_send_signal(fd, signal.SIGKILL)
                sig = "KILL"
            except OSError:
                pass   # exited between the poll and now
        os.close(fd)
        killed.append({"pid": p, "cmd": cmd, "signal": sig})
    return killed


# ---------------------------------------------------------------- reading a run (the files: the lines are domain/run_reading)

def _read_lines(path: Path) -> list[str]:
    try:
        return path.read_text(errors="replace").splitlines()
    except OSError:
        return []


def _tail_lines(path: Path, tail_bytes: int) -> list[str]:
    """The lines of the last `tail_bytes` of a transcript, the first of them dropped when it is cut."""
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - tail_bytes))
            raw = f.read().decode(errors="replace").splitlines()
    except OSError:
        return []
    return raw[1:] if size > tail_bytes else raw   # the first line is cut



def _head_and_tail(path: Path, max_bytes: int) -> tuple[list[str], bool]:
    """The lines of a file up to `max_bytes`; beyond, its first line and the lines of its last `max_bytes`
    (their cut first line dropped), and True: the middle was not read."""
    try:
        size = path.stat().st_size
        if size <= max_bytes:
            return _read_lines(path), False
        with path.open("rb") as f:
            head = f.readline().decode(errors="replace").rstrip("\r\n")
        return [head] + _tail_lines(path, max_bytes), True
    except OSError:
        return [], False


if __name__ == "__main__":
    sys.exit(_supervise(json.loads(sys.argv[1])))
