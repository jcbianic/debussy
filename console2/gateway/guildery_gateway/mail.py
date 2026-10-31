"""Le courrier du Directeur (lot F1) : les asks de `bridge/asks.md`, les conversations et leurs messages, lus dans la v1 en processus.

Lecture seule ; l'écriture est `release_cmd_mail.py` (`ask-answer`, `ask-brief`, `mail-send`). Aucune règle n'est recopiée : les asks sont celles de
`parse_asks()`, la carte du lecteur celle de `read_brief()`, les conversations celles de `thread_index()` et `messages()` de bin/console.
Tailles bornées : 60 conversations, 200 messages par fil, 8000 caractères par message, 2000 par champ de la carte du lecteur.
"""
from __future__ import annotations

import re

from . import v1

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


def asks() -> dict:
    """{open: [...], closed: [...]} : les asks ouvertes avec leur réponse envoyée, leur relecture demandée et la carte du lecteur."""
    m = v1.load()
    parsed = m.parse_asks()
    answered = {}
    for x in m.messages():
        if x["ask"]:
            answered[x["ask"]] = {"at": x["at"], "handled": x["handled"], "text": _s(x["body"], 600)}
    out = []
    for a in parsed["open"]:
        out.append({"key": a["key"], "date": a["date"], "question": _s(a["question"]), "context": _s(a["context"]), "raw": _s(a["raw"], 3000),
                    "options": [{"key": o["key"], "label": _s(o["label"], 400)} for o in a["options"]],
                    "reply": answered.get(a["key"]), "redo": (m.BRIEFS / f"{a['key']}.redo").exists(), "brief": _brief(m.read_brief(a["key"]))})
    return {"open": out, "closed": [{"key": a["key"], "date": a["date"], "raw": _s(a["raw"], 3000)} for a in parsed["closed"]]}


def recipients() -> list[dict]:
    m = v1.load()
    out = [{"id": "governor", "name": "Maestro"}]
    for r in m.roster():
        if isinstance(r, dict) and isinstance(r.get("id"), str) and r["id"] != "governor":
            out.append({"id": r["id"], "name": _s(r.get("name") or r.get("label") or r["id"], 60)})
    return out


def threads() -> list[dict]:
    """Les conversations, la plus récemment active d'abord (thread_index de la v1) ; les archivées après les autres."""
    from .state import SOURCE   # tardif : state importe releases, qui importe le registre des commandes, qui importe ce module
    m = v1.load()
    idx = m.thread_index(m.messages(), SOURCE.pair().sessions)
    rows = [{"id": t["id"], "subject": t["subject"], "title": _s(t["title"], 90), "agent": t["agent"], "count": t["count"], "last": t["last"],
             "running": bool(t["running"]), "answered": bool(t["answered"]), "archived": bool(t["archived"])} for t in idx]
    rows.sort(key=lambda r: r["archived"])   # tri stable : l'ordre d'activité est gardé dans chaque groupe
    return rows[:THREADS_MAX]


def listing() -> dict:
    from .release_commands import MAIL_KINDS, HANDLERS
    return {"asks": asks(), "threads": threads(), "recipients": recipients(), "commands": [k for k in MAIL_KINDS if k in HANDLERS]}


def thread(tid: str) -> dict | None:
    """Les messages d'un fil (200 derniers, du plus ancien au plus récent) ; None pour un identifiant mal formé ou un fil sans message."""
    if not THREAD.match(tid):
        return None
    m = v1.load()
    msgs = [x for x in m.messages() if x["thread"] == tid]
    if not msgs:
        return None
    rows = [{"id": x["file"], "at": x["at"], "me": x["who"] == "director", "from": _s(x["from"] or ("director" if x["who"] == "director" else ""), 40),
             "to": _s(x["to"], 40), "text": _s(TAIL.sub("", x["body"]), TEXT_MAX), "handled": bool(x["handled"]),
             "attachments": len(x["attachments"])} for x in msgs[-MESSAGES_MAX:]]
    st = m.conv_settings(tid)
    return {"id": tid, "subject": m.subject(tid), "archived": bool(st.get("archived")), "agent": m.thread_agent(m.subject(tid), msgs[0]["to"]),
            "count": len(msgs), "messages": rows}
