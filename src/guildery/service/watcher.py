"""watcher: the console's background rounds, decided: who holds the hand, which tasks start, what failed.

  turn(now, mode, tasks)      one turn: in `auto` the gateway holds the hand and the tasks due now start (each one not already
                              running); in `off` nothing runs
  finished(name, error=None)  a task ended (its error, if any, is kept: the one health reports, cleared by its next success)
  health()                    the hand, when each task last started, the errors

It runs nothing and starts no thread: the caller does (threads, sleeps, the tasks themselves), and says when each ended (`turn` from one thread,
`finished` and `health` from any). The instants are parameters; the rules are `guildery.domain.watch`. The hand was shared with the console v1
(the gateway took it only while that unit was inactive); with the v1 retired, `auto` means the gateway's.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Iterable, Mapping

from guildery.domain import watch


@dataclass(frozen=True)
class Turn:
    """`owner` after this turn (`off` or `gateway`); `was`, the owner before it, only when this turn changed it; `took_over`: the gateway
    just took the hand (the caller's start hooks run); `launch`: the tasks to start, sorted."""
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
    def __init__(self):
        self._owner = "off"
        self._last: dict[str, float] = {}
        self._running: set[str] = set()
        self._errors: dict[str, str] = {}
        self._lock = threading.Lock()

    def turn(self, now: float, mode: str, tasks: Iterable[str]) -> Turn:
        """One turn at `now`. `mode`: `off` (nothing runs) or `auto`. `tasks`: the names the caller can run."""
        with self._lock:
            before, after = self._owner, "gateway" if mode == "auto" else "off"
            self._owner = after
            took = after == "gateway" and before != "gateway"
            if took:
                self._last = {}   # everything is due in the first turn
            launch: list[str] = []
            if after == "gateway":
                for name in sorted(watch.due(now, self._last) & set(tasks)):
                    if name not in self._running:
                        self._running.add(name)
                        self._last[name] = now
                        launch.append(name)
            return Turn(after, before if after != before else None, took, tuple(launch))

    def finished(self, name: str, error: BaseException | None = None) -> None:
        with self._lock:
            self._running.discard(name)
            if error is None:
                self._errors.pop(name, None)
            else:
                self._errors[name] = f"{type(error).__name__}: {error}"[:200]

    def health(self) -> Health:
        with self._lock:
            return Health(self._owner, dict(self._last), dict(self._errors))
