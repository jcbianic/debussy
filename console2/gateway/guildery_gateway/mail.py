"""Le courrier du Directeur (lot F1) : les asks de `bridge/asks.md`, les conversations et leurs messages, lus par `guildery.service.talk`.

Lecture seule ; l'écriture est `ReleaseFlow` (`ask-answer`, `ask-brief`, `mail-send`). Aucune règle n'est recopiée : les asks, la carte du lecteur, les conversations et leurs messages sont ceux de `Talk.overview()` et `Talk.thread()`.
||||||| parent of 1b7d53b (gateway: release_commands and mail docstrings say what ReleaseFlow now serves)
Lecture seule ; l'écriture est `ReleaseFlow` (`ask-answer`, `ask-brief`, `mail-send`). Aucune règle n'est recopiée : les asks sont celles de
`parse_asks()`, la carte du lecteur celle de `read_brief()`, les conversations celles de `thread_index()` et `messages()` de bin/console.
Tailles bornées : 60 conversations, 200 messages par fil, 8000 caractères par message, 2000 par champ de la carte du lecteur.
"""
from __future__ import annotations

import re

from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.talk import Talk

from . import v1
from .sessions import service as sessions_service

THREADS_MAX = 60
MESSAGES_MAX = 200
TEXT_MAX = 8000
FIELD_MAX = 2000
THREAD = re.compile(r"^[a-z][a-z0-9]*-[\w.\-]{1,70}$")
ASK_KEY = re.compile(r"^[0-9a-f]{10}$")
TAIL = re.compile(r"\n*📎 Pièces jointes[^\n]*(\n- .*)*$")   # la liste des pièces jointes (la page de la v1 la masque aussi)


def _s(v, n: int = FIELD_MAX) -> str:
    return v.strip()[:n] if isinstance(v, str) else ""


def _brief(b) -> dict | None:
    """La carte du lecteur (bridge/briefs/<clé>.json) réduite à des champs de texte bornés : un fichier écrit par un agent n'est pas cru."""
    if not isinstance(b, dict):
        return None
    opts = [{"key": _s(o.get("key"), 4), "label": _s(o.get("label"), 400), "effect": _s(o.get("effect"), 600)}
            for o in b.get("options", []) if isinstance(o, dict)][:6]
    rec = b.get("recommendation") if isinstance(b.get("recommendation"), dict) else {}
    links = [{"url": _s(x.get("url"), 400), "label": _s(x.get("label"), 120)} for x in b.get("links", [])
             if isinstance(x, dict) and re.match(r"^https?://", str(x.get("url") or ""))][:6]
    words = b.get("words")
    return {"title": _s(b.get("title"), 300), "question": _s(b.get("question")), "context": _s(b.get("context")), "whyNow": _s(b.get("why_now")),
            "situation": [_s(x, 400) for x in b.get("situation", []) if isinstance(x, str)][:8] if isinstance(b.get("situation"), list) else [],
            "options": opts, "verdict": _s(b.get("verdict"), 20), "missing": _s(b.get("missing")), "readerNote": _s(b.get("reader_note"), 400),
            "recommendation": {"key": _s(rec.get("key"), 4), "why": _s(rec.get("why"), 600), "by": _s(rec.get("by"), 20)} if rec.get("key") else None,
            "links": links, "words": words if isinstance(words, int) and 0 <= words < 100000 else 0}


def service() -> Talk:
    """Les messages de l'état lu (guildery.service.talk), reconstruits à chaque appel : la conf se relit. La passerelle ne lit que : pas de canal."""
    home = v1.state_home()
    return Talk(StateStore(home), Settings.load(home), sessions_service(), None, home=home)


def asks() -> dict:
    """{open: [...], closed: [...]} : les asks ouvertes avec leur réponse envoyée, leur relecture demandée et la carte du lecteur."""
    ov = service().overview()
    return _asks(ov)


def _asks(ov) -> dict:
    out = [{"key": a.key, "date": a.date, "question": _s(a.question), "context": _s(a.context), "raw": _s(a.raw, 3000),
            "options": [{"key": k, "label": _s(label, 400)} for k, label in a.options],
            "reply": {"at": a.reply.at, "handled": a.reply.handled, "text": _s(a.reply.text, 600)} if a.reply else None,
            "redo": a.redo, "brief": _brief(a.brief)} for a in ov.asks]
    return {"open": out, "closed": [{"key": a.key, "date": a.date, "raw": _s(a.raw, 3000)} for a in ov.closed]}


def _recipients(ov) -> list[dict]:
    return [{"id": r.id, "name": r.name if r.id == "governor" else _s(r.name, 60)} for r in ov.recipients]


def recipients() -> list[dict]:
    return _recipients(service().overview())


def _threads(ov) -> list[dict]:
    rows = [{"id": t.id, "subject": t.subject, "title": _s(t.title, 90), "agent": t.agent, "count": t.count, "last": t.last,
             "running": t.running, "answered": t.answered, "archived": bool(t.archived)} for t in ov.threads]
    rows.sort(key=lambda r: r["archived"])   # tri stable : l'ordre d'activité est gardé dans chaque groupe
    return rows[:THREADS_MAX]


def threads() -> list[dict]:
    """Les conversations, la plus récemment active d'abord ; les archivées après les autres."""
    return _threads(service().overview())


def listing() -> dict:
    from .release_commands import MAIL_KINDS, HANDLERS
    ov = service().overview()   # une seule lecture des messages pour les trois listes
    return {"asks": _asks(ov), "threads": _threads(ov), "recipients": _recipients(ov), "commands": [k for k in MAIL_KINDS if k in HANDLERS]}


def thread(tid: str) -> dict | None:
    """Les messages d'un fil (200 derniers, du plus ancien au plus récent) ; None pour un identifiant mal formé ou un fil sans message."""
    if not THREAD.match(tid):
        return None
    t = service().thread(tid)
    if t is None:
        return None
    rows = [{"id": x.file, "at": x.at, "me": x.who == "director", "from": _s(x.sender or ("director" if x.who == "director" else ""), 40),
             "to": _s(x.to, 40), "text": _s(TAIL.sub("", x.body), TEXT_MAX), "handled": x.handled,
             "attachments": len(x.attachments)} for x in t.messages[-MESSAGES_MAX:]]
    return {"id": tid, "subject": t.subject, "archived": t.archived, "agent": t.agent, "count": len(t.messages), "messages": rows}
