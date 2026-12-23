"""The Director's conversation with a recruit of the plan (card 346, ADR 0110 D11): `Plan.talk`, an assignment of the recruit owned by
`plan:plan`, named `talk-plan-<agent>`, working in the instance's folder, read-only (declared), told who it speaks to and where to read the
plan, never a command that acts. The plan's team is `recruits` of `plans/plan.toml`; an agent outside it is refused."""

import pytest

from conftest import write_agent
from debussy.agent import Conversation
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def w(world):
    folder = world.folder.parent / "agents"
    write_agent(folder, "satie", 'instructions = "Tu tries."\nallowed_tools = ["Read", "Write", "Bash"]\n', persona='name = "Satie"\n')
    write_agent(folder, "other", 'instructions = "Tu es ailleurs."\n')
    file = world.folder.parent / "plans" / "plan.toml"
    file.parent.mkdir(exist_ok=True)
    file.write_text('recruits = ["satie"]\n')
    world.plans.sync()
    return world


@pytest.mark.proves("393:C1")
def test_a_recruit_carries_the_title_and_description_its_file_writes_and_none_otherwise(w):
    folder = w.folder.parent / "agents"
    write_agent(folder, "satie", 'title = "Product Owner"\ndescription = "Tient le cap."\n', persona='name = "Satie"\n')
    (w.folder.parent / "plans" / "plan.toml").write_text('recruits = ["satie", "ghost"]\n')
    w.plans.sync()
    got = {r.agent: (r.title, r.description) for r in w.plans.recruits()}
    assert got == {"satie": ("Product Owner", "Tient le cap."), "ghost": ("", "")}


def test_a_recruit_has_its_name_and_its_face_and_one_no_file_declares_its_word(w):
    write_agent(w.folder.parent / "agents", "satie", persona='name = "Satie"\nface = "personas/satie.png"\n')
    (w.folder.parent / "plans" / "plan.toml").write_text('recruits = ["satie", "ghost"]\n')
    w.plans.sync()
    assert [(r.agent, r.agent_name, r.has_face) for r in w.plans.recruits()] == [("satie", "Satie", True), ("ghost", "ghost", False)]


def launched(world):
    return world.agent.launches[-1][0].kit


def test_346_c4_only_the_director_talks_and_only_to_a_recruit(w):
    assert refusal(lambda: w.plans.talk("satie", "x", Caller("session", "s1"))) == ("refused", "DIRECTOR")
    assert refusal(lambda: w.plans.talk("other", "x", DIRECTOR)) == ("refused", "NOT_RECRUIT")
    assert w.plans.talk("satie", "x", DIRECTOR).outcome == "started"


def test_346_c4_without_the_key_nobody_is_a_recruit(w):
    (w.folder.parent / "plans" / "plan.toml").write_text('horizons = ["now"]\n')
    w.plans.sync()
    assert refusal(lambda: w.plans.talk("satie", "x", DIRECTOR)) == ("refused", "NOT_RECRUIT")


def test_a_conversation_belongs_to_the_plan_works_in_the_instance_folder_and_is_titled_by_both(w):
    w.plans.talk("satie", "Où en est le plan ?", DIRECTOR)
    [talk] = w.assignments.owned_by(["plan:plan"])["plan:plan"].assignments
    assert (talk.name, talk.role, talk.owner, talk.cwd, talk.title) == (
        "talk-plan-satie",
        "satie",
        "plan:plan",
        str(w.folder.parent),
        "Satie · Planification",
    )
    w.plans.talk("satie", "Encore", DIRECTOR)
    w.plans.talk("satie", "Autre sujet", DIRECTOR, new=True)
    assert [c.name for c in w.plans.talks("satie").conversations] == ["talk-plan-satie.2", "talk-plan-satie"]


def test_the_agent_is_read_only_for_the_conversation_alone(w):
    w.plans.talk("satie", "Écris un fichier", DIRECTOR)
    kit = launched(w)
    assert kit.tools == ("Read", "Bash(read *)") and kit.denied == ("Write", "Edit", "NotebookEdit", "Agent")
    w.assignments.tell(Conversation(agent="satie", text="ici"), DIRECTOR)
    assert launched(w).tools == ("Read", "Write", "Bash")


def test_346_c3_the_conversations_listed_are_this_agents_at_the_plan_and_the_read_only_is_declared(w):
    w.plans.talk("satie", "un", DIRECTOR)
    listed = w.plans.talks("satie")
    assert [c.name for c in listed.conversations] == ["talk-plan-satie"] and listed.read_only == "declared"
    assert w.plans.talks("other").conversations == []


def test_the_brief_says_whom_it_speaks_to_and_where_the_plan_is_and_names_no_command_that_acts(w):
    w.plans.talk("satie", "Où en est-on ?", DIRECTOR)
    [talk] = w.assignments.owned_by(["plan:plan"])["plan:plan"].assignments
    assert talk.current is not None
    first = w.sessions.get(talk.current.id).messages[0].body
    for said in ("Directeur", "debussy plan show", "DIRECTOR", str(w.folder.parent)):
        assert said in first
    assert "debussy plan arm" not in first and "Tu tries" not in first


def test_a_conversation_does_not_collide_with_the_directors_own_nor_a_boards(w):
    w.assignments.tell(Conversation(agent="satie", text="ici"), DIRECTOR)
    w.plans.talk("satie", "là", DIRECTOR)
    assert [c.name for c in w.assignments.agent("satie").conversations if c.owner == "director"] == ["talk-satie"]
    assert [c.name for c in w.assignments.owned_by(["plan:plan"])["plan:plan"].assignments] == ["talk-plan-satie"]


def test_346_c6_the_agents_page_and_the_owner_name_attribute_the_conversation_to_the_plan(w):
    w.plans.talk("satie", "là", DIRECTOR)
    detail = w.assignments.agent("satie")
    assert [(c.name, c.owner, c.owner_name) for c in detail.conversations] == [("talk-plan-satie", "plan:plan", "Planification")]
    assert detail.places == {"plan:plan": "Planification"}


def test_a_recruit_awaits_the_director_while_a_conversation_of_the_plan_has_the_last_word(w):
    def team():
        return {r.agent: (r.awaits, r.working) for r in w.plans.recruits()}

    said = w.plans.talk("satie", "Où en est-on ?", DIRECTOR)
    assert team() == {"satie": (False, True)}
    w.agent.finish(said.run, result="Presque fini.")
    w.sessions.sweep()
    assert team() == {"satie": (True, False)}
    w.plans.talk("satie", "Merci", DIRECTOR)
    assert team()["satie"][0] is False


def test_the_directors_other_conversation_with_the_agent_makes_no_recruit_await(w):
    said = w.assignments.tell(Conversation(agent="satie", text="ici"), DIRECTOR)
    w.agent.finish(said.run, result="Dites.")
    w.sessions.sweep()
    assert {r.awaits for r in w.plans.recruits()} == {False}
