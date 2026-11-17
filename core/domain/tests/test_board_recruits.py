"""The recruits of a board (card 75): the agents that hold its posts, each once, with every post it holds, the Board Master first.
Read from its active definition and from the agents' files, through `Boards.recruits`."""

import pytest

from debussy.board import NewBoard, NewRecruit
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


# ---------------------------------------------------------------------------------------------------------------- recruiting


def roster(world, **functions):
    agents(world, **{id: f'function = "{fn}"\n[persona]\nname = "{id.title()}"\n' for id, fn in functions.items()})


def file_of(world, id="b"):
    return (world.folder / f"{id}.toml").read_text()


def test_the_recruitable_are_the_declared_agents_with_no_post_of_the_board_and_a_post_of_their_function(world):
    roster(world, debussy="board-master", satie="stage-master", faure="task-master", nobody="")
    world.define("b", TWO)
    got = {r.agent: r for r in world.boards.recruitable("b")}
    assert set(got) == {"debussy"}  # TWO gives only the Board Master's post: no stage master's, no task master's; none: no function
    assert got["debussy"].posts == ["Board Master"] and got["debussy"].agent_name == "Debussy" and got["debussy"].function == "board-master"


def test_a_held_agent_is_not_recruitable_and_an_unreadable_board_has_none(world):
    roster(world, ravel="board-master", satie="stage-master")
    world.define("b", STAFFED)
    assert [r.agent for r in world.boards.recruitable("b")] == []  # ravel and satie hold posts; the file's others are no files
    world.outdate("b", "[board]\nname = 1\n")
    assert world.boards.recruitable("b") == []
    with pytest.raises(DomainError) as e:
        world.boards.recruitable("nope")
    assert e.value.kind is Kind.NOT_FOUND


def test_recruiting_into_the_one_post_of_its_function_makes_a_list_and_keeps_the_rest_of_the_file(world):
    roster(world, chopin="task-master")
    text = TWO + '# la veille\n[watch]\nmaster = "faure"  # eux\nstalled = "30m"\n[agents.faure]\nfunction = "task-master"\n'
    world.define("b", text)
    world.boards.recruit("b", NewRecruit(agent="chopin"))
    assert file_of(world) == text.replace('master = "faure"  # eux', 'master = ["faure", "chopin"]  # eux')
    assert [r.agent for r in world.boards.recruits("b")][-2:] == ["faure", "chopin"]
    assert "chopin" not in [r.agent for r in world.boards.recruitable("b")]


def test_the_default_board_master_post_is_written_out_when_a_second_agent_joins_it(world):
    roster(world, debussy="board-master")
    world.define("b", TWO)
    world.boards.recruit("b", NewRecruit(agent="debussy", post="Board Master"))
    assert file_of(world) == TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = ["board-master", "debussy"]\n')


def test_a_post_of_weights_gives_the_agent_one_and_a_long_form_keeps_its_threshold(world):
    roster(world, chopin="task-master", cage="board-master")
    text = (
        TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = { agents = { ravel = 2 }, threshold = 60 }\n')
        + '[watch]\nmaster = { faure = 3 }\nstalled = "30m"\n'
        + '[agents.ravel]\nfunction = "board-master"\n[agents.faure]\nfunction = "task-master"\n'
    )
    world.define("b", text)
    world.boards.recruit("b", NewRecruit(agent="chopin"))
    world.boards.recruit("b", NewRecruit(agent="cage"))
    assert "master = { faure = 3, chopin = 1 }\n" in file_of(world)
    assert "master = { agents = { ravel = 2, cage = 1 }, threshold = 60 }\n" in file_of(world)


def test_a_post_written_on_several_lines_is_replaced_whole(world):
    roster(world, chopin="task-master")
    text = (
        TWO
        + '[watch]\nmaster = [\n  "faure",\n  "ravel",\n]\nstalled = "30m"\n[agents.faure]\nfunction = "task-master"\n[agents.ravel]\nfunction = "task-master"\n'
    )
    world.define("b", text)
    world.boards.recruit("b", NewRecruit(agent="chopin"))
    assert file_of(world) == text.replace('master = [\n  "faure",\n  "ravel",\n]', 'master = ["faure", "ravel", "chopin"]')


def test_when_several_posts_fit_the_agent_is_told_which_and_goes_to_the_one_named(world):
    roster(world, vivaldi="stage-master")
    world.define("b", STAFFED)
    with pytest.raises(DomainError) as e:
        world.boards.recruit("b", NewRecruit(agent="vivaldi"))
    assert e.value.kind is Kind.INVALID and "plusieurs postes" in e.value.why
    posts = world.boards.recruitable("b")[0].posts
    assert len(posts) == 2
    before = file_of(world)
    world.boards.recruit("b", NewRecruit(agent="vivaldi", post=posts[1]))
    after = file_of(world)
    assert after.count('["satie", "vivaldi"]') == 1 and after.replace('["satie", "vivaldi"]', '"satie"') == before
    assert [r.posts for r in world.boards.recruits("b") if r.agent == "vivaldi"] == [[posts[1]]]


def test_a_refused_recruitment_changes_nothing(world):
    roster(world, vivaldi="stage-master", ravel="board-master", chopin="task-master")
    world.define("b", STAFFED)
    before = file_of(world)
    for req, kind in [
        (NewRecruit(agent="ravel"), Kind.REFUSED),  # holds a post already
        (NewRecruit(agent="ghost"), Kind.NOT_FOUND),
        (NewRecruit(agent="vivaldi", post="Board Master"), Kind.INVALID),  # not a post of its function
        (NewRecruit(agent="chopin", post="nope"), Kind.INVALID),
    ]:
        with pytest.raises(DomainError) as e:
            world.boards.recruit("b", req)
        assert e.value.kind is kind
    roster(world, lonely="lane-master")
    world.define("c", TWO)
    with pytest.raises(DomainError) as e:
        world.boards.recruit("c", NewRecruit(agent="lonely"))  # no post of its function in the board
    assert e.value.kind is Kind.INVALID
    assert file_of(world) == before
