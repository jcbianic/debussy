"""`Sessions.tree` through the interface: the family of a session, read from the ledger, never written."""

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.session import Start, Tell


def say(w, name, text, caller=DIRECTOR, fresh=False, **start):
    """`caller` tells `name` (a new session when `start` is given); returns what `tell` answered."""
    return w.sessions.tell(Tell(name=name, text=text, start=Start(**start) if start else None, fresh=fresh), caller)


def session_of(told) -> Caller:
    return Caller("session", session=told.session)


def family(w):
    """card (director) -> impl-a, impl-b ; impl-a -> rev. A brief down to each, impl-a answers its mother, impl-b tells its
    sister impl-a, the director tells rev, and impl-b has a message that nobody has read yet."""
    card = say(w, "card", "orchestre", cwd="/w", role="orchestrator", title="Orchestre")
    c = session_of(card)
    impl_a = say(w, "impl-a", "tranche A", c, cwd="/w", role="implementer", title="Tranche A")
    impl_b = say(w, "impl-b", "tranche B", c, cwd="/w", role="implementer", title="Tranche B")
    rev = say(w, "rev", "relis A", session_of(impl_a), cwd="/w", role="reviewer")
    say(w, "card", "A est prête", session_of(impl_a))  # queued: card's run is live
    say(w, "impl-a", "une soeur parle", session_of(impl_b))
    say(w, "rev", "du Directeur")
    return card, impl_a, impl_b, rev


def test_a_mother_with_two_sub_sessions_and_a_grandchild_in_depth_first_order(world):
    card, impl_a, *_ = family(world)
    t = world.sessions.tree("card")
    assert t.root == card.session == t.focus and not t.partial
    assert [(s.name, s.depth) for s in t.sessions] == [("card", 0), ("impl-a", 1), ("rev", 2), ("impl-b", 1)]
    by = {s.name: s for s in t.sessions}
    assert (by["card"].owner, by["card"].owner_name) == ("director", "director")
    assert (by["impl-a"].owner, by["impl-a"].owner_name) == (card.session, "card")
    assert (by["rev"].owner, by["rev"].owner_name) == (impl_a.session, "impl-a")
    assert (by["impl-b"].title, by["impl-b"].role) == ("Tranche B", "implementer") and by["rev"].title == ""
    assert [r.n for r in by["impl-a"].runs] == [1] and by["impl-a"].runs[0].status == "starting"


def test_tree_on_a_grandchild_returns_the_whole_tree_with_the_focus_on_it(world):
    card, _, _, rev = family(world)
    t = world.sessions.tree("rev")
    assert t.root == card.session and t.focus == rev.session
    assert [s.name for s in t.sessions] == ["card", "impl-a", "rev", "impl-b"]
    assert world.sessions.tree(rev.session).focus == rev.session  # by id as by name


def test_every_message_told_to_the_tree_is_there_word_for_word_with_its_sender_and_runs(world):
    card, impl_a, *_ = family(world)
    t = world.sessions.tree("card")
    said = {m.body: m for m in t.messages}
    assert list(said) == ["orchestre", "tranche A", "tranche B", "relis A", "A est prête", "une soeur parle", "du Directeur"]  # in order
    down = said["tranche A"]
    assert (down.sender, down.sender_name, down.sender_run, down.session, down.run) == (card.session, "card", 1, impl_a.session, 1)
    assert said["orchestre"].sender == "director" and said["orchestre"].sender_run is None and said["orchestre"].run == 1
    up = said["A est prête"]
    assert (up.sender_name, up.sender_run, up.session, up.run, up.state) == ("impl-a", 1, card.session, None, "pending")
    sister = said["une soeur parle"]
    assert (sister.sender_name, sister.sender_run, sister.session) == ("impl-b", 1, impl_a.session) and sister.state == "pending"
    assert said["du Directeur"].sender == "director" and said["du Directeur"].state == "pending"
    assert said["relis A"].delivered_at is not None and up.delivered_at is None


def test_a_message_is_attributed_to_the_run_live_when_it_was_said(world):
    card = say(world, "card", "un", cwd="/w")
    world.agent.finish(card.run, result="fini")
    world.sessions.sweep()
    again = say(world, "card", "deux")  # run 2
    kid = say(world, "kid", "brief", session_of(again), cwd="/w")
    assert again.n == 2 and kid.name == "kid"
    t = world.sessions.tree("kid")
    brief = next(m for m in t.messages if m.body == "brief")
    assert (brief.sender_run, brief.run) == (2, 1)
    assert [r.n for r in t.sessions[0].runs] == [1, 2] and t.sessions[0].runs[0].result == "fini"


def test_a_session_outside_the_tree_speaks_into_it_without_joining_it(world):
    outsider = say(world, "elsewhere", "x", cwd="/w")
    say(world, "card", "go", cwd="/w")
    say(world, "card", "coucou", session_of(outsider))
    t = world.sessions.tree("card")
    assert [s.name for s in t.sessions] == ["card"]
    m = t.messages[-1]
    assert (m.sender, m.sender_name, m.sender_run) == (outsider.session, "elsewhere", None)
    assert "elsewhere" not in [s.name for s in world.sessions.tree("card").sessions]


def test_a_reused_name_does_not_confuse_the_owner(world):
    first = say(world, "mother", "un", cwd="/w")
    say(world, "kid", "brief", session_of(first), cwd="/w")
    world.sessions.stop("mother", reason="fini")  # closed: the name is free again
    second = say(world, "mother", "deux", fresh=True, cwd="/w")
    assert second.session != first.session
    say(world, "kid2", "autre brief", session_of(second), cwd="/w")
    t = world.sessions.tree("kid")
    assert t.root == first.session and [s.name for s in t.sessions] == ["mother", "kid"] and t.sessions[1].owner == first.session
    t2 = world.sessions.tree("kid2")
    assert t2.root == second.session and [s.name for s in t2.sessions] == ["mother", "kid2"]
    assert {s.id for s in t.sessions}.isdisjoint({second.session})
    assert world.sessions.tree("mother").root == second.session  # the name is the live one's


def test_a_closed_sub_session_stays_in_the_tree(world):
    card = say(world, "card", "go", cwd="/w")
    say(world, "kid", "brief", session_of(card), cwd="/w")
    world.sessions.stop("kid", reason="fini")
    kid = world.sessions.tree("card").sessions[1]
    assert kid.closed and kid.status == "stopped"


def test_the_existing_views_still_show_names(world):
    card = say(world, "card", "go", cwd="/w")
    say(world, "kid", "brief", session_of(card), cwd="/w", title="T", role="r")
    d = world.sessions.get("kid")
    assert d.session.owner == "card" and d.messages[0].sender == "card" and d.runs[0].requested_by == "card"
    assert (d.session.title, d.session.role) == ("T", "r")
    assert [s.owner for s in world.sessions.list().sessions if s.name == "kid"] == ["card"]


def test_tree_is_a_read_that_never_writes(world):
    family(world)
    before = [tuple(r) for r in world.store.db.execute("SELECT * FROM events")]
    marks = world.store.db.total_changes
    world.sessions.tree("rev")
    assert world.store.db.total_changes == marks and [tuple(r) for r in world.store.db.execute("SELECT * FROM events")] == before


def test_a_tree_of_one_is_a_tree(world):
    say(world, "solo", "x", cwd="/w")
    t = world.sessions.tree("solo")
    assert [s.name for s in t.sessions] == ["solo"] and t.root == t.focus and len(t.messages) == 1


def test_tree_of_a_session_that_does_not_exist_is_not_found(world):
    import pytest

    from debussy.kernel.errors import DomainError, Kind

    with pytest.raises(DomainError) as e:
        world.sessions.tree("ghost")
    assert e.value.kind == Kind.NOT_FOUND


def test_a_bound_cuts_the_tree_and_says_so(world, monkeypatch):
    from debussy.session import tree as pure

    monkeypatch.setattr(pure, "MAX_SESSIONS", 2)
    card = say(world, "card", "go", cwd="/w")
    for i in range(3):
        say(world, f"kid-{i}", "b", session_of(card), cwd="/w")
    t = world.sessions.tree("card")
    assert t.partial and [s.name for s in t.sessions] == ["card", "kid-0"]
    assert {m.session for m in t.messages} <= {s.id for s in t.sessions}
