"""Les tâches de fond de l'ancienne console (`watcher()` de bin/console), tenues par la passerelle quand elle ne tourne plus.

Pourquoi ici : l'audit de l'accès distant (`access.Audit`) vit déjà dans ce processus, et `ship-merge` y appelle déjà `ReleaseFlow.refresh`. Un seul audit,
un seul verrou de lecture GitHub (celui de `GhSync`, dans le service) : aucune règle n'est recopiée, seules les périodes de `watcher()` le sont.

Pilotage, `GATEWAY_LOOPS` (guildery.conf, défaut `off`) :
- `off`  : rien ne tourne, aucun thread n'est même créé (état de la v1 seul écrivain, comme avant).
- `auto` : les boucles ne tournent que si l'unité `guildery-console` est inactive (`bin/lib/svc is-active`, relu toutes les 10 s). Arrêter la v1
  suffit à basculer (après deux constats successifs d'inactivité : 10 à 20 s) ; la redémarrer rend la main à la v1 au constat suivant (au plus
  10 s). Un doute (svc muet, en échec, trop lent) vaut « la v1 tourne » : jamais deux écrivains par erreur.

Fenêtre de recouvrement (honnête) : entre le redémarrage de la v1 et le constat suivant de la passerelle (10 s au plus) les deux peuvent tourner.
Pour GitHub et les archives cela ne duplique rien (l'archive est idempotente sous le flock `runtime/archive.lock`, celui de la v1 aussi) ; un `remote.cut`
ou `remote.reopen` vu sur Discord peut être journalisé deux fois.

Tâches, chacune dans son thread comme dans la v1 pour que GitHub ou le modèle, lents, ne retardent pas l'accès distant :
remote = Audit.flush ; gh = ReleaseFlow.refresh (et l'archive des releases fusionnées) ; pace = bin/usage ; summaries = relsum_auto et gates = refresh_gates
(release_summaries.py : un appel de modèle par une session ; release_gates.py : les portes d'une release fusionnée). Une erreur est gardée dans `/api/health` loops.errors, jamais propagée.

Aucun thread ne tourne dans les tests ni au démarrage tant que `GATEWAY_LOOPS` n'est pas `auto` (lifespan : `LOOPS.start()` ne fait rien en `off`).
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from guildery.repository.github import GhCli
from guildery.repository.state_store import StateStore

from . import access, conf, journal, releases
from . import sessions as sessions_gw
from .paths import CODE_ROOT, state_home
from .quota import ledger
from .release_gates import Gates
from .release_summaries import Summaries

UNIT = "guildery-console"
TURN_S = 2.0            # un tour de la boucle (Remote.flush : chaque tour, comme watcher())
OWNER_TTL_S = 10.0      # âge maximal d'un constat « la v1 tourne-t-elle ? »
TAKEOVER_READINGS = 2   # constats d'inactivité successifs avant de prendre la main
SVC_TIMEOUT_S = 5.0

# Les périodes de watcher() (bin/console) : gh 120 s ; résumés juste après une lecture GitHub (moins de 60 s), au plus toutes les 60 s ;
# quota 300 s ; portes GATES_EVERY (600 s) ; accès distant à chaque tour.
PERIODS = {"gh": 120.0, "summaries": 60.0, "pace": 300.0, "gates": 600.0}
SUMMARY_AFTER_GH_S = 60.0
EVERY_TURN = ("remote",)


def due(now: float, last: dict[str, float], gates_every: float = PERIODS["gates"]) -> set[str]:
    """Les tâches à lancer à l'instant `now`, `last` = le dernier lancement de chacune (absent : jamais, donc due). Pur : l'horloge est un argument.
    Même logique que watcher() : les résumés suivent une lecture GitHub, y compris celle lancée dans ce même tour."""
    out = set(EVERY_TURN)
    if now - last.get("gh", 0.0) > PERIODS["gh"]:
        out.add("gh")
    last_gh = now if "gh" in out else last.get("gh", 0.0)
    if now - last_gh < SUMMARY_AFTER_GH_S and now - last.get("summaries", 0.0) > PERIODS["summaries"]:
        out.add("summaries")
    if now - last.get("pace", 0.0) > PERIODS["pace"]:
        out.add("pace")
    if now - last.get("gates", 0.0) > gates_every:
        out.add("gates")
    return out


def mode() -> str:
    """`off` (défaut, et toute valeur inconnue) ou `auto`."""
    return "auto" if os.environ.get("GATEWAY_LOOPS", "off").strip().lower() == "auto" else "off"


def svc_active() -> bool:
    """L'unité de la v1 tourne-t-elle ? `bin/lib/svc is-active --quiet` (0 = oui). Tout doute (introuvable, trop lent, autre code) : oui."""
    svc = os.environ.get("GATEWAY_LOOPS_SVC") or str(CODE_ROOT / "bin/lib/svc")
    try:
        r = subprocess.run([svc, "is-active", "--quiet", UNIT], capture_output=True, timeout=SVC_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError):
        return True
    return r.returncode != 3   # svc : 0 actif, 3 inactif ; tout autre code (2 : usage, 127...) est un doute


@dataclass
class Task:
    fn: Callable[[], None]
    threaded: bool = False   # une tâche lente (réseau, modèle) a son thread : elle ne retarde pas l'accès distant


def _iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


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
    home, s = state_home(), conf.settings()
    store, github, repo = StateStore(home), GhCli(s.get("INKLYNE_REPO"), timeout=30, ttl=0), s.get("INKLYNE_REPO")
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
    """Le quota : `bin/usage` met à jour runtime/usage.json, que quota.py lit (Snapshot.quota). Une erreur de lancement n'est pas une erreur de la boucle."""
    try:
        subprocess.run([str(state_home() / "bin/usage")], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        pass


def _gates() -> None:
    """Les portes d'une release fusionnée : une passe quand l'une est ouverte (release_gates.Gates)."""
    if _service()[0].refresh():
        releases.forget()


def default_tasks() -> dict[str, Task]:
    return {"remote": Task(_remote_tick), "gh": Task(_gh, threaded=True), "summaries": Task(_summaries, threaded=True),
            "pace": Task(_pace, threaded=True), "gates": Task(_gates, threaded=True)}


class Loops:
    def __init__(self, clock: Callable[[], float] = time.time, active: Callable[[], bool] = svc_active, tasks: dict[str, Task] | None = None,
                 on_takeover: list[Callable[[], None]] | None = None, sync: bool = False):
        self.clock, self.active, self.sync = clock, active, sync
        self.tasks = default_tasks() if tasks is None else tasks
        self.on_takeover = [_takeover] if on_takeover is None else on_takeover
        self.owner = "v1"          # tant qu'on n'a pas constaté le contraire
        self.quiet = 0             # constats d'inactivité successifs
        self.checked = float("-inf")
        self.last: dict[str, float] = {}
        self.errors: dict[str, str] = {}
        self.running: set[str] = set()
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None

    # -- qui tient la main ------------------------------------------------
    def refresh_owner(self, now: float) -> str:
        if mode() == "off":
            return self._set_owner("off")
        if now - self.checked >= OWNER_TTL_S:
            self.checked = now
            try:
                v1_up = self.active()
            except Exception:   # noqa: BLE001 : un doute vaut « la v1 tourne »
                v1_up = True
            self.quiet = 0 if v1_up else self.quiet + 1
            if v1_up:
                self._set_owner("v1")
            elif self.quiet >= TAKEOVER_READINGS:
                self._set_owner("gateway")
        elif self.owner == "off":
            self._set_owner("v1")   # passé de off à auto : v1 jusqu'au premier constat
        return self.owner

    def _set_owner(self, owner: str) -> str:
        if owner != self.owner:
            was, self.owner = self.owner, owner
            journal.emit("loops", owner=owner, was=was)
            if owner == "gateway":
                self.last = {}   # tout est dû au premier tour, comme au démarrage de la v1
                for hook in self.on_takeover:
                    self._guarded("takeover", hook)
        return self.owner

    # -- un tour ----------------------------------------------------------
    def _guarded(self, name: str, fn: Callable[[], None]) -> None:
        try:
            fn()
            self.errors.pop(name, None)
        except Exception as e:   # noqa: BLE001 : une tâche en panne se lit dans /api/health, elle ne tue ni la boucle ni la passerelle
            self.errors[name] = f"{type(e).__name__}: {e}"[:200]

    def _run(self, name: str, task: Task) -> None:
        try:
            self._guarded(name, task.fn)
        finally:
            with self.lock:
                self.running.discard(name)

    def step(self, now: float | None = None) -> set[str]:
        """Un tour : qui tient la main ? si c'est la passerelle, les tâches dues sont lancées. Rend celles lancées."""
        now = self.clock() if now is None else now
        if self.refresh_owner(now) != "gateway":
            return set()
        started = set()
        for name in sorted(due(now, self.last) & set(self.tasks)):
            with self.lock:
                if name in self.running:
                    continue
                self.running.add(name)
            self.last[name] = now
            started.add(name)
            task = self.tasks[name]
            if task.threaded and not self.sync:
                threading.Thread(target=self._run, args=(name, task), daemon=True, name=f"loops-{name}").start()
            else:
                self._run(name, task)
        return started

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
                self.errors["loop"] = f"{type(e).__name__}: {e}"[:200]
            self.stop_event.wait(TURN_S)

    def stop(self) -> None:
        self.stop_event.set()
        t, self.thread = self.thread, None
        if t is not None:
            t.join(timeout=2)

    def health(self) -> dict:
        return {"mode": mode(), "owner": self.owner, "last": {k: _iso(v) for k, v in self.last.items()}, "errors": dict(self.errors)}


LOOPS = Loops()
