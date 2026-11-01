"""factory — what the console's Usine tab reads (imported by bin/console).

The tab answers three questions without opening tick.log: what is running and
what is each session doing right now, what waits in a queue, and why nothing
else starts. Sources, all files:

- Claude Code's own registry of live processes, ~/.claude/sessions/<pid>.json,
  so sessions started outside the Guildery (the Director's own terminal, a
  plugin) show too, marked as such. Their transcripts are
  ~/.claude/projects/<slug>/<session id>.jsonl, written as they go. A Guildery
  record of Claude Code (`agent: claude`, proposal 2026-10-31-d14) names its
  session (`session`: the first run's record id, several runs of one session
  share it, one running at most); a legacy record (no `agent`, before
  2026-10-02) is its session by its own id.
- omp (oh-my-pi) processes, which keep no pid registry: found in /proc (none,
  macOS: through ps, and one lsof for the file each holds open and its cwd),
  their transcript is the session file they hold open,
  ~/.omp/agent/sessions/<slug>/<timestamp>_<session id>.jsonl. A Guildery
  record of omp (`agent: omp`, 2026-10-02 to proposal 2026-10-31-d14) names
  that session (`session`) and its file (`transcript`).
- runtime/sessions/*.json: the Guildery's sessions (role, budget, title,
  `worker`: a chantier the drive caps, and scope: the item, release and
  department each works for).
- runtime/drive/state.json: the tick's last decision and its reason (bin/tick).
- runtime/drive/verdict.json: the governor's last drive verdict (governor.md).
- the governor's mailbox and the inbox's per-agent boxes.
- each agent's mail, received and handled (mail_log, a department's page):
  runtime/mailboxes/governor and its processed/, the inbox's messages `to:` an
  agent from another agent, and the boxes nobody reads (runtime/mailboxes/<x>
  but governor's: `bin/guildery send <x>` without --thread), flagged orphan.
- runtime/verify/: the verification queue (bin/verify): depth, the run in the slot, waits.
"""
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import verify_queue as VQ   # bin/lib/verify_queue.py: the single-slot verification queue
from roster import roster_path   # bin/lib/roster.py: the instance's departments, else the engine's

CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
OMP = Path(os.environ.get("PI_CODING_AGENT_DIR") or Path.home() / ".omp/agent")
RECORDS = Path(__file__).resolve().parents[2] / "runtime/sessions"   # bin/guildery's session records
TAIL_BYTES = 256_000
QUIET_S = 600   # a running session silent this long is flagged
PROC = Path("/proc")   # absent (macOS): processes are read through ps


def _read_json(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).astimezone().isoformat(timespec="seconds")


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _ps(*args: str) -> str:
    """ps's output (LC_ALL=C: English dates), "" if it fails: the reader where there is no /proc."""
    try:
        return subprocess.run(["ps", *args], capture_output=True, text=True, timeout=5,
                              env={**os.environ, "LC_ALL": "C"}).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _cmdline(pid: int) -> list[str]:
    if not PROC.is_dir():   # ps's command line, split on spaces (an argument with one is cut)
        return _ps("-o", "command=", "-p", str(pid)).split()
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
    except OSError:
        return []


def transcript(sid: str) -> Path | None:
    """The transcript of a Guildery record id (an omp or Claude Code record:
    its session's file), an omp session id, or a Claude Code session id."""
    if not re.fullmatch(r"[0-9a-f-]{36}", sid or ""):
        return None
    rec = _read_json(RECORDS / f"{sid}.json") or {}
    if rec.get("agent") in ("omp", "claude"):
        if rec.get("transcript") and Path(rec["transcript"]).is_file():
            return Path(rec["transcript"])
        sid = rec.get("session") or ""
        if not re.fullmatch(r"[0-9a-f-]{36}", sid):
            return None
    hits = list((CLAUDE / "projects").glob(f"*/{sid}.jsonl")) + list((OMP / "sessions").glob(f"*/*_{sid}.jsonl"))
    return max(hits, key=lambda p: p.stat().st_mtime) if hits else None


def _one_line(s, n=200) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def _tool_text(name: str, inp: dict) -> str:
    """The part of a tool call that says what it does."""
    inp = inp or {}
    for k in ("description", "i", "command", "file_path", "path", "pattern", "prompt", "url", "query"):
        if inp.get(k):
            return f"{name}: {_one_line(inp[k], 160)}"
    return name


def events(path: Path, limit: int = 40, tail_bytes: int = TAIL_BYTES) -> list[dict]:
    """The last `limit` meaningful steps of a transcript: what the model said,
    each tool call and a short form of its result."""
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - tail_bytes))
            raw = f.read().decode(errors="replace").splitlines()
    except OSError:
        return []
    if size > tail_bytes:
        raw = raw[1:]   # first line is cut
    out = []
    for line in raw:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        typ, at = e.get("type"), e.get("timestamp")
        if typ == "message":   # omp: role user | assistant | toolResult | developer (harness reminders)
            out += _omp_steps(e.get("message") or {}, at)
            continue
        content = (e.get("message") or {}).get("content")
        if typ not in ("assistant", "user") or content is None:
            continue
        if isinstance(content, str):
            if typ == "user" and not e.get("isMeta"):
                out.append({"at": at, "kind": "prompt", "text": _one_line(content, 400)})
            continue
        for c in content:
            k = c.get("type")
            if k == "text" and c.get("text", "").strip():
                out.append({"at": at, "kind": "say" if typ == "assistant" else "prompt", "text": _one_line(c["text"], 400)})
            elif k == "tool_use":
                out.append({"at": at, "kind": "tool", "text": _tool_text(c.get("name", "?"), c.get("input"))})
            elif k == "tool_result":
                r = c.get("content")
                if isinstance(r, list):
                    r = " ".join(x.get("text", "") for x in r if isinstance(x, dict))
                out.append({"at": at, "kind": "error" if c.get("is_error") else "result", "text": _one_line(r, 160)})
    return out[-limit:]


def _omp_steps(m: dict, at) -> list[dict]:
    role, content = m.get("role"), m.get("content")
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    if role not in ("user", "assistant", "toolResult") or not isinstance(content, list):
        return []
    if role == "toolResult":
        r = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
        return [{"at": at, "kind": "error" if m.get("isError") else "result", "text": _one_line(r, 160)}]
    out = []
    for c in content:
        k = c.get("type")
        if k == "text" and c.get("text", "").strip():
            out.append({"at": at, "kind": "say" if role == "assistant" else "prompt", "text": _one_line(c["text"], 400)})
        elif k == "toolCall":
            out.append({"at": at, "kind": "tool", "text": _tool_text(c.get("name", "?"), c.get("arguments"))})
    return out


def _proc_start(pid: int) -> float | None:
    """Epoch start time of a process, from /proc (stat field 22, in clock ticks since boot);
    no /proc: ps's lstart, to the second."""
    if not PROC.is_dir():
        try:
            return datetime.strptime(" ".join(_ps("-o", "lstart=", "-p", str(pid)).split()), "%a %b %d %H:%M:%S %Y").timestamp()
        except ValueError:
            return None
    try:
        ticks = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
        btime = next(int(l.split()[1]) for l in Path("/proc/stat").read_text().splitlines() if l.startswith("btime "))
    except (OSError, ValueError, IndexError, StopIteration):
        return None
    return btime + ticks / os.sysconf("SC_CLK_TCK")


def _held(pids: list[int]) -> dict[int, tuple[list[Path], str]]:
    """Per process, the files it holds open and its cwd: /proc/<pid>/fd and
    /proc/<pid>/cwd; no /proc (macOS): one lsof for them all (no lsof: nothing)."""
    out: dict[int, tuple[list[Path], str]] = {}
    if PROC.is_dir():
        for pid in pids:
            files = []
            try:
                for fd in (PROC / str(pid) / "fd").iterdir():
                    files.append(Path(os.readlink(fd)))
            except OSError:
                pass
            try:
                cwd = os.readlink(PROC / str(pid) / "cwd")
            except OSError:
                cwd = ""
            out[pid] = (files, cwd)
        return out
    if not pids:
        return out
    try:   # -F: one field per line, p<pid> then per descriptor f<fd>, t<type>, n<name>
        lines = subprocess.run(["lsof", "-w", "-a", "-p", ",".join(map(str, pids)), "-Fpftn"],
                               capture_output=True, text=True, timeout=10).stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        return out
    pid, fd = None, None
    for line in lines:
        tag, val = line[:1], line[1:]
        if tag == "p" and val.isdigit():
            pid, fd = int(val), None
            out[pid] = ([], "")
        elif tag == "f":
            fd = val
        elif tag == "n" and pid is not None:
            files, cwd = out[pid]
            if fd == "cwd":
                out[pid] = (files, val)
            else:
                files.append(Path(val))
    return out


def _omp_processes() -> list[tuple[int, list[str], Path | None, str]]:
    """Live omp agents (not their __omp_worker_* helpers), each with the session
    file it holds open (None with --no-session) and its cwd ("" unknown)."""
    root = OMP / "sessions"
    if PROC.is_dir():
        procs = ((int(d.name), _cmdline(int(d.name))) for d in PROC.iterdir() if d.name.isdigit())
    else:   # one ps for them all
        procs = ((int(p), rest.split()) for p, _, rest in (l.strip().partition(" ") for l in _ps("-A", "-o", "pid=,command=").splitlines())
                 if p.isdigit())
    agents = [(pid, argv) for pid, argv in procs
              if any(os.path.basename(a) == "omp" for a in argv[:2]) and not any(a.startswith("__omp_") for a in argv)]
    held = _held([pid for pid, _ in agents])
    out = []
    for pid, argv in agents:
        files, cwd = held.get(pid, ([], ""))
        files = [t for t in files if t.suffix == ".jsonl" and t.parent.parent == root]   # not a subagent's <session>/<Agent>.jsonl
        out.append((pid, argv, max(files, key=lambda p: p.stat().st_mtime) if files else None, cwd))
    return out


def _omp_meta(path: Path) -> dict:
    """id, cwd and title from the session header; the model last switched to."""
    meta = {}
    try:
        with path.open("rb") as f:
            head = f.read(32_000).decode(errors="replace").splitlines()[:-1]
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 64_000))
            tail = f.read().decode(errors="replace").splitlines()[1:]
    except OSError:
        return meta
    for line in head + tail:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        t = e.get("type")
        if t == "session":
            meta.update(id=e.get("id"), cwd=e.get("cwd"), title=meta.get("title") or e.get("title"))
        elif t in ("title", "title_change") and e.get("title"):
            meta["title"] = e["title"]
        elif t == "model_change" and e.get("model"):
            meta["model"] = e["model"].rsplit("/", 1)[-1]
    return meta


def _omp_rows(ours: dict, mine) -> list[dict]:
    """ours: the running Guildery records by omp session id; mine: is a cwd the instance's."""
    rows = []
    for pid, argv, tr, pcwd in _omp_processes():
        meta = _omp_meta(tr) if tr else {}
        cwd = meta.get("cwd") or pcwd
        sid = meta.get("id") or ""
        g = ours.get(sid) if sid else None
        if not g and not mine(cwd):
            continue
        start = _proc_start(pid)
        rows.append({
            "pid": pid, "session_id": sid, "cwd": cwd, "agent": "omp", "kind": None, "entrypoint": None,
            "started_at": start and _iso(start), "title": (g or {}).get("title") or meta.get("title"),
            "governed": bool(g), "role": (g or {}).get("role"), "scope": (g or {}).get("scope") or {},
            "worker": bool((g or {}).get("worker")), "gid": (g or {}).get("id"),
            "model": (g or {}).get("model") or meta.get("model") or next((argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--model"), ""),
            "headless": "-p" in argv or "--print" in argv,
            **_activity(tr),
            "resume": f"cd {cwd} && omp --resume {sid}" if sid else "",
        })
    return rows


def _activity(tr: Path | None) -> dict:
    """What a live session's transcript says about now. busy: the model owes
    the next step (its last step is a tool call, a tool result or a prompt, not
    its own answer) and the transcript moved within QUIET_S; otherwise it waits
    for its user (or is stuck: see quiet)."""
    last = events(tr, limit=1, tail_bytes=64_000) if tr else []
    mtime = tr.stat().st_mtime if tr else None
    quiet = bool(mtime and datetime.now().timestamp() - mtime > QUIET_S)
    last = last[-1] if last else None
    return {"last": last, "active_at": mtime and _iso(mtime), "quiet": quiet,
            "busy": bool(last and last["kind"] != "say" and not quiet)}


def _instance_dirs(home: Path, roots: list[Path]):
    """A cwd → is it this instance's: under a root (GUILDERY_HOME, INKLYNE_DIR)
    or one of its git worktrees, or a sibling worktree of the home (<home>-*).
    Real paths on both sides (macOS: /tmp is /private/tmp)."""
    dirs = set()
    for r in roots:
        dirs.add(os.path.realpath(r))
        try:
            wt = subprocess.run(["git", "-C", str(r), "worktree", "list", "--porcelain"],
                                capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            wt = ""
        dirs.update(os.path.realpath(l[len("worktree "):]) for l in wt.splitlines() if l.startswith("worktree "))
    sibling = os.path.realpath(home) + "-"

    def mine(cwd: str) -> bool:
        if not cwd:
            return False
        c = os.path.realpath(cwd)
        return c.startswith(sibling) or any(c == d or c.startswith(d + os.sep) for d in dirs)
    return mine


def host_sessions(guildery_sessions: list[dict], home: Path, roots: list[Path]) -> list[dict]:
    """The live Claude Code or omp processes of this instance: governed (a
    record knows the session) or working in its directories (_instance_dirs);
    another repository's are neither listed nor read. A Claude process is the
    running `agent: claude` record's of its session, or a legacy record's by
    id; an omp process is the running record's of its session. gid: that
    record's id."""
    mine = _instance_dirs(home, roots)
    running = [s for s in guildery_sessions if s.get("session") and s.get("status") == "running"]
    ours = {s["id"]: s for s in guildery_sessions if not s.get("agent")}
    ours |= {s["session"]: s for s in running if s.get("agent") == "claude"}
    by_session = {s["session"]: s for s in running if s.get("agent") == "omp"}
    rows = []
    for f in (CLAUDE / "sessions").glob("*.json"):
        reg = _read_json(f) or {}
        pid, sid = reg.get("pid"), reg.get("sessionId")
        if not pid or not sid or not _alive(int(pid)):
            continue
        argv = _cmdline(int(pid))
        if argv and "claude" not in os.path.basename(argv[0]) and not any("claude" in a for a in argv[:2]):
            continue   # pid reused by something else
        name = next((argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--name"), "")
        g = ours.get(sid)
        cwd = reg.get("cwd") or ""
        if not g and not mine(cwd):
            continue
        tr = transcript(sid)
        rows.append({
            "pid": pid, "session_id": sid, "cwd": cwd, "agent": "claude", "kind": reg.get("kind"), "entrypoint": reg.get("entrypoint"),
            "started_at": _iso(reg["startedAt"] / 1000) if reg.get("startedAt") else None, "title": (g or {}).get("title"),
            "governed": bool(g), "role": g["role"] if g else (name.removeprefix("guildery:") or None),
            "scope": (g or {}).get("scope") or {},
            "worker": bool((g or {}).get("worker")), "gid": (g or {}).get("id"),
            "model": (g or {}).get("model") or next((argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--model"), ""),
            "headless": "-p" in argv,
            **_activity(tr),
            "resume": f"cd {cwd} && claude --resume {sid}",
        })
    rows += _omp_rows(by_session, mine)
    # Guildery sessions first (workers before conversations), then the rest.
    rows.sort(key=lambda r: (not r["governed"], not r["worker"], r["started_at"] or ""))
    return rows


def _mail_item(p: Path) -> dict:
    try:
        text = p.read_text(errors="replace")
    except OSError:
        text = ""
    m = re.search(r"^from:\s*(\S+)", text, re.M)
    body = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)
    body = re.sub(r"^from:.*\n", "", body).strip()
    return {"name": p.name, "from": m.group(1) if m else "", "at": _iso(p.stat().st_mtime),
            "text": _one_line(body.split("\n\n")[0], 240)}


def queues(mail: Path, inbox: Path, runtime: Path) -> dict:
    gov = sorted(mail.glob("*.md"), key=lambda p: p.stat().st_mtime) if mail.is_dir() else []
    boxes = []
    for d in sorted(inbox.glob("to-*")):
        files = sorted(d.glob("*.md"), key=lambda p: p.stat().st_mtime)
        if not files:
            continue
        agent = d.name[3:]
        spawned = set((runtime / f"to-{agent}.spawned").read_text().split()) if (runtime / f"to-{agent}.spawned").exists() else set()
        boxes.append({"agent": agent, "count": len(files), "oldest": _iso(files[0].stat().st_mtime),
                      "stuck": sum(1 for f in files if str(f) in spawned),   # a turn ran and left them unfiled
                      "items": [_mail_item(f) for f in files[:5]]})
    return {"governor": [_mail_item(p) for p in gov], "inbox": boxes, "verify": VQ.snapshot(runtime)}


SID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")   # a session record id
NAMED = ("drive", "sweep", "digest", "auto", "land", "budget")   # the loop's own mail, named after its sender
INBOX_SCAN = 300   # the inbox's processed/: only its last file names (timestamped) are read
_PARSED: dict = {}   # path → ((mtime_ns, size), parsed): a mail is read again only once it changed


def _mail_parse(p: Path) -> dict | None:
    """A mail's header (frontmatter, or a bare `from: x` line, the tick's mail)
    and its first paragraph; at: its header's `at`, else its mtime."""
    try:
        st = p.stat()
        if (hit := _PARSED.get(str(p))) and hit[0] == (st.st_mtime_ns, st.st_size):
            return hit[1]
        text = p.read_text(errors="replace")
    except OSError:
        return None
    meta, body = {}, text
    if m := re.match(r"---\n(.*?)\n---\n?", text, re.S):
        body = text[m.end():]
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
    elif m := re.match(r"from:\s*(\S+)[^\n]*\n", text):
        meta["from"], body = m.group(1), text[m.end():]
    try:
        at = datetime.fromisoformat(meta.get("at", "")).timestamp()
    except ValueError:
        at = st.st_mtime
    if len(_PARSED) > 5000:   # moved and gone mails: the cache restarts rather than grows
        _PARSED.clear()
    parsed = {"meta": meta, "first": _one_line(body.strip().split("\n\n")[0], 240), "at": at}
    _PARSED[str(p)] = ((st.st_mtime_ns, st.st_size), parsed)
    return parsed


def _sender(p: Path, meta: dict, first: str, sessions: Path) -> str:
    """Who sent it, readable: the loop's name (drive, sweep…) or a department,
    the `[@dept]` a session's hand-off starts with, else that session's role."""
    f = meta.get("from", "")
    if f and not SID.fullmatch(f):
        return f
    if m := re.match(r"\d{8}T\d{4,6}-([a-z]+)", p.name):
        if m[1] in NAMED:
            return m[1]
    if m := re.match(r"\[@([a-z][a-z0-9-]*)\]", first):
        return m[1]
    rec = _read_json(sessions / f"{f}.json") if f else None
    return (rec or {}).get("role") or f[:8] or "?"


def _newest(d: Path, n: int, skip: str = "") -> list[Path]:
    """The last n mails of a box by name (timestamped), but those ending in skip."""
    try:
        names = sorted(x for x in os.listdir(d) if x.endswith(".md") and not x.startswith("."))[-n:]
    except OSError:
        return []
    return [d / x for x in names if not (skip and x.endswith(skip))]


def _mail_entries(agent: str, runtime: Path, inbox: Path, n: int) -> list[tuple]:
    """(path, box, pending, orphan, parsed) of an agent's mail, pending and
    orphan first, then the newest; at most n."""
    home, boxes = runtime.parent, runtime / "mailboxes"
    cands = []   # (path, pending, orphan, from the inbox)
    if agent == "governor":
        cands += [(p, True, False, False) for p in _newest(boxes / "governor", n)]
        cands += [(p, False, False, False) for p in _newest(boxes / "governor/processed", n)]
        # A box of no department (a chantier's role): nobody reads it either, the governor's page shows it.
        ids = {d.get("id") for d in (_read_json(roster_path(home)) or {}).get("departments", [])}
        if boxes.is_dir():
            cands += [(p, False, True, False) for d in sorted(boxes.iterdir())
                      if d.is_dir() and d.name != "governor" and d.name not in ids for p in _newest(d, n)]
    else:
        cands += [(p, False, True, False) for p in _newest(boxes / agent, n)]
    # The inbox: what another agent sent it (the console's own, -director.md, are the Director's, in his threads).
    cands += [(p, True, False, True) for p in _newest(inbox / f"to-{agent}", n, "-director.md")]
    cands += [(p, False, False, True) for p in _newest(inbox / "processed", INBOX_SCAN, "-director.md")]
    out = []
    for p, pending, orphan, inb in cands:
        m = _mail_parse(p)
        if not m:
            continue
        if inb and (m["meta"].get("to") != agent or m["meta"].get("from", "director") == "director"):
            continue
        out.append((p, os.path.relpath(p.parent, home), pending, orphan, m))
    out.sort(key=lambda e: (e[2] or e[3], e[4]["at"]), reverse=True)
    return out[:n]


def mail_log(agent: str, runtime: Path, inbox: Path, sessions: Path, n: int = 30) -> list[dict]:
    """An agent's mail, received and handled (its department page): the first
    paragraph of each; the whole text on demand (mail_text)."""
    return [{"name": p.name, "box": box, "at": _iso(m["at"]), "pending": pending, "orphan": orphan,
             "from": _sender(p, m["meta"], m["first"], sessions), "text": m["first"]}
            for p, box, pending, orphan, m in _mail_entries(agent, runtime, inbox, n)]


def mail_text(agent: str, name: str, runtime: Path, inbox: Path, n: int = 30) -> dict | None:
    """One mail of an agent's listing, whole: found by name among that listing,
    never a path built from the request."""
    for p, box, *_ in _mail_entries(agent, runtime, inbox, n):
        if p.name == name:
            try:
                return {"name": name, "box": box, "text": p.read_text(errors="replace")[:200_000]}
            except OSError:
                return None
    return None


def factory(guildery_sessions: list[dict], home: Path, runtime: Path, mail: Path, inbox: Path, roots: list[Path]) -> dict:
    """roots: the instance's directories (GUILDERY_HOME, INKLYNE_DIR), whose sessions the Usine shows."""
    return {
        "host": host_sessions(guildery_sessions, home, roots),
        "tick": _read_json(runtime / "drive/state.json"),
        "verdict": _read_json(runtime / "drive/verdict.json"),
        "queues": queues(mail, inbox, runtime),
    }


def watched() -> list[Path]:
    """Files whose change should push a new state: live transcripts."""
    out = []
    for f in (CLAUDE / "sessions").glob("*.json"):
        reg = _read_json(f) or {}
        if reg.get("sessionId") and reg.get("pid") and _alive(int(reg["pid"])):
            if tr := transcript(reg["sessionId"]):
                out.append(tr)
    out += [tr for _, _, tr, _ in _omp_processes() if tr]
    return out
