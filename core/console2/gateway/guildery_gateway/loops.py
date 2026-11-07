"""Les tâches de fond de la console (celles du `watcher()` de la v1, retirée), tenues par la passerelle.

Pourquoi ici : l'audit de l'accès distant (`access.Audit`) vit déjà dans ce processus. Aucune règle n'est recopiée. Les décisions (qui tient la main, quelles tâches, leurs périodes)
sont celles de `guildery.service.watcher.Watcher` (règles : `guildery.domain.watch`) ; ce module garde les threads, l'horloge et le branchement des tâches.

Pilotage, `GATEWAY_LOOPS` (guildery.conf, défaut `off`) :
- `off`  : rien ne tourne, aucun thread n'est même créé.
- `auto` : la passerelle tient la main dès son premier tour (avant le retrait de la v1, elle ne la prenait que si l'unité `guildery-console`
  était inactive) ; deux passerelles sur le même état ne dupliquent pas l'archive (flock `runtime/archive.lock`).

Tâches, chacune dans son thread pour que GitHub ou le modèle, lents, ne retardent pas l'accès distant :
remote = Audit.flush ; pace = Ledger.usage (ce que fait bin/usage). Une erreur est gardée dans `/api/health` loops.errors, jamais propagée.

Aucun thread ne tourne dans les tests ni au démarrage tant que `GATEWAY_LOOPS` n'est pas `auto` (lifespan : `LOOPS.start()` ne fait rien en `off`).
"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass
from typing import Callable

from guildery.domain import watch
from guildery.domain.moment import z_epoch
from guildery.service.watcher import Watcher

from . import access, journal
from .quota import ledger

TURN_S = 2.0            # un tour de la boucle (Remote.flush : chaque tour)


def mode() -> str:
    """`off` (défaut, et toute valeur inconnue) ou `auto`."""
    return watch.mode_of(os.environ.get("GATEWAY_LOOPS"))


@dataclass
class Task:
    fn: Callable[[], None]
    threaded: bool = False   # une tâche lente (réseau, modèle) a son thread : elle ne retarde pas l'accès distant


def _remote_tick() -> None:
    try:
        access.audit().flush()
    except OSError as e:   # un disque plein ne tue pas la boucle
        raise RuntimeError(f"accès distant : {e}") from e


def _takeover() -> None:
    """La prise de main : l'audit de l'accès distant relit `runtime/remote.json` (ce qu'un processus précédent y a laissé)."""
    access.audit().reload()


def _pace() -> None:
    """Le quota : ce que `bin/usage` fait (Ledger.usage, le cache runtime/usage.json relu au réseau quand il est périmé), que quota.py lit (Snapshot.quota)."""
    ledger().usage(fetch=True)


def default_tasks() -> dict[str, Task]:
    return {"remote": Task(_remote_tick), "pace": Task(_pace, threaded=True)}


class Loops:
    """Les threads et l'horloge ; les décisions (qui tient la main, quelles tâches, quelles périodes) sont celles de `guildery.service.watcher.Watcher`."""

    def __init__(self, clock: Callable[[], float] = time.time, tasks: dict[str, Task] | None = None,
                 on_takeover: list[Callable[[], None]] | None = None, sync: bool = False):
        self.clock, self.sync = clock, sync
        self.tasks = default_tasks() if tasks is None else tasks
        self.on_takeover = [_takeover] if on_takeover is None else on_takeover
        self.watcher = Watcher()
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None

    def _run(self, name: str, fn: Callable[[], None]) -> None:
        try:
            fn()
        except Exception as e:   # noqa: BLE001 : une tâche en panne se lit dans /api/health, elle ne tue ni la boucle ni la passerelle
            self.watcher.finished(name, e)
        else:
            self.watcher.finished(name)

    def step(self, now: float | None = None) -> set[str]:
        """Un tour : en `auto`, la passerelle tient la main et les tâches dues sont lancées. Rend celles lancées."""
        turn = self.watcher.turn(self.clock() if now is None else now, mode(), self.tasks)
        if turn.was is not None:
            journal.emit("loops", owner=turn.owner, was=turn.was)
        if turn.took_over:
            for hook in self.on_takeover:
                self._run("takeover", hook)
        for name in turn.launch:
            task = self.tasks[name]
            if task.threaded and not self.sync:
                threading.Thread(target=self._run, args=(name, task.fn), daemon=True, name=f"loops-{name}").start()
            else:
                self._run(name, task.fn)
        return set(turn.launch)

    # -- le thread --------------------------------------------------------
    def start(self) -> bool:
        """Lance le thread démon si GATEWAY_LOOPS=auto ; en `off` ne fait rien (rien ne tourne, rien n'est créé). Ne bloque pas."""
        if mode() == "off" or self.thread is not None:
            return False
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._loop, daemon=True, name="gateway-loops")
        self.thread.start()
        return True

    def _loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.step()
            except Exception as e:   # noqa: BLE001
                self.watcher.finished("loop", e)
            self.stop_event.wait(TURN_S)

    def stop(self) -> None:
        self.stop_event.set()
        t, self.thread = self.thread, None
        if t is not None:
            t.join(timeout=2)

    def health(self) -> dict:
        h = self.watcher.health()
        return {"mode": mode(), "owner": h.owner, "last": {k: z_epoch(v) for k, v in h.last.items()}, "errors": dict(h.errors)}


LOOPS = Loops()
