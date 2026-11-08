"""Les étapes du board et le rangement d'une carte dans l'une d'elles (MAPPING.md §§ 2 et 11).

Toute carte vivante est orchestrée : son étape est celle du moteur (`orch_step`, la fiche de `stage_of`), que son journal fait passer à `delivering`
(`ready`, ou le Valider du Director). `go-sent` (« Go transmis ») est un Go dont la session de la carte ne tourne pas ; `building`, une session qui
tourne. Une carte sans journal est une archive en lecture seule : `stage` en dit l'étape (livrée, fermée, ou la proposition qu'un Go arme encore).
Une carte cadrée dont l'orchestrateur recadre, depuis une réponse du Director ou un Ajuster plus récents que son cadrage, est en `framing`
(« Cadrage ») jusqu'au cadrage réécrit (proposition 2026-11-04-d12).
"""
from __future__ import annotations

from guildery.domain.stage import SELF_WORKFLOW, Stage
from guildery.domain.stage import step_of as _step

from . import production
from .clock import iso, parse, utc
from .models import StepView

FRAMING, VERDICT, GO_SENT, BUILDING, VALIDATION, DELIVERED, CLOSED = "framing", "awaiting-verdict", "go-sent", "building", "validation", "delivered", "closed"
# `delivering` : pour self, une carte dont le journal dit `ready` (ou validée), que le moteur livre ; pour un contexte de production, sa PR ouverte vers la base.
DELIVERING = "delivering"
# Les ids de Debussy sont ceux que la console connaît (boardModel.ts DEFAULT_STACKS) ; `go-sent` est propre à Guildery
# (la console le range dans la colonne de `building`, boardModel.ts).
# Les étapes de « self » sont celles du domaine (guildery.domain.stage) ; la passerelle y ajoute ce que la console attend d'elles.
WAIT_CAUSE = {VERDICT: "verdict", VALIDATION: "verdict", GO_SENT: "governor"}
# Self a son étape de livraison, après « À valider » : son libellé est celui des boards (un contexte qui déclare `delivering`, « PR vers
# staging », garde l'id ; production.merge_steps garde le libellé de self).
_SELF = [*((s.id, s.label) for s in SELF_WORKFLOW)]
_SELF.insert(next(i + 1 for i, (sid, _) in enumerate(_SELF) if sid == VALIDATION), (DELIVERING, "En livraison"))
STEPS = [StepView(id=sid, label=label, **({"waitCause": WAIT_CAUSE[sid]} if sid in WAIT_CAUSE else {})) for sid, label in _SELF]
STEP_LABEL = {s.id: s.label for s in STEPS}
# `validate` : une carte ux dont la session est finie, qui attend le Valider/Refuser du Director sur son avant/après.
# Les stages du domaine : `building` y couvre aussi go-sent (la fiche du moteur, `orch_step`, les sépare).
STEP_OF_STAGE = {x.value: _step(x).id for x in (Stage.DROPPED, Stage.FRAMED, Stage.VALIDATE, Stage.BUILDING, Stage.DELIVERED, Stage.CLOSED)}


def adjusting(c: dict):
    """Une carte cadrée que son orchestrateur recadre : (« answer », t) pour une réponse à une question, (« reframe », t) pour un Ajuster, plus récents
    que le cadrage ; `t` l'instant où le recadrage a été demandé (`orch_reframing`, lu du journal de la carte : proposition 2026-11-05-d17). None
    sinon : pas cadrée, déjà tranchée, recadrée depuis, ou une archive."""
    kind, at = c.get("orch_reframing") or ("", None)
    return (kind, t) if c.get("stage") == "framed" and kind and (t := parse(at)) else None


def step_of(c: dict) -> str:
    """L'étape d'une carte de improvements() : celle du moteur pour une carte orchestrée (`orch_step`, `delivering` quand son journal dit `ready` ou
    qu'elle est validée, `framing` quand son orchestrateur la recadre), sinon d'après son `stage` (une archive). Une carte d'un contexte de
    production dont la PR est sur GitHub prend l'étape de cette PR (delivering, delivered, rejected), sauf fermée."""
    if (p := pr_of(c)):
        return p.step
    if (s := c.get("orch_step")):
        if s == VERDICT and adjusting(c):   # le Director a répondu ou demandé Ajuster : l'orchestrateur recadre, rien n'est à lui
            return FRAMING
        return DELIVERING if s in (GO_SENT, BUILDING) and (c.get("orch_ready") or c.get("orch_validated")) else s
    return STEP_OF_STAGE[c["stage"]]


def pr_of(c: dict):
    """La PR GitHub d'une carte native d'un contexte de production (production.adopted), `None` pour une carte de self ou fermée."""
    ctx = c.get("context")
    return production.adopted(c["id"], ctx) if ctx and c.get("stage") != "closed" else None


def entered_at(c: dict) -> str:
    """Quand la carte est entrée dans son étape courante (ISO UTC « Z ») ; recadrée, l'instant de la réponse ou de l'Ajuster."""
    if (p := pr_of(c)):
        return p.at
    run, reply = c.get("run"), c.get("reply") or {}
    step = step_of(c)
    if step == FRAMING and (adj := adjusting(c)):
        return iso(adj[1])
    if step in (DELIVERED, CLOSED):
        t = c.get("done_at")
    elif c.get("orch_step") and step in (BUILDING, GO_SENT):
        t = reply.get("at") or (run or {}).get("started_at")   # une carte orchestrée entre en construction à son Go, pas à chaque réveil du moteur
    elif step in (GO_SENT, DELIVERING):
        t = (run or {}).get("ended_at") or reply.get("at") or (run or {}).get("started_at")
    elif step == VALIDATION:
        t = (run or {}).get("ended_at") or reply.get("at")
    elif step == VERDICT:
        t = c.get("framed_at")
    else:
        t = c.get("dropped_at")
    return utc(t or c.get("since")) or utc(c.get("since")) or ""
