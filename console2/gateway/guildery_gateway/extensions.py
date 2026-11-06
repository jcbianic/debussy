"""Les extensions de l'instance (GET /api/extensions, `contract-guildery/extensions.ts`) : les modules de operating/modules.json, chacun
allumé ou non (MODULES_OFF de guildery.conf et le drapeau de operating/ pour ceux qui ont un interrupteur), et pour la voix ce que
`bin/voice status` dit (installée ou non, l'installation en cours). Lecture seule : l'installation se déclenche par POST /api/voice/setup,
la coupure de la voix par POST /api/voice/state, sa désinstallation par POST /api/voice/remove, celle de Discord par la commande `switch-set`.
"""
from __future__ import annotations

import hashlib
import json

from guildery.domain.switches import FLAG_OF
from guildery.service.switches import Switches

from . import sidebar, voice
from .clock import now_iso
from .conf import settings
from .paths import CODE_ROOT, state_home

SWITCH_OF_ID = {"voix": "voice"}   # un module sans interrupteur déclaré : le nom que domain/switches.FLAG_OF (la seule table des drapeaux) lui donne ; à défaut son id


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
    n'est ni dans MODULES_OFF ni posé en drapeau. `cut` (modules à interrupteur) : ce qui coupe, `"conf"` (MODULES_OFF : seul guildery.conf
    rallume, même si le drapeau tient aussi), `"flag"` (le drapeau : la console rallume) ou null. `voice` (sur `voix`) : `Voice.status()`. `commands` : ce que la passerelle sait déclencher."""
    off = set(settings().words("MODULES_OFF"))
    flags = Switches(state_home())
    rows = []
    for m in _modules():
        sw = m.get("switch") if isinstance(m.get("switch"), str) else None
        flag = FLAG_OF.get(sw or SWITCH_OF_ID.get(m["id"], m["id"]))
        cut = "conf" if sw in off else "flag" if flag and flags.on(flag) else None
        row = {"id": m["id"], "label": str(m.get("label") or m["id"]), "owner": str(m.get("owner") or ""),
               "on": cut is None, "switchable": bool(sw or flag)}
        if sw or flag:
            row["cut"] = cut
        if m["id"] == "voix":
            row["voice"] = voice.service().status()
        rows.append(row)
    body = {"extensions": rows, "commands": (["voice-setup", "voice-state", "voice-remove"] if voice.present() else []) + ["switch-set"]}
    if (bar := sidebar.view()):   # la section de barre de l'instance (sidebar.py) : absente sans fichier valable
        body["sidebar"] = bar
    rev = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    return {"rev": rev, "at": now_iso(), **body}
