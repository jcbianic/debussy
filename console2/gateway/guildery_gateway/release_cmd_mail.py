"""Les commandes du courrier du Directeur (lot F1, extension Guildery : contract-guildery/releases.ts) : répondre à une ask (`ask-answer`),
la faire relire (`ask-brief`) et écrire à un agent (`mail-send`). Elles passent par les actes de la v1 en processus (`act("/api/ask")`,
`act("/api/brief")`, `act("/api/message")` de bin/console) : mêmes fichiers (bridge/inbox, bridge/briefs), mêmes messages, mêmes refus.
Cette passerelle ne copie aucune règle ; elle ajoute des tailles maximales, un refus sans écriture et un garde de doublon de 30 s.

Ce que la v1 fait côté page et que la passerelle refait : choisir la conversation (la plus récente non archivée du sujet, sinon une nouvelle
`<sujet>-YYYYmmdd-HHMMSS`, heure de Paris) et sortir une conversation archivée de ses archives quand on y écrit.
Les pièces jointes (`/api/upload`) ne sont pas servies : second temps du lot (MAPPING.md).
"""
from __future__ import annotations

import re
import threading
import time
from datetime import datetime
from typing import Callable
from zoneinfo import ZoneInfo

from . import v1
from .commands import Refused, refusal
from .mail import ASK_KEY, THREAD

DUPLICATE_S = 30
MAX_TEXT = 4000      # clean() de la v1 coupe un message à 4000 : refuser vaut mieux que couper en silence
MAX_NOTE = 3000      # la note d'une réponse (/api/ask)
MAX_BRIEF = 2000     # la remarque faite au lecteur (/api/brief)
CHOICE = re.compile(r"^(?:[A-D]|later|other)$")
DEPT = re.compile(r"^[a-z][a-z0-9_-]{0,19}$")

_lock = threading.Lock()
_recent: dict[tuple, float] = {}

# Les refus de act() sont des ValueError au message de la v1 (repris tel quel) : début du message -> (statut, code, champ).
V1_REFUSALS = (
    ("ask introuvable", 409, "conflict", None),
    ("une note est requise", 400, "invalid", "note"),
    ("dis au lecteur", 400, "invalid", "note"),
    ("choix inconnu", 400, "invalid", "choice"),
    ("message vide", 400, "invalid", "text"),
    ("destinataire inconnu", 400, "invalid", "to"),
    ("fil invalide", 400, "invalid", "thread"),
)


def _only(raw: dict, allowed: set[str]) -> None:
    extra = sorted(set(raw) - {"kind"} - allowed)
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))


def _text(raw: dict, field: str, limit: int, required: bool = False) -> str:
    v = raw.get(field, "")
    if not isinstance(v, str):
        raise Refused(400, refusal("invalid", f"{field} : texte attendu", field))
    v = v.strip()
    if required and not v:
        raise Refused(400, refusal("invalid", "message vide" if field == "text" else f"{field} manquant", field))
    if len(v) > limit:
        raise Refused(400, refusal("invalid", f"{field} : {limit} caractères au plus", field))
    return v


def conversation(m, subj: str) -> str:
    """La conversation où écrire : la plus récemment active du sujet, non archivée ; sinon une nouvelle (comme newConv de la page)."""
    last = {}
    for x in m.messages():
        if x.get("thread") and m.subject(x["thread"]) == subj:
            last[x["thread"]] = x.get("at") or ""
    for tid in sorted(last, key=last.get, reverse=True):
        if not m.conv_settings(tid).get("archived"):
            return tid
    return f"{subj}-{datetime.now(ZoneInfo('Europe/Paris')):%Y%m%d-%H%M%S}"


def _run(sig: tuple, act: Callable[[object], dict]) -> dict:
    """Le garde de doublon, puis l'acte de la v1 ; ses refus deviennent des reçus. Rien n'est écrit sur un refus."""
    m = v1.load()
    with _lock:
        now = time.monotonic()
        for k in [k for k, t in _recent.items() if now - t >= DUPLICATE_S]:
            del _recent[k]
        if sig in _recent:
            raise Refused(409, refusal("conflict", "ce courrier vient d'être envoyé : le maestro le traite"))
        try:
            out = act(m)
        except ValueError as e:
            msg = str(e)
            status, code, field = next(((s, c, f) for p, s, c, f in V1_REFUSALS if msg.startswith(p)), (409, "conflict", None))
            raise Refused(status, refusal(code, msg, field))
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))
        _recent[sig] = now
    return out


def _key(raw: dict) -> str:
    key = raw.get("key")
    if not isinstance(key, str) or not ASK_KEY.match(key):
        raise Refused(400, refusal("invalid", "clé d'ask invalide", "key"))
    return key


def answer(raw: dict) -> dict:
    """`ask-answer` {key, choice, note?} = /api/ask : A à D, `later` (pas maintenant) ou `other` (note requise)."""
    _only(raw, {"key", "choice", "note"})
    key = _key(raw)
    choice = raw.get("choice")
    if not isinstance(choice, str) or not CHOICE.match(choice):
        raise Refused(400, refusal("invalid", "choix inconnu : A à D, later ou other", "choice"))
    note = _text(raw, "note", MAX_NOTE)
    if choice == "other" and not note:
        raise Refused(400, refusal("invalid", "une note est requise pour une autre réponse", "note"))

    def act(m):
        return m.act("/api/ask", {"key": key, "choice": choice, "note": note, "thread": conversation(m, f"ask-{key}")})
    _run(("ask-answer", key, choice, note), act)
    return {"task": key}


def brief(raw: dict) -> dict:
    """`ask-brief` {key, note} = /api/brief (« Pas assez clair ») : le lecteur refait la carte avec la remarque, au prochain battement."""
    _only(raw, {"key", "note"})
    key = _key(raw)
    note = _text(raw, "note", MAX_BRIEF, required=True)

    def act(m):
        if (m.BRIEFS / f"{key}.redo").exists():   # la page de la v1 n'offre pas le bouton une fois la relecture demandée
            raise ValueError("ask introuvable : relecture déjà demandée")
        return m.act("/api/brief", {"key": key, "note": note})
    _run(("ask-brief", key, note), act)
    return {"task": key}


def send(raw: dict) -> dict:
    """`mail-send` {to, text, thread?} = /api/message : un message du Directeur à un département (ou au maestro), dans une conversation."""
    _only(raw, {"to", "text", "thread"})
    to = raw.get("to")
    if not isinstance(to, str) or not DEPT.match(to):
        raise Refused(400, refusal("invalid", "destinataire invalide", "to"))
    text = _text(raw, "text", MAX_TEXT, required=True)
    thread = raw.get("thread")
    if thread is not None and (not isinstance(thread, str) or not THREAD.match(thread)):
        raise Refused(400, refusal("invalid", "fil invalide", "thread"))

    def act(m):
        if to not in {r["id"] for r in m.roster()} | {"governor"}:
            raise ValueError("destinataire inconnu")
        th = thread or conversation(m, f"dept-{to}")
        if m.conv_settings(th).get("archived"):   # y écrire la sort des archives (sendConv de la page)
            m.act("/api/conversation", {"thread": th, "archived": False})
        return m.act("/api/message", {"text": text, "to": to, "thread": th})
    out = _run(("mail-send", to, thread or "", text), act)
    return {"task": out["id"]}


HANDLERS: dict[str, Callable[[dict], dict]] = {"ask-answer": answer, "ask-brief": brief, "mail-send": send}
