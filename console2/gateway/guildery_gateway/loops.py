"""Les tâches de fond de l'ancienne console (`watcher()` de bin/console), tenues par la passerelle quand elle ne tourne plus.

Pourquoi ici : l'audit de l'accès distant (`access.Audit`) vit déjà dans ce processus, et `ship-merge` y appelle déjà `ReleaseFlow.refresh`. Un seul audit,
un seul verrou de lecture GitHub (celui de `GhSync`, dans le service) : aucune règle n'est recopiée. Les décisions (qui tient la main, quelles tâches, leurs périodes)
sont celles de `guildery.service.watcher.Watcher` (règles : `guildery.domain.watch`) ; ce module garde les threads, l'horloge et le branchement des tâches.

Pilotage, `GATEWAY_LOOPS` (guildery.conf, défaut `off`) :
- `off`  : rien ne tourne, aucun thread n'est même créé (état de la v1 seul écrivain, comme avant).
- `auto` : les boucles ne tournent que si l'unité `guildery-console` est inactive (`bin/lib/svc is-active`, relu toutes les 10 s). Arrêter la v1
  suffit à basculer (après deux constats successifs d'inactivité : 10 à 20 s) ; la redémarrer rend la main à la v1 au constat suivant (au plus
  10 s). Un doute (svc muet, en échec, trop lent) vaut « la v1 tourne » : jamais deux écrivains par erreur.

Fenêtre de recouvrement (honnête) : entre le redémarrage de la v1 et le constat suivant de la passerelle (10 s au plus) les deux peuvent tourner.
Pour GitHub et les archives cela ne duplique rien (l'archive est idempotente sous le flock `runtime/archive.lock`, celui de la v1 aussi) ; un `remote.cut`
ou `remote.reopen` vu sur Discord peut être journalisé deux fois.

Tâches, chacune dans son thread comme dans la v1 pour que GitHub ou le modèle, lents, ne retardent pas l'accès distant :
remote = Audit.flush ; gh = ReleaseFlow.refresh (et l'archive des releases fusionnées) ; pace = Ledger.usage (ce que fait bin/usage) ; summaries = relsum_auto et gates = refresh_gates
(release_summaries.py : un appel de modèle par une session ; release_gates.py : les portes d'une release fusionnée). Une erreur est gardée dans `/api/health` loops.errors, jamais propagée.

Aucun thread ne tourne dans les tests ni au démarrage tant que `GATEWAY_LOOPS` n'est pas `auto` (lifespan : `LOOPS.start()` ne fait rien en `off`).
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Callable

from guildery.domain import watch
from guildery.domain.moment import z_epoch
from guildery.service.watcher import Watcher

from . import access, journal, releases
from . import sessions as sessions_gw
from .paths import CODE_ROOT, state_home
from .quota import ledger
from .release_gates import Gates
from .release_summaries import Summaries

UNIT = "guildery-console"
TURN_S = 2.0            # un tour de la boucle (Remote.flush : chaque tour, comme watcher())
SVC_TIMEOUT_S = 5.0


def mode() -> str:
    """`off` (défaut, et toute valeur inconnue) ou `auto`."""
    return watch.mode_of(os.environ.get("GATEWAY_LOOPS"))


def svc_active() -> bool:
    """L'unité de la v1 tourne-t-elle ? `bin/lib/svc is-active --quiet` (code : `watch.v1_up`). Tout doute (introuvable, trop lent) : oui."""
    svc = os.environ.get("GATEWAY_LOOPS_SVC") or str(CODE_ROOT / "bin/lib/svc")
    try:
        r = subprocess.run([svc, "is-active", "--quiet", UNIT], capture_output=True, timeout=SVC_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError):
        return True
    return watch.v1_up(r.returncode)


@dataclass
class Task:
    fn: Callable[[], None]
    threaded: bool = False   # une tâche lente (réseau, modèle) a son thread : elle ne retarde pas l'accès distant


def _remote_tick() -> None:
    try:
        access.audit().flush()
    except OSError as e:   # comme watcher() : un disque plein ne tue pas la boucle
        raise RuntimeError(f"accès distant : {e}") from e


def _takeover() -> None:
    """La prise de main : le cache GitHub de la v1 n'est plus lu (ReleaseFlow écrit `runtime/console-gh.json` et le relit), l'audit de l'accès distant
    relit `runtime/remote.json` (la v1 a pu l'écrire depuis le démarrage de la passerelle)."""
    access.audit().reload()


def _gh() -> None:
    """Une lecture de GitHub (ReleaseFlow.refresh : releases, lots, feuille de route, archive des fusionnées, cache runtime/console-gh.json). Une lecture en cours
    (celle de ship-merge, d'« Actualiser ») rend la suivante muette ; l'erreur de GitHub est celle du cache (`gh_error` de la v1), pas celle de la boucle."""
    releases.refresh(wait=False)


_services: dict[str, tuple[Gates, Summaries]] = {}   # un couple par état lu : le verrou d'une passe et les versions en cours y vivent
_services_lock = threading.Lock()


def _build() -> tuple[Gates, Summaries]:
    home = state_home()
    store, s, github = releases.ports()
    repo = s.get("INKLYNE_REPO")
    return Gates(store, s, github, ledger(), home=home, repo=repo), Summaries(store, s, github, sessions_gw.service, repo=repo)


def _service() -> tuple[Gates, Summaries]:
    with _services_lock:
        key = str(state_home())
        if key not in _services:
            _services[key] = _build()
        return _services[key]


def _summaries() -> None:
    """Les résumés de release (un appel au modèle, par une session), sous les règles de lancement d'une session : ni en pause, ni en mode frugal, ni
    au-dessus du rythme de la semaine. Sur le cache que ReleaseFlow vient d'écrire."""
    _service()[1].auto()
    releases.forget()


def _pace() -> None:
    """Le quota : ce que `bin/usage` fait (Ledger.usage, le cache runtime/usage.json relu au réseau quand il est périmé), que quota.py lit (Snapshot.quota)."""
    ledger().usage(fetch=True)


def _gates() -> None:
    """Les portes d'une release fusionnée : une passe quand l'une est ouverte (release_gates.Gates)."""
    if _service()[0].refresh():
        releases.forget()


def default_tasks() -> dict[str, Task]:
    return {"remote": Task(_remote_tick), "gh": Task(_gh, threaded=True), "summaries": Task(_summaries, threaded=True),
            "pace": Task(_pace, threaded=True), "gates": Task(_gates, threaded=True)}


class Loops:
    """Les threads et l'horloge ; les décisions (qui tient la main, quelles tâches, quelles périodes) sont celles de `guildery.service.watcher.Watcher`."""

    def __init__(self, clock: Callable[[], float] = time.time, active: Callable[[], bool] = svc_active, tasks: dict[str, Task] | None = None,
                 on_takeover: list[Callable[[], None]] | None = None, sync: bool = False, owner_ttl_s: float = watch.OWNER_TTL_S):
        self.clock, self.sync = clock, sync
        self.tasks = default_tasks() if tasks is None else tasks
        self.on_takeover = [_takeover] if on_takeover is None else on_takeover
        self.watcher = Watcher(active, reading_ttl_s=owner_ttl_s)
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
        """Un tour : qui tient la main ? si c'est la passerelle, les tâches dues sont lancées. Rend celles lancées."""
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
