"""The agents that intervened on a card (`CardDetail.agents`) and the Director's conversation with one of them, the card in its context
(ADR 0050). Through the interface, on an in-memory ledger."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Agents"

[[types]]
id = "work"
orchestrator = "card-orchestrator"

[[states]]
id = "build"

[agents.card-orchestrator]
instructions = "Fais avancer la carte."
"""


def declare(world, id, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(text)


@pytest.fixture
def card(world):
    world.define("ag", BOARD)
    return str(world.cards.create(NewCard(title="Un rail", board="ag")).id)


def play(w, role, owner, name):
    """An assignment of `role` owned by `owner`, and its session as the caller it is."""
    told = w.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=owner, cwd="/w")), DIRECTOR)
    return Caller("session", told.session)


def test_a_card_nobody_works_on_has_no_agent(world):
    world.define("ag", BOARD.replace('orchestrator = "card-orchestrator"', ""))
    c = str(world.cards.create(NewCard(title="Seule", board="ag")).id)
    assert world.cards.get(c).agents == []


def test_its_orchestrator_is_an_agent_that_worked_once_and_works_now(card, world):
    [a] = world.cards.get(card).agents
    assert (a.id, a.name, a.interventions, a.status) == (
        "card-orchestrator",
        "card-orchestrator",
        1,
        world.cards.get(card).orchestrator.status,
    )
    assert a.session == world.cards.get(card).orchestrator.id


def test_an_agent_is_read_by_its_persona_and_its_function(card, world):
    declare(
        world,
        "card-orchestrator",
        'instructions = "Tu mènes."\nfunction = "orchestrator"\n[persona]\nname = "Ravel"\nface = "imagery/r.png"\n',
    )
    [a] = world.cards.get(card).agents
    assert (a.name, a.has_face, a.function_name) == ("Ravel", True, "Orchestrateur")


def test_what_its_orchestrator_delegates_to_an_agent_is_one_more_agent(card, world):
    play(world, "reviewer", f"assignment:{world.assignments.list(owner=f'card:{card}').assignments[0].id}", "revue")
    assert [a.id for a in world.cards.get(card).agents] == ["card-orchestrator", "reviewer"]


def test_a_master_that_wrote_on_the_card_is_an_agent_of_it_with_its_sessions_counted(card, world):
    master = play(world, "master", "board:ag", "master-ag")
    world.cards.progress(card, "Je veille.", master)
    world.cards.progress(card, "Toujours.", master)
    got = {a.id: a for a in world.cards.get(card).agents}
    assert list(got) == ["card-orchestrator", "master"]
    assert (got["master"].interventions, got["master"].session) == (1, master.ref)  # one session, whatever its lines


def test_a_session_of_no_agent_that_wrote_on_the_card_is_none(card, world):
    loose = world.sessions.tell(Tell(name="seule", text="x", start=Start(cwd="/w")))
    world.cards.progress(card, "Moi.", Caller("session", loose.session))
    assert [a.id for a in world.cards.get(card).agents] == ["card-orchestrator"]


# ---- the conversation, the card in its context


def test_the_director_talks_to_an_agent_told_which_card_it_is_about(card, world):
    declare(world, "reviewer", 'instructions = "Tu relis."\nconversation = true\n')
    told = world.cards.converse(card, "reviewer", "Qu'en penses-tu ?")
    assert told.outcome == "started"
    [talk] = world.assignments.agent("reviewer").conversations
    body = world.sessions.get(talk.current.id).messages[0].body
    assert f"carte {card}" in body and f"debussy card show --id {card}" in body and body.endswith("Qu'en penses-tu ?")


def test_the_context_names_no_order(card, world):
    declare(world, "reviewer", 'instructions = "Tu relis."\nconversation = true\n')
    world.cards.converse(card, "reviewer", "Salut")
    [talk] = world.assignments.agent("reviewer").conversations
    first = world.sessions.get(talk.current.id).messages[0].body.split("---\n\n")[-1].split("\n")[0]
    assert "debussy card show" in first and "debussy card progress" not in first


def test_only_the_director_converses_and_the_card_must_exist(card, world):
    declare(world, "reviewer", 'instructions = "Tu relis."\nconversation = true\n')
    with pytest.raises(DomainError) as e:
        world.cards.converse(card, "reviewer", "x", Caller("session", "id-0001"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR")
    with pytest.raises(DomainError) as e:
        world.cards.converse("99", "reviewer", "x")
    assert e.value.kind == Kind.NOT_FOUND
