"""watcher: the console's background rounds, decided: who holds the hand, which tasks start, what failed.

What `watcher()` of bin/console decided, for the gateway that runs it when the v1 console no longer does:

  turn(now, mode, tasks)      one turn: the hand (read the v1 when a reading is due, never two writers), and, when the gateway holds it,
                              the tasks to start now (each one not already running)
  finished(name, error=None)  a task ended (its error, if any, is kept: the one health reports, cleared by its next success)
  health()                    the hand, when each task last started, the errors

It runs nothing and starts no thread: the caller does (threads, sleeps, the tasks themselves), and says when each ended (`turn` from one thread,
`finished` and `health` from any). The probe « does the
v1 run? » and the instants are parameters; a probe that fails counts as « the v1 runs ». The rules are `guildery.domain.watch`.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Callable, Iterable, Mapping

from guildery.domain import watch


@dataclass(frozen=True)
class Turn:
    """`owner` after this turn; `was`, the owner before it, only when this turn changed it; `took_over`: the gateway just took the hand (the
    caller reloads what the v1 wrote meanwhile); `launch`: the tasks to start, sorted."""
    owner: str
    was: str | None
    took_over: bool
    launch: tuple[str, ...]


@dataclass(frozen=True)
class Health:
    owner: str
    last: Mapping[str, float]      # task -> when it last started (epoch)
    errors: Mapping[str, str]      # task -> « Type: message », cleared when the task next succeeds


class Watcher:
    def __init__(self, v1_runs: Callable[[], bool], *, reading_ttl_s: float = watch.OWNER_TTL_S):
        self._probe, self._ttl = v1_runs, reading_ttl_s
        self._hand = watch.Hand()
        self._last: dict[str, float] = {}
        self._running: set[str] = set()
        self._errors: dict[str, str] = {}
        self._lock = threading.Lock()

    def turn(self, now: float, mode: str, tasks: Iterable[str]) -> Turn:
        """One turn at `now`. `mode`: `off` (nothing runs, the probe is not asked) or `auto`. `tasks`: the names the caller can run."""
        with self._lock:
            hand = self._hand
        reading = None
        if mode != "off" and watch.reading_due(hand, now, self._ttl):
            try:
                reading = bool(self._probe())   # outside the lock: a slow probe must not hold up `health`
            except Exception:   # noqa: BLE001 : a doubt is « the v1 runs »
                reading = True
        with self._lock:
            self._hand = after = watch.hand_after(hand, now, mode, reading)
            changed = after.owner != hand.owner
            took = changed and after.owner == "gateway"
            if took:
                self._last = {}   # everything is due in the first turn, as when the v1 starts
            launch: list[str] = []
            if after.owner == "gateway":
                for name in sorted(watch.due(now, self._last) & set(tasks)):
                    if name not in self._running:
                        self._running.add(name)
                        self._last[name] = now
                        launch.append(name)
            return Turn(after.owner, hand.owner if changed else None, took, tuple(launch))

    def finished(self, name: str, error: BaseException | None = None) -> None:
        with self._lock:
            self._running.discard(name)
            if error is None:
                self._errors.pop(name, None)
            else:
                self._errors[name] = f"{type(error).__name__}: {error}"[:200]

    def health(self) -> Health:
        with self._lock:
            return Health(self._hand.owner, dict(self._last), dict(self._errors))
