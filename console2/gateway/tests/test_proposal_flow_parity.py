"""Le ProposalFlow lit, sur l'état factice de la session, les cartes que décrit conftest.build_state : chacune à son stage (`building` couvre aussi un Go
sans session qui tourne), avec ses champs. Les attentes viennent des commentaires de build_state, pas d'un autre calcul."""
from conftest import DAY

from guildery_gateway import flow

WANT = {"a1": "framed", "b1": "dropped", "c1": "building", "d1": "landed", "e1": "closed", "f1": "building",
        "g1": "building", "h1": "building", "i1": "building", "j1": "building"}
FIELDS = {"id", "stage", "title", "why", "who", "theme", "kind", "age_h", "size", "risk", "change", "problem", "evidence"}


def test_the_flow_board_is_the_fixture_board(client):
    got = flow.get().board()
    assert got, "l'état factice a des cartes"
    assert {c.id: c.data["stage"] for c in got} == {f"{DAY}-{k}": v for k, v in WANT.items()}
    for c in got:
        assert FIELDS <= set(c.data), c.id
        assert c.data["id"] == c.id


def test_the_state_covers_several_stages(client):
    assert len({c["stage"] for c in flow.get().board()}) >= 4
