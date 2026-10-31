"""A5 : `ship-merge`, la fusion d'une release dans main depuis la console v2 (= /api/ship/merge de la v1, bin/console, appelé en processus).

Aucune règle de refus n'est recopiée : `act("/api/ship/merge", {version, head})` de la v1 relit GitHub (`refresh_gh`), puis refuse si GitHub est
muet, si la release est inconnue ou sans PR vers main, si la tête a bougé depuis l'écran du Directeur (`head`), si une porte de la Livraison
n'est pas verte ; sinon `gh pr merge --squash --match-head-commit <tête>`, un message de trace au governor, et une relecture de GitHub.
La session et l'accès sont déjà vérifiés par app.py avant tout dispatch.

Deux processus, un cache (risque O5) : la v1 (sa boucle) et cette passerelle lisent et archivent GitHub chacune de son côté, sans verrou commun
(`GH_LOCK` est par processus). Une release fusionnée est archivée (`archive()`) par celui qui la voit en premier ; l'autre, qui l'a vue avant
la fin de l'écriture, l'archiverait aussi : `archived_at` réécrit et surtout `.request` redéposé, ce qui peut relancer un post-mortem déjà
consommé. Ici `archive()` est donc rendue idempotente DANS CE PROCESSUS (verrou de fichier runtime/archive.lock + verrou de thread, puis
« déjà archivée : rien »). Reste, hors de portée sans toucher à la v1, la fenêtre de quelques millisecondes où l'autre processus écrit
au même instant (voir tests/test_release_cmd_ship.py).

`gh` est celui du PATH : les tests y posent un faux `gh`, aucun ne touche le vrai.
"""
from __future__ import annotations

import fcntl
import re
import subprocess
import threading
import time

from . import v1
from .commands import Refused, refusal

HEAD = re.compile(r"^[0-9a-f]{7,40}$", re.I)       # contract-guildery/releases.ts HEAD
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")   # ID du contrat, borné comme one_line(…, 40) de la v1
DUPLICATE_S = 30                                    # la même fusion redemandée dans ce délai : double clic, refusée (conflict)

_merge = threading.Lock()          # une fusion à la fois, et seulement elle : les Go (verrou de commands.py) ne l'attendent pas
_recent: dict[tuple[str, str], float] = {}
_archive_threads = threading.Lock()
_installed = threading.Lock()


def parse(raw: dict) -> tuple[str, str]:
    """(version, tête) d'une commande ship-merge. Les mêmes bornes que le contrat TypeScript."""
    extra = set(raw) - {"kind", "id", "head"}
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {sorted(extra)[0]}", sorted(extra)[0]))
    for field, rx in (("id", VERSION), ("head", HEAD)):
        v = raw.get(field)
        if not isinstance(v, str) or not rx.fullmatch(v):
            raise Refused(400, refusal("invalid", f"{field} invalide", field))
    return raw["id"], raw["head"]


def guard(m, original):
    """`original` (l'archive() de la v1) rendue idempotente : verrou de thread + verrou de fichier, puis « déjà rangée : rien »."""
    original = getattr(original, "unlocked", original)   # l'archive() de la v1 prend déjà ce verrou : ici on le tient, on appelle son corps
    def archive(rel: dict) -> None:
        lock = m.RUNTIME / "archive.lock"
        record = m.RS.ARCHIVES / f"{rel['version']}.release.json"
        with _archive_threads:
            lock.parent.mkdir(parents=True, exist_ok=True)
            with open(lock, "a") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                try:
                    if record.exists():   # rangée par l'autre processus (ou par un refresh précédent) : ni `.request` redéposé, ni wake
                        return
                    original(rel)
                finally:
                    fcntl.flock(fh, fcntl.LOCK_UN)

    archive._ship_guard = True   # type: ignore[attr-defined]
    archive.__wrapped__ = original   # type: ignore[attr-defined]
    return archive


def _guard_archive(m) -> None:
    """Pose la garde sur `m.archive` (refresh_gh cherche `archive` dans les globales du module à chaque appel). Une seule fois."""
    with _installed:
        if not getattr(m.archive, "_ship_guard", False):
            m.archive = guard(m, m.archive)


def _refuse(e: ValueError) -> Refused:
    """Un refus de la v1 (ValueError, message affiché tel quel) -> son reçu."""
    msg = str(e)
    if msg.startswith("GitHub ne répond pas"):
        return Refused(503, refusal("unavailable", msg))
    if msg.startswith("release inconnue"):
        return Refused(400, refusal("invalid", msg, "id"))
    return Refused(409, refusal("conflict", msg))


def ship_merge(raw: dict) -> dict:
    version, head = parse(raw)
    if not _merge.acquire(blocking=False):
        raise Refused(409, refusal("conflict", "une fusion est déjà en cours : attends sa fin"))
    try:
        now = time.monotonic()
        for k in [k for k, t in _recent.items() if now - t > DUPLICATE_S]:
            del _recent[k]
        if (version, head) in _recent:
            raise Refused(409, refusal("conflict", f"la fusion de {version} vient d'être demandée"))
        m = v1.load()
        _guard_archive(m)
        try:
            m.act("/api/ship/merge", {"version": version, "head": head})
        except ValueError as e:
            raise _refuse(e)
        except subprocess.TimeoutExpired:
            raise Refused(503, refusal("unavailable", "GitHub n'a pas répondu à temps : vérifie l'état de la PR avant de réessayer"))
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"gh est inutilisable : {e}"))
        _recent[(version, head)] = time.monotonic()
        return {"task": version}
    finally:
        _merge.release()
