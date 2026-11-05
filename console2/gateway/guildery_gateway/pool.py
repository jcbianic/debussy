"""Le pool de sessions de Guildery et sa part d'auto-amélioration (guildery.conf : POOL_MAX, IMPROVE_MAX ; surchargés par operating/workers.json, clés `pool` et `improve`).

Lecture : les chiffres en vigueur viennent de `Settings` (le guildery.conf du code, évalué pour l'état), dont `pool_counts` (IMPROVE_RUNNING : les pid vivants de
runtime/pool/improve/, IMPROVE_QUEUED : runtime/improve-queue/), et des sessions `worker` en cours. La règle « plein » est celle de bin/guildery.bash (spawn d'un improve-*) :
m >= IMPROVE_MAX ou w + m >= POOL_MAX (m : sessions improve-* en cours, w : chantiers en cours).
Écriture : `set_improve`, le geste « places d'auto-amélioration » de la v1 (POST /api/workers) réduit à cette clé : operating/workers.json réécrit d'un bloc
(StateStore : fichier voisin puis os.replace), les autres clés gardées, `by` et `at` renseignés.
"""
from __future__ import annotations

from guildery.repository.state_store import StateStore

from . import conf
from .clock import now_iso
from .paths import state_home

WORKERS = "operating/workers.json"
POOL_MIN, POOL_CAP = 1, 24   # les bornes de `pool` que Settings honore


def is_full(running: int, improve_max: int, workers: int, pool_max: int) -> bool:
    """La règle de bin/guildery.bash : une session improve-* ne démarre pas quand ses places sont prises ou que le pool entier l'est."""
    return running >= improve_max or workers + running >= pool_max


def counts(sessions: list[dict] | None = None) -> dict:
    """{max, improve, running, queued, workers, full} : le pool en vigueur. `sessions` : les enregistrements de session déjà lus (sinon lus ici)."""
    s = conf.settings()
    if sessions is None:
        from . import sessions as sess_mod
        sessions = sess_mod.records()
    pool_max, improve_max = int(s.get("POOL_MAX")), int(s.get("IMPROVE_MAX"))
    running, queued = int(s.get("IMPROVE_RUNNING") or 0), int(s.get("IMPROVE_QUEUED") or 0)
    workers = sum(1 for x in sessions if x.get("status") == "running" and x.get("worker") is True)
    return dict(max=pool_max, improve=improve_max, running=running, queued=queued, workers=workers,
                full=is_full(running, improve_max, workers, pool_max))


def places(c: dict) -> tuple[int, int, str]:
    """(occupées, places, nom) de ce qui manque à une session improve-* : le plafond d'auto-amélioration d'abord, sinon celui du pool entier."""
    if c["running"] >= c["improve"]:
        return c["running"], c["improve"], "pool d'auto-amélioration"
    return c["workers"] + c["running"], c["max"], "pool"


def reason(c: dict) -> str:
    """Pourquoi une carte sans session attend : la place qui manque."""
    used, size, name = places(c)
    return f"en attente d'une place : {name} plein ({used}/{size})"


def wait_of(c: dict) -> dict:
    """Les champs de BlockedView d'une carte qui attend une place : le motif et le compte affiché."""
    used, size, _ = places(c)
    return dict(reason=reason(c), pool={"running": used, "max": size})


def set_improve(value: object) -> None:
    """Fixe IMPROVE_MAX : un entier de 0 à pool - 1 (le pool en vigueur). ValueError (message français) sur un refus de valeur."""
    pool_max = int(conf.settings().get("POOL_MAX"))
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= pool_max - 1:
        raise ValueError(f"auto-amélioration : de 0 à {pool_max - 1} places (moins que le pool de {pool_max})")
    store = StateStore(state_home())
    if (state_home() / WORKERS).exists():
        doc = store.read(WORKERS)
        if not isinstance(doc, dict):
            raise ValueError("operating/workers.json n'est pas lisible : il n'est pas réécrit")
    else:
        doc = {}
    pool = doc.get("pool")
    if isinstance(pool, bool) or not isinstance(pool, int) or not POOL_MIN <= pool <= POOL_CAP:   # sans `pool` valable, Settings ignore `improve`
        doc["pool"] = pool_max
    doc.update(improve=value, by="director via console", at=now_iso())
    store.write(WORKERS, doc)
