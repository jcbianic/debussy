"""Who a job is for, as a person reads it (ADR 0052, card 88 T5): the owner's name and the places to show (an agent, its card, its board),
read once when the job is deposited and kept on it. The queue names no brick: `named_for` is a callback `build.py` hands over."""

import json

from conftest import write_agent
from debussy.agent import AssignmentTell, Birth
from debussy.build import queue_named
from debussy.kernel.caller import DIRECTOR, Caller, director, key
from debussy.queue import Named, Queue
from debussy.session import Start, Tell


def queue(world, named=None):
    world.executor.stay = True
    return (
        Queue(world.ledger, world.executor, clock=world.clock, named_for=named)
        if named
        else Queue(world.ledger, world.executor, clock=world.clock)
    )


A = Caller("session", "a")


def test_the_name_and_places_of_the_owner_are_read_at_the_deposit_and_kept_on_the_job(world):
    names = {"a": Named("Ravel", (("agent:ravel", "Ravel"), ("card:3", "carte #3")))}
    q = queue(world, lambda owner: names.get(owner, Named(owner)))
    job = q.submit(["x"], "/w", A)
    assert job.owner_name == "Ravel"
    assert [(p.key, p.name) for p in job.owner_where] == [("agent:ravel", "Ravel"), ("card:3", "carte #3")]
    names["a"] = Named("Satie")  # the agent is renamed: the job keeps what it was deposited with
    assert q.get(job.id).owner_name == "Ravel"
    assert [p.key for p in q.list()[0].owner_where] == ["agent:ravel", "card:3"]


def test_without_a_callback_the_job_shows_the_raw_key_and_no_place(world):
    job = queue(world).submit(["x"], "/w", A)
    assert (job.owner_name, job.owner_where) == ("a", [])


def test_a_job_from_before_the_migration_shows_its_key_never_an_empty_name(world):
    q = queue(world)
    job = q.submit(["x"], "/w", A)
    world.ledger.db.execute("UPDATE jobs SET owner_name = '', owner_where = '[]' WHERE id = ?", (job.id,))
    assert (q.get(job.id).owner_name, q.get(job.id).owner_where) == ("a", [])


def test_the_composition_root_names_the_director_a_party_that_is_no_session_and_a_session_that_does_not_exist(world):
    named = queue_named(world.sessions, world.assignments, world.cards)
    assert named("director") == Named("Directeur")
    assert named("engine:sweep") == Named("engine:sweep")
    assert named("external") == Named("external")
    assert named("nobody") == Named("nobody")


def test_a_session_of_a_board_is_named_with_its_card_and_its_board(world):
    world.add_board("alpha", "todo", "shipped")
    steward = world.sessions.tell(Tell(name="steward", text="x", start=Start(owner="board:alpha", cwd="/w"))).session
    named = queue_named(world.sessions, world.assignments, world.cards)(steward)
    assert named.name == world.sessions.names([steward])[steward]
    assert [k for k, _ in named.where] == ["board:alpha"]


def test_a_session_of_no_board_shows_its_name_alone(world):
    free = world.sessions.tell(Tell(name="free", text="x", start=Start(cwd="/w"))).session
    named = queue_named(world.sessions, world.assignments, world.cards)(free)
    assert (named.name, named.where) == (world.sessions.names([free])[free], ())


def test_a_session_played_by_an_agent_is_named_by_the_agent_first(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    write_agent(folder, "lead", persona='name = "Ravel"\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7")), DIRECTOR)
    session = world.sessions.get("lead-7").session
    named = queue_named(world.sessions, world.assignments, world.cards)(session.id)
    assert named.where[0] == ("agent:lead", "Ravel")
    assert json.loads(json.dumps(named.where)) == [list(w) for w in named.where]


def test_the_job_of_a_named_director_is_the_directors_as_well(world):
    named = queue_named(world.sessions, world.assignments, world.cards)
    assert named(key(director("alice"))) == Named("Directeur")
