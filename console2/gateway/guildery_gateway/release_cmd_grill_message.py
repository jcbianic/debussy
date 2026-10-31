"""La commande `grill-message` (extension Guildery, contract-guildery/releases.ts) : un message libre du Directeur dans la conversation du grill
d'une release (thread `grill-<version>`, que Product tient). Elle passe par l'acte de la v1 en processus (`act("/api/message")` de bin/console) :
mêmes fichiers (bridge/inbox), même message, mêmes destinataire (le chef du fil : Product) et canal. Cette passerelle ne copie aucune règle.

Ce que la v1 fait côté page et que la passerelle refait : choisir la conversation (la plus récente non archivée du sujet `grill-<version>`, sinon
une nouvelle `grill-<version>-YYYYmmdd-HHMMSS`, heure de Paris), et ne pas écrire pour une version mal formée ou un lot auto (les gardes de /api/grill/answer).
Gardes de la passerelle : taille maximale (4000, ce que `clean()` de la v1 couperait en silence), refus sans écriture, doublon de 30 s.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime
from typing import Callable
from zoneinfo import ZoneInfo

from . import v1
from .commands import Refused, refusal
from .release_cmd_grill import DUPLICATE_S, ID

MAX_TEXT = 4000   # RELEASE_MESSAGE_MAX du contrat

_lock = threading.Lock()
_recent: dict[tuple, float] = {}


def conversation(m, version: str) -> str:
    """La conversation du grill où écrire : la plus récemment active, non archivée ; sinon une nouvelle (comme newConv de la page)."""
    subj, last = f"grill-{version}", {}
    for x in m.messages():
        if x.get("thread") and m.subject(x["thread"]) == subj:
            last[x["thread"]] = x.get("at") or ""
    for tid in sorted(last, key=last.get, reverse=True):
        if not m.conv_settings(tid).get("archived"):
            return tid
    return f"{subj}-{datetime.now(ZoneInfo('Europe/Paris')):%Y%m%d-%H%M%S}"


def message(raw: dict) -> dict:
    extra = sorted(set(raw) - {"kind", "id", "text"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    version, text = raw.get("id"), raw.get("text")
    if not isinstance(version, str) or not ID.match(version):
        raise Refused(400, refusal("invalid", "id invalide", "id"))
    if not isinstance(text, str) or not text.strip():
        raise Refused(400, refusal("invalid", "message vide", "text"))
    text = text.strip()
    if len(text) > MAX_TEXT:
        raise Refused(400, refusal("invalid", f"text : {MAX_TEXT} caractères au plus", "text"))
    m = v1.load()
    sig = ("grill-message", version, text)
    with _lock:
        now = time.monotonic()
        for k in [k for k, t in _recent.items() if now - t >= DUPLICATE_S]:
            del _recent[k]
        if sig in _recent:
            raise Refused(409, refusal("conflict", "ce message vient d'être envoyé : Product le traite"))
        try:
            if not m.RS.VERSION.fullmatch(version):   # les mêmes gardes que /api/grill/answer : une version, jamais un lot
                raise ValueError("release inconnue")
            if m.AUTO_VERSION.fullmatch(version):
                raise ValueError(f"{version} : {m.NO_AUTO}")
            m.act("/api/message", {"text": text, "to": "governor", "release": version, "thread": conversation(m, version)})
        except ValueError as e:
            unknown = str(e).startswith("release inconnue")
            raise Refused(400 if unknown else 409, refusal("invalid" if unknown else "conflict", str(e), "id" if unknown else None))
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))
        _recent[sig] = now
    return {"task": version}


HANDLERS: dict[str, Callable[[dict], dict]] = {"grill-message": message}
