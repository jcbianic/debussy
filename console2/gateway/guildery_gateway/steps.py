"""Les étapes du board et le rangement d'une carte de la v1 dans l'une d'elles (MAPPING.md §§ 2 et 11).

Le `stage` `building` de la v1 couvre trois choses : une session `running`, ou un Go qui n'a pas (encore) de session qui tourne
(transmis au governor, en file « pool plein », session échouée/perdue « le maestro reprend », appliquée pas encore dans main).
Le board v2 les sépare : `building` = une vraie session en cours ; `landing` (« En atterrissage », proposition 2026-11-03-d13) = une
carte de self dont la session est finie et dont la branche improve-<id>, en avance sur main, attend bin/land (prête, en file, en cours,
retenue par land.hold ou refusée et reprise par le governor) ; `go-sent` (« Go transmis ») = tout le reste (Go sans session ni branche prête).
Les nombres de la v1 se retrouvent : building v1 = go-sent + building + landing v2.
Une carte cadrée (`framed`) qu'AIOps recadre, depuis une réponse du Director à une question ou un Ajuster plus récents que son cadrage,
est en `framing` (« Cadrage ») jusqu'au cadrage réécrit (proposition 2026-11-04-d12) : framed v1 = awaiting-verdict + framing recadrées.
"""
from __future__ import annotations

import time

from guildery.domain.stage import SELF_WORKFLOW, Stage
from guildery.domain.stage import step_of as _step

from guildery.service import land

from . import diffs, production
from .clock import iso, parse, utc
from .paths import state_home
from .models import StepView

FRAMING, VERDICT, GO_SENT, BUILDING, VALIDATION, DELIVERED, CLOSED = "framing", "awaiting-verdict", "go-sent", "building", "validation", "delivered", "closed"
# `landing` : pour self, une branche finie qui attend bin/land (ready_to_land) ; pour un contexte de production, sa PR ouverte vers la base.
LANDING = "landing"
# Les ids de Debussy sont ceux que la console connaît (boardModel.ts DEFAULT_STACKS) ; `go-sent` est propre à Guildery
# (la console le range dans la colonne de `building`, boardModel.ts).
# Les étapes de « self » sont celles du domaine (guildery.domain.stage) ; la passerelle y ajoute ce que la console attend d'elles.
WAIT_CAUSE = {VERDICT: "verdict", VALIDATION: "verdict", GO_SENT: "governor"}
# Self a son étape d'atterrissage, après « À valider » : son libellé est celui des boards (un contexte qui déclare `landing`, « PR vers
# staging », garde l'id ; production.merge_steps garde le libellé de self).
_SELF = [*((s.id, s.label) for s in SELF_WORKFLOW)]
_SELF.insert(next(i + 1 for i, (sid, _) in enumerate(_SELF) if sid == VALIDATION), (LANDING, "En atterrissage"))
STEPS = [StepView(id=sid, label=label, **({"waitCause": WAIT_CAUSE[sid]} if sid in WAIT_CAUSE else {})) for sid, label in _SELF]
STEP_LABEL = {s.id: s.label for s in STEPS}
# `validate` : une carte ux dont la session est finie, qui attend le Valider/Refuser du Director sur son avant/après (bin/console ux_gate).
# Les stages de la v1 : `building` y couvre aussi go-sent (step_of ci-dessous les sépare).
STEP_OF_STAGE = {x.value: _step(x).id for x in (Stage.DROPPED, Stage.FRAMED, Stage.VALIDATE, Stage.BUILDING, Stage.LANDED, Stage.CLOSED)}


def answered_at(msgs: list[dict]):
    """L'instant de la dernière réponse du Director à une question du cadrage (un message `question:` sans `proposal`, commands.send_answer)
    dans le fil de la carte ; None sans réponse."""
    ts = [t for m in msgs if m.get("who") == "director" and not m.get("proposal") and m.get("question") and (t := parse(m.get("at")))]
    return max(ts) if ts else None


def adjusting(c: dict, msgs: list[dict] | None = None):
    """Une carte cadrée qu'AIOps recadre : (« answer », t) pour une réponse à une question plus récente que le cadrage et que le dernier
    verdict (proposition 2026-11-04-d6 : plus récente que le verdict, l'ajustement en cours est le sien), (« reframe », t) pour un Ajuster
    plus récent que le cadrage ; `t` l'instant où le recadrage a été demandé. None sinon : pas cadrée, déjà tranchée, ou recadrée depuis.
    `msgs` : le fil de la carte (thread.index). Une carte orchestrée (`orch_step`) n'a que son journal pour source (`orch_reframing`,
    proposition 2026-11-05-d17 : la réponse va au journal de la carte, pas au fil de courrier) : jamais la règle du courrier ni de `reply`."""
    if "orch_step" in c:
        kind, at = c.get("orch_reframing") or ("", None)
        return (kind, t) if c.get("stage") == "framed" and kind and (t := parse(at)) else None
    if c.get("stage") != "framed" or not c.get("framed_at"):
        return None
    reply = c.get("reply") or {}
    t_framed, t_reply, t_answer = parse(c["framed_at"]), parse(reply.get("at")), answered_at(msgs or [])
    if t_answer is not None and (t_framed is None or t_answer >= t_framed) and (t_reply is None or t_answer >= t_reply):
        return "answer", t_answer
    if reply.get("answer") == "reframe" and t_reply is not None and (t_framed is None or t_reply >= t_framed):
        return "reframe", t_reply
    return None


def step_of(c: dict, msgs: list[dict] | None = None) -> str:
    """L'étape d'une carte de improvements() : `building` seulement pour une session `running` (la 1re branche de la v1), `landing`
    pour une carte de self prête à atterrir (ready_to_land), `framing` pour une carte cadrée qu'AIOps recadre (adjusting, d'après
    `msgs`, le fil de la carte : sans lui, une réponse à une question n'est pas vue). Une carte d'un contexte de production dont la PR
    est sur GitHub prend l'étape de cette PR (landing, delivered, rejected), sauf fermée."""
    if (p := pr_of(c)):
        return p.step
    if (s := c.get("orch_step")):   # une carte orchestrée : l'étape du moteur ; son journal `ready` ou `validated` (le Valider du Director) : atterrissage
        if s == VERDICT and adjusting(c):   # le Director a répondu ou demandé Ajuster : AIOps recadre, rien n'est à lui
            return FRAMING
        return LANDING if s in (GO_SENT, BUILDING) and (c.get("orch_ready") or c.get("orch_validated")) else s
    if c["stage"] == "framed" and adjusting(c, msgs):
        return FRAMING
    if c["stage"] == "building" and (c.get("run") or {}).get("status") != "running":
        return LANDING if ready_to_land(c) else _step(Stage.GO_SENT).id
    return STEP_OF_STAGE[c["stage"]]


AHEAD_TTL_S = 2.0   # un recalcul du snapshot lit l'étape d'une carte plusieurs fois (vue, entrée dans l'étape) : un seul appel à git
_AHEAD: dict[str, tuple[float, bool]] = {}


def _ahead(slug: str) -> bool:
    """La branche a des commits que main n'a pas (`main..<slug>`), comme bin/tick le demande avant de la lander ; absente : non."""
    hit = _AHEAD.get(slug)
    if hit and time.monotonic() - hit[0] < AHEAD_TTL_S:
        return hit[1]
    n = (diffs._git("rev-list", "--count", f"refs/heads/{diffs.MAIN}..refs/heads/{slug}") or "").strip()
    out = n.isdigit() and int(n) > 0
    _AHEAD[slug] = (time.monotonic(), out)
    return out


def ready_to_land(c: dict) -> bool:
    """Une carte de self dont la session est finie et dont la branche attend bin/land, les portes du tick (bin/tick 2c) passées : en
    file ou en cours d'atterrissage (runtime/landing/<slug>), ou bien ni renvoyée à sa session (Refuser à « À valider »), ni en file de
    Go (runtime/improve-queue), ni en attente de sa preuve (bridge/review/<slug>.md), et sa branche en avance sur main. Retenue
    (land.hold) ou refusée par bin/land, elle y reste : la branche ne bouge pas, seule une fusion (land.ok, livrée) l'en sort.
    Une carte ux non validée est « À valider » (stage validate), jamais ici."""
    run, pid = c.get("run") or {}, str(c.get("id") or "")
    if c.get("context") or c.get("stage") != "building" or run.get("status") != "done" or not diffs.PID.fullmatch(pid):
        return False
    slug = diffs.branch_of(pid)
    if slug in land.active_landings(state_home()):
        return True   # bin/land la tient : sa branche peut être au niveau de main entre la fusion et land.ok
    reply = c.get("reply") or {}
    asked, ended = parse(reply.get("at")), parse(run.get("ended_at") or run.get("started_at"))
    if reply.get("answer") == "refuse" and asked and ended and asked > ended:
        return False   # refusée à la validation : le maestro la renvoie à sa session
    if (state_home() / "runtime/improve-queue" / pid).is_file():
        return False
    needs_proof = bool((c.get("proof") or {}).get("types")) or c.get("kind") == "ux"
    if needs_proof and not any(f.get("name") == f"{slug}.md" for f in c.get("proof_files") or []):
        return False   # le tick attend sa note de preuve : le maestro la demande
    return _ahead(slug)


def pr_of(c: dict):
    """La PR GitHub d'une carte native d'un contexte de production (production.adopted), `None` pour une carte de self ou fermée."""
    ctx = c.get("context")
    return production.adopted(c["id"], ctx) if ctx and c.get("stage") != "closed" else None


def entered_at(c: dict, msgs: list[dict] | None = None) -> str:
    """Quand la carte est entrée dans son étape courante (ISO UTC « Z ») ; recadrée, l'instant de la réponse ou de l'Ajuster."""
    if (p := pr_of(c)):
        return p.at
    run, reply = c.get("run"), c.get("reply") or {}
    step = step_of(c, msgs)
    if step == FRAMING and (adj := adjusting(c, msgs)):
        return iso(adj[1])
    if step in (DELIVERED, CLOSED):
        t = c.get("done_at")
    elif c.get("orch_step") and step in (BUILDING, GO_SENT):
        t = reply.get("at") or (run or {}).get("started_at")   # une carte orchestrée entre en construction à son Go, pas à chaque réveil du moteur
    elif step == BUILDING:
        t = (run or {}).get("started_at") or reply.get("at")
    elif step in (GO_SENT, LANDING):
        t = (run or {}).get("ended_at") or reply.get("at") or (run or {}).get("started_at")
    elif step == VALIDATION:
        t = (run or {}).get("ended_at") or reply.get("at")
    elif step == VERDICT:
        t = c.get("framed_at")
    else:
        t = c.get("dropped_at")
    return utc(t or c.get("since")) or utc(c.get("since")) or ""
