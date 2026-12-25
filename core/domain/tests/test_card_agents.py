"""The agents that intervened on a card (`CardDetail.agents`) and the Director's conversation with one of them, the card in its context
(ADR 0050). Through the interface, on an in-memory ledger."""

import pytest

from conftest import write_agent
from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard, Progress
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Agents"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

"""


def declare(world, id, text, persona=None):
    write_agent(world.folder.parent / "agents", id, text, persona)


@pytest.fixture
def card(world):
    world.define("ag", BOARD)
    return str(world.cards.create(NewCard(title="Un rail", board="ag")).id)


def play(w, role, owner, name):
    """An assignment of `role` owned by `owner`, and its session as the caller it is."""
    told = w.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=owner, cwd="/w")), DIRECTOR)
    return Caller("session", told.session)


def test_a_card_nobody_works_on_has_no_agent(world):
    world.define("ag", BOARD.replace('handler = "card-handler"', ""))
    c = str(world.cards.create(NewCard(title="Seule", board="ag")).id)
    assert world.cards.get(c).agents == []


def test_its_handler_is_an_agent_that_worked_once_and_works_now(card, world):
    [a] = world.cards.get(card).agents
    assert (a.id, a.name, a.interventions, a.status) == (
        "card-handler",
        "card-handler",
        1,
        world.cards.get(card).handler.status,
    )
    assert a.session == world.cards.get(card).handler.id


def test_an_agent_is_read_by_its_persona(card, world):
    declare(
        world,
        "card-handler",
        'instructions = "Tu mènes."\n',
        persona='name = "Ravel"\nface = "imagery/r.png"\n',
    )
    [a] = world.cards.get(card).agents
    assert (a.name, a.has_face) == ("Ravel", True)


def test_an_agent_carries_its_role_and_its_description(card, world):
    declare(
        world,
        "card-handler",
        'title = "Product Owner"\ndescription = "Tient le cap."\n',
        persona='name = "Ravel"\n',
    )
    [a] = world.cards.get(card).agents
    assert (a.title, a.description) == ("Product Owner", "Tient le cap.")


def test_what_its_handler_delegates_to_an_agent_is_one_more_agent(card, world):
    play(world, "reviewer", f"assignment:{world.assignments.list(owner=f'card:{card}').assignments[0].id}", "revue")
    assert [a.id for a in world.cards.get(card).agents] == ["card-handler", "reviewer"]


def test_a_steward_that_wrote_on_the_card_is_an_agent_of_it_with_its_sessions_counted(card, world):
    steward = play(world, "steward", "board:ag", "steward-ag")
    world.cards.write(card, Progress(text="Je veille."), steward)
    world.cards.write(card, Progress(text="Toujours."), steward)
    got = {a.id: a for a in world.cards.get(card).agents}
    assert list(got) == ["card-handler", "steward"]
    assert (got["steward"].interventions, got["steward"].session) == (1, steward.ref)


def test_its_handler_leads_the_agents_even_when_another_came_before(world):
    world.define("ag", BOARD)
    world.at = "2026-11-08T09:00:00Z"
    steward = play(world, "steward", "board:ag", "steward-ag")
    world.at = "2026-11-08T10:00:00Z"
    card = str(world.cards.create(NewCard(title="Tard", board="ag")).id)
    world.cards.write(card, Progress(text="Je veille."), steward)
    assert [a.id for a in world.cards.get(card).agents] == ["card-handler", "steward"]


def test_an_agent_lists_its_sessions_on_the_card_from_the_newest_to_the_oldest(card, world):
    world.at = "2026-11-08T10:01:00Z"
    first = play(world, "reviewer", f"assignment:{world.assignments.list(owner=f'card:{card}').assignments[0].id}", "revue-1")
    key = world.assignments.get("revue-1").assignment.key
    world.at = "2026-11-08T10:05:00Z"
    second = world.sessions.tell(Tell(name="revue-1-bis", text="Reprends.", start=Start(owner=key, role="reviewer", cwd="/w")), DIRECTOR)
    got = {a.id: a for a in world.cards.get(card).agents}
    assert [s.id for s in got["reviewer"].sessions] == [second.session, first.ref]
    assert got["reviewer"].session == second.session and got["reviewer"].interventions == 2
    assert [s.id for s in got["card-handler"].sessions] == [world.cards.get(card).handler.id]


def test_a_session_of_no_agent_given_to_the_card_is_listed_last_as_without_agent(card, world):
    loose = world.sessions.tell(Tell(name="seule", text="x", start=Start(cwd="/w")))
    world.cards.write(card, Progress(text="Moi."), Caller("session", loose.session))
    got = world.cards.get(card).agents
    assert [a.id for a in got] == ["card-handler", ""]
    assert (got[-1].name, got[-1].has_face, got[-1].interventions, [s.id for s in got[-1].sessions]) == (
        "Sans agent",
        False,
        1,
        [loose.session],
    )
    assert (got[-1].title, got[-1].description) == ("", "")


def test_the_page_of_a_card_reads_two_rows_more_for_each_session_that_worked_on_it(world):
    def statements(n: int) -> int:
        w = type(world)()
        w.define("ag", BOARD)
        c = str(w.cards.create(NewCard(title="Un rail", board="ag")).id)
        for i in range(n):
            play(w, "reviewer", w.cards.get(c).handler.owner, f"revue-{i}")
            w.cards.write(c, Progress(text="Je veille."), play(w, "steward", "board:ag", f"steward-{i}"))
        w.cards.get(c)
        with w.ledger.metered() as took:
            read = w.cards.get(c)
        assert {a.id: a.interventions for a in read.agents} == {"card-handler": 1, "reviewer": n, "steward": n}
        w.close()
        return int(took.statements)

    # the assignment of each of the two (before: the delegation's own row and its tree too, and every run and message of the steward's)
    assert statements(4) - statements(1) == 2 * 3


def test_the_director_talks_to_an_agent_told_which_card_it_is_about(card, world):
    declare(world, "reviewer", 'instructions = "Tu relis."\n')
    told = world.cards.converse(card, "reviewer", "Qu'en penses-tu ?")
    assert told.outcome == "started"
    [talk] = world.assignments.agent("reviewer").conversations
    body = world.sessions.get(talk.current.id).messages[0].body
    assert f"carte {card}" in body and f"debussy card show --id {card}" in body and body.endswith("Qu'en penses-tu ?")
    assert talk.title == "Qu'en penses-tu ?"


def test_the_context_names_no_order(card, world):
    declare(world, "reviewer", 'instructions = "Tu relis."\n')
    world.cards.converse(card, "reviewer", "Salut")
    [talk] = world.assignments.agent("reviewer").conversations
    first = world.sessions.get(talk.current.id).messages[0].body.split("---\n\n")[-1].split("\n")[0]
    assert "debussy card show" in first and "debussy card progress" not in first


def test_only_the_director_converses_and_the_card_must_exist(card, world):
    declare(world, "reviewer", 'instructions = "Tu relis."\n')
    with pytest.raises(DomainError) as e:
        world.cards.converse(card, "reviewer", "x", Caller("session", "id-0001"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR")
    with pytest.raises(DomainError) as e:
        world.cards.converse("99", "reviewer", "x")
    assert e.value.kind == Kind.NOT_FOUND


def test_the_owner_of_an_assignment_is_read_by_its_name_in_the_list_and_in_the_detail(card, world):
    play(world, "air", f"card:{card}", "on-card")
    play(world, "air", "board:ag", "on-board")
    play(world, "air", "card:999", "on-nothing")  # an owner that no longer reads is shown by its key
    listed = {a.name: a.owner_name for a in world.assignments.list(role="air").assignments}
    assert listed == {"on-card": "Un rail", "on-board": "Agents", "on-nothing": "card:999"}
    assert world.assignments.get("on-card").assignment.owner_name == "Un rail"


def test_a_conversation_about_a_card_takes_files(card, world):
    from debussy.session import Attachment

    declare(world, "reviewer", 'instructions = "Tu relis."\n')
    told = world.cards.converse(card, "reviewer", "", files=[Attachment(name="n.txt", data=b"notes")])
    [view] = world.sessions.get(told.session).messages[-1].files
    assert world.sessions.attachment(told.session, view.name).read_bytes() == b"notes"
