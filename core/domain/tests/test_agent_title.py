"""The Director writes an agent's title and description from its fiche (`Assignments.set_title`, `identity.with_title`): only
`persona.title` and `persona.description` move, the rest of the file stays byte for byte, and no version of the agent is made by it."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

FILE = '# Lead, the one who leads\ninstructions = "Tu mènes."  # keep\nmodel = "opus"\n\n[persona]\n# its name\nname = "Léa"\n'
SESSION = Caller("session", "s1")


def code(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def lead(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text(FILE)
    return folder / "lead.toml"


def test_writing_a_title_and_a_description_then_clearing_them_leaves_the_file_as_it_was(world, lead):
    view = world.assignments.set_title("lead", "Cheffe de projet", "Elle mène.\nElle tranche.", DIRECTOR)
    assert (view.title, view.description) == ("Cheffe de projet", "Elle mène.\nElle tranche.")
    assert 'title = "Cheffe de projet"' in lead.read_text() and lead.read_text().startswith(FILE.split("[persona]")[0])
    cleared = world.assignments.set_title("lead", "", "", DIRECTOR)
    assert (cleared.title, cleared.description) == ("", "") and lead.read_text() == FILE


def test_the_table_persona_is_made_at_the_end_when_the_file_has_none_and_goes_when_emptied(world, lead):
    lead.write_text('instructions = "x"\n')
    world.assignments.set_title("lead", "T", "", DIRECTOR)
    assert lead.read_text() == 'instructions = "x"\n\n[persona]\ntitle = "T"\n'
    world.assignments.set_title("lead", "", "", DIRECTOR)
    assert lead.read_text() == 'instructions = "x"\n'


@pytest.mark.parametrize(
    "text",
    [
        'persona = { name = "Léa" }\n',
        'persona.name = "Léa"\n',
        '[persona]\ntitle = """\nun\ndeux"""\nname = "Léa"\n',
    ],
)
def test_a_file_written_in_a_form_the_edit_cannot_follow_is_refused_for_the_hand(world, lead, text):
    lead.write_text(text)
    kind, why = code(lambda: world.assignments.set_title("lead", "T", "d", DIRECTOR))
    assert (kind.name, why) == ("INVALID", "BAD_AGENT") and lead.read_text() == text


def test_a_description_over_280_characters_is_invalid_naming_its_key(world, lead):
    with pytest.raises(DomainError) as e:
        world.assignments.set_title("lead", "", "d" * 281, DIRECTOR)
    assert e.value.code == "BAD_AGENT" and "persona.description" in e.value.why
    assert lead.read_text() == FILE


def test_a_mission_born_after_the_edit_has_the_same_version_as_before(world, lead):
    world.assignments.tell(AssignmentTell(name="lead-1", text="x", birth=Birth(role="lead", owner="ticket:1")))
    before = world.assignments.agent("lead").versions
    world.assignments.set_title("lead", "Cheffe", "Une description.", DIRECTOR)
    world.assignments.tell(AssignmentTell(name="lead-2", text="x", birth=Birth(role="lead", owner="ticket:2")))
    assert [v.number for v in world.assignments.agent("lead").versions] == [v.number for v in before] == [1]


def test_only_the_director_writes_and_an_agent_with_no_file_is_not_found(world, lead):
    assert code(lambda: world.assignments.set_title("lead", "T", "", SESSION)) == (
        code(lambda: world.assignments.set_title("lead", "T", "", SESSION))[0],
        "DIRECTOR",
    )
    assert lead.read_text() == FILE
    assert code(lambda: world.assignments.set_title("ghost", "T", "", DIRECTOR))[1] == "NO_FILE"
