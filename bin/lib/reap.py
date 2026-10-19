"""reap — what a session left running is stopped when it ends (Security,
Director 2026-10-06, thread dept-security-20261006-102504: « make qa doit être
systématiquement arrêté quand on n'en a plus besoin »).

bin/guildery's runner calls it once omp has exited, before _finish:

    python3 bin/lib/reap.py <session-id> <runner-pid> [role]

A process is killed when all hold:
  - its environment (/proc/<pid>/environ, readable by us) carries
    GUILDERY_SESSION_ID=<session-id>: the runner sets it, every process omp
    starts inherits it, a child session gets its own;
  - its cgroup (/proc/<pid>/cgroup) is the runner's: what runs in a unit of its
    own (bin/stack's guildery-stack@ and transient guildery-stack-* services, the
    verify worker's guildery-verify-worker-*, the serve-demo service, the
    console) is spared;
  - it is neither the runner, one of its ancestors, nor one of its descendants
    (the watcher, this reaper): omp's leftovers are orphans by then.
Never by name, never by port. SIGTERM, then SIGKILL to whoever is still there
after GRACE_S. One session.reaped event per process killed, in
memory/log/events/<Paris day>.jsonl. Signals go through a pidfd taken while the
match was checked: a pid reused meanwhile is never hit.
"""
import json
import os
import select
import signal
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = Path(__file__).resolve().parents[2]
EVENTS = HOME / "memory/log/events"
PARIS = ZoneInfo("Europe/Paris")
GRACE_S = 5
CMD_HEAD = 200   # characters of the command line an event keeps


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


def _pids() -> list[int]:
    return [int(n) for n in os.listdir("/proc") if n.isdigit()]


def candidates(sid: str, runner: int) -> list[int]:
    """Pids carrying the session's id in the runner's cgroup, the runner's
    lineage (ancestors, itself, descendants) left out. [] when the runner's
    cgroup can't be read: no reference, no kill."""
    own = _read(f"/proc/{runner}/cgroup")
    if not own:
        return []
    var = f"GUILDERY_SESSION_ID={sid}".encode()
    pids = _pids()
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


def _cmdline(pid: int) -> str:
    raw = _read(f"/proc/{pid}/cmdline") or b""
    return raw.replace(b"\0", b" ").decode(errors="replace").strip()[:CMD_HEAD]


def _event(sid: str, role: str, pid: int, cmd: str, sig: str) -> None:
    now = datetime.now(PARIS)
    EVENTS.mkdir(parents=True, exist_ok=True)
    line = {"ts": now.isoformat(timespec="seconds"), "kind": "session.reaped", "id": sid[:8],
            "session": sid, "role": role, "pid": pid, "cmd": cmd, "signal": sig}
    with open(EVENTS / f"{now:%Y-%m-%d}.jsonl", "a") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def reap(sid: str, runner: int, role: str = "", grace: float = GRACE_S) -> list[dict]:
    """Stop what the session left behind; one event per process killed, also
    returned ({pid, cmd, signal})."""
    var = f"GUILDERY_SESSION_ID={sid}".encode()
    own = _read(f"/proc/{runner}/cgroup")
    held = {}   # pid → (pidfd, cmdline)
    for p in candidates(sid, runner):
        try:
            fd = os.pidfd_open(p)
        except OSError:
            continue
        # Still the process that matched (the pid may have been reused).
        if not _carries(p, var) or _read(f"/proc/{p}/cgroup") != own:
            os.close(fd)
            continue
        cmd = _cmdline(p)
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
        _event(sid, role, p, cmd, sig)
        killed.append({"pid": p, "cmd": cmd, "signal": sig})
    return killed


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit("usage: reap.py <session-id> <runner-pid> [role]")
    for k in reap(sys.argv[1], int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else ""):
        print(f"reaped {k['pid']} ({k['signal']}): {k['cmd']}")
