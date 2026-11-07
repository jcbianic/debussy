"""reap — what a session left running is stopped when it ends (Security,
Director 2026-10-06, thread dept-security-20261006-102504: « make qa doit être
systématiquement arrêté quand on n'en a plus besoin »).

The logic lives in guildery.repository.agent_runner (ClaudeCli.reap, called by `bin/guildery _finish`); this is its command line
and the old module's names, for the operator and tests/lib/test_reap.py:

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
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))   # the guildery package (src/)
from guildery.repository import agent_runner  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402

EVENTS = HOME / "memory/log/events"
PARIS = ZoneInfo("Europe/Paris")
GRACE_S = 5


def candidates(sid: str, runner: int) -> list[int]:
    """Pids carrying the session's id in the runner's cgroup, the runner's lineage left out."""
    return agent_runner._reap_candidates(sid, runner)


def reap(sid: str, runner: int, role: str = "", grace: float = GRACE_S) -> list[dict]:
    """Stop what the session left behind; one event per process killed, also returned ({pid, cmd, signal})."""
    killed = agent_runner._reap(sid, runner, grace)
    for k in killed:
        StateStore(HOME).log("session.reaped", id=sid[:8], session=sid, role=role, pid=k["pid"], cmd=k["cmd"], signal=k["signal"])
    return killed


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit("usage: reap.py <session-id> <runner-pid> [role]")
    for k in reap(sys.argv[1], int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else ""):
        print(f"reaped {k['pid']} ({k['signal']}): {k['cmd']}")
