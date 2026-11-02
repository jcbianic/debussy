"""Les étapes du board et le rangement d'une carte de la v1 dans l'une d'elles (MAPPING.md §§ 2 et 11).

Le `stage` `building` de la v1 couvre trois choses : une session `running`, ou un Go qui n'a pas (encore) de session qui tourne
(transmis au governor, en file « pool plein », session échouée/perdue « le maestro reprend », appliquée pas encore dans main).
Le board v2 les sépare : `building` = une vraie session en cours ; `go-sent` (« Go transmis ») = tout le reste.
Les nombres de la v1 se retrouvent : building v1 = go-sent + building v2.
"""
from __future__ import annotations

from . import production
from .clock import utc
from .models import StepView

FRAMING, VERDICT, GO_SENT, BUILDING, DELIVERED, CLOSED = "framing", "awaiting-verdict", "go-sent", "building", "delivered", "closed"
LANDING = "landing"   # une carte d'un contexte de production dont la PR vers la base est ouverte (étape du workflow du contexte, pas de self)
# Les ids de Debussy sont ceux que la console connaît (boardModel.ts DEFAULT_STACKS) ; `go-sent` est propre à Guildery
# (la console le range dans la colonne de `building`, boardModel.ts).
STEPS = [
    StepView(id=FRAMING, label="Cadrage"),
    StepView(id=VERDICT, label="Attente du verdict", waitCause="verdict"),
    StepView(id=GO_SENT, label="Go transmis", waitCause="governor"),
    StepView(id=BUILDING, label="Construction"),
    StepView(id=DELIVERED, label="Livrée"),
    StepView(id=CLOSED, label="Fermée"),
]
STEP_LABEL = {s.id: s.label for s in STEPS}
# `validate` (v1, « À valider » : une carte ux appliquée dont le Directeur doit voir l'avant/après) attend le Directeur : c'est un verdict.
STEP_OF_STAGE = {"dropped": FRAMING, "framed": VERDICT, "validate": VERDICT, "building": BUILDING, "landed": DELIVERED, "closed": CLOSED}


def step_of(c: dict) -> str:
    """L'étape d'une carte de improvements() : `building` seulement pour une session `running` (la 1re branche de la v1).
    Une carte d'un contexte de production dont la PR est sur GitHub prend l'étape de cette PR (landing, delivered, rejected), sauf fermée."""
    if (p := pr_of(c)):
        return p.step
    if c["stage"] == "building":
        return BUILDING if (c.get("run") or {}).get("status") == "running" else GO_SENT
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
    elif step == VERDICT:
        t = (run or {}).get("ended_at") if c["stage"] == "validate" else None
        t = t or c.get("framed_at")
    else:
        t = c.get("dropped_at")
    return utc(t or c.get("since")) or utc(c.get("since")) or ""
