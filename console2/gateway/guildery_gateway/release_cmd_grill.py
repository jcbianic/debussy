"""Les commandes `grill-answer` et `grill-visual` (extension Guildery, contract-guildery/releases.ts) : la réponse du Directeur à une question du
grill d'une release, et « Montre-moi ». Elles passent par les actes de la v1, en processus (`act("/api/grill/answer")`, `act("/api/grill/visual")`
de bin/console) : mêmes règles de refus, mêmes fichiers, mêmes messages bridge. Cette passerelle ne copie aucune règle, elle traduit le contrat
vers l'acte et son refus vers un reçu.

Seul ajout propre à la passerelle : la garde de doublons. La même commande avec les mêmes arguments dans les 30 s (double clic, onglet périmé) : 409,
sans rien écrire.
"""
from __future__ import annotations

import re
import threading
import time
from typing import Callable

from . import v1
from .commands import Refused, refusal

DUPLICATE_S = 30
MAX_NOTE = 3000                                          # RELEASE_NOTE_MAX du contrat
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")    # contract-guildery/releases.ts
REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$")
KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
# Les refus de la v1 qui sont une entrée fausse (400) ; tout autre refus (lot auto, …) est un conflit (409).
INVALID = ("release inconnue", "question introuvable", "choix inconnu", "une note est requise")
FIELD = {"release inconnue": "id", "question introuvable": "question", "choix inconnu": "key", "une note est requise": "note"}

_lock = threading.Lock()   # un acte du grill à la fois : la garde de doublons et l'écriture ne se croisent pas
_recent: dict[tuple, float] = {}


def _parse(raw: dict, fields: tuple[str, ...]) -> dict:
    extra = sorted(set(raw) - {"kind", *fields})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    for name, rx in (("id", ID), ("question", REF), ("key", KEY)):
        if name in fields and (not isinstance(raw.get(name), str) or not rx.match(raw[name])):
            raise Refused(400, refusal("invalid", f"{name} invalide", name))
    note = raw.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > MAX_NOTE:
        raise Refused(400, refusal("invalid", f"note : texte de {MAX_NOTE} caractères au plus", "note"))
    return {f: raw[f] for f in ("id", "question", "key") if f in fields} | {"note": note.strip()}


def _refusal(e: ValueError) -> Refused:
    msg = str(e)
    for start in INVALID:
        if msg.startswith(start):
            return Refused(400, refusal("invalid", msg, FIELD[start]))
    return Refused(409, refusal("conflict", msg))


def _act(kind: str, path: str, args: dict, body: dict) -> dict:
    """L'acte de la v1 sous verrou, après la garde de doublons ; rend les champs du reçu. Le doublon se note seulement après un succès."""
    m = v1.load()
    sig = (kind, *sorted(args.items()))
    with _lock:
        now = time.monotonic()
        for k in [k for k, t in _recent.items() if now - t >= DUPLICATE_S]:
            del _recent[k]
        if sig in _recent:
            raise Refused(409, refusal("conflict", f"déjà envoyée à l'instant ({kind}, question {args['question']}) : Product la traite"))
        try:
            m.act(path, body)
        except ValueError as e:
            raise _refusal(e)
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))
        _recent[sig] = now
    return {"task": args["id"]}


def answer(raw: dict) -> dict:
    a = _parse(raw, ("id", "question", "key", "note"))
    return _act("grill-answer", "/api/grill/answer", a, {"version": a["id"], "question": a["question"], "choice": a["key"], "note": a["note"]})


def visual(raw: dict) -> dict:
    a = _parse(raw, ("id", "question", "note"))
    return _act("grill-visual", "/api/grill/visual", a, {"version": a["id"], "question": a["question"], "note": a["note"]})


HANDLERS: dict[str, Callable[[dict], dict]] = {"grill-answer": answer, "grill-visual": visual}
