"""Parité v1 / ProposalFlow : sur l'état factice de la session, le service lit les mêmes cartes que `improvements()` de bin/console (tant que la v1 existe)."""
import json

from guildery_gateway import flow, v1


def test_the_flow_board_is_the_v1_board(client):
    m = v1.load()
    want = m.improvements(m.messages(), m.sessions())
    got = flow.get().board()
    assert want, "l'état factice a des cartes"
    assert [c.id for c in got] == [c["id"] for c in want]
    for w, g in zip(want, got):
        assert json.loads(json.dumps(g.data, default=str)) == json.loads(json.dumps(w, default=str)), w["id"]


def test_the_state_covers_several_stages(client):
    assert len({c["stage"] for c in flow.get().board()}) >= 4
