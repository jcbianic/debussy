"""agent_runner: how the Guildery runs an agent, and reads what it did (ADR 0013 D10).

The port (`AgentRunner`, four verbs) and its local adapter, `ClaudeLocal`: Claude Code's
`claude -p --output-format stream-json --verbose`, started detached. The cloud adapter is
`agent_cloud.ClaudeCloud`, the test double `agent_fake.FakeAgent`.

  launch(l)             a new Claude session (`--session-id <l.session>`, the ledger's uuid), in its own process group
  send(session, l)      a new run of an existing session (`--resume <session>`)
  observe(ref, steps)   where the run stands: alive, exit code, the session and its transcript, what
                        it cost and said so far, how full its context is, its last `steps` steps and
                        its native subagents (<session>/subagents/, via domain/run_reading.subagent)
  kill(ref)             SIGTERM the run's process group

The launched process gets GUILDERY_SESSION_ID=<l.session> and GUILDERY_RUN_ID=<l.run> in its environment.

A resident run (`Launch.resident`, a FIFO path) stays open between messages: its first user line is the prompt, and the
module-level `feed(fifo, text)` writes the next ones (False when nobody reads). It is no port verb.

What the adapter hides: the stream-json (<logs>/<run>.jsonl, stderr in <run>.err), where Claude
Code keeps transcripts (<CLAUDE_DIR>/projects/<slug>/<session>.jsonl; omp's, for the records
from before 2026-10-31, under ~/.omp/agent/sessions), the options every session gets, and how a run's end is
recorded: a small supervisor (this module run with `-m`) waits for claude, stops what the run left running
(the processes carrying its GUILDERY_RUN_ID in the supervisor's cgroup, its lineage spared: `_reap`), and writes
`<run>.rc` with claude's exit code, so that a run whose process is gone and whose `.rc` is missing is a lost one.
Given `control` (the argv prefix of the runner's reports, ADR 0013 D8: `[<tree>/bin/lib/session-runs]`), the
supervisor reports `<control> started <run> <its pid>` once claude is up and `<control> ended <run> <rc> <its pid>`
once, after the reaping: the end of a run is settled by the supervisor, with no reader needed.

What a stream and a transcript say (the summary and price of a run, MODEL_PRICES of guildery.conf, its context, its
steps) is read from their lines by the pure `domain/run_reading`; `Summary`, `Context`, `Step` and `Subagent` are its types.
"""
from __future__ import annotations

import json
import os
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
    """One run. `session`: the ledger's session uuid (`--session-id` of a new Claude session, GUILDERY_SESSION_ID);
    `run`: the run's id, which names its files (GUILDERY_RUN_ID). `home`: `--add-dir`. `tools`:
    a comma-separated list in the Guildery's words (read,write) or Claude's; None: all, "": none."""
    session: str
    run: str
    prompt_file: Path
    cwd: str
    model: str
    home: str
    effort: str = ""
    budget_usd: Optional[float] = None
    tools: Optional[str] = None
    permissions: Optional[dict] = None   # merged into --settings (deny rules, additionalDirectories)
    resident: Optional[str] = None   # path of a FIFO: the run stays open, reading stream-json user lines from it (see `feed`)

    @property
    def id(self) -> str:   # LEGACY: removed with the old Sessions
        return self.run


@dataclass(frozen=True)
class Ref:
    """A run already started: its id, the pid of its runner (a process group leader: the supervisor of a local run,
    the watcher of a cloud one), the session it belongs to (Claude's session; a cloud session's id for a cloud run),
    and the transcript already known (a hint)."""
    run: str
    pid: Optional[int] = None
    session: str = ""
    transcript: Optional[str] = None

    @property
    def id(self) -> str:   # LEGACY: removed with the old Sessions
        return self.run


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
    """A cloud call (`agent_cloud.ClaudeCloud`; FakeAgent.refuse) that did not go through: `why` is the one line that says so; `text` what the CLI printed."""

    def __init__(self, why: str, text: str = ""):
        super().__init__(why)
        self.why, self.text = why, text


class AgentRunner(Protocol):
    def launch(self, l: Launch) -> Ref: ...
    def send(self, session: str, l: Launch) -> Ref: ...
    def observe(self, ref: Ref, steps: int = 0, tail_bytes: int = TAIL_BYTES) -> Events: ...
    def kill(self, ref: Ref) -> None: ...


# ---------------------------------------------------------------- Claude Code, on this machine

class ClaudeLocal:
    """`claude -p` runs, started detached. `logs`: runtime/logs; `claude_dir`: Claude Code's own
    folder (CLAUDE_DIR); `prices`: MODEL_PRICES parsed; `omp_dir`: where omp's old transcripts are;
    `control`: the argv prefix of the runner's reports (none: only `<run>.rc` is written)."""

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

    def launch(self, l: Launch) -> Ref:
        return self._run(l, ["--session-id", l.session], l.session)

    def send(self, session: str, l: Launch) -> Ref:
        return self._run(l, ["--resume", session], session)

    def observe(self, ref: Ref, steps: int = 0, tail_bytes: int = TAIL_BYTES) -> Events:
        proc = self._procs.get(ref.run)
        alive = proc.poll() is None if proc is not None else _alive(ref.pid)
        summary, context, init, last = self._cached(self._logs / f"{ref.run}.jsonl", (),
                                                    lambda p: run_reading.summarize(_read_lines(p), self._prices))
        session = init or ref.session or ref.run
        transcript = self._transcript(session, ref.transcript)
        return Events(alive=alive, exit_code=self._exit_code(ref.run), session=session, transcript=transcript,
                      summary=summary, context=context, last_event=last,
                      steps=tuple(self._cached(Path(transcript), (steps, tail_bytes), lambda p: run_reading.steps(_tail_lines(p, tail_bytes), steps)))
                      if steps and transcript else (),
                      subagents=self._subagents(transcript, min(steps, SUBAGENT_STEPS)) if steps and transcript else ())

    def kill(self, ref: Ref) -> None:
        if ref.pid:
            try:
                os.killpg(ref.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass

    # --------------------------------------------------------------- internal

    def _run(self, l: Launch, which: list[str], session: str) -> Ref:
        self._logs.mkdir(parents=True, exist_ok=True)
        (self._logs / f"{l.run}.rc").unlink(missing_ok=True)
        cfg = {"claude": self._claude, "cwd": l.cwd, "prompt": str(l.prompt_file),
               "out": str(self._logs / f"{l.run}.jsonl"), "err": str(self._logs / f"{l.run}.err"),
               "rc": str(self._logs / f"{l.run}.rc"), "args": _arguments(l) + which,
               "run": l.run, "control": self._control, "fifo": l.resident}
        env = {**os.environ, "GUILDERY_SESSION_ID": l.session, "GUILDERY_RUN_ID": l.run,
               "PYTHONPATH": os.pathsep.join(filter(None, [str(Path(__file__).resolve().parents[2]), os.environ.get("PYTHONPATH")]))}
        proc = subprocess.Popen([sys.executable, "-m", "guildery.repository.agent_runner", json.dumps(cfg)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env=env, start_new_session=True, close_fds=True)
        self._procs[l.run] = proc
        return Ref(l.run, proc.pid, session, None)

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


ClaudeCli = ClaudeLocal   # LEGACY: removed with the old Sessions


def _arguments(launch: Launch) -> list[str]:
    """The command line (the Director's own Claude Code layer stays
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
    """The runner: claude in its own folder, its stream and stderr in files; once claude has exited, what the run
    left running is stopped (`_reap` on its GUILDERY_RUN_ID, this process the runner), then `<run>.rc`. A TERM
    sent to the group is taken by claude, not by this process, which waits for it to end. With a `control`
    prefix, `started` once claude is up and `ended`, once, last (the runner stays alive until then: a reader sees
    a run still going, never a half-settled one)."""
    signal.signal(signal.SIGTERM, lambda *_: None)
    rc, control, run = 1, cfg.get("control"), cfg.get("run", "")
    fifo, fd = cfg.get("fifo"), None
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
                _report(control, ["started", run, str(os.getpid())], err)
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
    if run:
        try:
            killed = _reap(run, os.getpid(), var="GUILDERY_RUN_ID")
        except OSError:
            killed = []
        if killed:
            with open(cfg["err"], "a") as err:
                for k in killed:
                    err.write(f"agent_runner: reaped {k['pid']} ({k['signal']}): {k['cmd']}\n")
    tmp = cfg["rc"] + ".part"
    Path(tmp).write_text(f"{rc}\n")
    os.replace(tmp, cfg["rc"])
    if control:
        with open(cfg["err"], "ab") as err:
            _report(control, ["ended", run, str(rc), str(os.getpid())], err)
    return rc


def _report(control: list, words: list, err) -> None:
    """`<control> <words…>`, waited for (2 min at most), its output in the run's stderr file; a failure is a line there."""
    try:
        subprocess.run([*control, *words], stdin=subprocess.DEVNULL, stdout=err, stderr=err, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        err.write(f"agent_runner: {words[0]}: {e}\n".encode())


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


# ---------------------------------------------------------------- reaping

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


def _reap_candidates(sid: str, runner: int, var: str = "GUILDERY_SESSION_ID") -> list[int]:
    """Pids carrying `<var>=<sid>` in the runner's cgroup, the runner's lineage (ancestors, itself,
    descendants) left out. [] when the runner's cgroup can't be read: no reference, no kill."""
    own = _read(f"/proc/{runner}/cgroup")
    if not own:
        return []
    var = f"{var}={sid}".encode()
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


def _reap(sid: str, runner: int, grace: float = 5, var: str = "GUILDERY_SESSION_ID") -> list[dict]:
    """What a session left running is stopped (Security, 2026-10-06): a process is killed when it carries
    <var>=<sid> (the supervisor of a run reaps on GUILDERY_RUN_ID=<run>), shares the runner's cgroup (what runs in a unit of its own is spared) and is
    neither the runner, one of its ancestors nor one of its descendants. Never by name, never by port. SIGTERM,
    then SIGKILL to whoever is still there after `grace` s, through a pidfd taken while the match was checked
    (a pid reused meanwhile is never hit). No /proc (macOS): nothing."""
    if not hasattr(os, "pidfd_open"):
        return []
    candidates = _reap_candidates(sid, runner, var)
    var = f"{var}={sid}".encode()
    own = _read(f"/proc/{runner}/cgroup")
    held: dict[int, tuple[int, str]] = {}
    for p in candidates:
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
