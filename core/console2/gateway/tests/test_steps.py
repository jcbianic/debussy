"""Chaque `stage` que le flux du board (guildery.service.proposal_flow) peut donner à une carte a une étape du board : un stage inconnu faisait
planter tout le recalcul du snapshot (KeyError), donc « Cœur injoignable » dans la console (2026-11-02, stage `validate` de la proposition
2026-11-02-d1)."""
from pathlib import Path

from guildery.domain.stage import Stage
from guildery_gateway.steps import STEP_OF_STAGE, VALIDATION, step_of


def test_validate_awaits_the_director():
    assert step_of({"stage": "validate"}) == VALIDATION


def test_every_stage_of_a_self_card_has_a_step():
    # GO_SENT arrive en « building » (ProposalFlow.board) ; DELIVERING et REJECTED sont ceux d'une carte de contexte, dont l'étape vient de sa PR (pr_of).
    stages = {s.value for s in Stage} - {Stage.GO_SENT.value, Stage.DELIVERING.value, Stage.REJECTED.value}
    assert stages <= set(STEP_OF_STAGE), sorted(stages - set(STEP_OF_STAGE))


# Toute carte vivante est orchestrée : son étape est celle du moteur ; `delivering` quand son journal dit `ready` ou qu'elle est validée.
from datetime import datetime, timezone

import pytest

from guildery_gateway import steps
from guildery_gateway.steps import GO_SENT, DELIVERING, STEPS

PID = "2026-11-03-z9"


def _card(**extra):
    return {"id": PID, "context": "", "stage": "building", "kind": "process", "run": None,
            "reply": {"answer": "go", "at": "2026-11-03T09:59:00+01:00"}, **extra}


def test_self_lands_after_validation_and_before_delivered():
    ids = [s.id for s in STEPS]
    assert ids.index("validation") < ids.index(DELIVERING) < ids.index("delivered")
    assert next(s for s in STEPS if s.id == DELIVERING).label == "En livraison"


def test_an_archive_takes_its_step_from_its_stage_and_never_lands():
    assert steps.step_of(_card()) == "building"   # aucune branche, aucune file, aucune session lue : le stage seul
    assert steps.step_of(_card(stage="delivered")) == "delivered"
    assert steps.step_of(_card(stage="closed")) == "closed"
    assert steps.step_of(_card(stage="framed", reply=None)) == steps.VERDICT
    assert steps.step_of(_card(context="tempo")) == "building"


# Proposition 2026-11-04-d12 : une carte cadrée que son orchestrateur recadre est en « Cadrage », plus « À trancher » : rien n'est à toi ;
# elle y revient au cadrage réécrit.
FRAMED = {"id": PID, "context": "", "stage": "framed", "framed_at": "2026-11-04T10:00:00+01:00", "dropped_at": "2026-11-04T09:00:00+01:00"}


@pytest.mark.parametrize("orch_step, ready, validated, expected", [
    ("go-sent", False, True, DELIVERING),
    ("building", False, True, DELIVERING),
    ("go-sent", True, False, DELIVERING),
    ("go-sent", False, False, GO_SENT),
    ("building", False, False, "building"),
    ("awaiting-verdict", False, True, "awaiting-verdict"),
    ("validation", False, True, "validation"),
    ("delivered", False, True, "delivered"),
])
def test_an_orchestrated_card_validated_or_ready_is_delivering(orch_step, ready, validated, expected):
    assert steps.step_of(_card(orch_step=orch_step, orch_ready=ready, orch_validated=validated)) == expected


# Proposition 2026-11-05-d17 : une carte orchestrée recadrée (réponse ou Ajuster, notés dans son journal) est en « Cadrage », pas à trancher ;
# le journal est sa seule source.
def test_an_orchestrated_card_whose_journal_is_reframing_is_in_framing():
    verdict = {**FRAMED, "orch_step": "awaiting-verdict"}
    assert steps.step_of(verdict) == steps.VERDICT
    for kind in ("answer", "reframe"):
        c = {**verdict, "orch_reframing": (kind, "2026-11-05T10:05:00+01:00")}
        assert steps.step_of(c) == steps.FRAMING
        assert steps.entered_at(c) == "2026-11-05T09:05:00Z"
    assert steps.step_of({**verdict, "orch_reframing": None}) == steps.VERDICT


def test_a_leftover_journal_reframing_does_not_move_a_card_out_of_building():
    c = {**FRAMED, "orch_step": "building", "orch_reframing": ("answer", "2026-11-05T10:05:00+01:00")}
    assert steps.step_of(c) == "building"


def test_an_archive_is_never_reframing():
    reply = {**FRAMED, "reply": {"answer": "reframe", "at": "2026-11-04T10:10:00+01:00"}}
    assert steps.step_of(reply) == steps.VERDICT and steps.adjusting(reply) is None


def test_an_orchestrated_card_counts_building_from_its_go():
    running = {"status": "running", "started_at": "2026-11-03T12:00:00+01:00"}
    assert steps.entered_at(_card(orch_step="building", run=running)) == "2026-11-03T08:59:00Z"
    assert steps.entered_at(_card(orch_step="go-sent")) == "2026-11-03T08:59:00Z"


def test_an_orchestrated_card_in_building_has_an_open_pass_from_its_go():
    from guildery_gateway import detail
    now = datetime(2026, 11, 3, 9, 59, 30, tzinfo=timezone.utc)
    view = detail._steps({**_card(orch_step="building"), "run": None}, [], "building", now)
    b = next(s for s in view if s.id == "building")
    assert [(p.enteredAt, p.leftAt) for p in b.passes] == [("2026-11-03T08:59:00Z", None)]
