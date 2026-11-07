"""Une carte ux refusée à « À valider » (Ajuster) : sa note est repartie à la session, la carte le dit (cadrage « adjusting » + la note)
au lieu de rester « validé » sans trace de ce que le Director a écrit."""
from guildery_gateway import state

C = {"id": "2026-11-02-d1", "framed_at": "2026-11-02T10:00:00Z", "stage": "building"}


def framing(stage, answer, note=""):
    return state._framing({**C, "stage": stage, "reply": {"answer": answer, "at": "2026-11-03T14:00:00Z", "note": note}}, 0, {})


def test_a_refused_card_is_adjusting_with_the_directors_note():
    f = framing("building", "refuse", "Refusée.\n\nNote : tout doit viser la v2")
    assert f.status == "adjusting" and f.note == "tout doit viser la v2"


def test_a_go_is_still_validated_and_a_validated_card_stays_so():
    assert framing("building", "go").status == "validated"
    assert framing("validate", "refuse").status == "validated"   # redéposée : de nouveau à valider
