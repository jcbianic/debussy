"""`Sessions.tree` through the interface: the family of a session, read from the ledger, never written."""

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.session import Start, Tell


def say(w, name, text, caller=DIRECTOR, **start):
    """`caller` tells `name` (a new session when `start` is given); returns what `tell` answered."""
    return w.sessions.tell(Tell(name=name, text=text, start=Start(**start) if start else None), caller)


def session_of(told) -> Caller:
    return Caller("session", told.session)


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
    world.sessions.archive("mother")  # the name is free again
    second = say(world, "mother", "deux", cwd="/w")
    assert second.session != first.session
    say(world, "kid2", "autre brief", session_of(second), cwd="/w")
    t = world.sessions.tree("kid")
    assert t.root == first.session and [s.name for s in t.sessions] == ["mother", "kid"] and t.sessions[1].owner == first.session
    t2 = world.sessions.tree("kid2")
    assert t2.root == second.session and [s.name for s in t2.sessions] == ["mother", "kid2"]
    assert {s.id for s in t.sessions}.isdisjoint({second.session})
    assert world.sessions.tree("mother").root == second.session  # the name is the live one's


def test_an_archived_sub_session_stays_in_the_tree(world):
    card = say(world, "card", "go", cwd="/w")
    say(world, "kid", "brief", session_of(card), cwd="/w")
    world.sessions.archive("kid")
    kid = world.sessions.tree("card").sessions[1]
    assert kid.archived and kid.status == "starting"


def test_the_existing_views_show_names(world):
    card = say(world, "card", "go", cwd="/w")
    say(world, "kid", "brief", session_of(card), cwd="/w", title="T", role="r")
    d = world.sessions.get("kid")
    assert d.session.owner == "session:card" and d.messages[0].sender == "card" and d.session.requester == "session:card"
    assert (d.session.title, d.session.role) == ("T", "r")
    assert [s.owner for s in world.sessions.list().sessions if s.name == "kid"] == ["session:card"]


def test_tree_is_a_read_that_never_writes(world):
    family(world)
    before = [tuple(r) for r in world.store._db.execute("SELECT * FROM events")]
    marks = world.store._db.total_changes
    world.sessions.tree("rev")
    assert world.store._db.total_changes == marks and [tuple(r) for r in world.store._db.execute("SELECT * FROM events")] == before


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


# ---- annotate


def test_annotate_changes_the_title_only_and_logs_it(world):
    import pytest

    from debussy.kernel.errors import DomainError

    say(world, "alpha", "x", cwd="/w", role="po", title="avant")
    runs_before = world.sessions.get("alpha").runs
    v = world.sessions.annotate("alpha", "  après  ")
    assert (v.title, v.role, v.name) == ("après", "po", "alpha")
    d = world.sessions.get("alpha")
    assert d.session.title == "après" and d.runs == runs_before and len(d.messages) == 1
    assert len(world.agent.launches) == 1  # nothing was woken
    [e] = [e for e in world.store.events(v.id) if e.verb == "annotate"]
    assert (e.detail, e.actor, e.outcome) == ("après", DIRECTOR, "ok")
    assert world.sessions.annotate("alpha", "").title == ""  # empty clears it
    with pytest.raises(DomainError):
        world.sessions.annotate("ghost", "x")


def test_the_owner_and_the_session_itself_may_annotate_a_stranger_may_not(world):
    import pytest

    from debussy.kernel.caller import engine
    from debussy.kernel.errors import DomainError, Kind

    mother = say(world, "mother", "x", cwd="/w")
    kid = say(world, "kid", "x", session_of(mother), cwd="/w")
    stranger = say(world, "stranger", "x", cwd="/w")
    assert world.sessions.annotate("kid", "par la mère", session_of(mother)).title == "par la mère"
    assert world.sessions.annotate("kid", "par elle-même", session_of(kid)).title == "par elle-même"
    assert world.sessions.annotate("kid", "par le Directeur").title == "par le Directeur"
    for who in (session_of(stranger), engine("sweep")):
        with pytest.raises(DomainError) as e:
            world.sessions.annotate("kid", "intrus", who)
        assert e.value.kind == Kind.REFUSED and e.value.code == "NOT_YOURS"
    assert world.sessions.get("kid").session.title == "par le Directeur"
    assert [e.outcome for e in world.store.events(kid.session) if e.verb == "annotate"] == ["ok", "ok", "ok", "refused", "refused"]
    with pytest.raises(DomainError):  # a child does not retitle her mother
        world.sessions.annotate("mother", "x", session_of(kid))


def test_a_title_is_one_short_line(world):
    import pytest

    from debussy.kernel.errors import DomainError, Kind

    say(world, "alpha", "x", cwd="/w")
    for bad in ("deux\nlignes", "x" * 121):
        with pytest.raises(DomainError) as e:
            world.sessions.annotate("alpha", bad)
        assert e.value.kind == Kind.INVALID
    assert world.sessions.annotate("alpha", "x" * 120).title == "x" * 120


def test_an_archived_session_can_be_retitled_and_stays_asleep(world):
    say(world, "alpha", "x", cwd="/w")
    world.sessions.archive("alpha")
    launches = len(world.agent.launches)
    v = world.sessions.annotate("alpha", "rangée")
    assert v.title == "rangée" and v.archived
    assert len(world.agent.launches) == launches and world.sessions.get("alpha").session.status == "starting"
    assert world.sessions.tree("alpha").sessions[0].title == "rangée"  # the tree shows it on the next read


def test_a_session_owned_by_a_card_is_a_root_and_its_owner_is_a_word(world):
    boss = say(world, "boss", "go", cwd="/w", owner="card:12")
    say(world, "kid", "brief", session_of(boss), cwd="/w")
    t = world.sessions.tree("kid")
    assert t.root == boss.session and [s.name for s in t.sessions] == ["boss", "kid"]
    assert (t.sessions[0].owner, t.sessions[0].owner_name) == ("card:12", "card:12")
    assert t.sessions[1].owner == boss.session and t.sessions[1].owner_name == "boss"
