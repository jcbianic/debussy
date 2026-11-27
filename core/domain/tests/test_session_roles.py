"""A tell addressed by owner and role: the session an owner holds in a role, started by the tell that finds none (ADR 0013, D4 amended).
Through `Sessions`, on a FakeAgent and an in-memory ledger."""

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

OWNER, ROLE = "ticket:12", "reviewer"


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def tell(w, text="", *, name="", start=None, owner=OWNER, role=ROLE, caller=DIRECTOR):
    return w.sessions.tell(Tell(name=name, text=text, owner=owner, role=role, start=start), caller)


def test_the_address_starts_the_session_with_its_instructions_before_the_text(world):
    t = tell(world, "où en es-tu ?", name="review-12", start=Start(cwd="/w", instructions="Tu relis."))
    assert (t.outcome, t.name) == ("started", "review-12")
    assert world.agent.launches[0][0].prompt == "Tu relis.\n\n---\n\noù en es-tu ?"
    s = world.sessions.get("review-12").session
    assert (s.owner, s.role, s.cwd) == (OWNER, ROLE, "/w")
    assert world.sessions.held(OWNER, ROLE).id == t.session


def test_the_instructions_alone_start_a_session(world):
    tell(world, "", start=Start(cwd="/w", instructions="Tu relis."))
    assert world.agent.launches[0][0].prompt == "Tu relis."


def test_the_view_shows_the_instructions_apart_from_the_text_and_the_body_is_what_the_agent_read(world):
    tell(world, "où en es-tu ?", name="review-12", start=Start(cwd="/w", instructions="Tu relis.\n\n---\n\nEt tu dis."))
    [m] = world.sessions.get("review-12").messages
    assert m.body == world.agent.launches[0][0].prompt  # unchanged: one body, the instructions, the separator, the text
    assert (m.preamble, m.text) == ("Tu relis.\n\n---\n\nEt tu dis.", "où en es-tu ?")  # a `---` in the instructions cuts nothing
    tell(world, "deux", name="review-12")
    assert [(m.preamble, m.text) for m in world.sessions.get("review-12").messages[1:]] == [("", "deux")]


def test_the_instructions_alone_are_the_text_with_no_preamble(world):
    tell(world, "", name="review-12", start=Start(cwd="/w", instructions="Tu relis."))
    [m] = world.sessions.get("review-12").messages
    assert (m.preamble, m.text) == ("Tu relis.", "")  # the brief is always the preamble (199-3): no text, no bubble


def test_a_second_tell_goes_to_the_holder_and_its_start_options_are_ignored(world):
    first = tell(world, "un", name="review-12", start=Start(cwd="/w", instructions="Tu relis."))
    second = tell(world, "deux", name="autre", start=Start(cwd="/ailleurs", model="opus", instructions="Autre."))
    assert (second.outcome, second.session, second.name) == ("queued", first.session, "review-12")
    d = world.sessions.get("review-12")
    assert d.session.cwd == "/w" and [m.body for m in d.messages] == ["Tu relis.\n\n---\n\nun", "deux"]


def test_a_tell_without_start_reaches_the_holder_and_without_one_is_not_found(world):
    assert kind_of(lambda: tell(world, "x")) == (Kind.NOT_FOUND, "UNKNOWN") and not world.agent.launches
    first = tell(world, "un", start=Start(cwd="/w"))
    assert tell(world, "deux").session == first.session


def test_an_archived_holder_is_woken_not_replaced(world):
    first = tell(world, "un", start=Start(cwd="/w"))
    world.agent.finish(first.run)
    world.sessions.sweep()
    world.sessions.archive(first.session)
    again = tell(world, "deux", start=Start(cwd="/w"))
    assert (again.outcome, again.session) == ("resumed", first.session)
    assert world.sessions.list(owner=OWNER, archived=None).total == 1


def test_the_holder_not_archived_comes_first_then_the_newest(world):
    old = tell(world, "un", name="old", start=Start(cwd="/w"))
    world.sessions.archive(old.session)
    assert world.sessions.held(OWNER, ROLE).name == "old"  # only an archived one
    world.sessions.tell(Tell(name="new", text="x", start=Start(owner=OWNER, role=ROLE)))
    world.sessions.tell(Tell(name="newer", text="x", start=Start(owner=OWNER, role=ROLE)))
    assert world.sessions.held(OWNER, ROLE).name == "newer"
    world.sessions.archive("newer")
    assert world.sessions.held(OWNER, ROLE).name == "new"
    assert world.sessions.held(OWNER, "other") is None and world.sessions.held("ticket:13", ROLE) is None


def test_two_tells_in_a_row_start_exactly_one_session(world):
    a, b = tell(world, "un", start=Start(cwd="/w")), tell(world, "deux", start=Start(cwd="/w"))
    assert (a.outcome, b.outcome, a.session == b.session) == ("started", "queued", True)
    assert world.sessions.list(owner=OWNER, archived=None).total == 1 and len(world.agent.launches) == 1


def test_a_taken_preferred_name_gives_another_name(world):
    world.sessions.tell(Tell(name="review-12", text="x", start=Start()))
    t = tell(world, "un", name="review-12", start=Start(cwd="/w"))
    assert t.outcome == "started" and t.name != "review-12" and t.name.startswith("session-")
    assert world.sessions.get(t.session).session.owner == OWNER
    free = tell(world, "un", name="review-13", start=Start(cwd="/w"), owner="ticket:13")
    assert free.name == "review-13"


def test_an_invalid_preferred_name_is_refused(world):
    assert kind_of(lambda: tell(world, "x", name="Not Valid", start=Start())) == (Kind.INVALID, "NAME")


def test_an_owner_without_a_role_or_a_role_without_an_owner_is_invalid(world):
    assert kind_of(lambda: tell(world, "x", role="", start=Start())) == (Kind.INVALID, "ADDRESS")
    assert kind_of(lambda: tell(world, "x", owner="", start=Start())) == (Kind.INVALID, "ADDRESS")
    assert world.sessions.held("", ROLE) is None and not world.agent.launches


def test_start_options_that_contradict_the_address_are_invalid(world):
    assert kind_of(lambda: tell(world, "x", start=Start(owner="ticket:13"))) == (Kind.INVALID, "ADDRESS")
    assert kind_of(lambda: tell(world, "x", start=Start(role="other"))) == (Kind.INVALID, "ADDRESS")
    t = tell(world, "x", start=Start(owner=OWNER, role=ROLE))  # agreeing is fine
    assert world.sessions.get(t.session).session.role == ROLE


def test_an_owner_session_is_resolved_by_name(world):
    boss = world.sessions.tell(Tell(name="boss", text="x", start=Start()))
    t = tell(world, "x", owner="session:boss", start=Start(cwd="/w"))
    assert world.sessions.get(t.session).session.owner == boss.session
    assert world.sessions.held("session:boss", ROLE).id == t.session
    assert kind_of(lambda: tell(world, "x", owner="session:ghost", start=Start())) == (Kind.NOT_FOUND, "OWNER")


def test_a_name_of_hex_digits_that_is_a_unique_uuid_prefix_can_be_created(world):
    first = world.sessions.tell(Tell(name="first", text="x", start=Start()))
    prefix = first.session[:6]
    t = world.sessions.tell(Tell(name=prefix, text="y", start=Start()))
    assert (t.outcome, t.name) == ("started", prefix) and t.session != first.session
    assert world.sessions.tell(Tell(name=first.session[:8], text="z")).session == first.session  # a tell by prefix still finds it
