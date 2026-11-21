"""The Director's title of a session is his: once he gave it, nothing else retitles the session, and it follows the session that takes
over. Through `Sessions`, on a FakeAgent and an in-memory ledger."""

import pytest

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import LaunchTerms, Start, Tell

OWNER = "ticket:12"
START = Start(cwd="/w", model="sonnet", title="Départ", owner=OWNER, role="lead")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def born(w, name="alpha"):
    return w.sessions.tell(Tell(name=name, text="x", start=START))


def test_without_a_directors_title_the_session_and_its_owner_retitle_freely(world):
    a = born(world)
    me = Caller("session", a.session)
    assert world.sessions.annotate(a.session, "Un", me).title == "Un"
    assert world.sessions.annotate(a.session, "Deux", me).title == "Deux"


def test_after_the_director_titled_it_the_session_is_refused_and_he_still_may(world):
    a = born(world)
    world.sessions.annotate(a.session, "Le mien", DIRECTOR)
    launches = len(world.agent.launches)
    assert kind_of(lambda: world.sessions.annotate(a.session, "Pris", Caller("session", a.session))) == (Kind.REFUSED, "DIRECTOR_TITLE")
    assert world.sessions.get(a.session).session.title == "Le mien"
    [line, *_] = world.sessions.trail(a.session)
    assert (line.verb, line.outcome, line.detail) == ("annotate", "refused", "DIRECTOR_TITLE")
    assert world.sessions.annotate(a.session, "Encore moi", DIRECTOR).title == "Encore moi"
    assert len(world.agent.launches) == launches  # nothing was woken (criterion 8)


def test_the_owner_of_the_session_is_refused_too(world):
    boss = world.sessions.tell(Tell(name="boss", text="x", start=Start(cwd="/w")))
    kid = world.sessions.tell(Tell(name="kid", text="y", start=Start(cwd="/w", owner=f"session:{boss.session}")))
    world.sessions.annotate(kid.session, "Le mien", DIRECTOR)
    assert kind_of(lambda: world.sessions.annotate(kid.session, "Pris", Caller("session", boss.session))) == (
        Kind.REFUSED,
        "DIRECTOR_TITLE",
    )


def test_a_refused_line_does_not_lift_the_protection(world):
    a = born(world)
    world.sessions.annotate(a.session, "Le mien", DIRECTOR)
    me = Caller("session", a.session)
    kind_of(lambda: world.sessions.annotate(a.session, "Pris", me))
    assert kind_of(lambda: world.sessions.annotate(a.session, "Pris", me)) == (Kind.REFUSED, "DIRECTOR_TITLE")


def test_the_successor_of_a_renewal_stays_protected(world):
    first = world.sessions.tell(Tell(name="lead", text="un", owner=OWNER, role="lead", start=START))
    world.sessions.annotate(first.session, "Le mien", DIRECTOR)
    world.agent.usage(first.run, used=150_000, window=200_000)
    world.agent.finish(first.run)
    world.sessions.sweep()
    world.terms_of = lambda o, r: LaunchTerms(at=0.7)
    second = world.sessions.tell(Tell(name="lead", text="deux", owner=OWNER, role="lead"))
    assert second.session != first.session
    assert kind_of(lambda: world.sessions.annotate(second.session, "Pris", Caller("session", second.session))) == (
        Kind.REFUSED,
        "DIRECTOR_TITLE",
    )


def test_the_successor_of_a_relief_stays_protected_when_it_keeps_the_title(world):
    first = world.sessions.tell(Tell(name="lead", text="un", owner=OWNER, role="lead", start=START))
    world.sessions.annotate(first.session, "Le mien", DIRECTOR)
    relief = Tell(name="lead.b", text="passation", start=START.model_copy(update={"title": "Le mien"}))
    told = world.sessions.hand_over(first.session, relief, "relevée")
    assert kind_of(lambda: world.sessions.annotate(told.session, "Pris", Caller("session", told.session))) == (
        Kind.REFUSED,
        "DIRECTOR_TITLE",
    )


def test_a_successor_without_the_title_is_not_protected(world):
    first = world.sessions.tell(Tell(name="lead", text="un", owner=OWNER, role="lead", start=START))
    world.sessions.annotate(first.session, "Le mien", DIRECTOR)
    told = world.sessions.hand_over(first.session, Tell(name="lead.b", text="p", start=START), "relevée")
    me = Caller("session", told.session)
    assert world.sessions.annotate(told.session, "Libre", me).title == "Libre"
