"""Les commandes de release de POST /api/command (extension Guildery, console2/contract-guildery/releases.ts : `ReleaseCommand`).

Un registre `HANDLERS` : `kind` -> fonction qui valide la commande et l'exécute (par les actes de la v1, en processus), et rend les champs
du reçu (`task` : l'objet touché). Chaque lot d'écriture (grill, revue, plan,
livraison...) ajoute sa ligne ici ; `ReleasesView.commands` annonce `list(HANDLERS)`, jamais plus.

Un `kind` de release non servi répond 501 « unsupported » avec une raison explicite (pas le 400 « commande inconnue » du contrat vendu), sans rien écrire.
Après un succès : la lecture des releases est oubliée (`releases.forget()` : un message dans l'inbox ne change ni le cache GitHub ni le plan,
donc ni la clé de la mémoire de 20 s) et le snapshot est recalculé par l'appelant.
"""
from __future__ import annotations

from typing import Any, Callable

from . import release_cmd_grill
from .commands import Refused, refusal

Handler = Callable[[dict], dict]

# Les kinds de release, dans l'ordre du contrat (contract-guildery/releases.ts RELEASE_COMMAND_KINDS ; concordance testée).
KINDS = ("release-plan-order", "release-plan-add", "release-plan-budget", "release-direction", "release-new",
         "grill-answer", "grill-visual", "grill-message", "review-answer", "ship-merge",
         "ask-answer", "ask-brief", "mail-send", "pr-verdict",
         "switch-set", "line-set", "wake", "quota-reread", "gh-refresh", "budget-set")
MAIL_KINDS = ("ask-answer", "ask-brief", "mail-send")   # F1 : le courrier du Directeur (annoncé aussi par GET /api/mail)
HANDLERS: dict[str, Handler] = {}
HANDLERS.update(release_cmd_grill.HANDLERS)   # A1 : le grill

# Pourquoi un kind n'est pas servi, quand on le sait (sinon : « pas encore servie »).
NOT_PLANNED = {
    "release-plan-budget": "la v1 n'a pas de budget par release (seulement la consigne de budget de l'instance, /api/budget) : cette commande n'est pas servie",
}


def is_release(kind: Any) -> bool:
    return isinstance(kind, str) and kind in KINDS


def dispatch(raw: dict) -> dict:
    """Les champs du reçu d'une commande de release servie ; Refused(501) pour un kind non servi. Les refus du handler (Refused) passent tels quels."""
    kind = raw.get("kind")
    handler = HANDLERS.get(kind) if isinstance(kind, str) else None
    if handler is None:
        why = NOT_PLANNED.get(str(kind), "cette passerelle ne la sert pas encore")
        raise Refused(501, refusal("unsupported", f"commande de release non servie ({kind}) : {why}"))
    out = handler(raw)
    from . import releases   # import tardif : releases lit ce registre
    releases.forget()
    return out


# Le registre : une ligne par lot d'écriture servi.
from . import release_review  # noqa: E402
HANDLERS["review-answer"] = release_review.handle
from .release_cmd_ship import ship_merge  # noqa: E402
HANDLERS["ship-merge"] = ship_merge
from . import release_cmd_plan  # noqa: E402
HANDLERS.update(release_cmd_plan.HANDLERS)   # plan : release-plan-add, release-plan-order
from . import release_cmd_new  # noqa: E402
HANDLERS.update(release_cmd_new.HANDLERS)   # A6 : release-new
from . import release_cmd_pr  # noqa: E402
HANDLERS.update(release_cmd_pr.HANDLERS)   # A7 : pr-verdict
from . import release_cmd_grill_message  # noqa: E402
HANDLERS.update(release_cmd_grill_message.HANDLERS)   # A8 : le fil libre du grill
from . import release_cmd_mail  # noqa: E402
HANDLERS.update(release_cmd_mail.HANDLERS)   # F1 : asks et courrier
from . import release_cmd_switch  # noqa: E402
HANDLERS.update(release_cmd_switch.HANDLERS)   # F3 : pause, orchestre, Discord, Répétitions, lignes de production, wake, relectures, budget
