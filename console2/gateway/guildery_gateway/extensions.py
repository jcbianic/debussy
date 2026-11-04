"""Les extensions de l'instance (GET /api/extensions, `contract-guildery/extensions.ts`) : les modules de operating/modules.json, chacun
allumé ou non (MODULES_OFF de guildery.conf pour ceux qui ont un interrupteur), et pour la voix ce que `bin/voice status` dit
(installée ou non, l'installation en cours). Lecture seule : l'installation se déclenche par POST /api/voice/setup.
"""
from __future__ import annotations

import hashlib
import json

from . import sidebar, voice
from .clock import now_iso
from .conf import settings
from .paths import CODE_ROOT, state_home


def _modules() -> list[dict]:
    """Les modules déclarés (id, label, owner, switch), [] si le fichier manque ou est invalide : la page ne simule rien."""
    for root in (state_home(), CODE_ROOT):
        try:
            doc = json.loads((root / "operating/modules.json").read_text())
        except (OSError, ValueError):
            continue
        return [m for m in doc.get("modules", []) if isinstance(m, dict) and isinstance(m.get("id"), str)] if isinstance(doc, dict) else []
    return []


def view() -> dict:
    """`{rev, at, extensions: [{id, label, owner, on, switchable, voice?}], commands, sidebar?}`. `on` : sans interrupteur, toujours ; sinon l'interrupteur
    n'est pas dans MODULES_OFF. `voice` (sur `voix`) : `Voice.status()`. `commands` : ce que la passerelle sait déclencher."""
    off = set(settings().words("MODULES_OFF"))
    rows = []
    for m in _modules():
        sw = m.get("switch") if isinstance(m.get("switch"), str) else None
        row = {"id": m["id"], "label": str(m.get("label") or m["id"]), "owner": str(m.get("owner") or ""),
               "on": sw not in off if sw else True, "switchable": bool(sw)}
        if m["id"] == "voix":
            row["voice"] = voice.service().status()
        rows.append(row)
    body = {"extensions": rows, "commands": ["voice-setup"] if voice.available() else []}
    if (bar := sidebar.view()):   # la section de barre de l'instance (sidebar.py) : absente sans fichier valable
        body["sidebar"] = bar
    rev = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    return {"rev": rev, "at": now_iso(), **body}
