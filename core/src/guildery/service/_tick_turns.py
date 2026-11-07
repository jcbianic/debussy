"""_tick_turns — step 4 (spawn queue) and 4b of the heartbeat: the chantiers that waited, and the conversation turns
(private to `heartbeat`).

  spawn-queue  4   the oldest chantier `guildery spawn` held, started if it may (`Control.drain`, bin/spawn-drain's rules)
  dispatch     4b  per department, one turn at a time, on the conversation with the oldest waiting message; the governor,
                   up to GOVERNOR_TURNS_MAX turns at once on distinct threads, oldest waiting message first, none while its
                   ops wake runs (proposal 2026-10-07-d5); steering committees one at a time. The turn's end re-runs the
                   tick (--followup) for the next one. The Director waits on these, so they run even ahead of pace.

A turn that ended without filing its messages is not relaunched on the same ones every tick (no hot loop): the messages a
turn was started for are listed in runtime/to-<id>.spawned, and only new ones wake the agent again.
"""
from __future__ import annotations

from pathlib import Path

from guildery.service._tick_pass import Pass, Ports, frontmatter


def spawn_queue(p: Pass, x: Ports) -> None:
    """A chantier `guildery spawn` held (another started less than SPAWN_GAP_S ago, or the machine is saturated) waits in
    runtime/spawn-queue/; the oldest starts here, one per call, under the same gates. In a dry run its own lines are this
    step's (id 4)."""
    if p.dry:
        def say(line: str) -> None:
            p.say(line if line.startswith(" ") else f"4 {line}")
    else:
        p.step("4 spawn-queue")
        say = p.say

    def spawn(argv: list) -> "tuple[int, str]":
        return x.run([str(p.bin / "guildery"), "spawn", *argv], None)

    def usage_rc() -> int:
        rc = x.state.get("rc")
        return rc if rc is not None else x.usage().rc

    x.drain(dry=p.dry, usage_rc=usage_rc, spawn=spawn, say=say)


def _by_age(files: list[Path]) -> list[Path]:
    """`ls -tr`: oldest first (a tie: the name backwards, as ls -t then reversed)."""
    return sorted(sorted(files, key=lambda f: f.name, reverse=True), key=lambda f: f.stat().st_mtime_ns)


def dispatch(p: Pass, x: Ports) -> None:
    cap = int(p.settings.number("GOVERNOR_TURNS_MAX"))
    p.step(f"4b dispatch: per department, one turn on its oldest waiting message; governor, up to {cap} on distinct threads")
    _dispatch(p, x, cap)


def dispatch_again(p: Pass, x: Ports) -> None:
    """Step 6's: a turn may have ended during steps 5, the Director goes first."""
    p.step("6 dispatch: turns whose session ended meanwhile")
    _dispatch(p, x, int(p.settings.number("GOVERNOR_TURNS_MAX")))


def _dispatch(p: Pass, x: Ports, cap: int) -> None:
    running = [s.role for s in x.sessions.list(settle=False, status="running")]
    for d in sorted(p.inbox.glob("to-*/")):
        agent = d.name[len("to-"):]
        messages = [f for f in d.glob("*.md") if f.is_file()]
        if not messages:
            continue
        # The messages a turn was started for: they wait for new ones.
        seen = p.runtime / f"to-{agent}.spawned"
        p.touch(seen)
        taken = set(seen.read_text().splitlines()) if seen.exists() else set()
        waiting = [f for f in _by_age(messages) if str(f) not in taken]
        if agent == "committee":
            if "committee" in running or not waiting:
                continue
            first = waiting[0]
            _committee(p, x, first)
            _remember(p, seen, first)
        elif agent == "governor":
            # Its running sessions, one thread each (the empty one: the ops wake).
            busy = [str(s.raw.get("thread") or "") for s in x.sessions.list(settle=False, status="running") if s.role == "governor"]
            if "" in busy:
                continue
            for f in waiting:
                if len(busy) >= cap:
                    break
                thread = frontmatter(f).get("thread", "")
                if thread in busy:
                    continue
                busy.append(thread)
                _turn(p, x, agent, thread, d, seen)
        else:
            if f"dept-{agent}" in running or not waiting:
                continue
            _turn(p, x, agent, frontmatter(waiting[0]).get("thread", ""), d, seen)


def _turn(p: Pass, x: Ports, agent: str, thread: str, box: Path, seen: Path) -> None:
    """One turn of `agent` on `thread`; the thread's waiting messages join the agent's seen list."""
    sid = ""
    if p.dry:
        p.act(p.bin / "converse", agent, thread)
        p.log(f"converse {agent} {thread} → ")
    else:
        rc, out, err = _converse(x, agent, thread)
        if err:
            p.append_log(err)
        if rc == 0:
            sid = out.rstrip("\n").rsplit("\n", 1)[-1]
            p.log(f"converse {agent} {thread} → {sid}")
        else:
            p.log(f"converse {agent} {thread} failed rc={rc}")
    mine = {str(f) for f in box.glob("*.md") if f"thread: {thread}" in _lines(f)}
    kept = set(seen.read_text().splitlines()) if seen.exists() else set()
    listed = sorted(f for f in (kept | mine) if Path(f).exists())
    tmp = Path(f"{seen}.tmp")
    p.write(tmp, "".join(f"{f}\n" for f in listed))
    p.rename(tmp, seen)


def _converse(x: Ports, agent: str, thread: str) -> "tuple[int, str, str]":
    """bin/converse's own run: (exit code, stdout, stderr)."""
    from guildery.service.converse import ConverseError
    try:
        t = x.converse.turn(agent, thread)
    except ConverseError as e:
        return e.code, "", e.reason + "\n"
    except Exception as e:   # a turn that cannot start never stops the tick
        return 1, "", f"converse: {e}\n"
    return t.rc, t.out, t.err


def _committee(p: Pass, x: Ports, first: Path) -> None:
    if p.dry:
        p.act(p.bin / "committee", first)
        return p.log(f"committee {first.name} → ")
    try:
        r = x.converse.committee(first)
        rc, out, err = r.rc, r.out, r.err
    except Exception as e:
        rc, out, err = 1, "", f"committee: {e}\n"
    if err:
        p.append_log(err)
    if rc == 0:
        p.log(f"committee {first.name} → {out.rstrip(chr(10))}")
    else:
        p.log(f"committee {first.name} failed rc={rc}")


def _remember(p: Pass, seen: Path, first: Path) -> None:
    if p.dry:
        return p.act("write", seen)
    with open(seen, "a", encoding="utf-8") as f:
        f.write(f"{first}\n")


def _lines(f: Path) -> list[str]:
    try:
        return f.read_text(errors="replace").split("\n")
    except OSError:
        return []
