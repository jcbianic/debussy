"""`Assignments.installs`: the port the fonds asks, without naming an agent (ADR 0116, D2): each agent that has a file, with the skills it installs."""

from conftest import write_agent
from debussy.agent import NewAgent
from debussy.kernel.caller import DIRECTOR


def test_installs_says_each_agent_with_a_file_and_the_skills_it_installs(world):
    born = world.assignments.create(NewAgent(name="Verdi"), DIRECTOR).id  # a file, written empty
    write_agent(world.folder.parent / "agents", "lead", 'skills = ["alpha", "beta"]\n', 'name = "Alma"\n')
    (world.folder.parent / "agents" / "broken.toml").write_text("skills = [")  # a file that does not read: it is there all the same
    assert world.assignments.installs() == {born: [], "lead": ["alpha", "beta"], "broken": []}


def test_installs_has_no_agent_without_a_file(world):
    assert world.assignments.installs() == {}


def test_installs_still_sees_the_skills_of_a_file_whose_other_keys_do_not_read(world):
    """The guard that refuses to drop an installed skill reads the key `skills` alone: an unknown key does not hide it."""
    write_agent(world.folder.parent / "agents", "odd", 'skills = ["alpha"]\nno_such_key = 1\n', 'name = "Odd"\n')
    assert world.assignments.installs() == {"odd": ["alpha"]}
