"""What a card's relations tell (`Cards.relations`): who worked on it, with whom, and what they said, from the registry alone. Through
the interface, on an in-memory ledger; the handler is the session `card-<n>`, its delegations are born of its assignment."""

from dataclasses import replace

import pytest

from conftest import touching
from debussy.agent import AssignmentTell, Birth
from debussy.card import Decide, NewCard
from debussy.card import relations as rel
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Relations"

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


@pytest.fixture
def card(world):
    """Card 1 and its handler, `card-1`, which has one run."""
    world.define("relations", BOARD)
    world.at = "2026-11-08T10:00:00Z"
    return world.cards.create(NewCard(title="Une carte", board="relations")).id


def delegate(world, card, name, role, text="Fais-le.", brief="", owner=None):
    """A delegation `name` of agent `role`, told `text` by the handler (or by `owner`, an assignment name)."""
    boss = owner or f"card-{card}"
    mine = world.assignments.get(boss).assignment
    sender = world.sessions.get(mine.current.id).session.id if mine.current else ""
    return world.assignments.tell(
        AssignmentTell(name=name, text=text, birth=Birth(role=role, owner=mine.key, cwd="/w", brief=brief)),
        Caller("session", sender),
    )


def test_the_director_the_handler_and_the_delegations_are_parties_with_their_depths(world, card):
    first = delegate(world, card, "archi-1", "architect")
    delegate(world, card, "dev-1", "developer")
    below = world.assignments.get("archi-1").assignment.key
    delegate(world, card, "sous-archi", "architect", owner="archi-1")
    got = world.cards.relations(str(card))
    assert [(p.name, p.kind, p.depth) for p in got.parties] == [
        ("Directeur", "director", 0),
        ("card-handler · Une carte", "assignment", 0),
        ("architect · pour card-handler", "assignment", 1),
        ("developer · pour card-handler", "assignment", 1),
        ("architect · pour architect", "assignment", 2),
    ]
    assert got.card == card and got.root == got.parties[1].key and got.root_name == "card-handler · Une carte"
    assert got.parties[2].owner == got.root and got.parties[4].owner == below
    assert first.session in [r.session for r in got.parties[2].runs]


def at(world, time):
    world.at = f"2026-11-08T{time}Z"


def say(world, to, text, sender):
    """`text` told to the session `to` by the session `sender` (an id)."""
    return world.sessions.tell(Tell(name=to, text=text), Caller("session", sender))


def sub(world, parent, name, role="", text="Fais-le."):
    """A sub-session `name` of the session `parent` (an id), told `text` by it: what `session tell --create` makes."""
    return world.sessions.tell(
        Tell(name=name, text=text, start=Start(owner=f"session:{parent}", role=role, cwd="/w")), Caller("session", parent)
    )


def test_a_sub_session_of_the_handler_is_a_party_under_it_entered_in_its_order_with_its_runs_and_state(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    at(world, "10:01:00")
    archi = sub(world, me, "archi", "architect")
    at(world, "10:02:00")
    dev = sub(world, me, "dev", "developer")
    world.agent.finish(archi.run)
    world.agent.finish(dev.run)
    world.sessions.sweep()
    got = world.cards.relations(str(card))
    [root] = [p for p in got.parties if p.depth == 0 and p.kind == "assignment"]
    [a, d] = [p for p in got.parties if p.depth == 1]
    assert (a.owner, d.owner) == (root.key, root.key)
    assert (a.entered, d.entered) == (1, 2)
    assert (a.key, d.key) == (f"session:{archi.session}", f"session:{dev.session}")
    assert (len(a.runs), len(d.runs)) == (1, 1) and (a.states[-1].state, d.states[-1].state) == ("done", "done")


def test_what_the_handler_and_its_sub_session_said_is_in_the_messages_and_in_one_exchange(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    at(world, "10:01:00")
    archi = sub(world, me, "archi", "architect", text="Conçois-le.")
    at(world, "10:02:00")
    say(world, f"card-{card}", "Voici le plan.", archi.session)
    got = world.cards.relations(str(card))
    [_, down, up] = got.messages
    assert (down.text, up.text) == ("Conçois-le.", "Voici le plan.")
    [_, e] = got.exchanges
    [root, aide] = [p for p in got.parties if p.kind == "assignment"]
    assert (e.a, e.b, e.down, e.up) == (root.key, aide.key, 1, 1)


def test_a_sub_session_is_a_party_one_level_deeper_under_the_sub_session_that_created_it(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    mother = sub(world, me, "mere", "architect")
    sub(world, mother.session, "fille", "developer")
    got = world.cards.relations(str(card))
    [_, m, f] = [p for p in got.parties if p.kind == "assignment"]
    assert (m.depth, f.depth, f.owner) == (1, 2, m.key)


def test_a_delegation_s_sub_session_hangs_under_the_delegation(world, card):
    told = delegate(world, card, "archi-1", "architect")
    sub(world, told.session, "aide", "developer")
    got = world.cards.relations(str(card))
    [archi] = [p for p in got.parties if p.agent == "architect"]
    [aide] = [p for p in got.parties if p.agent == "developer"]
    assert (archi.key.startswith("assignment:"), aide.depth, aide.owner) == (True, 2, archi.key)


def test_sub_sessions_of_one_agent_under_one_parent_are_one_party_with_their_missions(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    at(world, "10:01:00")
    first = sub(world, me, "dev-1", "developer")
    sub(world, me, "dev-2", "developer")
    sub(world, me, "dev-3", "developer")
    got = world.cards.relations(str(card))
    [dev] = [p for p in got.parties if p.depth == 1]
    assert (dev.key, dev.name, dev.sessions, len(dev.missions)) == (f"session:{first.session}", "dev-1", 3, 3)


def test_a_sub_session_and_an_assignment_of_one_agent_under_one_parent_are_one_party(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    at(world, "10:01:00")
    told = delegate(world, card, "dev-1", "developer")
    at(world, "10:02:00")
    sub(world, me, "dev-2", "developer")
    got = world.cards.relations(str(card))
    [dev] = [p for p in got.parties if p.depth == 1]
    assert [m.key.split(":")[0] for m in dev.missions] == ["assignment", "session"]
    assert dev.key == world.assignments.get("dev-1").assignment.key and told.session in [r.session for r in dev.runs]


def test_a_sub_session_with_no_role_is_a_party_of_its_own(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    sub(world, me, "aide-1")
    sub(world, me, "aide-2")
    got = world.cards.relations(str(card))
    parties = [p for p in got.parties if p.depth == 1]
    assert [(p.name, p.persona) for p in parties] == [("aide-1", ""), ("aide-2", "")]


def test_a_sub_session_with_a_role_is_shown_by_its_agent_s_name(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    sub(world, me, "archi", "architect")
    got = world.cards.relations(str(card))
    [p] = [p for p in got.parties if p.depth == 1]
    assert p.persona == world.assignments.agent_names(["architect"])["architect"] and not p.has_face


def test_each_party_costs_its_own_sessions_and_the_parties_add_up_to_the_card_s_cost(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    handler = world.sessions.get(f"card-{card}").runs[-1]
    world.agent.finish(handler.id, cost=1.0)
    helper = sub(world, me, "archi", "architect")
    world.agent.finish(helper.run, cost=2.0)
    world.sessions.sweep()
    got = world.cards.relations(str(card))
    assert [p.cost_usd for p in got.parties if p.kind == "assignment"] == [1.0, 2.0]
    assert sum(p.cost_usd for p in got.parties) == world.cards.cost(str(card)).total_usd == 3.0


def test_the_handler_is_idle_while_its_sub_session_runs(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    handler = world.sessions.get(f"card-{card}").runs[-1]
    at(world, "10:01:00")
    world.agent.finish(handler.id)
    world.sessions.sweep()
    at(world, "10:02:00")
    helper = sub(world, me, "archi", "architect")
    at(world, "10:03:00")
    world.agent.finish(helper.run)
    world.sessions.sweep()
    got = world.cards.relations(str(card))
    [root, _] = [p for p in got.parties if p.kind == "assignment"]
    assert "idle" in [s.state for s in root.states]


def test_a_card_of_before_shows_its_sub_sessions_as_the_ledger_kept_them(world, card, tmp_path):
    me = world.sessions.get(f"card-{card}").session.id
    at(world, "10:01:00")
    far = sub(world, me, "farrenc-34", "architect")
    at(world, "10:02:00")
    viv = sub(world, me, "vivaldi-34", "developer")
    world.agent.finish(far.run)
    world.agent.finish(viv.run)
    world.sessions.sweep()
    world.sessions.archive(far.session)
    world.sessions.archive(viv.session)
    world.cards.progress(str(card), "Fait", Caller("session", viv.session))
    got = world.cards.relations(str(card))
    [far_p, viv_p] = [p for p in got.parties if p.depth == 1]
    assert (far_p.name, far_p.entered, far_p.states[-1].state) == ("farrenc-34", 1, "archived")
    assert (viv_p.name, viv_p.entered, viv_p.states[-1].state) == ("vivaldi-34", 2, "archived")
    assert [(m.sender, m.text) for m in got.messages if m.kind == "journal"] == [(viv_p.key, "Fait")]


def test_the_delegations_enter_in_the_order_of_their_first_exchange_and_the_others_have_no_rank(world, card):
    at(world, "10:01:00")
    delegate(world, card, "dev-1", "developer")
    at(world, "10:02:00")
    delegate(world, card, "archi-1", "architect")
    got = world.cards.relations(str(card))
    assert [(p.name, p.entered, p.first_at) for p in got.parties] == [
        ("Directeur", 0, "2026-11-08T10:00:00Z"),  # it told the card's handler what the card is
        ("card-handler · Une carte", 0, "2026-11-08T10:00:00Z"),
        ("developer · pour card-handler", 1, "2026-11-08T10:01:00Z"),
        ("architect · pour card-handler", 2, "2026-11-08T10:02:00Z"),
    ]
    assert [(e.a_name, e.b_name) for e in got.exchanges] == [
        ("Directeur", "card-handler · Une carte"),
        ("card-handler · Une carte", "developer · pour card-handler"),
        ("card-handler · Une carte", "architect · pour card-handler"),
    ]


def test_what_is_told_goes_down_with_its_brief_apart_and_the_report_comes_back_up_word_for_word(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect", text="Conçois-le.", brief="Tu es l'architecte.")
    at(world, "10:02:00")
    say(world, f"card-{card}", "Voici le plan.", told.session)
    got = world.cards.relations(str(card))
    [_, down, up] = got.messages  # the first is the Director's, at the card's birth
    assert (down.kind, down.sender_name, down.to_name, down.preamble, down.text) == (
        "message",
        "card-handler · Une carte",
        "architect · pour card-handler",
        "Tu es l'architecte.",
        "Conçois-le.",
    )
    assert (up.sender_name, up.to_name, up.preamble, up.text) == (
        "architect · pour card-handler",
        "card-handler · Une carte",
        "",
        "Voici le plan.",
    )
    [_, exchange] = got.exchanges
    assert (exchange.a_name, exchange.b_name, exchange.down, exchange.up) == (
        "card-handler · Une carte",
        "architect · pour card-handler",
        1,
        1,
    )
    assert exchange.messages == [down.id, up.id] and (exchange.first_at, exchange.last_at) == (down.at, up.at)


def test_the_director_is_above_and_a_line_of_the_journal_the_handler_signed_goes_up_to_him(world, card):
    at(world, "10:01:00")
    world.cards.tell(str(card), "Où en es-tu ?")
    at(world, "10:02:00")
    me = world.sessions.get(f"card-{card}").session.id
    world.cards.progress(str(card), "Plan validé", Caller("session", me))
    got = world.cards.relations(str(card))
    [_, asked, wrote] = got.messages
    assert (asked.kind, asked.sender, asked.to_name, asked.text) == (
        "message",
        "director",
        "card-handler · Une carte",
        "Où en es-tu ?",
    )
    assert (wrote.kind, wrote.sender_name, wrote.to, wrote.text) == (
        "journal",
        "card-handler · Une carte",
        "director",
        "Plan validé",
    )
    assert wrote.id.startswith("j") and wrote.label and asked.id.startswith("m")
    [exchange] = got.exchanges
    assert (exchange.a, exchange.b_name, exchange.down, exchange.up) == ("director", "card-handler · Une carte", 2, 1)


def test_a_line_the_director_or_the_engine_wrote_is_no_message(world, card):
    world.cards.progress(str(card), "Une ligne du moteur", Caller("engine", "sweep"))
    assert [m for m in world.cards.relations(str(card)).messages if m.kind == "journal"] == []


def test_a_message_of_the_engine_makes_a_party_of_another_kind_after_the_others(world, card):
    at(world, "10:01:00")
    world.sessions.tell(Tell(name=f"card-{card}", text="Réveil."), Caller("engine", "sweep"))
    delegate(world, card, "archi-1", "architect")
    got = world.cards.relations(str(card))
    assert [(p.key, p.name, p.kind, p.entered) for p in got.parties][-1] == ("engine:sweep", "engine:sweep", "other", 0)
    [e] = [x for x in got.exchanges if x.b_name == "engine:sweep" or x.a_name == "engine:sweep"]
    assert (e.a_name, e.b_name) == ("engine:sweep", "card-handler · Une carte")  # the `other` party is the one above


def test_two_sessions_of_one_assignment_are_one_party_with_their_cost_together_and_a_relief_is_no_exchange(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    world.agent.finish(told.run, cost=1.5)
    world.sessions.sweep()
    key = world.assignments.get("archi-1").assignment.key
    second = world.sessions.tell(
        Tell(name="archi-1-bis", text="Reprends.", start=Start(owner=key, role="architect", cwd="/w")), Caller("session", told.session)
    )
    world.agent.finish(second.run, cost=0.5)
    world.sessions.sweep()
    got = world.cards.relations(str(card))
    [archi] = [p for p in got.parties if p.name == "architect · pour card-handler"]
    assert (archi.sessions, archi.cost_usd) == (2, 2.0)
    assert [(e.a_name, e.b_name, e.down, e.up) for e in got.exchanges][1:] == [
        ("card-handler · Une carte", "architect · pour card-handler", 1, 0)
    ]
    assert [m.text for m in got.messages if m.to_name == "architect · pour card-handler"] == [
        "Fais-le."
    ]  # the relief, from archi-1 to archi-1, says nothing between parties


def test_what_sets_a_run_off_is_the_sender_of_the_first_message_it_read(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    me = world.sessions.get(f"card-{card}").session.id
    at(world, "10:02:00")
    world.agent.finish(told.run)
    world.sessions.sweep()
    at(world, "10:03:00")
    say(world, "archi-1", "Encore.", me)
    world.sessions.sweep()
    got = world.cards.relations(str(card))
    [archi] = [p for p in got.parties if p.name == "architect · pour card-handler"]
    assert [(r.n, r.by_name) for r in archi.runs] == [
        (1, "card-handler · Une carte"),
        (2, "card-handler · Une carte"),
    ]
    [root] = [p for p in got.parties if p.name == "card-handler · Une carte"]
    assert root.runs[0].by == "" or root.runs[0].by in {p.key for p in got.parties}
    assert [m.run for m in got.messages if m.to_name == "architect · pour card-handler"] == [1, 2]
    assert got.messages[0].delivered_at is not None


def test_relations_touch_no_file_and_start_no_process(world, card):
    delegate(world, card, "archi-1", "architect")
    with touching() as touched:
        world.cards.relations(str(card))
    assert touched == []


def test_a_card_nobody_was_asked_has_the_director_and_the_handler_alone(world, card):
    got = world.cards.relations(str(card))
    assert [(p.kind, p.name) for p in got.parties] == [
        ("director", "Directeur"),
        ("assignment", "card-handler · Une carte"),
    ]
    assert (
        [(e.a, e.down, e.up) for e in got.exchanges] == [("director", 1, 0)]
        and got.root_name == "card-handler · Une carte"
        and got.live is True
    )


def test_a_card_without_handler_has_no_root_and_raises_nothing(world):
    world.define("sans", '[board]\nname = "Sans"\n\n[[types]]\nid = "libre"\n\n[[states]]\nid = "a"\n')
    n = world.cards.create(NewCard(title="Rien", board="sans")).id
    got = world.cards.relations(str(n))
    assert (got.root, got.root_name) == ("", "") and [p.kind for p in got.parties] == ["director"]


def test_an_unknown_card_is_not_found(world):
    with pytest.raises(DomainError) as e:
        world.cards.relations("99")
    assert e.value.kind == Kind.NOT_FOUND


def states(got, name):
    [p] = [p for p in got.parties if p.name == name]
    return [(s.at[11:19], s.state) for s in p.states]


def end(world, run, time, **how):
    at(world, time)
    world.agent.finish(run, **how)
    world.sessions.sweep()


def test_an_handler_is_idle_while_a_delegation_works_even_when_its_own_session_is_over_then_it_is_done(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    end(world, world.sessions.get(f"card-{card}").runs[0].id, "10:02:00")
    end(world, told.run, "10:05:00")
    got = world.cards.relations(str(card))
    assert states(got, "card-handler · Une carte") == [("10:00:00", "running"), ("10:02:00", "idle"), ("10:05:00", "done")]
    assert states(got, "architect · pour card-handler") == [("10:01:00", "running"), ("10:05:00", "done")]
    assert states(got, "Directeur") == []


def test_a_party_is_idle_between_two_runs_and_failed_when_its_last_run_failed_or_was_lost(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    end(world, told.run, "10:02:00")
    at(world, "10:03:00")
    again = say(world, "archi-1", "Encore.", world.sessions.get(f"card-{card}").session.id)
    end(world, again.run, "10:04:00", rc=1, error=True)
    assert states(world.cards.relations(str(card)), "architect · pour card-handler") == [
        ("10:01:00", "running"),
        ("10:02:00", "idle"),
        ("10:03:00", "running"),
        ("10:04:00", "failed"),
    ]


def test_a_party_whose_sessions_are_all_archived_is_archived(world, card):
    told = delegate(world, card, "archi-1", "architect")
    end(world, told.run, "10:02:00")
    world.sessions.archive(told.session, reason="fini")
    assert states(world.cards.relations(str(card)), "architect · pour card-handler")[-1][1] == "archived"


def test_a_run_still_open_is_running_now(world, card):
    at(world, "10:01:00")
    delegate(world, card, "archi-1", "architect")
    got = world.cards.relations(str(card))
    assert states(got, "architect · pour card-handler") == [("10:01:00", "running")]
    assert [(r.n, r.ended_at) for p in got.parties for r in p.runs if p.name == "architect · pour card-handler"] == [(1, None)]


# The pure rules, on their edges.


def member(key, name, depth=1, owner="assignment:1", sessions=None, runs=(), received=(), **kw):
    return rel.Member(key, name, owner, "boss", depth, sessions=sessions or [f"s-{key}"], runs=runs, received=received, **kw)


def said(id, at, sender, to, text="x", **kw):
    return rel.Said(id, at, sender, sender, to, text, **kw)


def test_with_no_message_nobody_spoke_and_the_handler_is_still_the_root():
    got = rel.relations(1, "a", "b", True, [member("assignment:1", "card-1", depth=0, owner="card:1")])
    assert (got.messages, got.exchanges, got.root) == ([], [], "assignment:1")
    assert [p.first_at for p in got.parties] == ["", ""]


def test_messages_at_the_same_instant_keep_their_place_a_message_before_a_line_of_the_journal():
    boss = member("assignment:1", "card-1", depth=0, owner="card:1", received=[said(7, "t", "director", "s-assignment:1")])
    got = rel.relations(1, "a", "b", True, [boss], [rel.Line(3, "t", "s-assignment:1", "progress", "Fait")])
    assert [m.id for m in got.messages] == ["m7", "j3"]
    assert [(e.down, e.up) for e in got.exchanges] == [(1, 1)]


def test_a_delegation_nobody_wrote_to_has_no_rank_and_comes_last_among_them():
    boss = member("assignment:1", "card-1", depth=0, owner="card:1")
    late = member("assignment:3", "late", received=[said(2, "t2", "s-assignment:1", "s-assignment:3")])
    idle = member("assignment:2", "idle")
    got = rel.relations(1, "a", "b", True, [boss, idle, late])
    assert [(p.name, p.entered) for p in got.parties[1:]] == [("card-1", 0), ("late", 1), ("idle", 0)]


def test_a_run_still_open_is_running_and_one_that_ended_after_a_delegation_started_leaves_it_idle():
    boss = member("assignment:1", "card-1", depth=0, owner="card:1", runs=[rel.Run("r1", "s-assignment:1", 1, "done", "t1", "t3")])
    below = member("assignment:2", "below", runs=[rel.Run("r2", "s-assignment:2", 1, "running", "t2")])
    got = rel.relations(1, "a", "b", True, [boss, below])
    assert [(s.at, s.state) for s in got.parties[1].states] == [("t1", "running"), ("t3", "idle")]
    assert [(s.at, s.state) for s in got.parties[2].states] == [("t2", "running")]


def test_a_message_of_an_ignored_session_belongs_to_no_party():
    boss = member("assignment:1", "card-1", depth=0, owner="card:1", received=[said(1, "t", "sub", "s-assignment:1")])
    got = rel.relations(1, "a", "b", True, [boss], ignored={"sub"})
    assert got.messages == [] and [p.kind for p in got.parties] == ["director", "assignment"]


# A deposit: a line of the journal that says what was deposited, and a ring of artifacts on its party.


def deposit_line(id, at, session, type, version, label="", name="f.md"):
    return rel.Line(id, at, session, "artifact", name, label or type.title(), artifact=type, version=version)


def test_a_deposit_is_a_message_of_kind_deposit_that_keeps_its_type_version_and_label_and_counts_up_to_the_director():
    boss = member("assignment:1", "card-1", depth=0, owner="card:1")
    got = rel.relations(1, "a", "b", True, [boss], [deposit_line(4, "t", "s-assignment:1", "spec", 3, "Spec", "plan.md")])
    [m] = got.messages
    assert (m.id, m.kind, m.artifact, m.version, m.label, m.text, m.to) == ("j4", "deposit", "spec", 3, "Spec", "plan.md", "director")
    assert [(e.down, e.up, e.messages) for e in got.exchanges] == [(0, 1, ["j4"])]


def test_a_party_groups_its_deposits_by_type_in_the_order_of_the_first_one_with_the_version_of_the_last():
    boss = member("assignment:1", "card-1", depth=0, owner="card:1")
    lines = [
        deposit_line(1, "t1", "s-assignment:1", "spec", 1, "Spec"),
        deposit_line(2, "t2", "s-assignment:1", "code", 1, "Code"),
        deposit_line(3, "t3", "s-assignment:1", "spec", 2, "Spec"),
    ]
    got = rel.relations(1, "a", "b", True, [boss], lines)
    assert [(a.type, a.label, a.version, a.deposits) for a in got.parties[1].artifacts] == [
        ("spec", "Spec", 2, ["j1", "j3"]),
        ("code", "Code", 1, ["j2"]),
    ]
    assert got.parties[0].artifacts == []


def test_a_sub_session_mission_is_a_party_its_deposit_its_lines_and_its_messages_are_its_own():
    boss = member("assignment:1", "card-1", depth=0, owner="card:1", agent="card-handler")
    aide = member("session:sub", "aide", depth=1, owner="assignment:1", sessions=["sub"], received=[said(1, "t", "s-assignment:1", "sub")])
    lines = [deposit_line(5, "t", "sub", "spec", 1, "Spec"), rel.Line(6, "t", "sub", "progress", "Fait")]
    got = rel.relations(1, "a", "b", True, [boss, aide], lines)
    assert [(m.id, m.kind, m.sender) for m in got.messages] == [
        ("m1", "message", "assignment:1"),
        ("j5", "deposit", "session:sub"),
        ("j6", "journal", "session:sub"),
    ]
    assert [p.key for p in got.parties if p.artifacts] == ["session:sub"] and got.parties[1].artifacts == []
    assert [p.key for p in got.parties] == ["director", "assignment:1", "session:sub"]


def test_a_deposit_of_a_session_given_by_hand_stays_ignored():
    boss = member("assignment:1", "card-1", depth=0, owner="card:1")
    got = rel.relations(1, "a", "b", True, [boss], [deposit_line(5, "t", "hand", "spec", 1)], ignored={"hand"})
    assert got.messages == [] and got.parties[1].artifacts == []


# Through the service: the version of a deposit is the one the card's tab shows.

DEPOSITS = (
    BOARD.replace("Relations", "Deposits")
    .replace(
        '[[states]]\nid = "framing"',
        """[[types.artifacts]]
id = "spec"
label = "Spec"

[[types.artifacts]]
id = "code"
label = "Code"

[[types.decisions]]
id = "framing"
label = "Verdict"
on = ["spec"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[states]]
id = "framing\"""",
        1,
    )
    .replace('id = "done"\nend = "success"', 'id = "done"\nend = "success"\nfrom = ["framing"]\nwhen = { decision = "framing" }')
)


def deposit(world, card, type, tmp_path, name, who):
    f = tmp_path / name
    f.write_text("x")
    return world.cards.deposit(str(card), type, f, Caller("session", who))


def test_a_deposit_carries_the_version_the_tab_shows_a_seal_opens_a_second_one_and_a_sub_session_deposits_for_its_own_party(
    world, tmp_path
):
    world.define("deposits", DEPOSITS)
    world.at = "2026-11-08T10:00:00Z"
    card = world.cards.create(NewCard(title="Une carte", board="deposits")).id
    me = world.sessions.get(f"card-{card}").session.id
    at(world, "10:01:00")
    deposit(world, card, "spec", tmp_path, "a.md", me)
    deposit(world, card, "code", tmp_path, "b.md", me)
    at(world, "10:02:00")
    world.cards.decide(str(card), Decide(decision="framing", option="revise", note="Reprends."), Caller("director", ""))
    at(world, "10:03:00")
    helper = world.sessions.tell(Tell(name="aide", text="x", start=Start(owner=f"session:{me}", cwd="/w")), Caller("session", me))
    deposit(world, card, "spec", tmp_path, "c.md", helper.session)
    world.cards.progress(str(card), "Dit par la sous-session", Caller("session", helper.session))
    got = world.cards.relations(str(card))
    [handler, aide] = [p for p in got.parties if p.kind == "assignment"]
    assert [(a.type, a.label, a.version, len(a.deposits)) for a in handler.artifacts] == [("spec", "Spec", 1, 1), ("code", "Code", 1, 1)]
    assert [(a.type, a.label, a.version, len(a.deposits)) for a in aide.artifacts] == [("spec", "Spec", 2, 1)]
    assert [(m.kind, m.artifact, m.version) for m in got.messages if m.kind == "deposit"] == [
        ("deposit", "spec", 1),
        ("deposit", "code", 1),
        ("deposit", "spec", 2),
    ]
    assert [(m.sender, m.text) for m in got.messages if m.kind == "journal"] == [(aide.key, "Dit par la sous-session")]


# A party is an agent under one parent: its missions (assignments) and their sessions make one.


def boss():
    return member("assignment:1", "card-1", depth=0, owner="card:1", agent="card-handler")


def test_two_missions_of_one_agent_under_one_parent_are_one_party_under_the_key_of_the_oldest_with_their_sessions_and_cost_added():
    first = member("assignment:2", "dev-1", agent="developer", sessions=["s2", "s2b"], cost_usd=1.5)
    second = member("assignment:3", "dev-2", agent="developer", sessions=["s3"], cost_usd=0.5)
    got = rel.relations(1, "a", "b", True, [boss(), first, second])
    assert [p.key for p in got.parties] == ["director", "assignment:1", "assignment:2"]
    [dev] = got.parties[2:]
    assert (dev.name, dev.owner, dev.sessions, dev.cost_usd) == ("dev-1", "assignment:1", 3, 2.0)
    assert [(m.key, m.name, m.sessions) for m in dev.missions] == [
        ("assignment:2", "dev-1", ["s2", "s2b"]),
        ("assignment:3", "dev-2", ["s3"]),
    ]


def test_party_of_groups_sub_sessions_with_no_role_by_name_under_one_parent_and_an_assignment_with_no_agent_never():
    a = member("session:a", "aide", via="session")
    b = member("session:b", "aide", via="session")
    c = member("session:c", "autre", via="session")
    x = member("assignment:7", "aide")
    y = member("assignment:8", "aide")
    assert rel.party_of([a, b, c, x, y]) == {
        "session:a": "session:a",
        "session:b": "session:a",
        "session:c": "session:c",
        "assignment:7": "assignment:7",
        "assignment:8": "assignment:8",
    }


def test_a_sub_session_with_no_role_named_like_an_agent_does_not_join_that_agent_s_party():
    dev = member("assignment:2", "dev-1", agent="developer")
    named = member("session:n", "developer", via="session")
    assert rel.party_of([dev, named]) == {"assignment:2": "assignment:2", "session:n": "session:n"}


def test_a_relieved_handler_is_one_party_with_two_missions():
    old = member("assignment:1", "card-1", depth=0, owner="card:1", agent="card-handler")
    new = member("assignment:4", "card-1-bis", depth=0, owner="card:1", agent="card-handler")
    got = rel.relations(1, "a", "b", True, [old, new])
    assert [p.key for p in got.parties] == ["director", "assignment:1"] and got.root == "assignment:1"
    assert [m.key for m in got.parties[1].missions] == ["assignment:1", "assignment:4"]


def test_the_same_agent_under_two_parents_is_two_parties_that_name_each_other_in_also():
    one = member("assignment:2", "archi-1", agent="architect")
    two = member("assignment:3", "revue-1", agent="reviewer")
    under_one = member("assignment:5", "dev-a", depth=2, owner="assignment:2", agent="developer")
    under_two = member("assignment:6", "dev-b", depth=2, owner="assignment:3", agent="developer")
    got = rel.relations(1, "a", "b", True, [boss(), one, two, under_one, under_two])
    [a, b] = [p for p in got.parties if p.agent == "developer"]
    assert (a.key, b.key) == ("assignment:5", "assignment:6")
    assert (a.also, b.also) == (["assignment:6"], ["assignment:5"])
    assert [p.also for p in got.parties if p.agent != "developer"] == [[], [], [], []]


def test_the_delegates_of_two_missions_of_a_party_group_under_it_and_own_its_key():
    one = member("assignment:2", "archi-1", agent="architect")
    two = member("assignment:3", "archi-2", agent="architect")
    under_one = member("assignment:5", "dev-a", depth=2, owner="assignment:2", agent="developer")
    under_two = member("assignment:6", "dev-b", depth=2, owner="assignment:3", agent="developer")
    got = rel.relations(1, "a", "b", True, [boss(), one, two, under_one, under_two])
    [dev] = [p for p in got.parties if p.agent == "developer"]
    assert (dev.key, dev.owner, dev.depth, dev.also) == ("assignment:5", "assignment:2", 2, [])
    assert [m.key for m in dev.missions] == ["assignment:5", "assignment:6"]


def test_a_message_between_two_missions_of_a_party_is_no_exchange():
    one = member("assignment:2", "dev-1", agent="developer", received=[said(1, "t", "s2b", "s2")], sessions=["s2"])
    two = member("assignment:3", "dev-2", agent="developer", sessions=["s2b"])
    got = rel.relations(1, "a", "b", True, [boss(), one, two])
    assert (got.messages, got.exchanges) == ([], [])


def test_a_party_runs_when_one_of_its_missions_runs_and_each_mission_keeps_its_own_states():
    done = member("assignment:2", "dev-1", agent="developer", runs=[rel.Run("r1", "s2", 1, "done", "t1", "t2")])
    going = member("assignment:3", "dev-2", agent="developer", runs=[rel.Run("r2", "s3", 1, "running", "t3")])
    got = rel.relations(1, "a", "b", True, [boss(), done, going])
    [dev] = got.parties[2:]
    assert [(s.at, s.state) for s in dev.states] == [("t1", "running"), ("t2", "idle"), ("t3", "running")]
    assert [[(s.at, s.state) for s in m.states] for m in dev.missions] == [[("t1", "running"), ("t2", "done")], [("t3", "running")]]


def test_a_party_enters_with_its_first_exchange_and_adds_up_the_artifacts_of_its_missions():
    one = member("assignment:2", "dev-1", agent="developer", received=[said(2, "t5", "s-assignment:1", "s-assignment:2")])
    two = member("assignment:3", "dev-2", agent="developer", received=[said(1, "t4", "s-assignment:1", "s-assignment:3")])
    other = member("assignment:4", "archi", agent="architect", received=[said(3, "t4b", "s-assignment:1", "s-assignment:4")])
    lines = [deposit_line(7, "t6", "s-assignment:2", "spec", 1), deposit_line(8, "t7", "s-assignment:3", "spec", 2)]
    got = rel.relations(1, "a", "b", True, [boss(), one, two, other], lines)
    dev = next(p for p in got.parties if p.agent == "developer")
    assert dev.entered == 1 and dev.first_at == "t4"
    assert [(a.type, a.version, a.deposits) for a in dev.artifacts] == [("spec", 2, ["j7", "j8"])]
    assert next(p for p in got.parties if p.agent == "architect").entered == 2


def test_a_mission_says_its_title_and_when_it_was_born():
    one = member("assignment:2", "dev-1", agent="developer", title="Le plan", born_at="t1")
    got = rel.relations(1, "a", "b", True, [boss(), one])
    [m] = got.parties[2].missions
    assert (m.title, m.first_at) == ("Le plan", "t1")


# Off the handler: a message a mission of the card sends to anyone but its parent party and its own delegates.


def sent(id, at, to, to_name=None, text="x"):
    return rel.Sent(id, at, to, to_name or to, text)


def talk():
    """handler (assignment:1) -> a, b (its delegates); a -> c (a's delegate)."""
    boss = member("assignment:1", "card-1", depth=0, owner="card:1")
    a = member("assignment:2", "a", owner="assignment:1")
    b = member("assignment:3", "b", owner="assignment:1")
    c = member("assignment:4", "c", owner="assignment:2")
    return boss, a, b, c


def lateral(members, lines=(), **kw):
    return {m.id: m.lateral for m in rel.relations(1, "a", "b", True, members, lines, **kw).messages}


def test_a_delegate_answering_its_parent_and_a_parent_writing_to_its_delegate_are_not_off_the_handler():
    boss, a, b, c = talk()
    a = replace(a, received=[said(1, "t1", "s-assignment:1", "s-assignment:2")], sent=[sent(2, "t2", "s-assignment:1")])
    boss = replace(boss, received=[said(2, "t2", "s-assignment:2", "s-assignment:1")])
    assert lateral([boss, a, b, c]) == {"m1": False, "m2": False}


def test_a_delegate_writing_to_its_brother_or_to_the_outside_is_off_the_handler_and_so_is_the_handler_to_a_steward():
    boss, a, b, c = talk()
    a = replace(a, sent=[sent(1, "t1", "s-assignment:3"), sent(2, "t2", "s-steward", "steward")])
    b = replace(b, received=[said(1, "t1", "s-assignment:2", "s-assignment:3")])
    boss = replace(boss, sent=[sent(3, "t3", "s-other", "other-handler")])
    got = rel.relations(1, "a", "b", True, [boss, a, b, c])
    assert {m.id: (m.lateral, m.to_name) for m in got.messages} == {
        "m1": (True, "b"),
        "m2": (True, "steward"),
        "m3": (True, "other-handler"),
    }
    assert [p.kind for p in got.parties][-2:] == ["other", "other"]  # the outside gets its party, as a sender from outside does
    assert {(e.a_name, e.b_name): e.lateral for e in got.exchanges}[("steward", "a")] == 1


def test_a_message_from_the_outside_a_line_of_the_journal_and_a_deposit_are_never_off_the_handler():
    boss, a, b, c = talk()
    boss = replace(boss, received=[said(1, "t1", "s-steward", "s-assignment:1")])
    lines = [
        rel.Line(5, "t2", "s-assignment:2", "progress", "Fait"),
        rel.Line(6, "t3", "s-assignment:2", "artifact", "Rendu", "Rendu", "plan", 1),
    ]
    got = rel.relations(1, "a", "b", True, [boss, a, b, c], lines)
    assert [(m.kind, m.lateral) for m in got.messages] == [("message", False), ("journal", False), ("deposit", False)]
    assert [e.lateral for e in got.exchanges] == [0, 0]


def test_a_delegate_of_the_second_mission_of_a_grouped_party_writes_to_that_party_freely():
    boss = member("assignment:1", "card-1", depth=0, owner="card:1")
    first = member("assignment:2", "dev", owner="assignment:1", agent="dev", received=[said(1, "t1", "s-assignment:4", "s-assignment:2")])
    second = member("assignment:3", "dev-2", owner="assignment:1", agent="dev")
    kid = member("assignment:4", "kid", owner="assignment:3")
    got = rel.relations(1, "a", "b", True, [boss, first, second, kid])
    assert [(m.sender_name, m.to_name, m.lateral) for m in got.messages] == [("kid", "dev", False)]


def test_what_a_session_of_the_card_told_outside_it_is_shown_as_off_the_handler(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    world.sessions.tell(Tell(name="steward-x", text="Un steward.", start=Start(cwd="/w")), Caller("director", ""))
    at(world, "10:02:00")
    world.sessions.tell(Tell(name="steward-x", text="Peux-tu m'aider ?"), Caller("session", told.session))
    got = world.cards.relations(str(card))
    [out] = [m for m in got.messages if m.text == "Peux-tu m'aider ?"]
    assert (out.sender_name, out.to_name, out.lateral) == ("architect · pour card-handler", "steward-x", True)
    assert [p.kind for p in got.parties][-1] == "other"
    [e] = [x for x in got.exchanges if x.messages == [out.id]]
    assert e.lateral == 1
    assert [m.lateral for m in got.messages if m.id != out.id] == [False] * (len(got.messages) - 1)


def test_sub_sessions_with_no_role_and_one_name_under_one_parent_are_one_party_with_their_missions(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    at(world, "10:01:00")
    first = sub(world, me, "aide")
    world.sessions.archive(first.session)
    at(world, "10:02:00")
    second = sub(world, me, "aide")
    world.sessions.archive(second.session)
    at(world, "10:03:00")
    sub(world, me, "aide")
    got = world.cards.relations(str(card))
    [aide] = [p for p in got.parties if p.depth == 1]
    assert (aide.key, aide.name, len(aide.missions)) == (f"session:{first.session}", "aide", 3)


def test_sub_sessions_with_no_role_and_two_names_are_two_parties(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    sub(world, me, "aide")
    sub(world, me, "autre")
    got = world.cards.relations(str(card))
    assert [p.name for p in got.parties if p.depth == 1] == ["aide", "autre"]


def test_a_relief_of_a_sub_session_with_no_role_stays_in_its_party_and_is_no_exchange(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    at(world, "10:01:00")
    old = sub(world, me, "aide")
    at(world, "10:02:00")
    world.sessions.hand_over(old.session, Tell(name="aide", text="Reprends.", start=Start(owner=f"session:{me}", cwd="/w")), "relève")
    got = world.cards.relations(str(card))
    [aide] = [p for p in got.parties if p.depth == 1]
    assert len(aide.missions) == 2
    assert [(e.a_name, e.b_name, e.down) for e in got.exchanges if "Directeur" not in (e.a_name, e.b_name)] == [
        (got.parties[1].name, "aide", 1)
    ]


def test_the_same_name_under_two_parents_is_two_parties(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    one = sub(world, me, "archi", "architect")
    two = sub(world, me, "revue", "reviewer")
    under_one = sub(world, one.session, "aide")
    world.sessions.archive(under_one.session)  # archiving frees the name
    sub(world, two.session, "aide")
    got = world.cards.relations(str(card))
    assert [p.name for p in got.parties if p.depth == 2] == ["aide", "aide"]
