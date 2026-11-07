"""La section de la barre que l'instance déclare (MAPPING.md § 27) : `$INSTANCE_DIR/operating/sidebar.json`, lu en LECTURE SEULE.

Le fichier dit le titre de la section, son icône et ses liens ; un lien vise le board d'un contexte de production déclaré
(`{"label", "context"}` -> `/board/production?context=<id>`) ou une page de la console (`{"label", "to": "/…"}`). La passerelle le sert dans
`GET /api/extensions` (`sidebar`, `contract-guildery/extensions.ts`) et l'annonce par `features` (`sidebar`, state.py). Sans fichier, ou
s'il est invalide, rien n'est servi ni annoncé : la barre reste celle d'avant (« Releases »). Un lien vers un contexte qui n'est pas déclaré
est écarté (il ouvrirait un board non filtré) ; s'il ne reste aucun lien, le fichier ne vaut rien. Chaque refus est dit une fois par
version du fichier dans le journal (`sidebar what=…`).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import flow, journal
from .paths import state_home

FILE = "operating/sidebar.json"
DEFAULT_ICON = "i-lucide-factory"
ICON = re.compile(r"^i-lucide-[a-z0-9-]+$")
PAGE = re.compile(r"^/[A-Za-z0-9/_.?=&%-]*$")   # un chemin de la console, jamais une autre origine (`//hôte`)
MAX_TITLE, MAX_LABEL, MAX_LINKS = 40, 40, 12
_said: set[tuple] = set()


def path() -> Path:
    return Path(flow.settings().get("INSTANCE_DIR") or state_home()) / FILE


def _say(what: str, key: tuple, **fields) -> None:
    if (what, key) not in _said:
        _said.add((what, key))
        journal.emit("warn", "sidebar", what=what, **fields)


def _text(x, limit: int) -> str | None:
    return x.strip() if isinstance(x, str) and x.strip() and len(x.strip()) <= limit else None


def view(contexts: list[str] | None = None) -> dict | None:
    """`{title, icon, links: [{label, to, context?}]}`, ou None (pas de fichier, fichier invalide, aucun lien valable). `contexts` : les ids des
    contextes de production déclarés (par défaut, ceux de production.declared())."""
    f = path()
    try:
        st = f.stat()
        raw = f.read_text()
    except OSError:
        return None
    key = (str(f), st.st_mtime_ns, st.st_size)
    try:
        doc = json.loads(raw)
    except ValueError as e:
        _say("invalid", key, reason=f"JSON illisible : {e}"[:120])
        return None
    title = _text(doc.get("title"), MAX_TITLE) if isinstance(doc, dict) else None
    icon = doc.get("icon", DEFAULT_ICON) if isinstance(doc, dict) else None
    links = doc.get("links") if isinstance(doc, dict) else None
    if title is None or not isinstance(icon, str) or not ICON.match(icon) or not isinstance(links, list) or not 0 < len(links) <= MAX_LINKS:
        _say("invalid", key, reason="title (texte), icon (i-lucide-…) et links (1 à 12) attendus")
        return None
    if contexts is None:
        from . import production   # ici : production importe tout le service, inutile sans fichier
        contexts = [c.id for c in production.declared()]
    out: list[dict] = []
    for i, ln in enumerate(links):
        label = _text(ln.get("label"), MAX_LABEL) if isinstance(ln, dict) else None
        ctx, to = (ln.get("context"), ln.get("to")) if isinstance(ln, dict) else (None, None)
        if label is None or (ctx is None) == (to is None):
            _say("invalid", key, reason=f"lien {i + 1} : label et un seul de context ou to attendus")
            return None
        if ctx is not None:
            if ctx not in contexts or ctx == "self":
                _say("link-dropped", key + (i,), link=label, reason=f"contexte {ctx!r} non déclaré")
                continue
            out.append({"label": label, "to": f"/board/production?context={ctx}", "context": ctx})
        elif isinstance(to, str) and PAGE.match(to) and not to.startswith("//"):
            out.append({"label": label, "to": to})
        else:
            _say("invalid", key, reason=f"lien {i + 1} : to doit être un chemin de la console (/…)")
            return None
    return {"title": title, "icon": icon, "links": out} if out else None
