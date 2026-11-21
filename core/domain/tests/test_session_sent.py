"""`Sessions.sent`: what some sessions told, each with the session it went to, read from the ledger alone."""

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.session import Start, Tell


def say(w, name, text, caller=DIRECTOR, **start):
    return w.sessions.tell(Tell(name=name, text=text, start=Start(**start) if start else None), caller)


def test_the_messages_these_sessions_sent_come_with_their_recipient_and_no_other(world):
    a = say(world, "a", "go", cwd="/w")
    b = say(world, "b", "go", cwd="/w")
    c = say(world, "c", "go", cwd="/w")
    say(world, "b", "salut b", Caller("session", a.session))
    say(world, "c", "salut c", Caller("session", b.session))
    say(world, "a", "du Directeur")
    got = world.sessions.sent([a.session])
    assert [(m.sender, m.to, m.to_name, m.text) for m in got] == [(a.session, b.session, "b", "salut b")]
    assert c.session not in {m.to for m in got}


def test_with_no_session_nothing_was_sent(world):
    a = say(world, "a", "go", cwd="/w")
    say(world, "a", "encore", Caller("session", a.session))
    assert world.sessions.sent([]) == []
