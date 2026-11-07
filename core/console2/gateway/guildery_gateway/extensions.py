"""Les extensions de l'instance (GET /api/extensions, `contract-guildery/extensions.ts`) : les modules de core/etc/modules.json, chacun
allumé ou non (MODULES_OFF de guildery.conf et le drapeau de operating/ que le `contract.turn` du module déclare : `flag:<NOM>`), et ce que
chaque extension montée par plugins.py dit d'elle (`view()`, sous la clé qu'elle déclare), ses commandes, sa faute de chargement. Lecture seule :
les gestes d'une extension sont ses propres routes (plugins.py), ceux des interrupteurs la commande `switch-set`.
"""
from __future__ import annotations

import hashlib
import json

from guildery.service.switches import Switches

from . import plugins, sidebar
from .clock import now_iso
from .conf import settings
from .paths import state_home


def turn_flag(module: dict) -> str | None:
    """Le drapeau que déclare `contract.turn` (`flag:ECHO_OFF` → `ECHO_OFF`), None si le module n'en a pas."""
    contract = module.get("contract")
    turn = contract.get("turn") if isinstance(contract, dict) else None
    return turn[5:] if isinstance(turn, str) and turn.startswith("flag:") and len(turn) > 5 else None


def view() -> dict:
    """`{rev, at, extensions: [{id, label, owner, on, switchable, <clé du plugin>?, fault?}], commands, sidebar?}`. `on` : sans interrupteur, toujours ;
    sinon le module n'est ni dans MODULES_OFF ni coupé par son drapeau. `cut` (modules à interrupteur ou à drapeau) : ce qui coupe, `"conf"` (MODULES_OFF :
    seul guildery.conf rallume, même si le drapeau tient aussi), `"flag"` (le drapeau : la console rallume) ou null. La clé d'un plugin (celle qu'il déclare, `key`) :
    sa `view()`. `fault` : pourquoi l'extension n'a pas pu être montée. `commands` : ce que la passerelle sait déclencher."""
    off = set(settings().words("MODULES_OFF"))
    flags = Switches(state_home())
    by_id = {p.id: p for p in plugins.CURRENT.plugins}
    rows = []
    for m in plugins.modules():
        sw = m.get("switch") if isinstance(m.get("switch"), str) else None
        flag = turn_flag(m)
        cut = "conf" if plugins.is_off(m, off) else "flag" if flag and flags.on(flag) else None
        row = {"id": m["id"], "label": str(m.get("label") or m["id"]), "owner": str(m.get("owner") or ""),
               "on": cut is None, "switchable": bool(sw or flag)}
        if sw or flag:
            row["cut"] = cut
        if (p := by_id.get(m["id"])) and p.key and p.view:
            row[p.key] = p.view()
        if m["id"] in plugins.CURRENT.faults:
            row["fault"] = plugins.CURRENT.faults[m["id"]]
        rows.append(row)
    body = {"extensions": rows, "commands": [*(c for p in plugins.CURRENT.plugins for c in p.commands()), "switch-set"]}
    if (bar := sidebar.view()):   # la section de barre de l'instance (sidebar.py) : absente sans fichier valable
        body["sidebar"] = bar
    rev = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    return {"rev": rev, "at": now_iso(), **body}
