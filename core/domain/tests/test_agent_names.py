"""What a person reads of an agent: its persona's name, else the word of its template, never its id; two agents of the same name told
apart by their department, else their template. Worked out once, in Agent, from the files, which are read again only when one changed."""

from conftest import touching
from debussy.agent import NewAgent
from debussy.kernel.caller import DIRECTOR


def born(world, text):
    """An agent of the instance, at an emitted id, whose file says `text`."""
    id = world.assignments.create(NewAgent(name="x"), DIRECTOR).id
    write(world, id, text)
    return id


def write(world, id, text):
    (world.folder.parent / "agents" / f"{id}.toml").write_text(text)


def test_two_agents_of_the_same_name_are_told_apart_by_their_department_else_their_template(world):
    tech = born(world, 'department = "Tech"\n[persona]\nname = "Verdi"\n')
    ops = born(world, 'department = "Ops"\n[persona]\nname = "Verdi"\n')
    hr = born(world, 'template = "hr"\n[persona]\nname = "Ravel"\n')
    dev = born(world, 'template = "dev"\n[persona]\nname = "Ravel"\n')
    names = world.assignments.agent_names([tech, ops, hr, dev])
    assert names == {tech: "Verdi (Tech)", ops: "Verdi (Ops)", hr: "Ravel (hr)", dev: "Ravel (dev)"}


def test_an_agent_with_no_persona_is_shown_by_its_template_else_unnamed_never_by_its_id(world):
    hr = born(world, 'template = "hr"\n')
    bare = born(world, 'department = "Tech"\n')
    assert world.assignments.agent_names([hr, bare, "lead"]) == {hr: "hr", bare: "agent sans nom", "lead": "lead"}


def test_a_name_changed_in_its_file_is_read_at_the_next_call(world):
    one = born(world, '[persona]\nname = "Verdi"\n')
    assert world.assignments.agent_names([one]) == {one: "Verdi"}
    two = born(world, '[persona]\nname = "Verdi"\n')  # a second Verdi appears: both are told apart no more than they can be
    write(world, two, '[persona]\nname = "Satie"\n')
    assert world.assignments.agent_names([one, two]) == {one: "Verdi", two: "Satie"}


def test_a_second_call_with_nothing_changed_opens_nothing(world):
    one = born(world, '[persona]\nname = "Verdi"\n')
    world.assignments.agent_names([one])
    with touching() as touched:
        assert world.assignments.agent_names([one]) == {one: "Verdi"}
    assert touched == []


def test_the_listing_gives_each_agent_its_shown_name_and_its_post_holders_too(world):
    hr = born(world, 'template = "hr"\n')
    verdi = born(world, '[persona]\nname = "Verdi"\n')
    listed = {a.id: a for a in world.assignments.agents().agents}
    assert (listed[hr].shown, listed[hr].name, listed[verdi].shown) == ("hr", "", "Verdi")
