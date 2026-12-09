"""prompts: what the Plan brick tells a recruit first when the Director talks to it about the plan (card 346), pure. Data and pointers, never
what to do (that is the agent's instructions, ADR 0017, A12): whom it speaks to, where the instance is, where to read the plan, and the one
fact that bounds it, that arming an intake is refused it (`DIRECTOR`). It names no command that acts."""

from __future__ import annotations

from debussy.plan.views import BlockerView


def talk(workdir: str) -> str:
    """What a recruit is told first, after its own brief: whom it speaks to, the instance's folder, where to read the plan, and that arming
    is refused it."""
    return "\n".join(
        [
            "## Conversation sur le plan",
            "",
            "Tu parles au Directeur, depuis la page Plan : ce n'est pas le travail d'une carte.",
            "",
            f"L'instance est à `{workdir}`.",
            "Le plan, ses entrées, ses features et ses releases : `debussy plan show`.",
            "Armer une entrée te sera refusé (`DIRECTOR`) : c'est le geste du Directeur seul.",
        ]
    )


def received(blockers: list[BlockerView]) -> str:
    """What an armed card's brief says it receives, written once at its birth: a line per blocking card, with its handoff version and the
    commands that read it, so a later deposit changes nothing. Empty when nothing blocked it."""
    lines = []
    for b in blockers:
        if b.card is None:
            continue
        look = f"debussy card show --id {b.card}"
        if b.handoff_type and b.handoff:
            lines.append(
                f"- carte {b.card} « {b.title} » : remise v{b.handoff}. Relis-la : "
                f"debussy card artifact --id {b.card} --type {b.handoff_type} --show --version {b.handoff} ; la carte : {look}"
            )
        else:
            lines.append(f"- carte {b.card} « {b.title} » : sans remise. La carte : {look}")
    return "Remises reçues, figées à l'armement :\n" + "\n".join(lines) if lines else ""
