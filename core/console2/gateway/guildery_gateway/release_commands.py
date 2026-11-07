"""Les commandes de release de POST /api/command (extension Guildery, core/console2/contract-guildery/releases.ts : `ReleaseCommand`).

La table `HANDLERS` : `kind` -> la fonction qui valide la commande et l'exécute, et rend les champs du reçu (`task` : l'objet touché).
Les kinds de `guildery.service.release_flow.KINDS` (plan, nouvelle release, grill, revue, ligne d'une release, verdict sur une PR, fusion,
courrier : `ask-*`, `mail-send`) sont des méthodes de ReleaseFlow : ce module ne fait que les nommer et traduire leurs refus
(releases.flow_command). Les interrupteurs (pause, orchestre, Discord, Répétitions, auto-amélioration, wake, quota, GitHub, budget) passent encore
par les actes de la v1, en processus (release_cmd_switch).
`ReleasesView.commands` annonce `list(HANDLERS)`, jamais plus (releases.served, posé ici).

Un `kind` de release non servi répond 501 « unsupported » avec une raison explicite (pas le 400 « commande inconnue » du contrat vendu), sans rien écrire.
`release-direction` est annoncé dans KINDS du contrat mais n'a pas de handler : il répond 501.
Après un succès : la lecture des releases est oubliée (`releases.forget()` : un message dans l'inbox ne change ni le cache GitHub ni le plan,
donc ni la clé de la mémoire de 20 s) et le snapshot est recalculé par l'appelant.
"""
from __future__ import annotations

from typing import Any, Callable

from guildery.service.release_flow import KINDS as FLOW_KINDS

from . import release_cmd_services, release_cmd_switch, releases
from .commands import Refused, refusal

Handler = Callable[[dict], dict]

# Les kinds de release, dans l'ordre du contrat (contract-guildery/releases.ts RELEASE_COMMAND_KINDS ; concordance testée).
KINDS = ("release-plan-order", "release-plan-add", "release-plan-budget", "release-direction", "release-new",
         "grill-answer", "grill-visual", "grill-message", "review-answer", "ship-merge",
         "ask-answer", "ask-brief", "mail-send", "pr-verdict",
         "switch-set", "line-set", "wake", "quota-reread", "gh-refresh", "budget-set", "pace-set", "pool-set", "services-restart")
MAIL_KINDS = ("ask-answer", "ask-brief", "mail-send")   # F1 : le courrier du Directeur (annoncé aussi par GET /api/mail)

# Pourquoi un kind n'est pas servi, quand on le sait (sinon : « pas encore servie »).
NOT_PLANNED = {
    "release-plan-budget": "la v1 n'a pas de budget par release (seulement la consigne de budget de l'instance, /api/budget) : cette commande n'est pas servie",
    "release-direction": "annoncée par le contrat, sans handler : pas encore servie",
}


def _flow(kind: str) -> Handler:
    return lambda raw: releases.flow_command(kind, raw)


def line_set(raw: dict) -> dict:
    """`line-set` : une ligne `release:<version>` est celle d'une release (ReleaseFlow), toute autre est un interrupteur (release_cmd_switch)."""
    line = raw.get("line")
    if isinstance(line, str) and line.startswith("release:"):
        return releases.flow_command("line-set", raw)
    return release_cmd_switch.line_set(raw)


# Le registre : kind -> méthode de ReleaseFlow, ou handler des interrupteurs (acte de la v1).
HANDLERS: dict[str, Handler] = {k: _flow(k) for k in FLOW_KINDS if k != "line-set"}
HANDLERS["line-set"] = line_set
HANDLERS.update({k: h for k, h in release_cmd_switch.HANDLERS.items() if k != "line-set"})   # F3 : pause, orchestre, Discord, Répétitions, wake, relectures, budget
HANDLERS.update(release_cmd_services.HANDLERS)   # services-restart : la console v2 et la passerelle
releases.served = lambda: list(HANDLERS)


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
    releases.forget()
    return out
