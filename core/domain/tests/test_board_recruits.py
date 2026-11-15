"""The recruits of a board (card 75): the agents that hold its posts, each once, with every post it holds, the Board Master first.
Read from its active definition and from the agents' files, through `Boards.recruits`."""

import pytest

from debussy.board import NewBoard
from debussy.kernel.errors import DomainError, Kind

TWO = '[board]\nname = "Deux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'

STAFFED = (
    TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = "ravel"\n')
    .replace('id = "todo"\n', 'id = "todo"\nmaster = "satie"\n')
    .replace('id = "done"\n', 'id = "done"\nmaster = "satie"\n')
    + '[[types]]\nid = "carte"\norchestrator = "lucie"\n'
    + '[[lanes.states]]\nid = "open"\n[[lanes.types]]\nid = "release"\nbranch = "release"\norchestrator = "debussy"\n'
    + '[watch]\nmaster = "faure"\nstalled = "30m"\n'
    + "".join(
        f'[agents.{id}]\nfunction = "{function}"\n'
        for id, function in [
            ("ravel", "board-master"),
            ("satie", "stage-master"),
            ("lucie", "orchestrator"),
            ("debussy", "lane-master"),
            ("faure", "task-master"),
        ]
    )
)


def agents(world, **declared):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id, text in declared.items():
        (folder / f"{id}.toml").write_text(text)


def test_an_agent_holding_several_posts_is_one_recruit_with_all_its_posts_and_the_master_is_the_head(world):
    agents(world, ravel='[persona]\nname = "Ravel"\n', satie='conversation = true\n[persona]\nname = "Satie"\n')
    world.define("b", STAFFED)
    recruits = world.boards.recruits("b")
    assert [r.agent for r in recruits] == ["ravel", "satie", "lucie", "debussy", "faure"]  # the posts' order; the head first
    assert [r.agent_name for r in recruits][:2] == ["Ravel", "Satie"]
    assert recruits[0].posts == ["Board Master"] and len(recruits[1].posts) == 2  # Satie: the stage master of two states
    assert [len(r.posts) for r in recruits] == [1, 2, 1, 1, 1]  # lane masters and the task master are recruits too


def test_a_recruit_says_whether_its_agent_may_converse(world):
    agents(world, ravel="conversation = true\n")
    world.define("b", STAFFED)
    assert {r.agent: r.conversation for r in world.boards.recruits("b")} == {
        "ravel": True,
        "satie": False,
        "lucie": False,
        "debussy": False,
        "faure": False,
    }


def test_a_board_naming_no_agent_has_the_core_master_as_its_only_recruit(world):
    world.define("b", TWO)
    assert [(r.agent, r.posts) for r in world.boards.recruits("b")] == [("board-master", ["Board Master"])]


def test_a_board_without_master_nor_agent_has_no_recruit(world):
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = false\n'))
    assert world.boards.recruits("b") == []


def test_the_master_that_wrote_a_board_s_file_is_its_head_on_duty(world):
    world.boards.create(NewBoard(id="b", name="Deux", brief="x"))
    world.define("b", TWO)
    assert [(r.agent, r.posts, r.on_duty) for r in world.boards.recruits("b")] == [("board-master", ["Board Master"], True)]


def test_a_recruit_is_on_duty_when_a_relief_of_its_post_lives(world):
    world.define("b", TWO)
    assert [r.on_duty for r in world.boards.recruits("b")] == [False]
    world.boards.tell("b", "Bonjour.")
    assert [r.on_duty for r in world.boards.recruits("b")] == [True]


def test_a_recruit_counts_its_live_assignments_of_the_board_and_says_whether_it_has_a_face(world):
    agents(world, ravel='[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n')
    world.define("b", STAFFED)
    by = lambda: {r.agent: r for r in world.boards.recruits("b")}  # noqa: E731
    assert (by()["ravel"].assignments, by()["ravel"].has_face, by()["satie"].has_face) == (0, True, False)
    world.boards.tell("b", "Bonjour.")
    assert by()["ravel"].assignments == 1 and by()["satie"].assignments == 0


def test_a_board_that_does_not_read_has_no_recruits_and_an_unknown_one_is_not_found(world):
    world.define("b", TWO)
    world.outdate("b", "[board]\nname = 1\n")
    assert world.boards.recruits("b") == []
    with pytest.raises(DomainError) as e:
        world.boards.recruits("nope")
    assert e.value.kind is Kind.NOT_FOUND
