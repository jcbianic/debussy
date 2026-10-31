"""A2 : `review-answer`, trancher un constat de la revue d'une release (= POST /api/review/answer de la v1, appelé en processus).

Le choix : fix | issue | follow-up | accept | dig. `issue` est l'alias de `follow-up` (la v1 n'a qu'un bouton : « Issue de suivi ») ; la v1 reçoit toujours
`follow-up`. Les règles de refus sont celles de `act("/api/review/answer")` (release inconnue, constat introuvable, choix inconnu) : 409 avec
leur message. Garde propre à cette passerelle : le même choix du même constat (même note) répété en moins de 30 s est refusé (double clic,
onglet périmé), sans rien écrire.
"""
from __future__ import annotations

import re
import threading
import time

from . import v1
from .commands import Refused, refusal, v1_refusal

DUPLICATE_S = 30
ALIAS = {"issue": "follow-up"}
VERDICTS = ("fix", "issue", "follow-up", "accept", "dig")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,79}\Z")
NOTE_MAX = 3000


def _invalid(msg: str, field: str) -> Refused:
    return Refused(400, refusal("invalid", msg, field))
_lock = threading.Lock()
_recent: dict[tuple, float] = {}


def handle(raw: dict) -> dict:
    version, finding, verdict, note = raw.get("id"), raw.get("finding"), raw.get("verdict"), raw.get("note") or ""
    extra = sorted(set(raw) - {"kind", "id", "finding", "verdict", "note"})
    if extra:
        raise _invalid(f"champ inconnu : {extra[0]}", extra[0])
    if not (isinstance(version, str) and ID.match(version)):
        raise _invalid("identifiant de release invalide", "id")
    if not (isinstance(finding, str) and REF.match(finding)):
        raise _invalid("identifiant de constat invalide", "finding")
    if verdict not in VERDICTS:
        raise _invalid("verdict manquant ou inconnu", "verdict")
    if not isinstance(note, str) or len(note) > NOTE_MAX:
        raise _invalid(f"note : texte de {NOTE_MAX} caractères au plus", "note")
    choice = ALIAS.get(verdict, verdict)
    m = v1.load()
    key, now = (version, finding, choice, note.strip()), time.monotonic()
    with _lock:
        for k in [k for k, t in _recent.items() if now - t >= DUPLICATE_S]:
            del _recent[k]
        if key in _recent:
            raise Refused(409, refusal("conflict", f"constat {finding} déjà tranché à l'instant ({choice}) : la réponse est partie"))
        try:
            m.act("/api/review/answer", {"version": version, "finding": finding, "choice": choice, "note": note})
        except ValueError as e:
            raise v1_refusal(e)
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))
        _recent[key] = now
    return {"task": f"{version}/{finding}"}
