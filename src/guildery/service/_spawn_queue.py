"""_spawn_queue — who may start now: the gap between chantiers, the machine, the queue of the ones that wait, and the
pool of improve-* and card-* sessions (what Sessions.open asks before it writes a record).

  Spaced chantier starts (guildery.conf SPAWN_GAP_S): a chantier, a resume included, starts only when no chantier
  started within SPAWN_GAP_S and the machine keeps up; otherwise it waits in runtime/spawn-queue/
  (`<stamp>-<pid>-<role>.json`: queued_at, role, reason, args (the options a queued start replays), prompt,
  queued_by; `.prompt.md`: the prompt, copied) and the tick starts the oldest (bin/spawn-drain). First come, first
  served: while the queue holds an entry a direct start goes to its tail, gate open or not; a release-manager-*
  and --force skip that, and --force the gate too. One check at a time (runtime/spawn-queue.lock, held until the
  record is written). A cloud chantier loads no CPU here: neither the gap, the machine nor the queue holds it.

  The machine keeps up (DRIVE_VERIFY_QUEUE_MAX, DRIVE_LOAD_PER_CORE_MAX, DRIVE_CPU_WAIT_MAX): the verify queue's
  depth (not counted while operating/NO_VERIFY, nor for a VERIFY_FREE_ROLES role), the load per core and the CPU
  pressure, read through the Host port; one unreadable reading holds (fail safe).

  The global pool (proposal 2026-10-06-d24): an improve-*, a resume included, starts if m < IMPROVE_MAX and
  w + m < POOL_MAX (m: improve-* running, as the markers runtime/pool/improve/<pid> say, a dead pid ignored;
  w: chantiers running); otherwise its Go waits in runtime/improve-queue/<id> (the first refusal's date kept) and
  the tick sends the governor a « relance » mail once a place frees. A start leaves a marker named by the
  runner's pid, removed when the session ends.

The files keep the format bin/spawn-drain, bin/tick and bin/console read.
"""
from __future__ import annotations

import contextlib
import os
import re
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator, Optional, Sequence

from guildery.repository.host import Host
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.switches import Switches

_NUM = re.compile(r"[0-9]+([.][0-9]+)?")
_DIGITS = re.compile(r"[0-9]+")


@dataclass(frozen=True)
class Pool:
    """pool_counts: improve-* running (live markers), Go waiting, and the chantiers' cap that follows."""
    running: int
    queued: int
    max_workers: int


class SpawnQueue:
    def __init__(self, store: StateStore, settings: Settings, host: Optional[Host], records: Callable[[], list],
                 *, runtime: Path, home: Path, clock: Callable[[], datetime], alive: Callable[[int], bool]):
        self._store, self._settings, self._host, self._records = store, settings, host, records
        self._runtime, self._home, self._clock, self._alive = Path(runtime), Path(home), clock, alive
        self.dir = Path(settings.get("SPAWN_QUEUE_DIR") or self._runtime / "spawn-queue")
        self.pool_dir = Path(settings.get("POOL_IMPROVE_DIR") or self._runtime / "pool" / "improve")
        self.improve_dir = Path(settings.get("IMPROVE_QUEUE_DIR") or self._runtime / "improve-queue")
        self._logs = Path(settings.get("LOGS") or self._runtime / "logs")

    # ------------------------------------------------------------------ the gate

    @contextmanager
    def hold(self) -> Iterator[None]:
        """One check at a time: the lock is held until the caller has written its record (or its queue entry)."""
        with self._store.lock(Path(str(self.dir) + ".lock")):
            yield

    def waiting(self) -> int:
        return len(list(self.dir.glob("*.json"))) if self.dir.is_dir() else 0

    def gate(self, role: str = "") -> str:
        """Why a chantier may not start now (« dernier chantier démarré il y a Ns (SPAWN_GAP_S 180) », « machine
        saturée (…) »), "" when it may. The last start is the newest started_at of a worker record, whatever its
        status. An unreadable SPAWN_GAP_S holds (fail safe)."""
        gap = self._settings.get("SPAWN_GAP_S")
        if not _DIGITS.fullmatch(gap):
            return f"SPAWN_GAP_S illisible ({gap})"
        now = int(self._clock().timestamp())
        if int(gap) > 0:
            last = 0
            for r in self._records():
                if r.get("worker") is True and r.get("started_at"):
                    try:
                        last = max(last, int(datetime.fromisoformat(str(r["started_at"]).replace("Z", "+00:00")).timestamp()))
                    except ValueError:
                        continue
            if last > now - int(gap):
                return f"dernier chantier démarré il y a {now - last}s (SPAWN_GAP_S {gap})"
        sat = self.saturation(role)
        return f"machine saturée ({sat})" if sat else ""

    def saturation(self, role: str = "") -> str:
        """Why the machine does not keep up (« file de vérif N, charge X/cœur, attente CPU N % »), "" when it
        does (or when no Host is given: nothing to read)."""
        if self._host is None:
            return ""
        s = self._settings
        off = ""
        if (self._home / "operating/NO_VERIFY").exists():
            off = "à l'arrêt"
        elif role:
            off = next((f"ignorée ({p})" for p in s.words("VERIFY_FREE_ROLES") if role.startswith(p)), "")
        qdir = self._runtime / "verify" / "queue"
        try:
            q: Optional[int] = len([p for p in qdir.iterdir() if p.is_file() and p.suffix == ".json"])
        except FileNotFoundError:
            q = 0   # no verify queue was ever created (module off): nothing waits; an unreadable one stays unknown (fail safe)
        except OSError:
            q = None
        ld = self._host.load()
        qmax, lmax, pmax = s.get("DRIVE_VERIFY_QUEUE_MAX"), s.get("DRIVE_LOAD_PER_CORE_MAX"), s.get("DRIVE_CPU_WAIT_MAX")
        per = f"{ld.load1 / ld.cores:.1f}" if ld.load1 is not None and ld.cores and ld.cores > 0 else "?"
        w = "" if not ld.psi else (f"{ld.cpu_wait:.0f}" if ld.cpu_wait is not None else "?")
        q_over = off == "" and (q is None or not _DIGITS.fullmatch(qmax) or q > int(qmax))
        load_over = per == "?" or not _NUM.fullmatch(lmax) or (ld.load1 or 0) > float(lmax) * (ld.cores or 1)
        cpu_over = ld.psi and (ld.cpu_wait is None or not _NUM.fullmatch(pmax) or ld.cpu_wait > float(pmax))
        if q_over or load_over or cpu_over:
            return f"file de vérif {off or ('?' if q is None else q)}, charge {per}/cœur" + (f", attente CPU {w} %" if ld.psi else "")
        return ""

    # ------------------------------------------------------------------ the queue

    def enqueue(self, role: str, prompt: str, why: str, replay: Sequence[str], by: str, pid: int) -> str:
        """Put a start in line: the entry's name (`<stamp>-<pid>-<role>`). OSError when the queue is unwritable."""
        stamp = self._clock().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
        name = f"{stamp}-{pid}-{role}"
        entry = {"queued_at": self._clock().isoformat(timespec="seconds"), "role": role, "reason": why,
                 "args": list(replay), "prompt": f"{name}.prompt.md"}
        if by:
            entry["queued_by"] = by
        try:
            self._store.write(self.dir / f"{name}.prompt.md", prompt.rstrip("\n") + "\n")
            self._store.write(self.dir / f"{name}.json", entry, indent=2)
        except OSError:
            for ext in (".json.part", ".prompt.md"):
                (self.dir / f"{name}{ext}").unlink(missing_ok=True)
            raise
        self._log(f"spawn-queue: {role} en attente ({name}.json): {why}")
        return name

    def _log(self, text: str) -> None:
        self._logs.mkdir(parents=True, exist_ok=True)
        with open(self._logs / "tick.log", "a", encoding="utf-8") as f:
            f.write(f"{self._clock().isoformat(timespec='seconds')} {text}\n")

    def drain(self, **kw) -> None:
        """Start the oldest waiting chantier, if it may (see `_drain`)."""
        _drain(self, **kw)

    # ------------------------------------------------------------------ the pool

    def pool(self) -> Pool:
        """pool_counts: the improve-* running (a marker whose pid lives), the Go waiting, DRIVE_MAX_WORKERS."""
        running = sum(1 for f in self.pool_dir.glob("*") if f.name.isdigit() and self._alive(int(f.name))) if self.pool_dir.is_dir() else 0
        queued = sum(1 for f in self.improve_dir.glob("*") if f.is_file()) if self.improve_dir.is_dir() else 0
        pool_max, improve_max = int(self._settings.number("POOL_MAX", 0)), int(self._settings.number("IMPROVE_MAX", 0))
        free = pool_max - improve_max if queued else pool_max - running
        return Pool(running, queued, max(free, 0))

    def pool_admit(self, role: str, workers: int, pid: int) -> tuple[Optional[Path], str]:
        """An improve-* or a card-*: (its marker, "") when it may start, else (None, why), an improve-*'s Go put in the queue (a
        card-*'s waits for the tick's next pass, nothing written). One check at a time (runtime/pool/improve.lock)."""
        pool_max, improve_max = int(self._settings.number("POOL_MAX", 0)), int(self._settings.number("IMPROVE_MAX", 0))
        card = role.startswith("card-")   # an orchestrated card: no file in the queue, the tick's chore is its queue
        go = self.improve_dir / role.removeprefix("improve-")
        with self._store.lock(Path(str(self.pool_dir) + ".lock")):
            p = self.pool()
            if p.running >= improve_max or workers + p.running >= pool_max:
                if card:
                    return None, (f"pool plein pour l'auto-amélioration ({p.running}/{improve_max}, total {workers + p.running}/{pool_max})"
                                  " : la carte orchestrée repart à la passe suivante du tick")
                if not go.exists():
                    self._store.write(go, self._clock().isoformat(timespec="seconds") + "\n")
                return None, (f"pool plein pour l'auto-amélioration ({p.running}/{improve_max}, total {workers + p.running}/{pool_max})"
                              " : ton Go est mis en file, ne relance pas")
            go.unlink(missing_ok=True)
            mark = self.pool_dir / str(pid)
            self._store.write(mark, "")
            return mark, ""

    def pool_adopt(self, mark: Path, runner_pid: int) -> None:
        """The marker now names the runner's pid (the spawning process's, until the run started)."""
        if mark.exists() and runner_pid:
            os.replace(mark, mark.with_name(str(runner_pid)))

    def pool_release(self, runner_pid: int) -> None:
        """The session ended: its place in the pool is free."""
        if runner_pid:
            (self.pool_dir / str(runner_pid)).unlink(missing_ok=True)


# ---------------------------------------------------------------------- the drain (bin/spawn-drain)

_ITEM = re.compile(r"(issue|pr)-[0-9]+")
_STAMP = re.compile(r"[0-9]{8}T[0-9]{6}")


def _drain(q: "SpawnQueue", *, dry: bool, usage_rc: Callable[[], int], spawn: Callable[[list], "tuple[int, str]"],
           github, repo: str, say: Callable[[str], None], sleep: Callable[[float], None], queue_wait_s: float = 5.0) -> None:
    """Start the oldest chantier waiting in the queue, at most one (what bin/spawn-drain does; bin/tick runs it at the
    start of each pass, after the PAUSE and quota checks). `usage_rc`: `usage check`; `spawn(argv)`: `guildery spawn`'s
    (exit code, output), the argv being `<role> <its options> --queued <entry> --prompt-file <prompt>`; `github`: to
    see whether the issues and PRs it works on are still open; `say(line)`: the dry run's lines, the guard as
    `spawn-queue: <guard>` and the acts and log lines indented (bin/tick --dry-run's format).

    Held, the entry stays and nothing is logged: NO_BUILD, PAUSE, the quota hard stop, `usage check` ≠ 0, the gate (SPAWN_GAP_S,
    the machine). Dropped unstarted, one tick.log line: an unreadable entry, a session of its role already running, its
    prompt or its --cwd gone, none of its issue/PR items still open (« non évalué » in a dry run). Otherwise `guildery
    spawn … --queued`, which checks the gate again: started, the entry goes; held again or refused with exit 3, it stays;
    any other refusal drops it. One drain at a time (runtime/spawn-drain.lock: held elsewhere, nothing this time), and the
    queue's lock from the pick to the spawn, 5 s at most (a start or a rename under way: nothing this time). Under
    `dry`: nothing is written, no lock, no gh, no quota fetch."""
    home = str(q._home) + "/"

    def act(*words: str) -> None:
        s = " ".join(words).replace(home, "").replace("\n", "\\n")
        say("    act: " + _STAMP.sub("<now>", s))

    def log(text: str) -> None:
        say("    log: " + text) if dry else q._log(text)

    def step(text: str) -> None:
        if dry:
            say("spawn-queue: " + text)

    def remove(*paths: Path) -> None:
        if dry:
            act("rm", "-f", *map(str, paths))
        else:
            for p in paths:
                p.unlink(missing_ok=True)

    def oldest() -> str:
        return min((p.name for p in q.dir.glob("*.json") if p.is_file()), default="") if q.dir.is_dir() else ""

    if not oldest():
        step("empty")
        return
    with contextlib.ExitStack() as stack:
        if not dry:
            if not stack.enter_context(q._store.lock(q._runtime / "spawn-drain.lock", wait=False)):
                return
            queue_lock = contextlib.ExitStack()
            stack.callback(queue_lock.close)
            tries = max(1, int(queue_wait_s * 10))
            for i in range(tries):
                if queue_lock.enter_context(q._store.lock(Path(str(q.dir) + ".lock"), wait=False)):
                    break
                queue_lock.close()
                queue_lock = contextlib.ExitStack()
                stack.callback(queue_lock.close)
                if i == tries - 1:
                    return
                sleep(0.1)
        entry = oldest()
        if not entry:
            step("empty")
            return
        n = len(list(q.dir.glob("*.json")))
        e = q.dir / entry
        try:
            doc = q._store.read(e)
        except OSError:
            doc = None
        role = doc.get("role") if isinstance(doc, dict) and isinstance(doc.get("role"), str) else ""
        if not role:
            step(f"{n} waiting, {entry} unreadable: dropped")
            remove(e, e.with_name(e.name[:-len(".json")] + ".prompt.md"))
            log(f"spawn-queue: {entry} illisible, abandonné")
            return
        at, why = str(doc.get("queued_at") or ""), str(doc.get("reason") or "")
        prompt = q.dir / str(doc.get("prompt") or "")
        args = [str(a) for a in (doc.get("args") or [])] if isinstance(doc.get("args"), list) else []
        now = int(q._clock().timestamp())
        try:
            queued = int(datetime.fromisoformat(at.replace("Z", "+00:00")).timestamp())
        except ValueError:
            queued = now
        waited = int((now - queued) / 60)

        def held(why_held: str) -> None:
            step(f"{n} waiting, {role} held ({waited} min): {why_held}")

        sw = Switches(q._home, q._settings, q._runtime)
        for flag in ("NO_BUILD", "PAUSE", "HARDSTOP"):
            if sw.on(flag):
                return held(sw.refusal(flag))
        rc = usage_rc()
        if rc != 0:
            return held(f"usage check rc={rc}")
        gate = q.gate(role)
        if gate:
            return held(gate)
        step(f"{n} waiting, start the oldest, {role} ({waited} min)")

        def drop(why_dropped: str) -> None:
            remove(e, prompt)
            log(f"spawn-queue: {role} abandonné après {waited} min d'attente ({why_dropped}) ; mis en attente pour : {why}")

        busy = next((str(r.get("id"))[:8] for r in q._records() if r.get("status") == "running" and r.get("role") == role), "")
        if busy:
            return drop(f"{role} déjà en cours, {busy}")
        if not prompt.is_file() or prompt.stat().st_size == 0:
            return drop(f"prompt {prompt.name} absent")
        cwd, asked = "", []
        for i, a in enumerate(args):
            nxt = args[i + 1] if i + 1 < len(args) else ""
            if a == "--cwd":
                cwd = nxt
            elif a == "--item" and _ITEM.fullmatch(nxt):
                asked.append(nxt)
        if cwd and not Path(cwd).is_dir():
            return drop(f"dossier {cwd} disparu")
        still_open, closed = [], ""
        for item in asked:
            kind, num = item.split("-")
            if dry:
                act("gh", kind, "view", num, "-R", repo, "--json", "state", "--jq", ".state")
                still_open.append(item)
                continue
            try:
                state = str(github.pr(int(num), "state")["state"] if kind == "pr"
                            else github.api(f"repos/{repo}/issues/{num}")["state"]).upper()
            except Exception:   # gh failed: the entry stays, the next pass looks again
                return log(f"spawn-queue: {role} gardé : gh {kind} view {num} a échoué")
            if state == "OPEN":
                still_open.append(item)
            else:
                closed += f" {item} {state}"
        if dry and asked:
            say(f"    spawn-queue: état de {' '.join(asked)} non évalué : dépend de gh")
        if asked and not still_open:
            return drop(f"plus rien d'ouvert :{closed}")
        argv = [role, *args, "--queued", entry, "--prompt-file", str(prompt)]
        if dry:
            act("bin/guildery", "spawn", *argv)
            return
        queue_lock.close()   # `guildery spawn` takes it again
        rc_s, out = spawn(argv)
        oneline = out.replace("\n", " ")
        if rc_s == 0:
            remove(e, prompt)
            started = (out.strip().splitlines() or [""])[-1][:8]
            log(f"spawn-queue: {role} démarré {started or '<id>'} après {waited} min d'attente (mis en attente pour : {why}), {n - 1} encore en attente")
        elif rc_s == 3:
            log(f"spawn-queue: {role} gardé : {oneline}")
        else:
            drop(f"spawn refusé, exit {rc_s} : {oneline}")
