"""What a person reads of an agent: its persona's name, else the word of its template, never its id; two agents of the same name told
apart by their department, else their template. Worked out once, in Agent, from the files, which are read again only when one changed."""

import subprocess
import tomllib

import pytest

from conftest import statted, touching, write_agent
from debussy import git
from debussy.agent import AgentEdit, FromTemplate, NewAgent
from debussy.agent.templates import Templates
from debussy.ids import Ids
from debussy.kernel.caller import DIRECTOR


def born(world, text="", persona=None):
    """An agent of the instance, at an emitted id, whose file says `text`."""
    id = world.assignments.create(NewAgent(name="x"), DIRECTOR).id
    world.assignments.edit(id, AgentEdit(persona=""), DIRECTOR)  # born uncast: `write_agent` casts its persona
    write(world, id, text, persona)
    return id


def write(world, id, text="", persona=None):
    write_agent(world.folder.parent / "agents", id, text, persona)


def test_two_agents_of_the_same_name_are_told_apart_by_their_department_else_their_template(world):
    tech = born(world, 'department = "Tech"\n', persona='name = "Verdi"\n')
    ops = born(world, 'department = "Ops"\n', persona='name = "Verdi"\n')
    hr = born(world, 'template = "hr"\n', persona='name = "Ravel"\n')
    dev = born(world, 'template = "dev"\n', persona='name = "Ravel"\n')
    names = world.assignments.agent_names([tech, ops, hr, dev])
    assert names == {tech: "Verdi (Tech)", ops: "Verdi (Ops)", hr: "Ravel (hr)", dev: "Ravel (dev)"}


def test_an_agent_with_no_persona_is_shown_by_its_template_else_unnamed_never_by_its_id(world):
    hr = born(world, 'template = "hr"\n')
    bare = born(world, 'department = "Tech"\n')
    assert world.assignments.agent_names([hr, bare, "lead"]) == {hr: "hr", bare: "agent sans nom", "lead": "lead"}


def test_a_name_changed_in_its_file_is_read_at_the_next_call(world):
    one = born(world, persona='name = "Verdi"\n')
    assert world.assignments.agent_names([one]) == {one: "Verdi"}
    two = born(world, persona='name = "Verdi"\n')  # a second Verdi appears: both are told apart no more than they can be
    write(world, two, persona='name = "Satie"\n')
    assert world.assignments.agent_names([one, two]) == {one: "Verdi", two: "Satie"}


def test_a_second_call_with_nothing_changed_opens_nothing(world):
    one = born(world, persona='name = "Verdi"\n')
    world.assignments.agent_names([one])
    with touching() as touched:
        assert world.assignments.agent_names([one]) == {one: "Verdi"}
    assert touched == []


def test_a_read_that_names_agents_many_times_stats_their_files_once(world):
    one = born(world, persona='name = "Verdi"\n')
    two = born(world, persona='name = "Satie"\n')
    world.assignments.agent_names([one])
    with statted(world.folder.parent / "agents") as once:
        world.assignments.agent_names([one])
    with statted(world.folder.parent / "agents") as many, world.assignments.naming():
        for _ in range(5):
            assert world.assignments.agent_names([one, two]) == {one: "Verdi", two: "Satie"}
        with world.assignments.naming():  # inside another, the outer one counts
            world.assignments.agent_names([two])
    assert once and many == once  # a `stat` of each file for the read, not one for each time it names


def test_a_name_changed_during_a_read_is_read_at_the_next(world):
    one = born(world, persona='name = "Verdi"\n')
    with world.assignments.naming():
        assert world.assignments.agent_names([one]) == {one: "Verdi"}
        write(world, one, persona='name = "Satie"\n')
        assert world.assignments.agent_names([one]) == {one: "Verdi"}  # the read sees its agents as its first name found them
    assert world.assignments.agent_names([one]) == {one: "Satie"}


def test_naming_no_agent_stats_nothing(world):
    born(world, persona='name = "Verdi"\n')
    with statted(world.folder.parent / "agents") as seen:
        assert world.assignments.agent_names([]) == {}
    assert seen == []


def test_the_listing_gives_each_agent_its_shown_name_and_its_post_holders_too(world):
    hr = born(world, 'template = "hr"\n')
    verdi = born(world, persona='name = "Verdi"\n')
    listed = {a.id: a for a in world.assignments.agents().agents}
    assert (listed[hr].shown, listed[hr].name, listed[verdi].shown) == ("hr", "", "Verdi")


# ------------------------------------------------------------------------------------------------------------ from a source (ADR 0088)


@pytest.fixture
def remote(tmp_path):
    """A source whose one agent has no persona: nothing in its file names it."""
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "agents").mkdir(parents=True)
    (root / "agents" / "reviewer.toml").write_text('instructions = "Relis."\n')
    for args in (["add", "-A"], ["commit", "-q", "-m", "templates"]):
        subprocess.run(["git", "-C", str(root), *args], check=True)
    return root


@pytest.fixture
def instance(world, tmp_path, remote):
    """The instance with the source plugged, played by the local repository."""

    def fetch(url, here):
        git.clone(f"file://{remote}", here)

    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    world.fonds(tmp_path / "rt", fetch)
    world.assignments._templates = Templates(agents, Ids(world.ledger), runtime=tmp_path / "rt", fetch=fetch, faces=set)
    world.library.skills.add("acme/templates", DIRECTOR)
    world.assignments.cited({"agent": []})
    return world


def test_an_agent_pulled_from_a_source_without_a_persona_is_named_by_its_file_there(instance):
    id = instance.assignments.create(FromTemplate(word="reviewer", source="acme/templates"), DIRECTOR).id
    assert instance.assignments.agent_names([id])[id] == "reviewer"
    assert {a.id: a.shown for a in instance.assignments.agents().agents}[id] == "reviewer"


def test_a_line_agent_removed_from_the_library_falls_back_to_unnamed(instance):
    id = instance.assignments.create(FromTemplate(word="reviewer", source="acme/templates"), DIRECTOR).id
    assert instance.assignments.agent_names([id])[id] == "reviewer"
    lock = instance.folder.parent / "library.toml"
    data = tomllib.loads(lock.read_text())
    assert [a["name"] for a in data["agent"]] == [id]
    lock.write_text("".join(f'[[source]]\nsource = "{s["source"]}"\n' for s in data["source"]))
    assert instance.assignments.agent_names([id])[id] == "agent sans nom"


def test_agent_personas_gives_each_agent_what_a_person_reads_of_it_and_a_file_less_one_stays_bare(world):
    ravel = born(world, 'title = "Product Owner"\ndescription = "Tient le cap."\ndepartment = "Tech"\n', persona='name = "Ravel"\n')
    got = world.assignments.agent_personas([ravel, "ghost"])
    assert (got[ravel].name, got[ravel].title, got[ravel].description, got[ravel].department) == (
        "Ravel",
        "Product Owner",
        "Tient le cap.",
        "Tech",
    )
    assert got["ghost"].has_face is False and (got["ghost"].title, got["ghost"].department) == ("", "")
    assert world.assignments.agent_personas([]) == {}
