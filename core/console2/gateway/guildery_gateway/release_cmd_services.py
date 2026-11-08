"""`services-restart` (extension Guildery, contract-guildery/releases.ts) : redémarrer la console v2 et/ou la passerelle depuis Instance › Machine.

Les unités sont une liste blanche (UNITS : console2, gateway) ; le tick n'en fait pas partie, il se réveille par `wake` (« Réveiller »). La passerelle part
toujours la dernière : elle porte la requête, son redémarrage coupe la connexion. Le redémarrage ne se fait jamais dans la requête : le reçu revient
d'abord, `_later` lance le redémarrage une seconde après (un Timer daemon ; les tests y mettent un appel direct). C'est le Host des interrupteurs
(`release_cmd_switch.HOST`, sinon celui de la machine) qui redémarre : systemd ou launchd, jamais ce module. Un échec après le reçu se journalise sur stderr.
Trois gardes, rien n'est écrit sur un refus : 409 tant qu'un atterrissage tient runtime/land.lock (la même sonde que Land.status ; un bin/land n'est jamais
coupé), 409 tant qu'une reconstruction tient runtime/console2-build.lock (la même sonde ; bin/land et `bin/console2 rebuild` le prennent, même pour un redémarrage
sans reconstruction : on ne redémarre pas la console au milieu d'un échange de .output), 409 pour un second clic dans les DUPLICATE_S (la garde des interrupteurs,
quelles que soient les unités). Un succès laisse l'événement `services.restart`.
`build: true` (la console seule, jamais avec la passerelle) : après le reçu, `bin/console2 rebuild` construit cet arbre et met le build en place (il prend lui-même le
verrou de build, la passerelle ne le tient pas), puis la console redémarre, SEULEMENT si la reconstruction a réussi ; un échec ne redémarre rien et se dit sur stderr.
runtime/console2-build.json passe à `building` avant le reçu (la console le lit dès la réponse) ; si la reconstruction échoue sans l'avoir fermé (délai, bin/console2
absent, code 75), il passe à `failed`.
"""
from __future__ import annotations

import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from guildery.repository.state_store import StateStore

from . import host, release_cmd_switch
from .commands import Refused, refusal
from .paths import state_home

UNITS = {"console2": "guildery-console2", "gateway": "guildery-gateway"}   # l'ordre est celui du redémarrage : la passerelle en dernier
SETTLE_S = 3   # LAND_SETTLE_S de bin/land : l'attente avant de juger les unités
DELAY_S = 1.0

LAND_LOCK = "runtime/land.lock"
BUILD_LOCK = "runtime/console2-build.lock"
BUILD_STATE = "runtime/console2-build.json"
REBUILD_TIMEOUT_S = 900
BUSY = 75   # le code de bin/console2 rebuild quand le verrou de build est tenu


def _timer(fn: Callable[[], None]) -> None:
    t = threading.Timer(DELAY_S, fn)
    t.daemon = True
    t.start()


_later: Callable[[Callable[[], None]], None] = _timer


def _run_rebuild(home: Path) -> tuple[int, str]:
    """`bin/console2 rebuild` de l'arbre `home`, sortie capturée ; un délai dépassé ou un bin/console2 absent est un échec, jamais une exception."""
    try:
        r = subprocess.run([str(home / "bin/console2"), "rebuild"], capture_output=True, text=True, timeout=REBUILD_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return 124, f"délai dépassé ({REBUILD_TIMEOUT_S} s)"
    except OSError as e:
        return 127, f"{type(e).__name__} : {e}"
    return r.returncode, (r.stdout or "") + (r.stderr or "")


_rebuild: Callable[[Path], tuple[int, str]] = _run_rebuild


def _build_state(store: StateStore, state: str, error: str = "") -> None:
    """runtime/console2-build.json comme bin/console2 l'écrit ({state, sha, at[, error]}) ; le sha est celui déjà écrit, que la passerelle ne cherche pas."""
    old = store.read(BUILD_STATE)
    sha = old.get("sha", "unknown") if isinstance(old, dict) else "unknown"
    doc = {"state": state, "sha": sha, "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **({"error": error} if error else {})}
    store.write(BUILD_STATE, doc, indent=None)


def _rebuilt(home: Path) -> bool:
    """La reconstruction a réussi ; sinon la raison est sur stderr et le json, resté `building`, passe à `failed`."""
    store = StateStore(home)
    try:
        code, out = _rebuild(home)
    except Exception as e:
        code, out = 1, f"{type(e).__name__} : {e}"
    if code == 0:
        return True
    print(f"services-restart : la reconstruction a échoué (code {code}), rien n'est redémarré : {out.strip()[-500:]}", file=sys.stderr, flush=True)
    state = store.read(BUILD_STATE)
    if isinstance(state, dict) and state.get("state") == "building":
        _build_state(store, "failed", "un atterrissage construit déjà" if code == BUSY else "la reconstruction a échoué")
    return False


def _restart(units: tuple[str, ...], build: bool = False) -> None:
    try:
        if build and not _rebuilt(state_home()):
            return
        down = (release_cmd_switch.HOST or host.machine()).restart(*units, settle=SETTLE_S)
        if down:
            print(f"services-restart : inactives après le redémarrage : {', '.join(down)}", file=sys.stderr, flush=True)
    except Exception as e:   # le reçu est déjà parti : rien à remonter
        print(f"services-restart : {type(e).__name__} : {e}", file=sys.stderr, flush=True)


def services_restart(raw: dict) -> dict:
    release_cmd_switch._only(raw, ("units", "build"))
    units = raw.get("units")
    if not isinstance(units, list) or not units:
        raise Refused(400, refusal("invalid", "units : console2 et/ou gateway", "units"))
    if "tick" in units:
        raise Refused(400, refusal("invalid", "units : le tick se réveille par « Réveiller » (wake), il ne redémarre pas", "units"))
    if any(not isinstance(u, str) or u not in UNITS for u in units):
        raise Refused(400, refusal("invalid", "units : console2 et/ou gateway", "units"))
    if len(set(units)) != len(units):
        raise Refused(400, refusal("invalid", "units : sans doublon", "units"))
    build = raw.get("build")
    if "build" in raw and (build is not True or units != ["console2"]):
        raise Refused(400, refusal("invalid", "build : seulement true, et seulement avec units [console2]", "build"))
    ordered = tuple(UNITS[u] for u in UNITS if u in units)
    sw = release_cmd_switch
    with sw._lock:
        store = StateStore(sw._home())
        with store.lock(LAND_LOCK, wait=False) as free:   # la sonde de Land.status : relâchée aussitôt, le redémarrage ne tient pas le verrou
            if not free:
                raise Refused(409, refusal("conflict", "un atterrissage est en cours : la relance attend qu'il finisse"))
        with store.lock(BUILD_LOCK, wait=False) as free:   # la même sonde, relâchée aussitôt : bin/console2 rebuild prend lui-même le verrou
            if not free:
                raise Refused(409, refusal("conflict", "une reconstruction est en cours : la relance attend qu'elle finisse"))
        sig = ("services-restart",)
        sw._duplicate(sig)
        if build:
            _build_state(store, "building")
        store.log("services.restart", units=[u for u in UNITS if u in units], by="director via console2", **({"build": True} if build else {}))
        sw._recent[sig] = time.monotonic()
    _later(lambda: _restart(ordered, bool(build)))
    return {"task": "services"}


HANDLERS: dict[str, Callable[[dict], dict]] = {"services-restart": services_restart}
