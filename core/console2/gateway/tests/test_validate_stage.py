"""Une carte ux `validate` (session finie, avant/après à valider par le Director, bin/console ux_gate) est à l'étape
« À valider » (étape propre à Self) : avant, `STEP_OF_STAGE['validate']` manquait et /api/card/<id> comme /api/state répondaient 500."""
from guildery_gateway import state, steps

CARD = {"id": "2026-11-02-d1", "title": "t", "stage": "validate", "framed_at": "2026-11-02T10:00:00Z",
        "run": {"id": "s-d1", "status": "done", "started_at": "2026-11-02T11:00:00Z", "ended_at": "2026-11-02T12:00:00Z"}}


def test_a_validate_card_waits_for_the_verdict_since_its_session_ended():
    assert steps.step_of(CARD) == steps.VALIDATION
    assert steps.entered_at(CARD) == "2026-11-02T12:00:00Z"


def test_a_validate_card_is_already_validated_in_its_framing():
    assert state._framing(CARD, 0, {}).status == "validated"
