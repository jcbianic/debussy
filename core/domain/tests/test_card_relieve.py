"""The relief of a card's handler by the Director (ADR 0042, D5, D9): a new assignment of the agent's file as it is now, the former one
archived with what waited for it handed over, a signed line `relieved`, and the refusals that leave the ledger as it was. Through the
interface, on an in-memory ledger."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.card import Change, NewCard
from debussy.card import model as d
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Relief"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
"""

HANDLER = Caller("session", "id-0001")  # the first session of the world: the handler of the first card
V1, V2 = 'instructions = "Tu mènes la carte."\n', 'instructions = "Tu mènes la carte, autrement."\n'


def declare(world, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "card-handler.toml").write_text(text)


@pytest.fixture
def relief(world):
    declare(world, V1)
    world.define("relief", BOARD)
    return world


def new(w):
    return str(w.cards.create(NewCard(title="Une carte", board="relief")).id)


def rest(w, name="card-1"):
    w.agent.finish(w.sessions.get(name).runs[-1].id)
    w.sessions.sweep()


def refused_with(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def born(w):
    return w.assignments.list(owner="card:1").total


def test_the_director_relieves_the_handler_by_the_agent_s_file_as_it_is_now(relief):
    c = new(relief)
    rest(relief)
    before = relief.cards.get(c).handler
    old = relief.assignments.owned_by(["card:1"])["card:1"].assignments[0]
    declare(relief, V2)
    told = relief.cards.relieve(c, "  une version plus claire ")
    new_ = relief.assignments.owned_by(["card:1"])["card:1"].assignments
    current = next(a for a in new_ if not a.archived)
    versions = {a.key: a.version for a in relief.assignments.agent_assignments("card-handler").assignments}
    assert (current.name, current.key != old.key, versions[current.key], versions[old.key], told.outcome) == (
        "card-1",
        True,
        2,
        1,
        "started",
    )
    assert relief.assignments.get(old.key).assignment.archived
    assert relief.assignments.get(old.key).sessions[0].archived_reason == "une version plus claire"
    assert relief.cards.get(c).handler.id == told.session != before.id
    line = relief.cards.get(c).journal[-1]
    assert (line.kind, line.text, line.actor) == ("relieved", "une version plus claire", "director")
    prompt = relief.agent.launches[-1][0].prompt
    assert "relève" in prompt and f"card show --id {c}" in prompt and "Tu mènes la carte, autrement." not in prompt  # data and a pointer


def test_what_waited_for_the_former_handler_is_delivered_to_the_new_one(relief):
    c = new(relief)
    rest(relief)
    for name in "abcd":  # the board's places are taken: what is told to the card waits
        relief.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    waiting = relief.cards.tell(c, "Une précision en attente.")
    assert waiting.outcome in ("queued", "held")
    told = relief.cards.relieve(c, "relève")  # no place yet: the new handler's start is held, with all it is to be told
    new_ = relief.sessions.get(told.session)
    assert told.outcome == "held" and new_.session.name == "card-1"
    assert relief.assignments.get("card-1").sessions[0].archived is False
    for name in "abcd":
        rest(relief, name)
    assert "Une précision en attente." in relief.agent.launches[-1][0].prompt


def test_a_relief_is_an_intervention_of_the_director_not_a_line_of_life(relief):
    c = new(relief)
    rest(relief)
    before = relief.cards.timeline(c).interventions
    relief.cards.relieve(c, "relève")
    assert "relieved" not in d.LIFE and relief.cards.timeline(c).interventions == before + 1


@pytest.mark.parametrize("caller", [HANDLER, Caller("session", "id-0099")])
def test_only_the_director_relieves_a_session_even_the_card_s_own_is_refused(relief, caller):
    c = new(relief)
    rest(relief)
    assert refused_with(lambda: relief.cards.relieve(c, "x", caller)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert born(relief) == 1


def test_a_relief_is_refused_while_the_handler_works_and_nothing_is_born(relief):
    c = new(relief)  # its first run is going
    n = len(relief.cards.get(c).journal)
    assert refused_with(lambda: relief.cards.relieve(c, "x")) == (Kind.REFUSED, "WORKING")
    assert (born(relief), len(relief.cards.get(c).journal)) == (1, n)


def test_a_relief_is_refused_while_a_delegation_under_the_handler_works(relief):
    c = new(relief)
    rest(relief)
    key = relief.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    relief.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    assert refused_with(lambda: relief.cards.relieve(c, "x")) == (Kind.REFUSED, "WORKING")
    assert born(relief) == 1


def test_a_relief_is_refused_while_a_sub_session_of_the_handler_works(relief):
    c = new(relief)
    rest(relief)
    relief.sessions.tell(Tell(name="aide", text="x", start=Start(owner="session:card-1", cwd="/w")), DIRECTOR)
    assert refused_with(lambda: relief.cards.relieve(c, "x")) == (Kind.REFUSED, "WORKING")


def test_a_relief_is_refused_while_debussy_is_paused(relief):
    c = new(relief)
    rest(relief)
    relief.paused = True
    assert refused_with(lambda: relief.cards.relieve(c, "x")) == (Kind.REFUSED, "PAUSED")
    assert born(relief) == 1


def test_a_relief_is_refused_on_a_card_put_aside(relief):
    c = new(relief)
    rest(relief)
    relief.cards.set(c, Change.aside())
    assert refused_with(lambda: relief.cards.relieve(c, "x")) == (Kind.REFUSED, "PAUSED")
    assert born(relief) == 1


def test_a_relief_is_refused_on_an_archived_card_and_on_one_at_an_end_state(relief):
    c, other = new(relief), new(relief)
    rest(relief)
    rest(relief, "card-2")
    relief.cards.set(c, Change.archived())
    assert refused_with(lambda: relief.cards.relieve(c, "x")) == (Kind.REFUSED, "ARCHIVED")
    relief.cards.set(other, Change.to_state("done"))
    assert refused_with(lambda: relief.cards.relieve(other, "x")) == (Kind.REFUSED, "FINISHED")


def test_a_card_with_no_handler_cannot_be_relieved(relief):
    c = relief.cards.create(NewCard(title="Sans board")).id
    assert refused_with(lambda: relief.cards.relieve(str(c), "x")) == (Kind.NOT_FOUND, "NO_HANDLER")


def test_a_relief_is_refused_while_a_delegation_seven_levels_below_the_handler_works(relief):
    c = new(relief)
    rest(relief)
    owner = relief.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    for level in range(7):
        relief.assignments.tell(AssignmentTell(name=f"niveau-{level}", text="x", birth=Birth(role="reviewer", owner=owner)))
        if level < 6:
            relief.agent.finish(relief.sessions.get(f"niveau-{level}").runs[-1].id)
            relief.sessions.sweep()
        owner = relief.assignments.get(f"niveau-{level}").assignment.key
    assert refused_with(lambda: relief.cards.relieve(c, "x")) == (Kind.REFUSED, "WORKING")
    assert born(relief) == 1
