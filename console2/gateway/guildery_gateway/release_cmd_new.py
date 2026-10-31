"""A6 : `release-new`, « Nouvelle release » (= /api/release/new de la v1, bin/console, appelé en processus).

Aucune règle de refus n'est recopiée : `act("/api/release/new", {version, text, issues, note})` de la v1 vérifie le nom provisoire
(<nature>-<mot>), la longueur de la direction, que la release n'est pas déjà livrée, que la branche `release/<version>` et le milestone
n'existent pas déjà (ou sont fermés), puis, sur GitHub, crée le milestone et coupe la branche depuis main ; il enregistre la direction et
dépose le premier message du cadrage chez Product, puis relit GitHub. La session et l'accès sont déjà vérifiés par app.py avant tout dispatch.

`gh` est celui du PATH : les tests y posent un faux `gh`, aucun ne touche le vrai GitHub. Les suggestions de direction (/api/release/suggest)
n'ont pas de commande dans le contrat : elles ne sont pas servies ici.
"""
from __future__ import annotations

import re
import subprocess
import threading
import time

from . import v1
from .commands import Refused, refusal

DUPLICATE_S = 30
TEXT_MAX = 200       # RELPRIO_MAX de la v1
NOTE_MAX = 3000      # RELEASE_NOTE_MAX du contrat
ISSUES_MAX = 12
PROVISIONAL = re.compile(r"(patch|mineure|majeure)-([a-z0-9][a-z0-9-]{0,22}[a-z0-9])")   # bin/lib/release_steps.py PROVISIONAL

_lock = threading.Lock()     # un lancement à la fois : les appels GitHub peuvent durer ; il ne bloque pas les Go (verrou de commands.py)
_recent: dict[tuple, float] = {}


def _bad(message: str, field: str) -> Refused:
    return Refused(400, refusal("invalid", message, field))


def parse(raw: dict) -> dict:
    extra = sorted(set(raw) - {"kind", "version", "text", "issues", "note"})
    if extra:
        raise _bad(f"champ inconnu : {extra[0]}", extra[0])
    version = raw.get("version")
    if not isinstance(version, str) or not PROVISIONAL.fullmatch(version):
        raise _bad("version invalide : <nature>-<mot> attendu (patch, mineure ou majeure, puis 2 à 24 caractères a-z, 0-9 ou -)", "version")
    text = raw.get("text", "")
    if not isinstance(text, str) or len(text.strip()) > TEXT_MAX or re.search(r"[\r\n]", text.strip()):
        raise _bad(f"text : une ligne de {TEXT_MAX} caractères au plus", "text")
    note = raw.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > NOTE_MAX:
        raise _bad(f"note : texte de {NOTE_MAX} caractères au plus", "note")
    issues = raw.get("issues", [])
    if (not isinstance(issues, list) or len(issues) > ISSUES_MAX
            or not all(isinstance(n, int) and not isinstance(n, bool) and n > 0 for n in issues)):
        raise _bad(f"issues : {ISSUES_MAX} numéros au plus", "issues")
    return {"version": version, "text": text.strip(), "issues": sorted(set(issues)), "note": note.strip()}


def _refuse(e: ValueError) -> Refused:
    """Un refus de la v1 (ValueError, message affiché tel quel) -> son reçu."""
    msg = str(e)
    if msg.startswith("nom invalide"):
        return _bad(msg, "version")
    if msg.startswith("direction trop longue"):
        return _bad(msg, "text")
    if msg.startswith("GitHub :"):
        return Refused(503, refusal("unavailable", msg))
    return Refused(409, refusal("conflict", msg))


def release_new(raw: dict) -> dict:
    a = parse(raw)
    if not _lock.acquire(blocking=False):
        raise Refused(409, refusal("conflict", "un lancement de release est déjà en cours : attends sa fin"))
    try:
        now = time.monotonic()
        for k in [k for k, t in _recent.items() if now - t >= DUPLICATE_S]:
            del _recent[k]
        sig = (a["version"], a["text"], tuple(a["issues"]), a["note"])
        if sig in _recent:
            raise Refused(409, refusal("conflict", f"le lancement de {a['version']} vient d'être demandé : Product traite le cadrage"))
        m = v1.load()
        try:
            m.act("/api/release/new", a)
        except ValueError as e:
            raise _refuse(e)
        except subprocess.TimeoutExpired:
            raise Refused(503, refusal("unavailable", "GitHub n'a pas répondu à temps : vérifie la branche et le milestone avant de réessayer"))
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"écriture ou gh impossible : {e.strerror or e}"))
        _recent[sig] = time.monotonic()
        return {"task": a["version"]}
    finally:
        _lock.release()


HANDLERS = {"release-new": release_new}
