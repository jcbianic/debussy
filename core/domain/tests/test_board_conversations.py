"""The conversations of the working boards (card 205, T4a): `Boards.conversations`, the conversations with each board's steward and with
its recruits, read from the ledger alone, each with its board. No relief of a stage or a task steward is one, no board of post has any."""

from debussy.agent import AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR

TEAM = (
    '[board]\nname = "NAME"\ndescription = "Le board des tests."\nrecruits = ["dev"]\n'
    '[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
    '[[types]]\nid = "carte"\nhandler = { agents = "lead", brief = "BRIEF" }\n'
)


def team(name):
    return TEAM.replace("NAME", name)


def steward(world, board, name="steward-{}", thread="steward"):
    birth = Birth(role="steward", owner=f"board:{board}", thread=thread)
    return world.assignments.tell(AssignmentTell(name=name.format(board), text="x", birth=birth))


def test_a_working_board_gives_its_steward_s_and_its_recruits_conversations_with_their_board(world):
    world.define("b", team("Deux"))
    world.define("c", team("Trois"))
    steward(world, "b")
    world.boards.recruits.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    steward(world, "c")
    found = world.boards.conversations()
    assert sorted((c.kind, c.board, c.board_name, c.assignment.thread) for c in found) == [
        ("recruit", "b", "Deux", "talk"),
        ("steward", "b", "Deux", "steward"),
        ("steward", "c", "Trois", "steward"),
    ]


def test_a_relief_of_a_stage_or_a_task_steward_is_no_conversation(world):
    world.define("b", team("Deux"))
    steward(world, "b", name="stage-{}-todo", thread="stage:todo")
    steward(world, "b", name="task-{}-1", thread="task:1")
    assert world.boards.conversations() == []


def test_a_closed_conversation_is_given_too_with_its_hand_closed(world):
    world.define("b", team("Deux"))
    told = steward(world, "b")
    world.agent.finish(told.run, result="Fini.")
    world.sessions.sweep()
    world.assignments.archive("steward-b")
    [only] = world.boards.conversations()
    assert only.assignment.hand.who == "closed"


def test_a_board_of_post_and_the_instance_s_own_board_have_none(world):
    world.boards.sync()
    post = world.post_of()  # made before the instance has an own board: none is made once it has one (ADR 0101)
    world.define("own", team("Soi").replace("[board]\n", "[board]\nself = true\n"))
    steward(world, "own")
    steward(world, post)
    assert world.boards.conversations() == []
