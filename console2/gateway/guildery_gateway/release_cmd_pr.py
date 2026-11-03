"""A7 : `pr-verdict`, le verdict du Directeur sur une PR de carte (= /api/pr de la v1, bin/console, appelé en processus) : bon pour la release,
changements, question, en attente, ou une preuve demandée.

Aucune règle de refus n'est recopiée : `act("/api/pr", {pr, verdict, note, release, proof})` de la v1 refuse un verdict inconnu, une note manquante
(changements, question), une preuve hors du catalogue ; sinon il écrit UN message dans bridge/inbox (une question ou une preuve va dans la
conversation `pr-<n>` de la carte). Ajout propre à la passerelle : la PR doit appartenir à la release `id` (même règle que la fiche, GET
/api/release/{id}/pr/{n}), et la garde de doublons de 30 s. La session et l'accès sont déjà vérifiés par app.py avant tout dispatch.
"""
from __future__ import annotations

import re
import threading
import time

from . import releases, v1
from .commands import Refused, refusal

DUPLICATE_S = 30
NOTE_MAX = 3000        # RELEASE_NOTE_MAX du contrat
PROOF_MAX = 300
VERDICTS = ("approve", "changes", "question", "hold", "proof")
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
INVALID = {"verdict inconnu": "verdict", "une note est requise": "note", "preuve hors du catalogue": "proof"}   # refus de la v1 : une entrée fausse (400)

_lock = threading.Lock()
_recent: dict[tuple, float] = {}


def _bad(message: str, field: str) -> Refused:
    return Refused(400, refusal("invalid", message, field))


def parse(raw: dict) -> dict:
    extra = sorted(set(raw) - {"kind", "id", "pr", "verdict", "note", "proof"})
    if extra:
        raise _bad(f"champ inconnu : {extra[0]}", extra[0])
    if not isinstance(raw.get("id"), str) or not ID.match(raw["id"]):
        raise _bad("id invalide", "id")
    pr = raw.get("pr")
    if not isinstance(pr, int) or isinstance(pr, bool) or not 1 <= pr <= 10**9:
        raise _bad("pr : un numéro de PR", "pr")
    if raw.get("verdict") not in VERDICTS:
        raise _bad("verdict inconnu", "verdict")
    note = raw.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > NOTE_MAX:
        raise _bad(f"note : texte de {NOTE_MAX} caractères au plus", "note")
    proof = raw.get("proof", "")
    if not isinstance(proof, str) or len(proof.strip()) > PROOF_MAX or re.search(r"[\r\n]", proof.strip()):
        raise _bad(f"proof : une ligne de {PROOF_MAX} caractères au plus", "proof")
    if raw["verdict"] == "proof" and not proof.strip():
        raise _bad("proof : la ligne de preuve demandée", "proof")
    if raw["verdict"] != "proof" and proof.strip():
        raise _bad("proof : seulement pour une preuve", "proof")
    return {"id": raw["id"], "pr": pr, "verdict": raw["verdict"], "note": note.strip(), "proof": proof.strip()}


def _refuse(e: ValueError) -> Refused:
    msg = str(e)
    for start, field in INVALID.items():
        if msg.startswith(start):
            return _bad(msg, field)
    return Refused(409, refusal("conflict", msg))


def pr_verdict(raw: dict) -> dict:
    a = parse(raw)
    if releases.flow().pull(a["id"], a["pr"]) is None:
        raise _bad(f"la PR #{a['pr']} n'appartient pas à la release {a['id']}", "pr")
    m = v1.load()
    sig = (a["id"], a["pr"], a["verdict"], a["note"], a["proof"])
    with _lock:
        now = time.monotonic()
        for k in [k for k, t in _recent.items() if now - t >= DUPLICATE_S]:
            del _recent[k]
        if sig in _recent:
            raise Refused(409, refusal("conflict", f"déjà envoyé à l'instant (PR #{a['pr']}, {a['verdict']}) : le maestro le traite"))
        body = {"pr": a["pr"], "verdict": a["verdict"], "note": a["note"], "release": a["id"], **({"proof": a["proof"]} if a["proof"] else {})}
        try:
            m.act("/api/pr", body)
        except ValueError as e:
            raise _refuse(e)
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))
        _recent[sig] = now
    return {"task": a["id"]}


HANDLERS = {"pr-verdict": pr_verdict}
