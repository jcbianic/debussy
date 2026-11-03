"""Les étapes du board et le rangement d'une carte de la v1 dans l'une d'elles (MAPPING.md §§ 2 et 11).

Le `stage` `building` de la v1 couvre trois choses : une session `running`, ou un Go qui n'a pas (encore) de session qui tourne
(transmis au governor, en file « pool plein », session échouée/perdue « le maestro reprend », appliquée pas encore dans main).
Le board v2 les sépare : `building` = une vraie session en cours ; `go-sent` (« Go transmis ») = tout le reste.
Les nombres de la v1 se retrouvent : building v1 = go-sent + building v2.
"""
from __future__ import annotations

from guildery.domain.stage import SELF_WORKFLOW, Stage
from guildery.domain.stage import step_of as _step

from . import production
from .clock import utc
from .models import StepView

FRAMING, VERDICT, GO_SENT, BUILDING, VALIDATION, DELIVERED, CLOSED = "framing", "awaiting-verdict", "go-sent", "building", "validation", "delivered", "closed"
LANDING = "landing"   # une carte d'un contexte de production dont la PR vers la base est ouverte (étape du workflow du contexte, pas de self)
# Les ids de Debussy sont ceux que la console connaît (boardModel.ts DEFAULT_STACKS) ; `go-sent` est propre à Guildery
# (la console le range dans la colonne de `building`, boardModel.ts).
# Les étapes de « self » sont celles du domaine (guildery.domain.stage) ; la passerelle y ajoute ce que la console attend d'elles.
WAIT_CAUSE = {VERDICT: "verdict", VALIDATION: "verdict", GO_SENT: "governor"}
STEPS = [StepView(id=s.id, label=s.label, **({"waitCause": WAIT_CAUSE[s.id]} if s.id in WAIT_CAUSE else {})) for s in SELF_WORKFLOW]
STEP_LABEL = {s.id: s.label for s in STEPS}
# `validate` : une carte ux dont la session est finie, qui attend le Valider/Refuser du Director sur son avant/après (bin/console ux_gate).
# Les stages de la v1 : `building` y couvre aussi go-sent (step_of ci-dessous les sépare).
STEP_OF_STAGE = {x.value: _step(x).id for x in (Stage.DROPPED, Stage.FRAMED, Stage.VALIDATE, Stage.BUILDING, Stage.LANDED, Stage.CLOSED)}


def step_of(c: dict) -> str:
    """L'étape d'une carte de improvements() : `building` seulement pour une session `running` (la 1re branche de la v1).
    Une carte d'un contexte de production dont la PR est sur GitHub prend l'étape de cette PR (landing, delivered, rejected), sauf fermée."""
    if (p := pr_of(c)):
        return p.step
    if c["stage"] == "building" and (c.get("run") or {}).get("status") != "running":
        return _step(Stage.GO_SENT).id
    return STEP_OF_STAGE[c["stage"]]


def pr_of(c: dict):
    """La PR GitHub d'une carte native d'un contexte de production (production.adopted), `None` pour une carte de self ou fermée."""
    ctx = c.get("context")
    return production.adopted(c["id"], ctx) if ctx and c.get("stage") != "closed" else None


def entered_at(c: dict) -> str:
    """Quand la carte est entrée dans son étape courante (ISO UTC « Z »)."""
    if (p := pr_of(c)):
        return p.at
    run, reply = c.get("run"), c.get("reply") or {}
    step = step_of(c)
    if step in (DELIVERED, CLOSED):
        t = c.get("done_at")
    elif step == BUILDING:
        t = (run or {}).get("started_at") or reply.get("at")
    elif step == GO_SENT:
        t = (run or {}).get("ended_at") or reply.get("at") or (run or {}).get("started_at")
    elif step == VALIDATION:
        t = (run or {}).get("ended_at") or reply.get("at")
    elif step == VERDICT:
        t = c.get("framed_at")
    else:
        t = c.get("dropped_at")
    return utc(t or c.get("since")) or utc(c.get("since")) or ""
