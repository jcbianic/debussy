"""`Assignments` through its interface, on an in-memory ledger shared with `Sessions` (a FakeAgent runs nothing): an agent is born, told
through its current session, read, listed; and the migration that adopts the sessions a brick above owned. The owners are made up
(`ticket:7`): Agent names no brick above it."""

import itertools
import json

import pytest
from pydantic import ValidationError

from conftest import statted, touching, write_agent
from debussy import agent as agent_brick
from debussy import ids
from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import FakeAgent, Kit, Sessions, Start, Tell, Told
from debussy.session.claude import ClaudeLocal

HELP = "Si tu hésites sur la commande à lancer : `debussy help`."


def before_the_rekey(path):
    """The ledger as the migration under test leaves it: opened to the entry before the rekey, which rewrites the keys of what it cites."""
    return Ledger(path, MIGRATIONS[: MIGRATIONS.index(ids.SCHEMA_V2)], migrate=True)


LEAD = Birth(
    role="lead",
    owner="ticket:7",
    title="Mène le ticket 7",
    cwd="/w",
    brief="Tu mènes le ticket 7.",
)


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def tell(w, name="", text="", birth=None, caller=DIRECTOR):
    return w.assignments.tell(AssignmentTell(name=name, text=text, birth=birth), caller)


def test_an_agent_is_born_then_its_first_session_started_owned_by_it_bearing_its_name_told_its_brief_then_the_text(world):
    declare(world, "lead", 'model = "opus"\neffort = "high"\n')
    told = tell(world, "lead-7", "Commence.", LEAD)
    assert (told.outcome, told.name) == ("started", "lead-7")
    s = world.sessions.get("lead-7")
    assert (s.session.owner, s.session.role, s.session.title, s.session.model, s.session.effort, s.session.cwd) == (
        "assignment:1",
        "lead",
        "Mène le ticket 7",
        "opus",
        "high",
        "/w",
    )
    assert s.messages[0].body == f"Tu mènes le ticket 7.\n\n{HELP}\n\n---\n\nCommence."
    a = world.assignments.get("lead-7")
    assert (a.assignment.key, a.assignment.owner, a.assignment.owner_name, a.assignment.requester, a.assignment.sessions) == (
        "assignment:1",
        "ticket:7",
        "ticket:7",
        "director",
        1,
    )
    current = a.assignment.current
    assert current is not None and (current.id, current.name, current.status) == (told.session, "lead-7", "starting")


def declare(world, id, text, persona=None):
    write_agent(world.folder.parent / "agents", id, text, persona)


def test_the_agent_the_instance_declares_is_the_whole_of_what_a_session_is_launched_with(world):
    declare(
        world,
        "lead",
        'instructions = "Tu mènes le ticket."\nmodel = "sonnet"\neffort = "low"\nskills = ["tdd"]\ndisallowed_tools = ["WebFetch"]\n',
        persona='name = "Ravel"\nface = "imagery/ravel.png"\n',
    )
    tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))
    s = world.sessions.get("lead-7").session
    assert (s.model, s.effort) == ("sonnet", "low")
    assert world.agent.launches[-1][0].kit == Kit(
        agent="lead",
        persona="Tu t'appelles Ravel.",
        instructions="Tu mènes le ticket.",
        denied=("WebFetch",),
        skills=("tdd",),
        model="sonnet",
        effort="low",
    )
    assert world.agent.launches[-1][0].args == ()
    assert world.sessions.get("lead-7").messages[0].body == f"{HELP}\n\n---\n\ngo"  # what it is goes in its role, not in its first message


def test_every_declared_role_is_listed_with_its_agents_and_what_they_cost(world):
    declare(
        world,
        "lead",
        'instructions = "Tu mènes."\nmodel = "sonnet"\nskills = ["tdd"]\n',
        persona='name = "Ravel"\nface = "imagery/ravel.png"\n',
    )
    declare(world, "porter", "")  # not "keeper": six letters of the alphabet of the ids read as one emitted (ADR 0076)
    declare(world, "scribe", 'effort = "low"\n')
    tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))
    lead, keeper, scribe = world.assignments.agents().agents
    assert (lead.id, lead.declared_by, lead.model, lead.instructions, lead.skills) == (
        "lead",
        ["instance"],
        "sonnet",
        "Tu mènes.",
        ["tdd"],
    )
    assert (lead.name, lead.face, lead.assignments) == ("Ravel", "imagery/ravel.png", 1)
    assert (keeper.id, keeper.declared_by, keeper.assignments) == ("porter", ["instance"], 0)
    assert (scribe.id, scribe.declared_by, scribe.effort, scribe.model, scribe.assignments) == ("scribe", ["instance"], "low", "", 0)


def test_each_agent_counts_every_assignment_of_its_role_archived_ones_too_and_sums_their_sessions_costs(world):
    declare(world, "lead", "")
    declare(world, "scribe", "")
    first = tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    second = tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    third = tell(world, "scribe-9", "x", Birth(role="scribe", owner="ticket:9"))
    for told, cost in ((first, 0.25), (second, 0.5), (third, 0.125)):
        world.agent.finish(told.run, cost=cost)
    world.sessions.sweep()
    world.sessions.archive(first.session)  # its one session archived, the assignment is: still one its agent had, its cost still spent
    # counted and summed by role in the ledger, a row a role, not every assignment ever born listed with its sessions (1535 rows for a few
    # roles at five times the bench): the rows read are the review's to hold
    assert {a.id: (a.assignments, a.cost_usd) for a in world.assignments.agents().agents} == {"lead": (2, 0.75), "scribe": (1, 0.125)}


def test_a_role_file_that_does_not_read_is_listed_with_its_error_and_declared_by_nobody(world):
    declare(world, "lead", 'modele = "opus"\n')
    declare(world, "scribe", "effort = 3\n")
    lead, scribe = world.assignments.agents().agents
    assert (lead.id, lead.model, lead.declared_by) == ("lead", "", []) and "clé inconnue" in lead.error
    assert (scribe.id, scribe.declared_by) == ("scribe", []) and "effort" in scribe.error  # declared by nobody that reads


def test_the_agents_filed_are_those_a_file_that_reads_declares_whoever_plays(world):
    declare(world, "scribe", "")
    declare(world, "clerk", "effort = 3\n")  # it does not read
    tell(world, "lead-7", "Commence.", LEAD)  # played, and no file declares it
    listed = world.assignments.agents().agents
    assert [a.id for a in listed] == ["clerk", "lead", "scribe"]
    assert world.assignments.filed() == ["scribe"] == [a.id for a in listed if a.declared_by]


def test_a_post_may_name_the_agents_declared_and_each_agent_has_the_kind_of_post_it_holds(world):
    world.assignments = agent_brick.Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        labels={"chief": "Chef"},
        posts=lambda: [holding("a"), holding("a", label="Autre")],
    )
    declare(world, "a", "")
    declare(world, "b", 'effort = "low"\n')
    assert {"a", "b", "task-steward"} <= set(world.assignments.declared())
    assert world.assignments.kinds() == {"a": "chief"}
    [place, *_] = world.assignments.agents().places
    assert place.agents[0].posts[0].function_name == "Chef"


def test_a_file_that_still_says_function_is_refused_saying_what_replaced_it(world):
    declare(world, "lead", 'function = "x"\n')
    [lead] = [a for a in world.assignments.agents().agents if a.id == "lead"]
    assert lead.declared_by == [] and "se lit à la clé qui le déclare" in lead.error


def test_a_bare_instance_declares_no_role(world):
    bare = agent_brick.Assignments(world.ledger, world.sessions, ids=world.registry)
    assert bare.agents().agents == []


def test_a_role_declared_nowhere_is_claude_codes_own(world):
    tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))
    assert world.agent.launches[-1][0].args == ()


def test_the_role_an_agent_was_born_with_starts_its_session_when_the_pause_held_it_back(world):
    declare(world, "lead", 'instructions = "Tu mènes."\n')
    world.paused = True
    assert kind_of(lambda: tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))) == (Kind.REFUSED, "PAUSE")
    declare(world, "lead", 'instructions = "Changé depuis."\n')
    world.paused = False
    tell(world, "lead-7", "go")
    assert world.agent.launches[-1][0].kit.instructions == "Tu mènes."


def test_a_role_file_that_does_not_read_refuses_the_birth_saying_why(world):
    declare(world, "lead", 'modele = "opus"\n')
    e = kind_of(lambda: tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7")))
    assert e == (Kind.INVALID, "BAD_AGENT") and world.assignments.list().total == 0
    declare(world, "lead", "model = \n")
    assert kind_of(lambda: tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))) == (Kind.INVALID, "BAD_AGENT")


def test_a_birth_carries_no_model_of_its_own():
    with pytest.raises(ValidationError):
        Birth.model_validate({"role": "lead", "model": "opus"})


def test_the_next_messages_go_to_its_current_session_by_its_name_or_its_key(world):
    first = tell(world, "lead-7", "un", LEAD)
    assert tell(world, "lead-7", "deux").session == first.session
    assert tell(world, "assignment:1", "trois").session == first.session
    assert tell(world, "lead-7", "quatre", LEAD).session == first.session
    assert [m.body for m in world.sessions.get(first.session).messages][1:] == ["deux", "trois", "quatre"]


def test_the_brief_alone_may_start_it_and_a_message_says_something_after(world):
    told = tell(world, "lead-7", "", LEAD)
    assert world.sessions.get(told.session).messages[0].body == f"Tu mènes le ticket 7.\n\n{HELP}"
    assert kind_of(lambda: tell(world, "lead-7", "  ")) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: tell(world, "rien", "", Birth(role="lead", owner="ticket:8"))) == (Kind.INVALID, "TEXT")


def test_an_agent_is_named_by_the_brick_when_the_request_names_none(world):
    a, b = tell(world, "", "x", LEAD), tell(world, "", "y", LEAD)
    assert (a.name, b.name) == ("lead-1", "lead-2")
    assert [x.name for x in world.assignments.list(owner="ticket:7").assignments] == ["lead-2", "lead-1"]


def test_a_request_is_refused_when_it_names_no_agent_or_another_owners(world):
    assert kind_of(lambda: tell(world, "", "x")) == (Kind.INVALID, "NAME")
    assert kind_of(lambda: tell(world, "personne", "x")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: tell(world, "Deux Mots", "x", LEAD)) == (Kind.INVALID, "NAME")
    tell(world, "lead-7", "x", LEAD)
    other = Birth(role="lead", owner="ticket:8")
    assert kind_of(lambda: tell(world, "lead-7", "x", other)) == (Kind.REFUSED, "EXISTS")
    assert tell(world, "lead-7", "y", Birth(role="scout", owner="ticket:7")).name == "lead-7"
    assert world.assignments.get("lead-7").assignment.role == "lead"
    assert kind_of(lambda: world.assignments.get("assignment:9")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.assignments.get("assignment:x")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_birth_says_its_role_and_owner_in_words_agent_knows(world):
    for owner in ("engine:sweep", "session:abc", "external", "director:x", "Ticket:7", "ticket"):
        assert kind_of(lambda o=owner: Birth(role="lead", owner=o)) == (Kind.INVALID, "OWNER")
    assert kind_of(lambda: Birth(role="Deux mots")) == (Kind.INVALID, "ROLE")
    assert Birth(role="lead").owner == "director"


def test_who_asked_for_an_agent_is_kept_and_shown_by_name(world):
    s = world.sessions.tell(Tell(name="chef", text="x", start=Start()))
    tell(world, "lead-7", "x", LEAD, Caller("session", s.session))
    a = world.assignments.get("lead-7").assignment
    assert (a.requester, a.requester_name) == (s.session, "chef")


def test_an_agent_born_without_a_session_starts_one_at_its_first_message(world):
    keeper = world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:7", brief="Veille."))
    assert (keeper.name, keeper.current, keeper.sessions, keeper.archived) == ("keeper", None, 0, False)
    assert world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:7")).id == keeper.id
    assert world.sessions.list().total == 0
    told = tell(world, "keeper", "Debout.")
    assert world.sessions.get(told.session).messages[0].body == f"Veille.\n\n{HELP}\n\n---\n\nDebout."


def test_a_sub_agent_is_owned_by_an_agent_named_by_its_key_or_its_name_and_shown_by_its_name(world):
    keeper = world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:7"))
    a = tell(world, "", "x", Birth(role="subject", owner="assignment:keeper"))
    b = tell(world, "", "y", Birth(role="subject", owner=keeper.key))
    sub = world.assignments.get(a.name).assignment
    assert (sub.owner, sub.owner_name) == (keeper.key, "keeper") and world.assignments.get(b.name).assignment.owner == keeper.key
    assert world.assignments.list(owner="assignment:keeper").total == world.assignments.list(owner=keeper.key).total == 2
    assert kind_of(lambda: tell(world, "", "x", Birth(role="subject", owner="assignment:99"))) == (Kind.NOT_FOUND, "OWNER")


def test_an_owner_a_brick_above_names_is_shown_by_that_name_asked_once_for_the_page_and_an_unknown_one_by_its_key(tmp_path):
    asked: list[list[str]] = []

    def places(owners):
        asked.append(list(owners))
        return {"ticket:7": "Le ticket sept"}

    ledger = open_ledger(":memory:")
    sessions = Sessions(ledger, FakeAgent(), media=tmp_path, clock=lambda: "2026-11-08T10:00:00Z")
    ids.Ids(ledger).adopt(["lead"], "agent")
    assignments = Assignments(ledger, sessions, places=places)
    for name, owner in (("a", "ticket:7"), ("b", "ticket:7"), ("c", "ticket:9")):
        assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role="lead", owner=owner)), DIRECTOR)
    listed = assignments.list().assignments
    assert sorted((a.name, a.owner, a.owner_name) for a in listed) == [
        ("a", "ticket:7", "Le ticket sept"),
        ("b", "ticket:7", "Le ticket sept"),
        ("c", "ticket:9", "ticket:9"),
    ]
    assert len(asked) == 1 and sorted(asked[0]) == ["ticket:7", "ticket:9"]
    assert assignments.get("a").assignment.owner_name == "Le ticket sept"
    assert assignments.trace.assignments("lead").assignments[0].owner_name in {"Le ticket sept", "ticket:9"}
    assert (
        assignments.owned_by(["ticket:7"])["ticket:7"].assignments[0].owner_name == "ticket:7"
    )  # `owned` is for the bricks above: it asks nothing


def test_an_agent_is_archived_when_all_its_sessions_are_and_a_message_wakes_it(world):
    told = tell(world, "lead-7", "x", LEAD)
    world.sessions.archive(told.session)
    a = world.assignments.get("lead-7").assignment
    assert (
        a.archived
        and world.assignments.list().total == 0
        and [x.name for x in world.assignments.list(archived=True).assignments] == ["lead-7"]
    )
    again = tell(world, "lead-7", "réveille-toi")
    assert again.session == told.session and again.outcome in ("queued", "resumed")


def test_an_archived_agent_frees_its_name_for_a_new_birth(world):
    told = tell(world, "lead-7", "x", LEAD)
    world.sessions.archive(told.session)
    reborn = tell(world, "lead-7", "de nouveau", LEAD)
    assert reborn.session != told.session and world.assignments.get("lead-7").assignment.key == "assignment:2"
    assert world.assignments.list(archived=None).total == 2


def test_its_current_session_is_the_newest_not_archived_and_its_cost_all_of_theirs(world):
    told = tell(world, "lead-7", "x", LEAD)
    later = world.sessions.tell(Tell(name="lead-7b", text="y", start=Start(owner="assignment:1", role="lead")))
    world.agent.finish(told.run, cost=0.25)
    world.agent.finish(later.run, cost=0.5)
    world.sessions.sweep()
    a = world.assignments.get("lead-7")
    assert a.assignment.current is not None and (a.assignment.current.name, a.assignment.sessions, a.assignment.cost_usd) == (
        "lead-7b",
        2,
        0.75,
    )
    assert [s.name for s in a.sessions] == ["lead-7b", "lead-7"]
    world.sessions.archive("lead-7b")
    assert world.assignments.get("lead-7").assignment.current.name == "lead-7"


def test_its_current_session_is_one_pick_read_alone_or_with_its_owners_whatever_the_ids(tmp_path):
    # Two sessions of its role started in the same second, both archived: the newest is its current one, the same read by `get` (one
    # assignment) and by `owned` (every assignment of an owner, at once), even when the ids sort the other way.
    countdown = itertools.count(9999, -1)
    ledger, second = open_ledger(":memory:"), lambda: "2026-11-08T10:00:00Z"
    sessions = Sessions(ledger, FakeAgent(), media=tmp_path, clock=second, new_id=lambda: f"id-{next(countdown):04d}")
    ids.Ids(ledger).adopt(["lead"], "agent")
    assignments = Assignments(ledger, sessions, clock=second)
    sessions.archive(assignments.tell(AssignmentTell(name="lead-7", text="x", birth=LEAD), DIRECTOR).session)
    sessions.archive(sessions.tell(Tell(name="lead-7b", text="y", start=Start(owner="assignment:1", role="lead"))).session)
    alone, owned = assignments.get("lead-7").assignment.current, assignments.owned_by(["ticket:7"])["ticket:7"].current("lead")
    assert alone is not None and owned is not None and (alone.name, owned.name) == ("lead-7b", "lead-7b")


def test_two_first_messages_at_once_end_as_one_session_told_both(world, monkeypatch):
    keeper = world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:7"))
    real, raced = world.sessions.tell, list[Told]()

    def racing(req, caller=DIRECTOR):  # another message starts the agent's session between this one's lookup and its start
        if req.start is not None and not raced:
            raced.append(real(Tell(name="keeper", text="un", start=Start(owner=keeper.key, role="keeper")), caller))
        return real(req, caller)

    monkeypatch.setattr(world.sessions, "tell", racing)
    told = tell(world, "keeper", "deux")
    assert told.session == raced[0].session and told.outcome == "queued"


def test_what_an_owner_has_through_its_agents_and_the_current_session_of_the_one_in_a_role(world):
    lead = tell(world, "lead-7", "x", LEAD)
    tell(world, "scout-7", "y", Birth(role="scout", owner="ticket:7"))
    tell(world, "lead-8", "z", Birth(role="lead", owner="ticket:8"))
    owned = world.assignments.owned_by(["ticket:7"])["ticket:7"]
    assert [a.name for a in owned.assignments] == ["scout-7", "lead-7"] and [s.name for s in owned.sessions] == ["scout-7", "lead-7"]
    assert owned.current("lead") is not None and owned.current("lead").id == lead.session
    assert owned.assignment("nobody") is None and owned.current("nobody") is None
    assert world.assignments.owned_by(["ticket:9"])["ticket:9"].assignments == []


def test_at_work_only_the_owners_a_live_session_works_for_are_read_in_the_order_asked(world):
    for n in (7, 8, 9):
        tell(world, f"lead-{n}", "x", Birth(role="lead", owner=f"ticket:{n}"))
    world.agent.finish(world.sessions.get("lead-8").runs[-1].id)
    world.sessions.sweep()
    owned = world.assignments.owned_by(["ticket:9", "ticket:8", "ticket:7"], working=True)
    assert {o: [a.name for a in x.assignments] for o, x in owned.items()} == {"ticket:9": ["lead-9"], "ticket:7": ["lead-7"]}
    assert list(owned) == ["ticket:9", "ticket:7"]  # nobody works for ticket:8


def test_more_owners_than_a_query_may_chain_are_read_at_once(world):
    tell(world, "lead-7", "x", LEAD)
    tell(world, "lead-8", "y", Birth(role="lead", owner="ticket:8"))
    owners = [f"ticket:{n}" for n in range(1001)]  # SQLite refuses a chain of more than 1000 ORs
    owned = world.assignments.owned_by(owners)
    assert len(owned) == 1001 and [a.name for a in owned["ticket:7"].assignments] == ["lead-7"]
    assert [s.name for s in owned["ticket:8"].sessions] == ["lead-8"] and owned["ticket:9"].assignments == []


def test_owners_read_at_once_check_the_agents_files_once_whatever_their_assignments(world):
    """What a person reads of the agents is checked against their files once a read (a `stat` each), not once an assignment: a brick
    above reads the assignments of many owners at once, and again and again."""
    for agent in ("lead", "scout", "critic"):
        declare(world, agent, "")
    for n in range(12):
        tell(world, f"lead-{n}", "x", Birth(role="lead", owner=f"ticket:{n}"))
    world.assignments.owned_by(["ticket:0"])  # what changed in the files is read once, before counting
    with statted(world.folder.parent / "agents") as few:
        world.assignments.owned_by([f"ticket:{n}" for n in range(2)])
    with statted(world.folder.parent / "agents") as many:
        owned = world.assignments.owned_by([f"ticket:{n}" for n in range(12)])
    assert sum(len(o.assignments) for o in owned.values()) == 12
    assert few and many == few  # as many `stat`s for 12 assignments as for 2


def test_owners_read_at_once_are_named_by_their_key_or_their_name_and_an_unknown_one_is_not_found(world):
    declare(world, "lead", "", persona='name = "Ravel"\n')
    for n in range(3):
        tell(world, f"lead-{n}", "x", Birth(role="lead", owner=f"ticket:{n}"))
    tell(world, "scout-0", "y", Birth(role="scout", owner="assignment:lead-0"))
    owned = world.assignments.owned_by([f"ticket:{n}" for n in range(3)])
    listed = world.assignments.list(role="lead", named=False).assignments
    assert [a.name for n in range(3) for a in owned[f"ticket:{n}"].assignments] == ["lead-0", "lead-1", "lead-2"]
    assert [(a.name, a.role_name, a.current.name if a.current else "") for a in listed] == [
        (f"lead-{n}", "Ravel", f"lead-{n}") for n in (2, 1, 0)
    ]
    lead = owned["ticket:0"].assignments[0]
    by_key, by_name = world.assignments.owned_by([lead.key, "assignment:lead-0"]).values()
    assert [a.name for a in by_key.assignments] == [a.name for a in by_name.assignments] == ["scout-0"]
    assert kind_of(lambda: world.assignments.owned_by(["assignment:99"])) == (Kind.NOT_FOUND, "OWNER")


def test_the_list_is_narrowed_and_paged(world):
    for n in range(3):
        tell(world, f"lead-{n}", "x", Birth(role="lead", owner=f"ticket:{n}"))
    page = world.assignments.list(role="lead", limit=2, offset=1)
    assert ([a.name for a in page.assignments], page.total) == (["lead-1", "lead-0"], 3)
    assert world.assignments.list(role="scout").total == 0
    assert kind_of(lambda: world.assignments.list(limit=-1)) == (Kind.INVALID, "PAGE")


def test_the_list_of_the_archived_ones_and_of_the_others_page_and_count_as_the_whole_list_says(world):
    for n in range(4):
        tell(world, f"lead-{n}", "x", Birth(role="lead", owner=f"ticket:{n}"))
    for n in (0, 2):
        world.sessions.archive(world.assignments.get(f"lead-{n}").assignment.current.id)
    with world.ledger.lock:  # the session of `lead-3` goes to `lead-2`: one is left with none, the other has an archived one and this one
        world.ledger.db.execute("UPDATE sessions SET owner_ref='3' WHERE owner_kind='assignment' AND owner_ref='4'")
    whole = world.assignments.list(archived=None).assignments
    assert [(a.name, a.archived) for a in whole] == [("lead-3", False), ("lead-2", False), ("lead-1", False), ("lead-0", True)]
    for archived in (None, False, True):
        kept = [a.name for a in whole if archived is None or a.archived is archived]
        pages = [world.assignments.list(archived=archived, limit=2, offset=at) for at in (0, 2)]
        assert [a.name for page in pages for a in page.assignments] == kept
        assert {page.total for page in pages} == {len(kept)}


def test_the_migration_gives_an_agent_to_each_session_a_brick_above_owned_and_leaves_the_others(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(agent_brick.SCHEMA_V1)], migrate=True)
    rows = [
        ("s1", "lead-12", "2026-01-01", "ticket", "12", "lead", None),
        ("s2", "lead-12", "2026-01-02", "ticket", "12", "lead", "2026-01-03"),
        ("s3", "mine", "2026-01-04", "director", "", "", None),
        ("s4", "helper", "2026-01-05", "session", "s1", "", None),
        ("s5", "keeper-b", "2026-01-06", "project", "b", "keeper", None),
    ]
    for id, name, at, kind, ref, role, archived in rows:
        old.db.execute(
            "INSERT INTO sessions (id, name, started_at, owner_kind, owner_ref, requester_kind, status, role, model, archived_at)"
            " VALUES (?, ?, ?, ?, ?, 'director', 'done', ?, 'opus', ?)",
            (id, name, at, kind, ref, role, archived),
        )
    del old
    ledger = before_the_rekey(path)
    owners = dict(ledger.db.execute("SELECT id, owner_kind || ':' || owner_ref FROM sessions").fetchall())
    assert owners == {"s1": "assignment:1", "s2": "assignment:2", "s3": "director:", "s4": "session:s1", "s5": "assignment:3"}
    assignments = ledger.db.execute("SELECT id, name, role, owner_kind, owner_ref, model, born_at FROM assignments ORDER BY id").fetchall()
    assert [tuple(a) for a in assignments] == [
        (1, "lead-12", "lead", "ticket", "12", "opus", "2026-01-01"),
        (2, "lead-12", "lead", "ticket", "12", "opus", "2026-01-02"),
        (3, "keeper-b", "keeper", "project", "b", "opus", "2026-01-06"),
    ]
    new = ledger.db.execute(
        "INSERT INTO assignments (name, born_at, role, owner_kind, requester_kind) VALUES ('x', 't', 'r', 'director', 'director')"
    ).lastrowid
    assert new == 4


def test_the_migration_renames_agents_to_assignments_and_the_kind_of_their_owner(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(agent_brick.SCHEMA_V3)], migrate=True)
    old.db.execute("INSERT INTO agents (name, born_at, role, owner_kind, requester_kind) VALUES ('master', 't', 'm', 'ticket', 'director')")
    old.db.execute(
        "INSERT INTO agents (name, born_at, role, owner_kind, owner_ref, requester_kind) VALUES ('sub', 't', 's', 'agent', '1', 'director')"
    )
    old.db.execute(
        "INSERT INTO sessions (id, name, started_at, owner_kind, owner_ref, requester_kind, status, role, model)"
        " VALUES ('s1', 'master', 't', 'agent', '1', 'director', 'done', 'm', 'opus')"
    )
    del old
    ledger = open_ledger(path, migrate=True)
    assert [tuple(r) for r in ledger.db.execute("SELECT name, owner_kind, owner_ref FROM assignments ORDER BY id")] == [
        ("master", "ticket", ""),
        ("sub", "assignment", "1"),
    ]
    assert ledger.db.execute("SELECT owner_kind, owner_ref FROM sessions").fetchone()[:] == ("assignment", "1")
    assert ledger.db.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND name LIKE 'assignments_%'").fetchall() != []


def test_the_former_roles_folder_is_refused_saying_where_an_agent_is_written(world):
    (world.folder.parent / "roles").mkdir()
    (world.folder.parent / "roles" / "lead.toml").write_text('model = "opus"\n')
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    with pytest.raises(DomainError) as e:
        tell(world, "lead-1", "x", Birth(role="lead", owner="ticket:1"))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_AGENT")
    assert e.value.why == "roles/lead.toml ne se lit plus : l'agent s'écrit agents/lead.toml"


def test_an_agent_is_read_with_its_identity_its_assignments_and_its_versions_newest_first(world):
    declare(world, "lead", 'model = "sonnet"\nskills = ["tdd"]\n', persona='name = "Ravel"\nface = "imagery/ravel.png"\n')
    first = tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    world.agent.finish(first.run, cost=0.25)
    world.sessions.sweep()
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    declare(world, "lead", 'model = "opus"\nskills = ["tdd", "pr"]\n', persona='name = "Ravel"\nface = "imagery/ravel.png"\n')
    tell(world, "lead-9", "x", Birth(role="lead", owner="ticket:9"))
    d = world.assignments.agent("lead")
    assert (d.agent.id, d.agent.declared_by, d.agent.model, d.agent.skills, d.agent.name, d.agent.face) == (
        "lead",
        ["instance"],
        "opus",
        ["tdd", "pr"],
        "Ravel",
        "imagery/ravel.png",
    )
    assert (d.agent.assignments, d.agent.cost_usd) == (3, 0.25)
    assert [
        (a.name, a.owner, a.owner_name, a.current.name, a.cost_usd, a.archived, a.version)
        for a in world.assignments.trace.assignments("lead").assignments
    ] == [
        ("lead-9", "ticket:9", "ticket:9", "lead-9", 0.0, False, 2),
        ("lead-8", "ticket:8", "ticket:8", "lead-8", 0.0, False, 1),
        ("lead-7", "ticket:7", "ticket:7", "lead-7", 0.25, False, 1),
    ]
    assert [(v.number, v.assignments, v.cost_usd, v.declared) for v in d.versions] == [(2, 1, 0.0, True), (1, 2, 0.25, False)]
    assert (
        d.versions[1].since == world.assignments.trace.assignments("lead").assignments[2].born_at
        and d.versions[0].since == world.assignments.trace.assignments("lead").assignments[0].born_at
    )
    assert d.versions[0].fingerprint != d.versions[1].fingerprint and len(d.versions[0].fingerprint) == 12


def test_a_version_is_not_made_by_its_persona_its_face_its_model_its_effort_nor_the_way_its_file_is_written(world):
    declare(world, "lead", 'instructions = "Tu mènes."\nmodel = "sonnet"\n', persona='name = "Ravel"\nface = "imagery/ravel.png"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    declare(
        world,
        "lead",
        '# Ravel, en somme\nmodel = "opus"\neffort = "max"\ninstructions = """\nTu mènes.\n"""\n',
        persona='face = "imagery/ravel-2.png"\nname = "Maurice"\npersonality = "Précis."\n',
    )
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    tell(world, "lead-9", "x", Birth(role="lead", owner="ticket:9"))
    d = world.assignments.agent("lead")
    assert [a.version for a in world.assignments.trace.assignments("lead").assignments] == [1, 1, 1]
    assert [(v.number, v.assignments, v.declared) for v in d.versions] == [(1, 3, True)]


@pytest.mark.parametrize(
    "changed",
    [
        'instructions = "Tu mènes, puis tu relis."\n',
        'instructions = "Tu mènes."\nskills = ["tdd"]\n',
        'instructions = "Tu mènes."\nallowed_tools = ["Read"]\n',
        'instructions = "Tu mènes."\ndisallowed_tools = ["WebFetch"]\n',
        'instructions = "Tu mènes."\nallowed_tools = []\n',  # none of the tools is not all of them (unwritten)
    ],
)
def test_a_change_of_its_instructions_or_its_permissions_makes_a_version(world, changed):
    declare(world, "lead", 'instructions = "Tu mènes."\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    declare(world, "lead", changed)
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    assert [a.version for a in world.assignments.trace.assignments("lead").assignments] == [2, 1]


def test_the_missions_of_one_version_are_listed_with_their_own_total(world):
    declare(world, "lead", 'instructions = "Tu mènes."\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    tell(world, "lead-9", "x", Birth(role="lead", owner="ticket:9"))
    declare(world, "lead", 'instructions = "Tu mènes, puis tu relis."\n')
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    one = world.assignments.trace.assignments("lead", version=1)
    two = world.assignments.trace.assignments("lead", version=2)
    assert ([a.name for a in one.assignments], one.total) == (["lead-9", "lead-7"], 2)
    assert ([a.name for a in two.assignments], two.total) == (["lead-8"], 1)
    with pytest.raises(Exception, match="VERSION"):
        world.assignments.trace.assignments("lead", version=3)


def test_a_version_says_its_instructions_and_its_permissions_as_its_missions_kept_them(world):
    declare(world, "lead", 'instructions = "Tu mènes."\nskills = ["tdd"]\ndisallowed_tools = ["WebFetch"]\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    declare(world, "lead", 'instructions = "Tu mènes, puis tu relis."\nallowed_tools = ["Read", "Edit"]\n')
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    declare(world, "lead", 'instructions = "Tu ne mènes plus."\n')
    one, two = reversed(world.assignments.agent("lead").versions)
    assert (one.instructions, one.skills, one.allowed_tools, one.disallowed_tools) == ("Tu mènes.", ["tdd"], None, ["WebFetch"])
    assert (two.instructions, two.skills, two.allowed_tools, two.disallowed_tools) == (
        "Tu mènes, puis tu relis.",
        [],
        ["Edit", "Read"],
        None,
    )


def test_the_order_of_a_list_of_permissions_makes_no_version(world):
    declare(world, "lead", 'skills = ["tdd", "pr"]\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    declare(world, "lead", 'skills = ["pr", "tdd"]\n')
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    assert [a.version for a in world.assignments.trace.assignments("lead").assignments] == [1, 1]


def test_an_assignment_keeps_the_agent_it_was_born_of_whole(world):
    declare(world, "lead", 'instructions = "Tu mènes."\nmodel = "opus"\nskills = ["pr"]\n', persona='name = "Ravel"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    kept = json.loads(world.ledger.db.execute("SELECT agent FROM assignments WHERE name = 'lead-7'").fetchone()[0])
    assert kept == {
        "id": "lead",
        "instructions": "Tu mènes.",
        "skills": ["pr"],
        "mcp": None,
        "hooks": None,
        "allowed_tools": None,
        "disallowed_tools": None,
        "model": "opus",
        "effort": None,
        "harness": None,
        "department": None,
        "brief": None,
        "owns": None,
    }  # no persona, no title: who plays it is read from the files of the day at each launch (ADR 0096)


def unkept(world, name, tmp_path):
    """As an assignment born before its agent was kept (agent.SCHEMA_V4): its words for Claude Code alone, as the translation of its
    kit gives them (a row of before wrote them in `args`, which nothing writes now)."""
    claude = ClaudeLocal(tmp_path / "logs", work=None, claude_dir=tmp_path / "claude")  # type: ignore[arg-type]
    row = world.ledger.db.execute("SELECT kit FROM assignments WHERE name = ?", (name,)).fetchone()
    words = json.dumps(claude.translate(Kit.model_validate_json(row[0])), ensure_ascii=False)
    world.ledger.db.execute("UPDATE assignments SET agent = '', kit = '', args = ? WHERE name = ?", (words, name))


def test_an_assignment_born_before_its_agent_was_kept_is_read_from_its_words_for_claude_code(world, tmp_path):
    declare(world, "lead", 'instructions = "Tu mènes."\nskills = ["tdd"]\nallowed_tools = ["Read"]\nmodel = "opus"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    unkept(world, "lead-7", tmp_path)
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    declare(world, "lead", 'instructions = "Tu mènes."\nskills = ["tdd"]\nallowed_tools = ["Read", "Bash"]\n')
    tell(world, "lead-9", "x", Birth(role="lead", owner="ticket:9"))
    unkept(world, "lead-9", tmp_path)
    assert [a.version for a in world.assignments.trace.assignments("lead").assignments] == [2, 1, 1]


def test_an_assignment_born_before_its_agent_was_kept_with_a_persona_is_a_version_of_its_own(world, tmp_path):
    declare(world, "lead", 'instructions = "Tu mènes."\n', persona='name = "Ravel"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    unkept(world, "lead-7", tmp_path)  # its instructions are read as it received them, after who it presents itself as
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    assert [a.version for a in world.assignments.trace.assignments("lead").assignments] == [2, 1]


def test_an_agent_of_more_assignments_than_a_query_may_name_is_read_whole(world):
    for n in range(1001):  # a handler's, one per owner: more owners than one expression of SQLite may name (1000)
        world.assignments.birth(f"lead-{n}", Birth(role="lead", owner=f"ticket:{n}"))
    tell(world, "lead-1000", "x")
    page = world.assignments.trace.assignments("lead", limit=2)
    assert (page.total, [a.name for a in page.assignments], page.assignments[1].current) == (1001, ["lead-1000", "lead-999"], None)
    assert page.assignments[0].current.name == "lead-1000"
    assert world.assignments.agent("lead").counts.missions == 1001


def test_an_agent_adopted_before_any_declaration_and_one_born_bare_are_one_version(world):
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    world.ledger.db.execute("UPDATE assignments SET args = '', agent = '' WHERE name = 'lead-7'")  # as adopted, before ADR 0032
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    assert [(v.number, v.assignments) for v in world.assignments.agent("lead").versions] == [(1, 2)]


def holding(agent, scope="ticket:7", label="Chef"):
    return agent_brick.AgentPost(
        agent=agent,
        scope=scope,
        scope_name=scope.replace("ticket:", "Le ticket "),
        post=label,
        function="chief",
    )


def test_an_agent_shows_the_posts_it_holds_as_the_brick_above_says_them(world):
    held = holding("lead")
    declare(world, "scout", "")
    world.assignments = agent_brick.Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        posts=lambda: [held, holding("other")],
    )
    assert world.assignments.agent("lead").posts == [held] and world.assignments.agent("scout").posts == []
    # an agent with no file that no assignment plays is known by the post it holds
    assert [p.agent for p in world.assignments.agent("other").posts] == ["other"]
    assert world.assignments.trace.assignments("other").total == world.assignments.trace.delegations("other").given == 0


def test_an_agent_whose_file_is_gone_is_still_read_by_its_assignments_and_listed_declared_by_nobody(world):
    declare(world, "scout", 'model = "opus"\n')
    tell(world, "scout-7", "x", Birth(role="scout", owner="ticket:7"))
    (world.folder.parent / "agents" / "scout.toml").unlink()
    d = world.assignments.agent("scout")
    assert (d.agent.declared_by, d.agent.model, d.agent.assignments) == ([], "", 1) and [
        a.name for a in world.assignments.trace.assignments("scout").assignments
    ] == ["scout-7"]
    assert [(v.number, v.declared) for v in d.versions] == [(1, False)]
    assert [(r.id, r.declared_by, r.assignments) for r in world.assignments.agents().agents] == [("scout", [], 1)]


def test_an_agent_nobody_declares_and_no_assignment_plays_is_not_found_and_a_malformed_id_is_invalid(world):
    assert kind_of(lambda: world.assignments.agent("personne")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.assignments.agent("Pas un id")) == (Kind.INVALID, "AGENT")
    declare(world, "lead", 'modele = "opus"\n')
    d = world.assignments.agent("lead")
    assert (d.agent.declared_by, world.assignments.trace.assignments("lead").assignments, d.versions) == (
        [],
        [],
        [],
    ) and "clé inconnue" in d.agent.error


def test_the_instances_declaration_is_the_one_read(world):
    declare(world, "lead", 'instructions = "Tu mènes."\nmodel = "sonnet"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    d = world.assignments.agent("lead")
    assert (d.agent.declared_by, d.agent.model, d.agent.instructions) == (["instance"], "sonnet", "Tu mènes.")
    assert [(v.number, v.declared) for v in d.versions] == [(1, True)]


def test_the_face_is_the_image_its_persona_names_in_the_instances_repository(world):
    repository = world.folder.parent
    declare(world, "lead", "", persona='name = "Ravel"\nface = "imagery/ravel.png"\n')
    assert kind_of(lambda: world.assignments.face("lead")) == (Kind.NOT_FOUND, "NO_FACE")
    (repository / "imagery").mkdir()
    (repository / "imagery" / "ravel.png").write_bytes(b"\x89PNG")
    assert world.assignments.face("lead").read_bytes() == b"\x89PNG"
    declare(world, "scribe", 'effort = "low"\n')
    assert kind_of(lambda: world.assignments.face("scribe")) == (Kind.NOT_FOUND, "NO_FACE")
    assert kind_of(lambda: world.assignments.face("personne")) == (Kind.NOT_FOUND, "NO_FACE")
    assert kind_of(lambda: world.assignments.face("Pas un id")) == (Kind.INVALID, "AGENT")


def test_a_face_that_leaves_the_repository_or_is_no_image_is_refused(world, tmp_path):
    repository = world.folder.parent
    outside = tmp_path.parent / f"{tmp_path.name}-outside.png"
    outside.write_bytes(b"\x89PNG")
    (repository / "imagery").mkdir(parents=True)
    (repository / "imagery" / "out.png").symlink_to(outside)  # a path the grammar lets through, a file outside the repository
    declare(world, "lead", "", persona='name = "Ravel"\nface = "imagery/out.png"\n')
    assert kind_of(lambda: world.assignments.face("lead")) == (Kind.INVALID, "FACE")
    (repository / "notes.txt").write_text("secret")
    declare(world, "lead", "", persona='name = "Ravel"\nface = "notes.txt"\n')
    assert kind_of(lambda: world.assignments.face("lead")) == (Kind.INVALID, "FACE")


def played(world, name="lead-7", role="lead"):
    tell(world, name, "go", Birth(role=role, owner="ticket:7"))
    return world.assignments.get(name).assignment


def test_the_persona_of_an_assignment_is_its_agents_name_and_face_read_from_its_file_today(world):
    declare(world, "lead", "", persona='name = "Ravel"\nface = "imagery/ravel.png"\n')
    a = played(world)
    p = world.assignments.persona(world.sessions.get("lead-7").session.owner)
    assert (p.id, p.name, p.has_face) == ("lead", "Ravel", True)
    assert world.assignments.persona(a.key) == p
    declare(world, "lead", "", persona='name = "Satie"\n')
    p = world.assignments.persona(a.key)
    assert (p.name, p.has_face) == ("Satie", False)


def test_a_persona_read_again_opens_nothing_even_just_after_its_file_was_written(world):
    declare(world, "lead", "", persona='name = "Ravel"\nface = "imagery/ravel.png"\n')
    a = played(world)
    world.assignments.persona(a.key)
    with touching() as touched:
        p = world.assignments.persona(a.key)
    assert (p.name, p.has_face, touched) == ("Ravel", True, [])


def test_the_persona_carries_the_role_and_its_description_read_with_the_names_and_opening_nothing(world):
    declare(world, "lead", 'title = "Product Owner"\ndescription = "Tient le cap."\n', persona='name = "Ravel"\n')
    a = played(world)
    world.assignments.persona(a.key)
    with touching() as touched:
        p = world.assignments.persona(a.key)
    assert (p.title, p.description, touched) == ("Product Owner", "Tient le cap.", [])
    declare(world, "lead", "", persona='name = "Ravel"\n')
    p = world.assignments.persona(a.key)
    assert (p.title, p.description) == ("", "")


def test_an_agent_without_a_persona_is_shown_by_its_id_with_no_face(world):
    a = played(world)
    p = world.assignments.persona(a.key)
    assert (p.id, p.name, p.has_face) == ("lead", "lead", False)


def test_a_file_that_does_not_read_raises_nothing_and_the_cast_still_names_its_persona(world):
    declare(world, "lead", "", persona='name = "Chef"\n')
    a = played(world)
    assert world.assignments.persona(a.key).name == "Chef"
    declare(world, "lead", "modele = 1\n")  # does not read: nothing raised, and who plays it is `cast.toml`'s, not the file's
    p = world.assignments.persona(a.key)
    assert (p.name, p.has_face) == ("Chef", False)


def test_an_archived_assignment_still_has_its_persona(world):
    declare(world, "lead", "", persona='name = "Ravel"\n')
    told = tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))
    world.sessions.archive(told.session)
    a = world.assignments.get("lead-7").assignment
    assert a.archived and world.assignments.persona(a.key).name == "Ravel"


def test_an_owner_that_is_no_assignment_has_no_persona_and_an_assignment_there_is_none_of_is_not_found(world):
    played(world)
    for owner in ("director", "session:x", "ticket:7", "lead-7", ""):
        assert world.assignments.persona(owner) is None
    assert kind_of(lambda: world.assignments.persona("assignment:99")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_an_agent_is_read_with_its_department(world):
    declare(world, "ravel", 'department = "Tech"\n', persona='name = "Maurice Ravel"\n')
    declare(world, "satie", 'department = "Tech"\n')
    declare(world, "faure", "")
    faure, ravel, satie = world.assignments.agents().agents
    assert (ravel.department, satie.department, faure.department) == ("Tech", "Tech", "")
    assert not hasattr(satie, "reports_to") and not hasattr(satie, "line_error")
    assert world.assignments.agent("satie").agent.department == "Tech"


def test_the_listing_gathers_the_agents_by_department_by_name_those_without_one_last(world):
    declare(world, "ravel", 'department = "Tech"\n')
    declare(world, "satie", 'department = "Tech"\n')
    declare(world, "faure", 'department = "Produit"\n')
    declare(world, "lili", "")
    listing = world.assignments.agents()
    assert not hasattr(listing, "tree")
    assert [(g.department, g.agents) for g in listing.departments] == [
        ("Produit", ["faure"]),
        ("Tech", ["ravel", "satie"]),
        ("", ["lili"]),
    ]


def test_the_agents_of_a_department_are_ordered_by_their_shown_name_then_by_id(world):
    declare(world, "a", 'department = "Tech"\n', persona='name = "Zoé"\n')
    declare(world, "b", 'department = "Tech"\n', persona='name = "Anna"\n')
    declare(world, "d", 'department = "Tech"\n', persona='name = "Anna"\n')
    declare(world, "c", 'department = "Tech"\n')
    [tech] = world.assignments.agents().departments
    assert tech.agents == ["b", "d", "c", "a"]


def test_a_brief_makes_a_version(world):
    declare(world, "lead", 'instructions = "Tu mènes."\n')
    tell(world, "lead-1", "x", Birth(role="lead", owner="ticket:1"))
    declare(world, "lead", 'instructions = "Tu mènes."\nbrief = "Commence par relire."\n')
    tell(world, "lead-2", "x", Birth(role="lead", owner="ticket:2"))
    assert [a.version for a in world.assignments.trace.assignments("lead").assignments] == [2, 1]


def test_an_agents_brief_opens_its_first_message_before_the_data_a_birth_brings(world):
    declare(world, "lead", 'brief = "Tu es le chef du ticket."\n')
    told = tell(world, "lead-1", "go", Birth(role="lead", owner="ticket:1", brief="Le ticket 12."))
    body = world.sessions.get(told.session).messages[0].body
    assert body.index("Tu es le chef du ticket.") < body.index("Le ticket 12.") < body.index("go")


def test_a_keeper_keeps_its_block_and_the_others_are_told_one_line_that_points_to_the_command(world):
    declare(world, "architect", 'owns = ["docs/architecture/", { path = "instance:roadmap", mode = "strict" }]\n')
    declare(world, "lead", "")
    keeper = world.sessions.get(tell(world, "arch-1", "go", Birth(role="architect", owner="ticket:1")).session).messages[0].body
    other = world.sessions.get(tell(world, "lead-1", "go", Birth(role="lead", owner="ticket:2")).session).messages[0].body
    assert "Documents que tu gardes" in keeper and "- repo:docs/architecture (partagé" in keeper and "- instance:roadmap (strict" in keeper
    assert "debussy agent documents" not in keeper
    pointer = [line for line in other.splitlines() if "debussy agent documents" in line]
    assert len(pointer) == 1 and "ton équipe" in pointer[0]
    assert "Documents que tu gardes" not in other
    for told in ("docs/architecture", "roadmap", "architect", "poste"):
        assert told not in other.split("go")[0]


def test_the_documents_kept_are_told_after_the_mission_and_before_the_line_to_debussy_help(world):
    declare(world, "architect", 'brief = "Tu es l\'architecte."\nowns = ["docs/architecture/"]\n')
    declare(world, "lead", 'brief = "Tu mènes."\n')
    for role, documents in (("architect", "Documents que tu gardes"), ("lead", "debussy agent documents")):
        birth = Birth(role=role, owner="ticket:1", brief="Le ticket 12.")
        body = world.sessions.get(tell(world, f"{role}-1", "go", birth).session).messages[0].body
        assert body.startswith("Tu ")
        assert body.index("Le ticket 12.") < body.index(documents) < body.index("debussy help")


def test_every_first_message_ends_its_pointers_on_the_line_to_debussy_help(world):
    declare(world, "lead", 'brief = "Tu mènes."\n')
    declare(world, "architect", 'owns = ["docs/architecture/"]\n')
    for role in ("lead", "architect"):
        body = world.sessions.get(tell(world, f"{role}-1", "go", Birth(role=role, owner="ticket:1")).session).messages[0].body
        lines = [line for line in body.splitlines() if "debussy help" in line]
        assert lines == ["Si tu hésites sur la commande à lancer : `debussy help`."]


def test_nothing_is_told_of_documents_when_no_agent_keeps_any(world):
    declare(world, "lead", 'brief = "Tu mènes."\n')
    body = world.sessions.get(tell(world, "lead-1", "go", Birth(role="lead", owner="ticket:1")).session).messages[0].body
    assert "gardé" not in body


def test_a_conflict_of_kept_paths_refuses_both_agents_naming_both_and_the_listing_says_so(world):
    declare(world, "architect", 'owns = ["repo:docs/"]\n')
    declare(world, "designer", 'owns = ["repo:docs/design"]\n')
    declare(world, "po", 'owns = ["instance:docs"]\n')
    with pytest.raises(DomainError) as e:
        tell(world, "d-1", "go", Birth(role="designer", owner="ticket:1"))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_AGENT")
    assert "architect" in e.value.why and "designer" in e.value.why
    errors = {a.id: a.error for a in world.assignments.agents().agents}
    assert "architect" in errors["architect"] and "designer" in errors["architect"] and errors["po"] == ""
    tell(world, "po-1", "go", Birth(role="po", owner="ticket:2"))


def test_kept_paths_conflict_by_folder_not_by_letters_and_the_same_path_conflicts(world):
    declare(world, "a", 'owns = ["docs", "docs/x"]\n')
    declare(world, "b", 'owns = ["docs2", "instance:docs"]\n')
    assert {x.id: x.error for x in world.assignments.agents().agents} == {"a": "", "b": ""}
    declare(world, "c", 'owns = ["docs/x/"]\n')
    errors = {x.id: x.error for x in world.assignments.agents().agents}
    assert errors["b"] == "" and errors["a"] == errors["c"] and "a garde repo:docs" in errors["a"] and "c garde repo:docs/x" in errors["a"]


def test_the_harness_an_agent_declares_is_the_one_its_session_is_started_on(world):
    declare(world, "lead", 'harness = "vibe"\nmodel = "mistral-medium-3.5"\n')
    tell(world, "lead-7", "Commence.", LEAD)
    assert world.sessions.get("lead-7").session.harness == "vibe"
    assert world.agent.launches[-1][0].harness == "vibe"


def test_an_agent_that_declares_no_harness_runs_on_claude_code(world):
    declare(world, "lead", 'model = "opus"\n')
    tell(world, "lead-8", "Commence.", LEAD)
    assert world.sessions.get("lead-8").session.harness == "claude"


def test_an_agent_says_its_short_title_and_without_one_none_is_made_up(world):
    declare(world, "lead", 'title = "Designer UX/UI"\n', persona='name = "Ravel"\n')
    declare(world, "scribe", "", persona='name = "Satie"\n')
    lead, scribe = world.assignments.agents().agents
    assert (lead.title, scribe.title) == ("Designer UX/UI", "")


def test_an_agent_says_its_description_and_without_one_none_is_made_up(world):
    declare(world, "lead", 'description = "Dessine les écrans.\\nPense aux usages."\n', persona='name = "Ravel"\n')
    declare(world, "scribe", "", persona='name = "Satie"\n')
    lead, scribe = world.assignments.agents().agents
    assert (lead.description, scribe.description) == ("Dessine les écrans.\nPense aux usages.", "")


@pytest.mark.proves("638:C6")
def test_what_an_owner_has_keeps_its_archived_agents_unless_asked_for_those_on_duty(world):
    gone = tell(world, "gone", "x", Birth(role="lead", owner="ticket:7"))
    world.sessions.archive(gone.session)
    first = tell(world, "kept", "x", Birth(role="lead", owner="ticket:7"))
    world.agent.usage(first.run, used=160_000, window=200_000)
    world.agent.finish(first.run)
    world.sessions.sweep()
    second = tell(world, "kept", "y")  # past its threshold: a new session, the old one behind it
    assert second.session != first.session
    world.sessions.archive(first.session)

    def names(owned):
        return [a.name for a in owned.assignments]

    assert names(world.assignments.owned_by(["ticket:7"])["ticket:7"]) == ["kept", "gone"]
    live = world.assignments.owned_by(["ticket:7"], archived=False)["ticket:7"]
    assert names(live) == ["kept"] and sorted(s.id for s in live.sessions) == sorted([first.session, second.session])
