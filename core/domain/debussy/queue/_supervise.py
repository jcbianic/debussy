"""_supervise: the small process that runs one job's command, guards the memory of its tree, and writes its return code, once, when it ends.

`Local` starts it by its path (`python _supervise.py <config json>`), in its own process group, so it imports nothing of Debussy: a job's
start pays for the standard library only. A job whose supervisor is gone and whose `.rc` is missing is a lost one.

Every `every` seconds it reads the processes (`ps`) and weighs the job's tree, by the sum of their RSS: the command's descendants, its own
process group (the command's, once Local started it as a leader), and every process it has already seen, a pid and its start time, even once
a parent's death handed it to init. The most it weighed is the peak, kept in `<job>.mem` (JSON, replaced atomically at each rise and at the
end) with `stopped_by`. Past `mem_mib` (0: no limit) the whole tree is SIGKILLed, pid by pid (a group kill would take the supervisor too),
and the job ends with 137 and `stopped_by` `memory`. The command, and so all it starts, runs `nice` steps nicer (`cfg["nice"]`, `os.nice` in the child before it execs: no thread here, so `preexec_fn` is
safe); the supervisor keeps the priority of whoever started it, so the guard is not starved when the machine is saturated. A failed read kills nothing: that turn is skipped, a mute guard being better than a
false stop. `<job>.rc` is written last.

On SIGTERM (the queue cancels or expires the job) it stops the tree it knows, whatever the command does: SIGTERM to each member, `grace`
seconds, then SIGKILL to whoever is left (the tree read again), and it ends with 143. A process that was born and gone between two
readings was never seen: that is the limit.

It lives as long as its job: it imports subprocess (it reads `ps` and waits with a timeout), no pathlib, no typing (its annotations,
never evaluated, are the checker's)."""

import contextlib
import json
import os
import shlex
import signal
import subprocess
import sys
import time

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import Any

Row = tuple[int, int, int, int, str]  # pid, ppid, pgid, rss (KiB), start time (opaque: it tells a pid's reuse)
KILLED = 137
TERMINATED = 143


def read_processes() -> list[Row] | None:
    """Every process, or None when `ps` could not be read."""
    try:
        done = subprocess.run(
            ["ps", "-A", "-o", "pid=,ppid=,pgid=,rss=,lstart="],
            capture_output=True,
            text=True,
            env={**os.environ, "LC_ALL": "C"},
            stdin=subprocess.DEVNULL,
            timeout=10,
        )
    except OSError, subprocess.SubprocessError:
        return None
    if done.returncode != 0:
        return None
    rows: list[Row] = []
    for line in done.stdout.splitlines():
        parts = line.split(maxsplit=4)
        if len(parts) == 5:
            try:
                rows.append((int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3]), parts[4].strip()))
            except ValueError:
                continue
    return rows


class Tree:
    """What the supervisor holds for the job's: the members seen so far, and the peak of their weight."""

    def __init__(self, me: int, group: int):
        self.me, self.group = me, group
        self.seen: set[tuple[int, str]] = set()
        self.peak_kib = 0

    def members(self, rows: list[Row]) -> list[Row]:
        children: dict[int, list[Row]] = {}
        for row in rows:
            children.setdefault(row[1], []).append(row)
        found = {row[0] for row in rows if row[2] == self.group}
        stack = [self.me, *found]  # the descendants of the supervisor and of the group's members, each once
        while stack:
            for row in children.get(stack.pop(), []):
                if row[0] not in found:
                    found.add(row[0])
                    stack.append(row[0])
        found |= {row[0] for row in rows if (row[0], row[4]) in self.seen}
        found.discard(self.me)
        members = [row for row in rows if row[0] in found]
        self.seen |= {(row[0], row[4]) for row in members}
        return members

    def weigh(self, rows: list[Row]) -> tuple[list[Row], int]:
        members = self.members(rows)
        kib = sum(row[3] for row in members)
        self.peak_kib = max(self.peak_kib, kib)
        return members, kib


def replace(path: str, text: str) -> None:
    """`path` holds `text`, written whole: a reader finds the former text or the new one, never half of it."""
    with open(path + ".tmp", "w") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def write_mem(path: str, peak_mib: int, stopped_by: str) -> None:
    replace(path, json.dumps({"peak_mib": peak_mib, "stopped_by": stopped_by}))


def kill_all(tree: Tree) -> None:
    """SIGKILL every member of the tree, again while the next reading still finds some (a fork may race the first round)."""
    for _ in range(5):
        rows = read_processes()
        members = tree.members(rows) if rows is not None else []
        if not members:
            return
        for row in members:
            with contextlib.suppress(OSError):
                os.kill(row[0], signal.SIGKILL)
        time.sleep(0.05)


def stop_tree(tree: Tree, proc: subprocess.Popen[bytes], grace: float) -> None:
    """SIGTERM every member of the tree, once each; after `grace` seconds, or as soon as none is left, SIGKILL the rest."""
    deadline, told = time.monotonic() + grace, set[tuple[int, str]]()
    while True:
        proc.poll()  # reaps the command, a zombie of ours the tree would otherwise keep
        rows = read_processes()
        members = tree.members(rows) if rows is not None else []
        if rows is not None and not members:
            return
        for row in members:
            if (row[0], row[4]) not in told:
                told.add((row[0], row[4]))
                with contextlib.suppress(OSError):
                    os.kill(row[0], signal.SIGTERM)
        if time.monotonic() >= deadline:
            break
        time.sleep(0.05)
    kill_all(tree)


def supervise(cfg: dict[str, Any]) -> int:
    """Run the command with its output and its errors into one file, weigh its tree, then write its return code (127: no such command)."""
    limit_kib, every = cfg["mem_mib"] << 10, cfg["every"]
    asked: list[bool] = []  # raised by SIGTERM, read by the loop: the handler does nothing else
    signal.signal(signal.SIGTERM, lambda *_: asked.append(True))
    with open(cfg["out"], "wb") as out:
        try:
            proc = subprocess.Popen(
                shlex.split(cfg["command"]),
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                cwd=cfg["cwd"] or None,
                preexec_fn=lambda: os.nice(cfg["nice"]),  # in the child only: it and all it starts run nicer, the supervisor does not
            )
        except OSError as e:
            out.write(f"{e}\n".encode())
            return finish(cfg, 127, None, "")
        tree, written, stopped_by = Tree(os.getpid(), os.getpgid(0)), -1, ""
        while True:
            try:
                rc: int | None = proc.wait(timeout=every)
            except subprocess.TimeoutExpired:
                rc = None
            if asked:  # before the normal end: the tree goes first, whatever the command did meanwhile
                stop_tree(tree, proc, cfg["grace"])
                proc.wait()
                rc = TERMINATED
                break
            if rc is not None:
                break
            rows = read_processes()
            if rows is None:
                continue
            _, kib = tree.weigh(rows)
            if tree.peak_kib >> 10 > written:
                written = tree.peak_kib >> 10
                write_mem(cfg["mem"], written, "")
            if limit_kib and kib > limit_kib:
                stopped_by = "memory"
                kill_all(tree)
                proc.wait()
                rc = KILLED
                break
    return finish(cfg, rc, tree.peak_kib >> 10 if written >= 0 or stopped_by else None, stopped_by)


def finish(cfg: dict[str, Any], rc: int, peak_mib: int | None, stopped_by: str) -> int:
    if peak_mib is not None:
        write_mem(cfg["mem"], peak_mib, stopped_by)
    replace(cfg["rc"], str(rc))
    return rc


if __name__ == "__main__":
    sys.exit(supervise(json.loads(sys.argv[1])))
