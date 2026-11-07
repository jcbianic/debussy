"""Les commandes de l'extension Guildery de POST /api/command (core/console2/contract-guildery/switches.ts : `ExtensionCommand`) : les interrupteurs et la machine.

La table `HANDLERS` : `kind` -> la fonction qui valide la commande et l'exécute, et rend les champs du reçu (`task` : l'objet touché).
Les interrupteurs (pause, orchestre, Discord, Répétitions, auto-amélioration, wake, quota, budget, rythme, places) sont dans switch_commands,
`services-restart` dans services_commands.
Un `kind` de cette extension non servi répond 501 « unsupported », sans rien écrire. `GET /api/switches` annonce `commands` (switches.py).
"""
from __future__ import annotations

from typing import Any, Callable

from . import services_commands, switch_commands
from .commands import Refused, refusal

Handler = Callable[[dict], dict]

# Les kinds de l'extension, dans l'ordre du contrat (contract-guildery/switches.ts EXTENSION_COMMAND_KINDS ; concordance testée).
KINDS = ("switch-set", "line-set", "wake", "quota-reread", "budget-set", "pace-set", "pool-set", "services-restart")

HANDLERS: dict[str, Handler] = {**switch_commands.HANDLERS, **services_commands.HANDLERS}


def is_extension(kind: Any) -> bool:
    return isinstance(kind, str) and kind in KINDS


def dispatch(raw: dict) -> dict:
    """Les champs du reçu d'une commande de l'extension servie ; Refused(501) pour un kind non servi. Les refus du handler (Refused) passent tels quels."""
    kind = raw.get("kind")
    handler = HANDLERS.get(kind) if isinstance(kind, str) else None
    if handler is None:
        raise Refused(501, refusal("unsupported", f"commande non servie ({kind}) : cette passerelle ne la sert pas"))
    return handler(raw)
