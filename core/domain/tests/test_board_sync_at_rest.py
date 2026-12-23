"""The pass over the boards' folder at rest (ADR 0087, D7, amended for card 653): it reads the files again only once the ledger's
mark or the files' stamp moved, after a relief refused, or once 30 s passed since its last read. A file refused for good does not
keep it awake. Through the interface, on the World's ledger, folder and a clock the test sets (`world.at`)."""

import pytest

from conftest import write_agent

TWO = '[board]\nname = "{name}"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
T0 = "2026-11-10T10:00:00Z"


def settled(w):
    """The pass run until it acts no more: the last run found nothing to do and wrote nothing."""
    for _ in range(3):
        w.boards.sync()


@pytest.mark.parametrize("n", [1, 10])
@pytest.mark.proves("653:C1")
def test_the_folder_pass_at_rest_reads_the_ledger_s_mark_alone_beside_a_file_refused_for_good(world, n):
    world.at = T0
    for i in range(n):
        world.define(f"b{i}", TWO.format(name=f"Board {i}"))
    (world.folder / "livraison.toml").write_text(TWO.format(name="Refusé"))  # a word, not an emitted id: left aside for good
    settled(world)
    with world.ledger.metered() as took:
        assert world.boards.sync().registered == []
    assert took.statements <= 1


@pytest.mark.proves("653:C3")
def test_a_board_s_file_written_with_nothing_else_moved_is_adopted_by_the_next_pass(world):
    world.at = T0
    world.define("b", TWO.format(name="Avant"))
    settled(world)
    mark = world.ledger.mark()
    (world.folder / "b.toml").write_text(TWO.format(name="Après"))
    assert world.ledger.mark() == mark
    assert world.boards.sync().adopted == ["b"]


@pytest.mark.proves("653:C4")
def test_a_board_refused_for_want_of_an_agent_is_registered_by_the_pass_that_follows_its_file(world):
    world.at = T0
    world.define("a", TWO.format(name="Autre"))
    world.registry.adopt(["b"], "board")
    (world.folder / "b.toml").write_text(TWO.format(name="B").replace('"B"\n', '"B"\nsteward = "ravel"\n'))
    settled(world)
    assert [x.id for x in world.boards.list().unloaded] == ["b"]
    mark = world.ledger.mark()
    write_agent(world.folder.parent / "agents", "ravel")
    assert world.ledger.mark() == mark
    assert "b" in world.boards.sync().registered  # with the board of post of its steward


@pytest.mark.proves("661:C5")
def test_a_relief_under_a_pause_writes_nothing_and_is_done_once_by_the_pass_that_follows_the_resume(world):
    world.at = T0
    world.define("b", TWO.format(name="Deux").replace('"Deux"\n', '"Deux"\nsteward = "ravel"\n'))
    first = world.boards.tell("b", "Bonjour.")
    world.boards.tell("b", "Et la carte 3 ?")
    run = world.sessions.get(first.session).runs[-1].id
    world.agent.usage(run, used=160_000, window=200_000)
    world.agent.finish(run, result="Fait.")
    world.sessions.sweep()

    def handovers():
        return [x for x in world.journal.page("board:b").lines if x.kind == "handover"]

    world.paused = True
    for _ in range(3):
        assert world.boards.sync().relieved == []
    assert handovers() == [] and len(world.boards.steward_conversations("b")) == 1
    world.paused = False
    assert world.boards.sync().relieved == []  # asked to leave
    world.sessions.sweep()
    world.agent.finish(world.sessions.get(first.session).runs[-1].id, result="Ma passation.")
    world.sessions.sweep()
    world.paused = True
    for _ in range(3):
        assert world.boards.sync().relieved == []
    assert handovers() == [] and len(world.boards.steward_conversations("b")) == 1
    world.paused = False
    assert world.boards.sync().relieved == ["steward-b"]
    assert len(handovers()) == 1 and len(world.boards.steward_conversations("b")) == 2
