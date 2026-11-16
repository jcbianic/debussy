"""The lanes of a board that is deleted go with it (ADR 0024): each lane, its journal, which cards it holds, archived ones too, and its
orchestrator's sessions archived, never destroyed. The lanes of another board stay. Through `Lanes`."""

from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR
from debussy.lane import NewLane
from debussy.session import Start, Tell


def lane(w, id, board):
    return w.lanes.open(NewLane(id=id, board=board, title=f"La lane {id}"), DIRECTOR)


def test_a_board_says_how_many_lanes_it_holds_archived_ones_too(world):
    world.add_lane_board("flux")
    world.add_lane_board("autre")
    lane(world, "1.8.0", "flux")
    lane(world, "1.9.0", "flux")
    lane(world, "2.0.0", "autre")
    world.lanes.archive("1.9.0", DIRECTOR, "finie")
    assert (world.lanes.held("flux"), world.lanes.held("autre"), world.lanes.held("nope")) == (2, 1, 0)


def test_purging_a_board_removes_its_lanes_their_journals_and_rosters_and_retires_their_sessions(world):
    world.add_lane_board("flux")
    world.add_lane_board("autre")
    lane(world, "1.8.0", "flux")
    lane(world, "2.0.0", "autre")
    card = world.cards.create(NewCard(title="Un tableau", board="flux"), DIRECTOR).id
    world.lanes.join("1.8.0", [card], DIRECTOR)
    world.sessions.tell(Tell(name="chef", text="x", start=Start(cwd="/w", model="sonnet", owner="lane:1.8.0")))
    assert world.lanes.purge("flux") == 1
    assert world.lanes.held("flux") == 0 and [x.id for x in world.lanes.list().lanes] == ["2.0.0"]
    db = world.ledger.db
    assert [db.execute(f"SELECT COUNT(*) FROM {t} WHERE lane_id = '1.8.0'").fetchone()[0] for t in ("lane_journal", "lane_cards")] == [0, 0]
    assert db.execute("SELECT COUNT(*) FROM lane_journal WHERE lane_id = '2.0.0'").fetchone()[0] == 1
    assert [v.archived for v in world.sessions.list(archived=None).sessions] == [True]
    assert world.lanes.purge("flux") == 0
