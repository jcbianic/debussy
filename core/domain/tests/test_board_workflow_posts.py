"""Who is on the workflow (card 277, B2/B3/B4): the workflow `Boards.check` reads carries the posts of a definition by id (its Board
Steward, its watch's, each state's Stage Steward, each type's handler), the recruits each state names, the ones the team lists that
hold nothing and are on no state, and one table of the names and faces of every agent it cites."""

import pytest

from conftest import write_agent

TEXT = (
    '[board]\nname = "Posté"\nsteward = "ravel"\nrecruits = ["chopin", "idle"]\n'
    '[[states]]\nid = "todo"\nrecruits = ["chopin"]\n'
    '[[states]]\nid = "done"\nfrom = ["todo"]\nsteward = "satie"\n'
    '[[types]]\nid = "carte"\nhandler = "lucie"\n'
    '[watch]\nsteward = "faure"\nstalled = "30m"\n'
)


def agents(world, **declared):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id, (text, persona) in declared.items():
        write_agent(folder, id, text, persona)


def staffed(world):
    agents(world, **{n: ("", f'name = "{n.title()}"\n') for n in ("ravel", "satie", "lucie", "faure", "chopin", "idle")})
    return world.boards.check(TEXT).workflow


def test_the_workflow_carries_its_posts_by_id_and_one_table_of_their_names(world):
    w = staffed(world)
    assert w.steward == "ravel" and (w.watch.agent, w.watch.stalled) == ("faure", 30)
    assert [(s.id, s.steward, s.recruits) for s in w.states] == [("todo", "", ["chopin"]), ("done", "satie", [])]
    assert [(t.id, t.handler) for t in w.types] == [("carte", "lucie")]
    assert {a.agent: a.agent_name for a in w.agents} == {
        "ravel": "Ravel",
        "satie": "Satie",
        "lucie": "Lucie",
        "faure": "Faure",
        "chopin": "Chopin",
        "idle": "Idle",
    }
    assert all(a.has_face is False for a in w.agents)


def test_a_board_says_each_of_its_posts_by_the_name_of_who_holds_it(world):
    staffed(world)
    world.define("b", TEXT)
    posts = world.boards.get("b").board.posts()
    assert [(p.agent, p.agent_name) for p in posts] == [(n, n.title()) for n in ("ravel", "faure", "satie", "lucie")]


def test_the_workflow_lists_the_recruits_with_neither_post_nor_state(world):
    assert staffed(world).unplaced == ["idle"]


def test_a_board_without_steward_key_has_the_core_steward_and_no_watch(world):
    w = world.boards.check('[board]\nname = "Nu"\n[[states]]\nid = "todo"\n').workflow
    assert w.steward == "board-steward" and w.watch is None and w.unplaced == []
    assert [a.agent for a in w.agents] == ["board-steward"]


@pytest.mark.proves("393:C3")
def test_the_workflow_agents_carry_their_title_and_description_and_none_when_the_file_writes_none(world):
    agents(world, ravel=('title = "Product Owner"\ndescription = "Tient le cap."\n', 'name = "Ravel"\n'), satie=("", 'name = "Satie"\n'))
    w = world.boards.check('[board]\nname = "T"\nsteward = "ravel"\nrecruits = ["satie"]\n[[states]]\nid = "todo"\n').workflow
    by = {a.agent: a for a in w.agents}
    assert (by["ravel"].agent_name, by["ravel"].title, by["ravel"].description) == ("Ravel", "Product Owner", "Tient le cap.")
    assert (by["satie"].title, by["satie"].description) == ("", "")
