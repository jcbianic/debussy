"""_spawn_queue — who may start now: the gap between chantiers, the machine, the queue of the ones that wait, and the
pool of improve-* sessions (what Sessions.open asks before it writes a record).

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

    # ------------------------------------------------------------------ the pool

    def pool(self) -> Pool:
        """pool_counts: the improve-* running (a marker whose pid lives), the Go waiting, DRIVE_MAX_WORKERS."""
        running = sum(1 for f in self.pool_dir.glob("*") if f.name.isdigit() and self._alive(int(f.name))) if self.pool_dir.is_dir() else 0
        queued = sum(1 for f in self.improve_dir.glob("*") if f.is_file()) if self.improve_dir.is_dir() else 0
        pool_max, improve_max = int(self._settings.number("POOL_MAX", 0)), int(self._settings.number("IMPROVE_MAX", 0))
        free = pool_max - improve_max if queued else pool_max - running
        return Pool(running, queued, max(free, 0))

    def pool_admit(self, role: str, workers: int, pid: int) -> tuple[Optional[Path], str]:
        """An improve-*: (its marker, "") when it may start, else (None, why), its Go put in the queue. One check
        at a time (runtime/pool/improve.lock)."""
        pool_max, improve_max = int(self._settings.number("POOL_MAX", 0)), int(self._settings.number("IMPROVE_MAX", 0))
        go = self.improve_dir / role.removeprefix("improve-")
        with self._store.lock(Path(str(self.pool_dir) + ".lock")):
            p = self.pool()
            if p.running >= improve_max or workers + p.running >= pool_max:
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
