"""Le fil de discussion d'une carte (contract/interactions.ts ThreadEntryView) : la conversation `proposal-<id>` que la v1 tient
(l'idée du Director, les réponses d'AIOps qui la cadre) et les verdicts du Director sur la carte. Lecture de `messages()` seulement :
écrire dans le fil serait une commande, que cette passerelle ne sert pas.
"""
from __future__ import annotations

import re

from .clock import utc
from .models import ThreadEntryView

TEXT_MAX = 2000
IDEA_TAIL = "\n\n— Idée déposée sur le tableau Auto-amélioration"   # la requête à AIOps après l'idée elle-même (celle de bin/console, qui l'écrit)
ANSWER_TEXT = {"go": "Go donné", "reframe": "Recadrage demandé", "later": "Plus tard", "close": "Carte fermée"}
NOTE = re.compile(r"\n\nNote : (.*)\Z", re.S)


def verdict_text(answer: str | None, note: str | None, limit: int = 500) -> str:
    """« Go donné », « Recadrage demandé : <note> » : la note du Director est la partie après « Note : » du message."""
    m = NOTE.search(note or "")
    return ANSWER_TEXT[answer] + (f" : {m[1].strip()[:limit]}" if m and m[1].strip() else "")


def key_of(m: dict) -> str | None:
    """La carte d'un message : son verdict (`proposal`), sinon la conversation `proposal-<id>`."""
    if m.get("proposal"):
        return str(m["proposal"])
    t = m.get("thread") or ""
    return t[len("proposal-"):] if t.startswith("proposal-") else None


def index(msgs: list[dict]) -> dict[str, list[dict]]:
    """Les messages de chaque carte, du plus ancien au plus récent (l'ordre de messages())."""
    out: dict[str, list[dict]] = {}
    for m in msgs:
        if (k := key_of(m)):
            out.setdefault(k, []).append(m)
    return out


def _clip(text: str) -> str:
    text = text.strip()
    return text if len(text) <= TEXT_MAX else text[:TEXT_MAX].rstrip() + "…"


def entries(msgs: list[dict]) -> list[ThreadEntryView]:
    out = []
    for m in msgs:
        at = utc(m.get("at"))
        if not at:
            continue
        if m.get("proposal") and m.get("answer") in ANSWER_TEXT:
            out.append(ThreadEntryView(id=m["file"], at=at, **{"from": "humain"}, kind="verdict", text=verdict_text(m["answer"], m.get("body"))))
            continue
        human = m.get("who") == "director"
        body = _clip((m.get("body") or "").split(IDEA_TAIL)[0])
        if body:
            out.append(ThreadEntryView(id=m["file"], at=at, **{"from": "humain" if human else "agent"}, kind="message", text=body))
    return sorted(out, key=lambda e: e.at)


def fingerprint(msgs: list[dict]) -> list[tuple]:
    return [(m["file"], m.get("at")) for m in msgs]
