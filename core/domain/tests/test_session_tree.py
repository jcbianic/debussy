"""`Sessions.tree` through the interface: the family of a session, read from the ledger, never written."""

import pytest

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell


def say(w, name, text, caller=DIRECTOR, **start):
    """`caller` tells `name` (a new session when `start` is given); returns what `tell` answered."""
    return w.sessions.tell(Tell(name=name, text=text, start=Start(**start) if start else None), caller)


def session_of(told) -> Caller:
    return Caller("session", told.session)


def family(w):
    """lead (director) -> impl-a, impl-b ; impl-a -> rev. A brief down to each, impl-a answers its mother, impl-b tells its
    sister impl-a, the director tells rev, and impl-b has a message that nobody has read yet."""
    lead = say(w, "lead", "pilote", cwd="/w", role="dispatcher", title="Pilote")
    c = session_of(lead)
    impl_a = say(w, "impl-a", "partie A", c, cwd="/w", role="writer", title="Partie A")
    impl_b = say(w, "impl-b", "partie B", c, cwd="/w", role="writer", title="Partie B")
    rev = say(w, "rev", "relis A", session_of(impl_a), cwd="/w", role="checker")
    say(w, "lead", "A est prête", session_of(impl_a))  # queued: lead's run is live
    say(w, "impl-a", "une soeur parle", session_of(impl_b))
    say(w, "rev", "du Directeur")
    return lead, impl_a, impl_b, rev


def test_a_mother_with_two_sub_sessions_and_a_grandchild_in_depth_first_order(world):
    lead, impl_a, *_ = family(world)
    t = world.sessions.tree("lead")
    assert t.root == lead.session == t.focus and not t.partial
    assert [(s.name, s.depth) for s in t.sessions] == [("lead", 0), ("impl-a", 1), ("rev", 2), ("impl-b", 1)]
    by = {s.name: s for s in t.sessions}
    assert (by["lead"].owner, by["lead"].owner_name) == ("director", "director")
    assert (by["impl-a"].owner, by["impl-a"].owner_name) == (lead.session, "lead")
    assert (by["rev"].owner, by["rev"].owner_name) == (impl_a.session, "impl-a")
    assert (by["impl-b"].title, by["impl-b"].role) == ("Partie B", "writer") and by["rev"].title == ""
    assert [r.n for r in by["impl-a"].runs] == [1] and by["impl-a"].runs[0].status == "starting"


def test_tree_on_a_grandchild_returns_the_whole_tree_with_the_focus_on_it(world):
    lead, _, _, rev = family(world)
    t = world.sessions.tree("rev")
    assert t.root == lead.session and t.focus == rev.session
    assert [s.name for s in t.sessions] == ["lead", "impl-a", "rev", "impl-b"]
    assert world.sessions.tree(rev.session).focus == rev.session  # by id as by name


def test_every_message_told_to_the_tree_is_there_word_for_word_with_its_sender_and_runs(world):
    lead, impl_a, *_ = family(world)
    t = world.sessions.tree("lead")
    said = {m.body: m for m in t.messages}
    assert list(said) == ["pilote", "partie A", "partie B", "relis A", "A est prête", "une soeur parle", "du Directeur"]  # in order
    down = said["partie A"]
    assert (down.sender, down.sender_name, down.sender_run, down.session, down.run) == (lead.session, "lead", 1, impl_a.session, 1)
    assert said["pilote"].sender == "director" and said["pilote"].sender_run is None and said["pilote"].run == 1
    up = said["A est prête"]
    assert (up.sender_name, up.sender_run, up.session, up.run, up.state) == ("impl-a", 1, lead.session, None, "pending")
    sister = said["une soeur parle"]
    assert (sister.sender_name, sister.sender_run, sister.session) == ("impl-b", 1, impl_a.session) and sister.state == "pending"
    assert said["du Directeur"].sender == "director" and said["du Directeur"].state == "pending"
    assert said["relis A"].delivered_at is not None and up.delivered_at is None


def test_a_message_is_attributed_to_the_run_live_when_it_was_said(world):
    lead = say(world, "lead", "un", cwd="/w")
    world.agent.finish(lead.run, result="fini")
    world.sessions.sweep()
    again = say(world, "lead", "deux")  # run 2
    kid = say(world, "kid", "brief", session_of(again), cwd="/w")
    assert again.n == 2 and kid.name == "kid"
    t = world.sessions.tree("kid")
    brief = next(m for m in t.messages if m.body == "brief")
    assert (brief.sender_run, brief.run) == (2, 1)
    assert [r.n for r in t.sessions[0].runs] == [1, 2] and t.sessions[0].runs[0].result == "fini"


def test_a_session_outside_the_tree_speaks_into_it_without_joining_it(world):
    outsider = say(world, "elsewhere", "x", cwd="/w")
    say(world, "lead", "go", cwd="/w")
    say(world, "lead", "coucou", session_of(outsider))
    t = world.sessions.tree("lead")
    assert [s.name for s in t.sessions] == ["lead"]
    m = t.messages[-1]
    assert (m.sender, m.sender_name, m.sender_run) == (outsider.session, "elsewhere", None)
    assert "elsewhere" not in [s.name for s in world.sessions.tree("lead").sessions]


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


def test_the_tree_counts_its_sessions_runs_cost_and_those_running(world):
    family(world)
    c = world.sessions.tree("lead").counts
    assert (c.sessions, c.runs, c.running) == (4, 4, 4) and c.cost_usd == 0.0


def test_a_tree_of_one_counts_itself(world):
    say(world, "solo", "x", cwd="/w")
    c = world.sessions.tree("solo").counts
    assert (c.sessions, c.runs, c.running, c.cost_usd) == (1, 1, 1, 0.0)


def test_an_archived_sub_session_stays_in_the_tree(world):
    lead = say(world, "lead", "go", cwd="/w")
    say(world, "kid", "brief", session_of(lead), cwd="/w")
    world.sessions.archive("kid")
    kid = world.sessions.tree("lead").sessions[1]
    assert kid.archived and kid.status == "starting"


def test_the_existing_views_show_names(world):
    lead = say(world, "lead", "go", cwd="/w")
    say(world, "kid", "brief", session_of(lead), cwd="/w", title="T", role="r")
    d = world.sessions.get("kid")
    s, m = d.session, d.messages[0]
    assert (s.owner, s.owner_name, s.requester, s.requester_name) == (lead.session, "lead", lead.session, "lead")
    assert (m.sender, m.sender_name) == (lead.session, "lead")  # the same key and the same name as the tree's
    assert (s.title, s.role) == ("T", "r")
    assert [x.owner_name for x in world.sessions.list().sessions if x.name == "kid"] == ["lead"]
    [told] = [x for x in world.sessions.tree("kid").messages if x.session == s.id]
    assert (told.sender, told.sender_name) == (m.sender, m.sender_name)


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
    lead = say(world, "lead", "go", cwd="/w")
    for i in range(3):
        say(world, f"kid-{i}", "b", session_of(lead), cwd="/w")
    t = world.sessions.tree("lead")
    assert t.partial and [s.name for s in t.sessions] == ["lead", "kid-0"]
    assert {m.session for m in t.messages} <= {s.id for s in t.sessions}


# ---- annotate


def test_annotate_changes_the_title_only_and_logs_it(world):
    import pytest

    from debussy.kernel.errors import DomainError

    say(world, "alpha", "x", cwd="/w", role="muse", title="avant")
    runs_before = world.sessions.get("alpha").runs
    v = world.sessions.annotate("alpha", "  après  ")
    assert (v.title, v.role, v.name) == ("après", "muse", "alpha")
    d = world.sessions.get("alpha")
    assert d.session.title == "après" and d.runs == runs_before and len(d.messages) == 1
    assert len(world.agent.launches) == 1  # nothing was woken
    [e] = [e for e in world.sessions.trail(v.id) if e.verb == "annotate"]
    assert (e.detail, e.actor, e.outcome) == ("après", "director", "ok")
    assert world.sessions.annotate("alpha", "").title == ""  # empty clears it
    with pytest.raises(DomainError):
        world.sessions.annotate("ghost", "x")


def test_the_title_limit_served_is_the_one_annotate_holds(world):
    import pytest

    from debussy.kernel.errors import DomainError, Kind
    from debussy.session import SessionLimits

    most = SessionLimits().title
    say(world, "alpha", "x", cwd="/w")
    assert world.sessions.annotate("alpha", "t" * most).title == "t" * most
    with pytest.raises(DomainError) as e:
        world.sessions.annotate("alpha", "t" * (most + 1))
    assert e.value.kind == Kind.INVALID and e.value.code == "TITLE" and str(most) in str(e.value)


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
    assert [e.outcome for e in reversed(world.sessions.trail(kid.session)) if e.verb == "annotate"] == [
        "ok",
        "ok",
        "ok",
        "refused",
        "refused",
    ]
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


def test_a_session_owned_by_something_of_another_brick_is_a_root_and_its_owner_is_its_key(world):
    boss = say(world, "boss", "go", cwd="/w", owner="ticket:12")
    say(world, "kid", "brief", cwd="/w", owner="session:boss")
    t = world.sessions.tree("kid")
    assert t.root == boss.session and [s.name for s in t.sessions] == ["boss", "kid"]
    assert (t.sessions[0].owner, t.sessions[0].owner_name) == ("ticket:12", "ticket:12")
    assert t.sessions[1].owner == boss.session and t.sessions[1].owner_name == "boss"


def test_the_brick_makes_the_links_one_per_sub_session_in_the_trees_order(world):
    lead, impl_a, impl_b, rev = family(world)
    world.agent.finish(impl_a.run, result="A est faite")
    world.sessions.sweep()
    t = world.sessions.tree("lead")
    by = {m.body: m for m in t.messages}
    assert [(k.owner, k.session) for k in t.links] == [
        (lead.session, impl_a.session),
        (impl_a.session, rev.session),
        (lead.session, impl_b.session),
    ]
    ended = next(m for m in t.messages if m.body.startswith("La sous-session impl-a a fini"))
    first = t.links[0]  # a brief down, an answer up (pending), the result of impl-a's run, then its end told up, in order of time
    assert [(x.message, x.run) for x in first.steps] == [
        (by["partie A"].id, None),
        (by["A est prête"].id, None),
        (None, 1),
        (ended.id, None),
    ]
    assert (first.down, first.up, first.results) == (1, 2, 1)
    assert [k.owner_name for k in t.links] == ["lead", "impl-a", "lead"]  # a party: its key, and its name for a person
    assert [s.link for s in t.sessions] == [None, 0, 1, 2]
    assert [(m.body, m.link) for m in t.messages] == [
        ("pilote", None),  # the Director: outside any link
        ("partie A", 0),
        ("partie B", 2),
        ("relis A", 1),
        ("A est prête", 0),
        ("une soeur parle", None),  # a sister: outside any link
        ("du Directeur", None),
        (ended.body, 0),  # impl-a's end, told to lead by the pass: in their link
    ]


def test_a_session_that_tells_itself_makes_no_link(world):
    lead = say(world, "lead", "go", cwd="/w")
    say(world, "lead", "note pour plus tard", session_of(lead))
    t = world.sessions.tree("lead")
    assert t.links == [] and [m.link for m in t.messages] == [None, None]


def test_each_node_says_what_it_cost_alone_and_with_everything_below_it(world):
    lead = say(world, "lead", "x", cwd="/w")
    a = say(world, "a", "x", session_of(lead), cwd="/w")
    b = say(world, "b", "x", session_of(lead), cwd="/w")
    leaf = say(world, "leaf", "x", session_of(a), cwd="/w")
    for told, cost in ((lead, 1.0), (a, 0.25), (b, 2.0), (leaf, 0.5)):
        world.agent.finish(told.run, cost=cost)
    world.sessions.sweep()
    t = world.sessions.tree("leaf")
    own = {s.name: (s.cost_usd, s.tree_cost_usd) for s in t.sessions}
    assert own == {"lead": (1.0, 3.75), "a": (0.25, 0.75), "leaf": (0.5, 0.5), "b": (2.0, 2.0)}
    assert t.sessions[0].tree_cost_usd == t.counts.cost_usd  # the root's subtree is the whole tree


def test_a_root_drawn_under_another_session_joins_its_tree_with_a_link_and_its_cost(world):
    boss = say(world, "boss", "go", cwd="/w")
    guest = say(world, "guest", "brief", session_of(boss), cwd="/w", owner="ticket:12")  # owned by something of another brick
    say(world, "boss", "ton rapport ?", session_of(guest))  # the guest answers up, as a sender
    world.agent.finish(guest.run, result="rapport", cost=0.5)
    world.agent.finish(boss.run, cost=1.0)
    world.sessions.sweep()
    t = world.sessions.tree("boss", under={guest.session: boss.session})
    assert [(s.name, s.depth) for s in t.sessions] == [("boss", 0), ("guest", 1)]
    assert t.sessions[1].owner == "ticket:12"  # the true owner is kept
    assert [(k.owner, k.session) for k in t.links] == [(boss.session, guest.session)] and t.sessions[1].link == 0
    assert t.links[0].results == 1 and t.links[0].down == 1
    assert t.sessions[0].tree_cost_usd == 1.5 == t.counts.cost_usd


def test_a_root_not_owned_by_a_session_is_found_below_its_parent_only_when_asked(world):
    boss = say(world, "boss", "go", cwd="/w")
    guest = say(world, "guest", "brief", cwd="/w", owner="ticket:12")
    assert [s.name for s in world.sessions.tree("boss").sessions] == ["boss"]
    t = world.sessions.tree("boss", under={guest.session: boss.session})
    assert [(s.name, s.depth, s.link) for s in t.sessions] == [("boss", 0, None), ("guest", 1, 0)]


def test_a_graft_whose_parent_is_outside_the_tree_is_ignored(world):
    say(world, "boss", "go", cwd="/w")
    guest = say(world, "guest", "brief", cwd="/w", owner="ticket:12")
    other = say(world, "other", "x", cwd="/w", owner="ticket:13")
    t = world.sessions.tree("boss", under={guest.session: other.session})
    assert [s.name for s in t.sessions] == ["boss"] and t.links == []


def test_a_session_that_serves_a_brick_above_creates_no_free_session_and_nor_does_its_descendant(world):
    boss = say(world, "boss", "go", cwd="/w", owner="ticket:12")
    kid = say(world, "kid", "brief", cwd="/w", owner="session:boss")  # given by the Director
    for caller in (session_of(boss), session_of(kid)):
        with pytest.raises(DomainError) as e:
            say(world, "free", "x", caller, cwd="/w")
        assert (e.value.kind, e.value.code) == (Kind.REFUSED, "FREE_SESSION")
    assert [s.name for s in world.sessions.tree("boss").sessions] == ["boss", "kid"]  # nothing was created
    assert any(e.verb == "tell" and e.outcome == "refused" for e in world.sessions.trail("boss"))


def test_the_director_an_external_session_and_their_sub_sessions_create_freely(world):
    lead = say(world, "lead", "go", cwd="/w")
    ext = say(world, "ext", "go", cwd="/w", owner="external")
    kid = say(world, "kid", "x", session_of(lead), cwd="/w")
    say(world, "other", "x", session_of(ext), cwd="/w")
    say(world, "great", "x", session_of(kid), cwd="/w")


def test_a_session_that_serves_a_brick_above_still_addresses_by_owner_and_role(world):
    boss = say(world, "boss", "go", cwd="/w", owner="ticket:12")
    told = world.sessions.tell(Tell(role="helper", owner="ticket:12", text="x", start=Start(cwd="/w")), session_of(boss))
    assert told.outcome == "started"


def test_the_trees_of_many_sessions_are_each_what_tree_tells_without_its_messages_in_the_reads_of_one(world):
    lead, *_ = family(world)
    other = say(world, "solo", "seul", cwd="/w")
    keys = [lead.session, other.session]
    got = world.sessions.trees(keys)
    assert {k: v.sessions for k, v in got.items()} == {k: world.sessions.tree(k).sessions for k in keys}  # the sessions, with their runs
    assert all(v.messages == [] for v in got.values())
    assert world.sessions.trees(["absent"]) == {}
    seen: list[str] = []
    world.ledger.db.set_trace_callback(seen.append)
    world.sessions.trees(keys[:1])
    one = len(seen)
    seen.clear()
    world.sessions.trees(keys)
    world.ledger.db.set_trace_callback(None)
    assert len(seen) == one
