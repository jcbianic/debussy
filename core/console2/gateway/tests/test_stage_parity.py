"""Parité domaine / passerelle : chaque `Stage` du domaine (guildery.domain.stage) a une étape du board.

Un stage ajouté sans entrée dans `STEP_OF_STAGE` faisait répondre 500 à /api/state et /api/card/<id> dès qu'une carte l'atteignait (`validate`,
2026-11-02-d1) ; le recalcul échoue alors en silence et la console garde un snapshot de plus en plus vieux. Les stages sont ceux de l'énumération
`Stage` ; seuls trois ont une autre route, nommée ici : `go-sent` (séparé de `building` par steps.step_of, d'après les faits de la carte), `delivering` et
`rejected` (une carte d'un contexte de production, étapes de son workflow)."""
from guildery.domain.stage import Stage
from guildery_gateway.steps import STEP_OF_STAGE

OTHER_ROUTE = {"go-sent", "delivering", "rejected"}


def stages() -> set[str]:
    return {s.value for s in Stage}


def test_the_scan_sees_the_stages_the_domain_documents():
    assert {"dropped", "framed", "building", "delivered", "closed", "validate"} <= stages()


def test_every_v1_stage_has_a_board_step():
    assert stages() - OTHER_ROUTE - set(STEP_OF_STAGE) == set(), "stage du domaine sans étape : l'ajouter à steps.STEP_OF_STAGE (MAPPING.md § 2)"
    assert OTHER_ROUTE <= stages() and not OTHER_ROUTE & set(STEP_OF_STAGE)
