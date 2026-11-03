"""agent_runner: how the Guildery runs an agent, and reads what it did.

The port (`AgentRunner`, four verbs) and its production adapter, `ClaudeCli`: Claude Code's
`claude -p --output-format stream-json --verbose` as bin/guildery spawns it today. The test double
is `agent_fake.FakeAgent`.

  start(launch)         a new session (`--session-id <launch.id>`), detached, in its own process group
  send(session, launch) a message to an existing session: a new run of it (`--resume <session>`)
  events(ref, steps)    where the run stands: alive, exit code, the session and its transcript, what
                        it cost and said so far, how full its context is, its last `steps` steps
  stop(ref)             SIGTERM the run's process group

What the adapter hides: the stream-json (runtime/logs/<id>.jsonl, stderr in <id>.err), where Claude
Code keeps transcripts (<CLAUDE_DIR>/projects/<slug>/<session>.jsonl; omp's, for the records
from before 2026-10-31, under ~/.omp/agent/sessions), the price of a run read off its messages
(MODEL_PRICES of guildery.conf), the options every session gets, and how a run's end is recorded:
a small supervisor (this module run with `-m`) waits for claude and writes `<id>.rc` with its exit
code, so that a record whose process is gone and whose `.rc` is missing is a lost one.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Protocol

CACHE_MAX = 16                # transcripts and streams kept parsed: re-read only when their size or mtime moves
TAIL_BYTES = 400_000          # what a transcript read keeps by default (bin/lib/factory.py)
SESSION_ID = re.compile(r"[0-9a-f-]{36}")
# The Claude Code settings every session gets: no auto-memory, no hook (the project's own included).
SETTINGS = '{"autoMemoryEnabled": false, "disableAllHooks": true}'
_TOOL_NAMES = {"read": "Read", "write": "Write", "edit": "Edit", "bash": "Bash", "grep": "Grep", "find": "Glob",
               "glob": "Glob", "fetch": "WebFetch", "web_search": "WebSearch", "task": "Task"}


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


@dataclass(frozen=True)
class Ref:
    """A run already started: its record's id, the pid of its runner (a process group leader), the
    session it belongs to, and the transcript the record already knows (a hint)."""
    id: str
    pid: Optional[int] = None
    session: str = ""
    transcript: Optional[str] = None


@dataclass(frozen=True)
class Summary:
    """What a run cost and said (bin/guildery run_summary_claude). `cost`: the run's own total once it
    ended, else what its messages are worth at MODEL_PRICES; `cost_est`: always the latter (the main
    agent's messages only: a subagent's are not in the stream). `usage`: tokens, per model too; None
    when no message carries one."""
    cost: float = 0.0
    cost_est: float = 0.0
    turns: int = 0
    error: bool = False
    capped: bool = False
    result: str = ""
    usage: Optional[dict] = None


@dataclass(frozen=True)
class Context:
    """How full the context was at the last turn: what the next resume re-reads."""
    tokens: int
    model: str
    window: Optional[int] = None


@dataclass(frozen=True)
class Step:
    at: Optional[str]
    kind: str      # prompt | say | tool | result | error
    text: str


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


class AgentRunner(Protocol):
    def start(self, launch: Launch) -> Ref: ...
    def send(self, session: str, launch: Launch) -> Ref: ...
    def events(self, ref: Ref, steps: int = 0, tail_bytes: int = TAIL_BYTES) -> Events: ...
    def stop(self, ref: Ref) -> None: ...


# ---------------------------------------------------------------- Claude Code

class ClaudeCli:
    """`claude -p` runs, started detached. `logs`: runtime/logs; `claude_dir`: Claude Code's own
    folder (CLAUDE_DIR); `prices`: MODEL_PRICES parsed; `omp_dir`: where omp's old transcripts are."""

    def __init__(self, logs: Path | str, claude_dir: Path | str, prices: Mapping[str, Mapping[str, float]],
                 *, claude: str = "claude", omp_dir: Path | str | None = None):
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
                                                    lambda p: _summarize(_read_lines(p), self._prices))
        session = init or ref.session or ref.id
        transcript = self._transcript(session, ref.transcript)
        return Events(alive=alive, exit_code=self._exit_code(ref.id), session=session, transcript=transcript,
                      summary=summary, context=context, last_event=last,
                      steps=tuple(self._cached(Path(transcript), (steps, tail_bytes), lambda p: _steps(p, steps, tail_bytes)))
                      if steps and transcript else ())

    def stop(self, ref: Ref) -> None:
        if ref.pid:
            try:
                os.killpg(ref.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass

    # --------------------------------------------------------------- internal

    def _run(self, launch: Launch, which: list[str], session: str) -> Ref:
        self._logs.mkdir(parents=True, exist_ok=True)
        (self._logs / f"{launch.id}.rc").unlink(missing_ok=True)
        cfg = {"claude": self._claude, "cwd": launch.cwd, "prompt": str(launch.prompt_file),
               "out": str(self._logs / f"{launch.id}.jsonl"), "err": str(self._logs / f"{launch.id}.err"),
               "rc": str(self._logs / f"{launch.id}.rc"), "args": _arguments(launch) + which}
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
            "--setting-sources", "project,local", "--strict-mcp-config", "--settings", SETTINGS]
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
    sent to the group is taken by claude, not by this process, which waits for it to end."""
    signal.signal(signal.SIGTERM, lambda *_: None)
    rc = 1
    try:
        os.chdir(cfg["cwd"])
        with open(cfg["prompt"], "rb") as stdin, open(cfg["out"], "wb") as out, open(cfg["err"], "ab") as err:
            rc = subprocess.Popen([cfg["claude"], *cfg["args"]], stdin=stdin, stdout=out, stderr=err).wait()
    except OSError as e:
        with open(cfg["err"], "a") as err:
            err.write(f"agent_runner: {e}\n")
        rc = 127
    tmp = cfg["rc"] + ".part"
    Path(tmp).write_text(f"{rc}\n")
    os.replace(tmp, cfg["rc"])
    return rc


# ---------------------------------------------------------------- reading a run

def _read_lines(path: Path) -> list[str]:
    try:
        return path.read_text(errors="replace").splitlines()
    except OSError:
        return []


def _n(x: Any) -> float:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else 0


def _price(msg: dict, prices: Mapping[str, Mapping[str, float]]) -> float:
    model = msg.get("model") or ""
    q = prices.get(model) or prices.get(re.sub(r"-\d{8}$", "", model)) or prices.get("*") or {}
    u = msg.get("usage") or {}
    w1 = _n((u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens"))
    return (_n(u.get("input_tokens")) * _n(q.get("in")) + _n(u.get("output_tokens")) * _n(q.get("out"))
            + _n(u.get("cache_read_input_tokens")) * _n(q.get("cacheRead"))
            + (_n(u.get("cache_creation_input_tokens")) - w1) * _n(q.get("cacheWrite5m"))
            + w1 * _n(q.get("cacheWrite1h"))) / 1e6


def _summarize(lines: Iterable[str], prices: Mapping[str, Mapping[str, float]]):
    """(Summary, Context | None, the session id of the `system` init event, the last event's type)
    of a stream-json: bin/guildery's run_summary_claude, context and learn_session."""
    events = []
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            events.append(e)
    init = next((e.get("session_id") for e in events if e.get("type") == "system" and e.get("subtype") == "init"
                 and e.get("session_id")), "")
    last = events[-1].get("type") or "" if events else ""
    results = [e for e in events if e.get("type") == "result"]
    r = results[-1] if results else None
    # One per API message: stream-json repeats it per content block.
    by_id: dict = {}
    for e in events:
        m = e.get("message") or {}
        if e.get("type") == "assistant" and isinstance(m.get("usage"), dict) and m.get("model") != "<synthetic>":
            by_id[m.get("id")] = m
    msgs = list(by_id.values())
    est = sum(_price(m, prices) for m in msgs)
    mains = [e for e in events if e.get("type") == "assistant" and e.get("parent_tool_use_id") is None]
    mu = (r or {}).get("modelUsage") or {}
    if r is None:
        turns, cost = len(msgs), est
        text = "\n".join(c.get("text", "") for c in ((mains[-1].get("message") or {}).get("content") or [])
                         if isinstance(c, dict) and c.get("type") == "text") if mains else ""
    else:
        turns = 0 if ("modelUsage" in r and not mu) else int(_n(r.get("num_turns")))
        cost = _n(r.get("total_cost_usd"))
        text = r.get("result")
        if text is None:
            text = "\n".join(str(x) for x in (r.get("errors") or []))
    usage = None
    if mu:
        usage = {"in": sum(_n(v.get("inputTokens")) for v in mu.values()), "out": sum(_n(v.get("outputTokens")) for v in mu.values()),
                 "cacheRead": sum(_n(v.get("cacheReadInputTokens")) for v in mu.values()),
                 "cacheWrite": sum(_n(v.get("cacheCreationInputTokens")) for v in mu.values()),
                 "costUsd": cost, "turns": turns,
                 "models": {k: {"costUsd": _n(v.get("costUSD")), "in": _n(v.get("inputTokens")), "out": _n(v.get("outputTokens"))}
                            for k, v in mu.items()}}
    elif msgs:
        models: dict = {}
        for m in msgs:
            d = models.setdefault(m.get("model"), {"costUsd": 0, "in": 0, "out": 0})
            d["costUsd"] += _price(m, prices)
            d["in"] += _n(m["usage"].get("input_tokens"))
            d["out"] += _n(m["usage"].get("output_tokens"))
        usage = {"in": sum(_n(m["usage"].get("input_tokens")) for m in msgs), "out": sum(_n(m["usage"].get("output_tokens")) for m in msgs),
                 "cacheRead": sum(_n(m["usage"].get("cache_read_input_tokens")) for m in msgs),
                 "cacheWrite": sum(_n(m["usage"].get("cache_creation_input_tokens")) for m in msgs),
                 "costUsd": cost, "turns": turns, "models": models}
    summary = Summary(cost=cost, cost_est=est, turns=turns, error=(r or {}).get("is_error") is True,
                      capped=(r or {}).get("subtype") == "error_max_budget_usd", result=text, usage=usage)
    return summary, _context(mains, mu), init, last


def _context(mains: list[dict], mu: dict) -> Optional[Context]:
    ms = [e["message"] for e in mains if isinstance(e.get("message"), dict) and e["message"].get("model") != "<synthetic>"
          and isinstance(e["message"].get("usage"), dict)]
    if not ms:
        return None
    m = ms[-1]
    u, mid = m["usage"], m.get("model") or ""
    tokens = int(sum(_n(u.get(k)) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")))
    window = (mu.get(mid) or {}).get("contextWindow")
    if window is None:
        window = next((v.get("contextWindow") for k, v in mu.items() if k.startswith(mid) or mid.startswith(k)), None)
    return Context(tokens, mid, int(window) if isinstance(window, (int, float)) else None)


def _one_line(s: Any, n: int = 200) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def _tool_text(name: str, inp: Any) -> str:
    inp = inp if isinstance(inp, dict) else {}
    for k in ("description", "i", "command", "file_path", "path", "pattern", "prompt", "url", "query"):
        if inp.get(k):
            return f"{name}: {_one_line(inp[k], 160)}"
    return name


def _steps(path: Path, limit: int, tail_bytes: int) -> list[Step]:
    """The last `limit` meaningful steps of a transcript read from its last `tail_bytes`: what the
    model said, each tool call and a short form of its result (bin/lib/factory.py events)."""
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - tail_bytes))
            raw = f.read().decode(errors="replace").splitlines()
    except OSError:
        return []
    if size > tail_bytes:
        raw = raw[1:]   # the first line is cut
    out: list[Step] = []
    for line in raw:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        typ, at = e.get("type"), e.get("timestamp")
        if typ == "message":   # omp: role user | assistant | toolResult | developer
            out += _omp_steps(e.get("message") or {}, at)
            continue
        content = (e.get("message") or {}).get("content")
        if typ not in ("assistant", "user") or content is None:
            continue
        if isinstance(content, str):
            if typ == "user" and not e.get("isMeta"):
                out.append(Step(at, "prompt", _one_line(content, 400)))
            continue
        for c in content:
            k = c.get("type")
            if k == "text" and c.get("text", "").strip():
                out.append(Step(at, "say" if typ == "assistant" else "prompt", _one_line(c["text"], 400)))
            elif k == "tool_use":
                out.append(Step(at, "tool", _tool_text(c.get("name", "?"), c.get("input"))))
            elif k == "tool_result":
                r = c.get("content")
                if isinstance(r, list):
                    r = " ".join(x.get("text", "") for x in r if isinstance(x, dict))
                out.append(Step(at, "error" if c.get("is_error") else "result", _one_line(r, 160)))
    return out[-limit:]


def _omp_steps(m: dict, at: Any) -> list[Step]:
    role, content = m.get("role"), m.get("content")
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    if role not in ("user", "assistant", "toolResult") or not isinstance(content, list):
        return []
    if role == "toolResult":
        r = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
        return [Step(at, "error" if m.get("isError") else "result", _one_line(r, 160))]
    out = []
    for c in content:
        k = c.get("type")
        if k == "text" and c.get("text", "").strip():
            out.append(Step(at, "say" if role == "assistant" else "prompt", _one_line(c["text"], 400)))
        elif k == "toolCall":
            out.append(Step(at, "tool", _tool_text(c.get("name", "?"), c.get("arguments"))))
    return out


if __name__ == "__main__":
    sys.exit(_supervise(json.loads(sys.argv[1])))
