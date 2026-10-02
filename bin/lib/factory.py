"""factory — what the console's Usine tab reads (imported by bin/console).

The tab answers three questions without opening tick.log: what is running and
what is each session doing right now, what waits in a queue, and why nothing
else starts. Sources, all files:

- Claude Code's own registry of live processes, ~/.claude/sessions/<pid>.json,
  so sessions started outside the Guildery (the Director's own terminal, a
  plugin) show too, marked as such. Their transcripts are
  ~/.claude/projects/<slug>/<session id>.jsonl, written as they go. A legacy
  Guildery record (no `agent`) is one of them: its id is the Claude session id.
- omp (oh-my-pi) processes, which keep no pid registry: found in /proc, their
  transcript is the session file they hold open,
  ~/.omp/agent/sessions/<slug>/<timestamp>_<session id>.jsonl. A Guildery
  record of omp (`agent: omp`) names that session (`session`, several runs of
  one session share it, one running at most) and its file (`transcript`).
- runtime/sessions/*.json: the Guildery's sessions (role, budget, title,
  `worker`: a chantier the drive caps, and scope: the item, release and
  department each works for).
- runtime/drive/state.json: the tick's last decision and its reason (bin/tick).
- runtime/drive/verdict.json: the governor's last drive verdict (governor.md).
- the governor's mailbox and the inbox's per-agent boxes.
- runtime/verify/: the verification queue (bin/verify): depth, the run in the slot, waits.
"""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import verify_queue as VQ   # bin/lib/verify_queue.py: the single-slot verification queue

CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
OMP = Path(os.environ.get("PI_CODING_AGENT_DIR") or Path.home() / ".omp/agent")
RECORDS = Path(__file__).resolve().parents[2] / "runtime/sessions"   # bin/guildery's session records
TAIL_BYTES = 256_000
QUIET_S = 600   # a running session silent this long is flagged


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


def _cmdline(pid: int) -> list[str]:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
    except OSError:
        return []


def transcript(sid: str) -> Path | None:
    """The transcript of a Guildery record id (an omp record: its session's
    file), an omp session id, or a Claude Code session id (a legacy record's id)."""
    if not re.fullmatch(r"[0-9a-f-]{36}", sid or ""):
        return None
    rec = _read_json(RECORDS / f"{sid}.json") or {}
    if rec.get("agent") == "omp":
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
    """Epoch start time of a process, from /proc (stat field 22, in clock ticks since boot)."""
    try:
        ticks = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
        btime = next(int(l.split()[1]) for l in Path("/proc/stat").read_text().splitlines() if l.startswith("btime "))
    except (OSError, ValueError, IndexError, StopIteration):
        return None
    return btime + ticks / os.sysconf("SC_CLK_TCK")


def _omp_processes() -> list[tuple[int, list[str], Path | None]]:
    """Live omp agents (not their __omp_worker_* helpers), each with the session
    file it holds open (None with --no-session)."""
    root = OMP / "sessions"
    out = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        argv = _cmdline(int(d.name))
        if not any(os.path.basename(a) == "omp" for a in argv[:2]) or any(a.startswith("__omp_") for a in argv):
            continue
        files = []
        try:
            for fd in (d / "fd").iterdir():
                t = Path(os.readlink(fd))
                if t.suffix == ".jsonl" and t.parent.parent == root:   # not a subagent's <session>/<Agent>.jsonl
                    files.append(t)
        except OSError:
            pass
        out.append((int(d.name), argv, max(files, key=lambda p: p.stat().st_mtime) if files else None))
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


def _omp_rows(home: Path, ours: dict) -> list[dict]:
    """ours: the running Guildery records by omp session id."""
    rows = []
    for pid, argv, tr in _omp_processes():
        meta = _omp_meta(tr) if tr else {}
        try:
            cwd = meta.get("cwd") or os.readlink(f"/proc/{pid}/cwd")
        except OSError:
            cwd = ""
        sid = meta.get("id") or ""
        g = ours.get(sid) if sid else None
        start = _proc_start(pid)
        rows.append({
            "pid": pid, "session_id": sid, "cwd": cwd, "agent": "omp", "kind": None, "entrypoint": None,
            "started_at": start and _iso(start), "title": (g or {}).get("title") or meta.get("title"),
            "governed": bool(g), "role": (g or {}).get("role"), "scope": (g or {}).get("scope") or {},
            "worker": bool((g or {}).get("worker")), "gid": (g or {}).get("id"),
            "model": (g or {}).get("model") or meta.get("model") or next((argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--model"), ""),
            "headless": "-p" in argv or "--print" in argv, "in_home": cwd.startswith(str(home)),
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


def host_sessions(guildery_sessions: list[dict], home: Path) -> list[dict]:
    """Every live Claude Code or omp process on this machine, Guildery or not.
    A Claude process is a legacy record's by id; an omp process is the running
    record's of its session. gid: that record's id."""
    ours = {s["id"]: s for s in guildery_sessions if not s.get("agent")}
    by_session = {s["session"]: s for s in guildery_sessions if s.get("agent") and s.get("session") and s.get("status") == "running"}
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
        tr = transcript(sid)
        rows.append({
            "pid": pid, "session_id": sid, "cwd": cwd, "agent": "claude", "kind": reg.get("kind"), "entrypoint": reg.get("entrypoint"),
            "started_at": _iso(reg["startedAt"] / 1000) if reg.get("startedAt") else None, "title": (g or {}).get("title"),
            "governed": bool(g), "role": g["role"] if g else (name.removeprefix("guildery:") or None),
            "scope": (g or {}).get("scope") or {},
            "worker": bool((g or {}).get("worker")), "gid": (g or {}).get("id"),
            "model": (g or {}).get("model") or next((argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--model"), ""),
            "headless": "-p" in argv, "in_home": cwd.startswith(str(home)),
            **_activity(tr),
            "resume": f"cd {cwd} && claude --resume {sid}",
        })
    rows += _omp_rows(home, by_session)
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


def factory(guildery_sessions: list[dict], home: Path, runtime: Path, mail: Path, inbox: Path) -> dict:
    return {
        "host": host_sessions(guildery_sessions, home),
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
    out += [tr for _, _, tr in _omp_processes() if tr]
    return out
