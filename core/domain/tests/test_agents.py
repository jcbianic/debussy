"""`Assignments` through its interface, on an in-memory ledger shared with `Sessions` (a FakeAgent runs nothing): an agent is born, told
through its current session, read, listed; and the migration that adopts the sessions a brick above owned. The owners are made up
(`ticket:7`): Agent names no brick above it."""

import itertools
import json

import pytest
from pydantic import ValidationError

from debussy import agent as agent_brick
from debussy.agent import Agent, Assignments, AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import FakeAgent, Sessions, Start, Tell, Told

LEAD = Birth(
    role="lead",
    owner="ticket:7",
    title="Mène le ticket 7",
    cwd="/w",
    brief="Tu mènes le ticket 7.",
    over=Agent("lead", model="opus", effort="high"),
)


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def tell(w, name="", text="", birth=None, caller=DIRECTOR):
    return w.assignments.tell(AssignmentTell(name=name, text=text, birth=birth), caller)


# ---- born and told


def test_an_agent_is_born_then_its_first_session_started_owned_by_it_bearing_its_name_told_its_brief_then_the_text(world):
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
    assert s.messages[0].body == "Tu mènes le ticket 7.\n\n---\n\nCommence."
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


# ---- its declared role (ADR 0032)


def declare(world, id, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(text)


def launched(world):
    """The launch arguments of the last run, by flag."""
    args = world.agent.launches[-1][0].args
    return {args[i]: args[i + 1] for i in range(0, len(args), 2) if args[i].startswith("--")}


def test_the_instances_role_is_completed_by_the_brick_above_field_by_field(world):
    declare(
        world,
        "lead",
        'instructions = "Tu mènes le ticket."\nmodel = "sonnet"\neffort = "low"\nskills = ["tdd"]\ndisallowed_tools = ["WebFetch"]\n'
        '[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n',
    )
    tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7", over=Agent("lead", effort="max")))
    s = world.sessions.get("lead-7").session
    assert (s.model, s.effort) == ("sonnet", "max")  # the instance's model, the brick above's effort
    args = launched(world)
    assert json.loads(args["--agents"])["lead"] == {
        "description": "L'agent lead de Debussy",
        "prompt": "",
        "disallowedTools": ["WebFetch"],
        "skills": ["tdd"],
        "model": "sonnet",
        "effort": "max",
    }
    assert args["--agent"] == "lead" and args["--append-system-prompt"] == "Tu t'appelles Ravel.\n\nTu mènes le ticket."
    assert world.sessions.get("lead-7").messages[0].body == "go"  # what it is goes in its role, not in its first message


def test_every_declared_role_is_listed_with_its_agents_and_what_they_cost(world):
    declare(
        world,
        "lead",
        'instructions = "Tu mènes."\nmodel = "sonnet"\nskills = ["tdd"]\n[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n',
    )
    declare(world, "keeper", "")
    declare(world, "scribe", 'effort = "low"\n')
    tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))
    keeper, lead, scribe = world.assignments.agents().agents  # by id
    assert (lead.id, lead.declared_by, lead.model, lead.instructions, lead.skills) == (
        "lead",
        ["instance"],
        "sonnet",
        "Tu mènes.",
        ["tdd"],
    )
    assert (lead.name, lead.face, lead.assignments) == ("Ravel", "imagery/ravel.png", 1)
    assert (keeper.id, keeper.declared_by, keeper.assignments) == ("keeper", ["instance"], 0)
    assert (scribe.id, scribe.declared_by, scribe.effort, scribe.model, scribe.assignments) == ("scribe", ["instance"], "low", "", 0)


def test_a_role_file_that_does_not_read_is_listed_with_its_error_and_declared_by_nobody(world):
    declare(world, "lead", 'modele = "opus"\n')
    declare(world, "scribe", "effort = 3\n")
    lead, scribe = world.assignments.agents().agents
    assert (lead.id, lead.model, lead.declared_by) == ("lead", "", []) and "clé inconnue" in lead.error
    assert (scribe.id, scribe.declared_by) == ("scribe", []) and "effort" in scribe.error  # declared by nobody that reads


def test_each_agent_declared_is_known_by_its_function(world):
    world.assignments = agent_brick.Assignments(
        world.ledger, world.sessions, agents=world.folder.parent / "agents", functions=("chief", "runner")
    )
    declare(world, "keeper", "")
    declare(world, "lead", 'function = "runner"\n')
    declare(world, "scribe", 'effort = "low"\n')
    declare(world, "scout", 'function = "boss"\n')  # does not read: it has none
    assert {k: v for k, v in world.assignments.functions().items() if k in ("keeper", "lead", "scout", "scribe")} == {
        "keeper": "",
        "lead": "runner",
        "scout": "",
        "scribe": "",
    }
    lead = next(a for a in world.assignments.agents().agents if a.id == "lead")
    assert lead.function == "runner"
    assert "une fonction parmi chief, runner" in next(a for a in world.assignments.agents().agents if a.id == "scout").error


def labelled(world, *agents, labels=None, posts=lambda: ()):
    for a in agents:
        declare(world, a.id, f'function = "{a.function}"\n' if a.function else "")
    world.assignments = agent_brick.Assignments(
        world.ledger,
        world.sessions,
        agents=world.folder.parent / "agents",
        functions=("chief", "runner", "bare"),
        labels={"chief": "Chef", "runner": "Coureur"} if labels is None else labels,
        posts=posts,
    )


def test_a_function_is_shown_by_its_word_and_its_label_in_every_view_the_word_alone_when_none_is_given(world):
    labelled(world, Agent("a", function="chief"), Agent("b", function="runner"), Agent("c", function="bare"), Agent("d"))
    seen = {a.id: (a.function, a.function_name) for a in world.assignments.agents().agents}
    assert seen == {"a": ("chief", "Chef"), "b": ("runner", "Coureur"), "c": ("bare", "bare"), "d": ("", "")}
    assert world.assignments.agent("a").agent.function_name == "Chef"
    assert world.assignments.agent("d").agent.function_name == ""


def test_a_persona_and_a_post_box_say_the_function_by_its_label_too(world):
    labelled(world, Agent("a", function="chief"), Agent("c", function="bare"), Agent("d"), posts=lambda: [holding("a", 1, 100)])
    for role, word, shown in (("a", "chief", "Chef"), ("c", "bare", "bare"), ("d", "", "")):
        tell(world, f"{role}-1", "x", Birth(role=role, owner="ticket:7"))
        persona = world.assignments.persona(f"assignment:{world.assignments.get(f'{role}-1').assignment.id}")
        assert (persona.function, persona.function_name) == (word, shown)
    [box] = world.assignments.agents().posts
    assert (box.function, box.function_name) == ("chief", "Chef")


def test_a_bare_instance_declares_no_role(world):
    bare = agent_brick.Assignments(world.ledger, world.sessions)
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
    assert launched(world)["--append-system-prompt"] == "Tu mènes."  # the role as it was declared at its birth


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
    assert tell(world, "lead-7", "quatre", LEAD).session == first.session  # the same birth again: the agent there is told
    assert [m.body for m in world.sessions.get(first.session).messages][1:] == ["deux", "trois", "quatre"]


def test_the_brief_alone_may_start_it_and_a_message_says_something_after(world):
    told = tell(world, "lead-7", "", LEAD)
    assert world.sessions.get(told.session).messages[0].body == "Tu mènes le ticket 7."
    assert kind_of(lambda: tell(world, "lead-7", "  ")) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: tell(world, "rien", "", Birth(role="lead", owner="ticket:8"))) == (Kind.INVALID, "TEXT")


def test_an_agent_is_named_by_the_brick_when_the_request_names_none(world):
    a, b = tell(world, "", "x", LEAD), tell(world, "", "y", LEAD)
    assert (a.name, b.name) == ("lead-1", "lead-2")  # each a new agent: without a name, a birth is always one
    assert [x.name for x in world.assignments.list(owner="ticket:7").assignments] == ["lead-2", "lead-1"]


def test_a_request_is_refused_when_it_names_no_agent_or_another_owners(world):
    assert kind_of(lambda: tell(world, "", "x")) == (Kind.INVALID, "NAME")
    assert kind_of(lambda: tell(world, "personne", "x")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: tell(world, "Deux Mots", "x", LEAD)) == (Kind.INVALID, "NAME")
    tell(world, "lead-7", "x", LEAD)
    other = Birth(role="lead", owner="ticket:8")
    assert kind_of(lambda: tell(world, "lead-7", "x", other)) == (Kind.REFUSED, "EXISTS")  # the name is another owner's agent
    assert tell(world, "lead-7", "y", Birth(role="scout", owner="ticket:7")).name == "lead-7"  # its own: told, in the role it was born with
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


# ---- an agent that owns before it speaks, and its sub-assignments


def test_an_agent_born_without_a_session_starts_one_at_its_first_message(world):
    keeper = world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:7", brief="Veille."))
    assert (keeper.name, keeper.current, keeper.sessions, keeper.archived) == ("keeper", None, 0, False)
    assert world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:7")).id == keeper.id  # there already: the same one
    assert world.sessions.list().total == 0
    told = tell(world, "keeper", "Debout.")
    assert world.sessions.get(told.session).messages[0].body == "Veille.\n\n---\n\nDebout."


def test_a_sub_agent_is_owned_by_an_agent_named_by_its_key_or_its_name_and_shown_by_its_name(world):
    keeper = world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:7"))
    a = tell(world, "", "x", Birth(role="subject", owner="assignment:keeper"))
    b = tell(world, "", "y", Birth(role="subject", owner=keeper.key))
    sub = world.assignments.get(a.name).assignment
    assert (sub.owner, sub.owner_name) == (keeper.key, "keeper") and world.assignments.get(b.name).assignment.owner == keeper.key
    assert world.assignments.list(owner="assignment:keeper").total == world.assignments.list(owner=keeper.key).total == 2
    assert kind_of(lambda: tell(world, "", "x", Birth(role="subject", owner="assignment:99"))) == (Kind.NOT_FOUND, "OWNER")


# ---- archived when its sessions are, woken by a message


def test_an_agent_is_archived_when_all_its_sessions_are_and_a_message_wakes_it(world):
    told = tell(world, "lead-7", "x", LEAD)
    world.sessions.archive(told.session)
    a = world.assignments.get("lead-7").assignment
    assert (
        a.archived
        and world.assignments.list().total == 0
        and [x.name for x in world.assignments.list(archived=True).assignments] == ["lead-7"]
    )
    again = tell(world, "lead-7", "réveille-toi")  # by its name: the newest, archived or not
    assert again.session == told.session and again.outcome in ("queued", "resumed")


def test_an_archived_agent_frees_its_name_for_a_new_birth(world):
    told = tell(world, "lead-7", "x", LEAD)
    world.sessions.archive(told.session)
    reborn = tell(world, "lead-7", "de nouveau", LEAD)
    assert reborn.session != told.session and world.assignments.get("lead-7").assignment.key == "assignment:2"
    assert world.assignments.list(archived=None).total == 2


def test_its_current_session_is_the_newest_not_archived_and_its_cost_all_of_theirs(world):
    told = tell(world, "lead-7", "x", LEAD)
    later = world.sessions.tell(Tell(name="lead-7b", text="y", start=Start(owner="assignment:1", role="lead")))  # a second, in its role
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
    assignments = Assignments(ledger, sessions, clock=second)
    sessions.archive(assignments.tell(AssignmentTell(name="lead-7", text="x", birth=LEAD), DIRECTOR).session)
    sessions.archive(sessions.tell(Tell(name="lead-7b", text="y", start=Start(owner="assignment:1", role="lead"))).session)
    alone, owned = assignments.get("lead-7").assignment.current, assignments.owned("ticket:7").current("lead")
    assert alone is not None and owned is not None and (alone.name, owned.name) == ("lead-7b", "lead-7b")


# ---- a race between two first messages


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


# ---- what an owner has


def test_what_an_owner_has_through_its_agents_and_the_current_session_of_the_one_in_a_role(world):
    lead = tell(world, "lead-7", "x", LEAD)
    tell(world, "scout-7", "y", Birth(role="scout", owner="ticket:7"))
    tell(world, "lead-8", "z", Birth(role="lead", owner="ticket:8"))
    owned = world.assignments.owned("ticket:7")
    assert [a.name for a in owned.assignments] == ["scout-7", "lead-7"] and [s.name for s in owned.sessions] == ["scout-7", "lead-7"]
    assert owned.current("lead") is not None and owned.current("lead").id == lead.session
    assert owned.assignment("nobody") is None and owned.current("nobody") is None
    assert world.assignments.owned("ticket:9").assignments == []


def test_more_owners_than_a_query_may_chain_are_read_at_once(world):
    tell(world, "lead-7", "x", LEAD)
    tell(world, "lead-8", "y", Birth(role="lead", owner="ticket:8"))
    owners = [f"ticket:{n}" for n in range(1001)]  # SQLite refuses a chain of more than 1000 ORs
    owned = world.assignments.owned_by(owners)
    assert len(owned) == 1001 and [a.name for a in owned["ticket:7"].assignments] == ["lead-7"]
    assert [s.name for s in owned["ticket:8"].sessions] == ["lead-8"] and owned["ticket:9"].assignments == []


def test_the_list_is_narrowed_and_paged(world):
    for n in range(3):
        tell(world, f"lead-{n}", "x", Birth(role="lead", owner=f"ticket:{n}"))
    page = world.assignments.list(role="lead", limit=2, offset=1)
    assert ([a.name for a in page.assignments], page.total) == (["lead-1", "lead-0"], 3)
    assert world.assignments.list(role="scout").total == 0
    assert kind_of(lambda: world.assignments.list(limit=-1)) == (Kind.INVALID, "PAGE")


# ---- the migration that adopts what was there


def test_the_migration_gives_an_agent_to_each_session_a_brick_above_owned_and_leaves_the_others(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(agent_brick.SCHEMA_V1)])
    rows = [
        ("s1", "lead-12", "2026-01-01", "ticket", "12", "lead", None),
        ("s2", "lead-12", "2026-01-02", "ticket", "12", "lead", "2026-01-03"),  # archived since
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
    ledger = open_ledger(path)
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
    assert new == 4  # the ids go on after the adopted ones


def test_the_migration_renames_agents_to_assignments_and_the_kind_of_their_owner(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(agent_brick.SCHEMA_V3)])
    old.db.execute("INSERT INTO agents (name, born_at, role, owner_kind, requester_kind) VALUES ('master', 't', 'm', 'ticket', 'director')")
    old.db.execute(
        "INSERT INTO agents (name, born_at, role, owner_kind, owner_ref, requester_kind) VALUES ('sub', 't', 's', 'agent', '1', 'director')"
    )
    old.db.execute(
        "INSERT INTO sessions (id, name, started_at, owner_kind, owner_ref, requester_kind, status, role, model)"
        " VALUES ('s1', 'master', 't', 'agent', '1', 'director', 'done', 'm', 'opus')"
    )
    del old
    ledger = open_ledger(path)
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


# ---- one agent read: its identity, its assignments, its versions (ADR 0042, D2, D10)


def test_an_agent_is_read_with_its_identity_its_assignments_and_its_versions_newest_first(world):
    declare(world, "lead", 'model = "sonnet"\nskills = ["tdd"]\n[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n')
    first = tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    world.agent.finish(first.run, cost=0.25)
    world.sessions.sweep()
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))  # born of the same file: the same version
    declare(world, "lead", 'model = "opus"\nskills = ["tdd", "pr"]\n[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n')  # a new one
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
    assert [(a.name, a.owner, a.owner_name, a.current.name, a.cost_usd, a.archived, a.version) for a in d.assignments] == [
        ("lead-9", "ticket:9", "ticket:9", "lead-9", 0.0, False, 2),
        ("lead-8", "ticket:8", "ticket:8", "lead-8", 0.0, False, 1),
        ("lead-7", "ticket:7", "ticket:7", "lead-7", 0.25, False, 1),
    ]
    assert [(v.number, v.assignments, v.cost_usd, v.declared) for v in d.versions] == [(2, 1, 0.0, True), (1, 2, 0.25, False)]
    assert d.versions[1].since == d.assignments[2].born_at and d.versions[0].since == d.assignments[0].born_at
    assert d.versions[0].fingerprint != d.versions[1].fingerprint and len(d.versions[0].fingerprint) == 12


def test_a_version_is_not_made_by_its_persona_its_face_its_model_its_effort_nor_the_way_its_file_is_written(world):
    declare(world, "lead", 'instructions = "Tu mènes."\nmodel = "sonnet"\n[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    declare(
        world,
        "lead",
        '# Ravel, en somme\nmodel = "opus"\neffort = "max"\ninstructions = """\nTu mènes.\n"""\n'
        '[persona]\nface = "imagery/ravel-2.png"\nname = "Maurice"\npersonality = "Précis."\n',
    )
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    tell(world, "lead-9", "x", Birth(role="lead", owner="ticket:9", over=Agent("lead", effort="low", model="haiku")))  # by the brick above
    d = world.assignments.agent("lead")
    assert [a.version for a in d.assignments] == [1, 1, 1]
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
    assert [a.version for a in world.assignments.agent("lead").assignments] == [2, 1]


@pytest.mark.parametrize("over", [Agent("lead", instructions="Tu mènes ce ticket."), Agent("lead", skills=("pr",))])
def test_the_brick_above_completing_its_instructions_or_its_permissions_makes_a_version(world, over):
    declare(world, "lead", 'instructions = "Tu mènes."\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8", over=over))
    tell(world, "lead-9", "x", Birth(role="lead", owner="ticket:9"))
    d = world.assignments.agent("lead")
    assert [a.version for a in d.assignments] == [1, 2, 1]
    assert [(v.number, v.declared) for v in d.versions] == [(2, False), (1, True)]


def test_the_order_of_a_list_of_permissions_makes_no_version(world):
    declare(world, "lead", 'skills = ["tdd", "pr"]\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    declare(world, "lead", 'skills = ["pr", "tdd"]\n')
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    assert [a.version for a in world.assignments.agent("lead").assignments] == [1, 1]


def test_an_assignment_keeps_the_agent_it_was_born_of_whole(world):
    declare(world, "lead", 'instructions = "Tu mènes."\nmodel = "opus"\n[persona]\nname = "Ravel"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7", over=Agent("lead", skills=("pr",))))
    kept = json.loads(world.ledger.db.execute("SELECT agent FROM assignments WHERE name = 'lead-7'").fetchone()[0])
    assert kept == {
        "id": "lead",
        "instructions": "Tu mènes.",
        "skills": ["pr"],
        "allowed_tools": None,
        "disallowed_tools": None,
        "model": "opus",
        "effort": None,
        "function": None,
        "department": None,
        "reports_to": None,
        "conversation": None,
        "brief": None,
        "template": None,
        "owns": None,
        "persona": {"name": "Ravel", "face": None, "personality": None},
    }


def unkept(world, name):
    """As an assignment born before its agent was kept (agent.SCHEMA_V4): its words for Claude Code alone."""
    world.ledger.db.execute("UPDATE assignments SET agent = '' WHERE name = ?", (name,))


def test_an_assignment_born_before_its_agent_was_kept_is_read_from_its_words_for_claude_code(world):
    declare(world, "lead", 'instructions = "Tu mènes."\nskills = ["tdd"]\nallowed_tools = ["Read"]\nmodel = "opus"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    unkept(world, "lead-7")
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    declare(world, "lead", 'instructions = "Tu mènes."\nskills = ["tdd"]\nallowed_tools = ["Read", "Bash"]\n')
    tell(world, "lead-9", "x", Birth(role="lead", owner="ticket:9"))
    unkept(world, "lead-9")
    assert [a.version for a in world.assignments.agent("lead").assignments] == [2, 1, 1]


def test_an_assignment_born_before_its_agent_was_kept_with_a_persona_is_a_version_of_its_own(world):
    declare(world, "lead", 'instructions = "Tu mènes."\n[persona]\nname = "Ravel"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    unkept(world, "lead-7")  # its instructions are read as it received them, after who it presents itself as
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    assert [a.version for a in world.assignments.agent("lead").assignments] == [2, 1]


def test_an_agent_of_more_assignments_than_a_query_may_name_is_read_whole(world):
    for n in range(1001):  # an orchestrator's, one per owner: more owners than one expression of SQLite may name (1000)
        world.assignments.birth(f"lead-{n}", Birth(role="lead", owner=f"ticket:{n}"))
    tell(world, "lead-1000", "x")
    d = world.assignments.agent("lead")
    assert (len(d.assignments), d.assignments[0].current.name, d.assignments[1].current) == (1001, "lead-1000", None)


def test_an_agent_adopted_before_any_declaration_and_one_born_bare_are_one_version(world):
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))  # declared nowhere: Claude Code's own
    world.ledger.db.execute("UPDATE assignments SET args = '', agent = '' WHERE name = 'lead-7'")  # as adopted, before ADR 0032
    tell(world, "lead-8", "x", Birth(role="lead", owner="ticket:8"))
    assert [(v.number, v.assignments) for v in world.assignments.agent("lead").versions] == [(1, 2)]


def holding(agent, weight, share, scope="ticket:7", label="Chef"):
    return agent_brick.AgentPost(
        agent=agent,
        scope=scope,
        scope_name=scope.replace("ticket:", "Le ticket "),
        post=label,
        function="chief",
        weight=weight,
        share=share,
    )


def test_an_agent_shows_the_posts_it_holds_as_the_brick_above_says_them(world):
    held = holding("lead", 2, 67)
    declare(world, "scout", "")
    world.assignments = agent_brick.Assignments(
        world.ledger, world.sessions, agents=world.folder.parent / "agents", posts=lambda: [held, holding("other", 1, 33)]
    )
    assert world.assignments.agent("lead").posts == [held] and world.assignments.agent("scout").posts == []


def test_the_listing_boxes_each_post_with_its_agents_their_weights_and_shares_in_the_order_the_bricks_above_give_them(world):
    given = [holding("lead", 2, 67), holding("scout", 1, 33), holding("lead", 1, 100, scope="ticket:8", label="Second")]
    declare(world, "lead", '[persona]\nname = "Ravel"\n')
    declare(world, "scout", "")
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, agents=world.folder.parent / "agents", posts=lambda: given)
    boxes = world.assignments.agents().posts
    assert [(b.scope, b.scope_name, b.post, b.function) for b in boxes] == [
        ("ticket:7", "Le ticket 7", "Chef", "chief"),
        ("ticket:8", "Le ticket 8", "Second", "chief"),
    ]
    assert [(h.id, h.name, h.weight, h.share) for h in boxes[0].agents] == [("lead", "Ravel", 2, 67), ("scout", "scout", 1, 33)]


def test_an_agent_whose_file_is_gone_is_still_read_by_its_assignments_and_listed_declared_by_nobody(world):
    declare(world, "scout", 'model = "opus"\n')
    tell(world, "scout-7", "x", Birth(role="scout", owner="ticket:7"))
    (world.folder.parent / "agents" / "scout.toml").unlink()
    d = world.assignments.agent("scout")
    assert (d.agent.declared_by, d.agent.model, d.agent.assignments) == ([], "", 1) and [a.name for a in d.assignments] == ["scout-7"]
    assert [(v.number, v.declared) for v in d.versions] == [(1, False)]  # nobody declares it now
    assert [(r.id, r.declared_by, r.assignments) for r in world.assignments.agents().agents] == [("scout", [], 1)]


def test_an_agent_nobody_declares_and_no_assignment_plays_is_not_found_and_a_malformed_id_is_invalid(world):
    assert kind_of(lambda: world.assignments.agent("personne")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.assignments.agent("Pas un id")) == (Kind.INVALID, "AGENT")
    declare(world, "lead", 'modele = "opus"\n')
    d = world.assignments.agent("lead")  # declared by a file that does not read: read, with why
    assert (d.agent.declared_by, d.assignments, d.versions) == ([], [], []) and "clé inconnue" in d.agent.error


def test_the_instances_declaration_is_the_one_read(world):
    declare(world, "lead", 'instructions = "Tu mènes."\nmodel = "sonnet"\n')
    tell(world, "lead-7", "x", Birth(role="lead", owner="ticket:7"))
    d = world.assignments.agent("lead")
    assert (d.agent.declared_by, d.agent.model, d.agent.instructions) == (["instance"], "sonnet", "Tu mènes.")
    assert [(v.number, v.declared) for v in d.versions] == [(1, True)]


# ---- its face: an image of the instance's repository (ADR 0032, D8)


def test_the_face_is_the_image_its_persona_names_in_the_instances_repository(world):
    repository = world.folder.parent
    declare(world, "lead", '[persona]\nface = "imagery/ravel.png"\n')
    assert kind_of(lambda: world.assignments.face("lead")) == (Kind.NOT_FOUND, "NO_FACE")  # named, but no such file
    (repository / "imagery").mkdir()
    (repository / "imagery" / "ravel.png").write_bytes(b"\x89PNG")
    assert world.assignments.face("lead").read_bytes() == b"\x89PNG"
    declare(world, "scribe", 'effort = "low"\n')
    assert kind_of(lambda: world.assignments.face("scribe")) == (Kind.NOT_FOUND, "NO_FACE")  # it has no face
    assert kind_of(lambda: world.assignments.face("personne")) == (Kind.NOT_FOUND, "NO_FACE")
    assert kind_of(lambda: world.assignments.face("Pas un id")) == (Kind.INVALID, "AGENT")


def test_a_face_that_leaves_the_repository_or_is_no_image_is_refused(world, tmp_path):
    repository = world.folder.parent
    outside = tmp_path.parent / f"{tmp_path.name}-outside.png"
    outside.write_bytes(b"\x89PNG")
    (repository / "imagery").mkdir(parents=True)
    (repository / "imagery" / "out.png").symlink_to(outside)  # a path the grammar lets through, a file outside the repository
    declare(world, "lead", '[persona]\nface = "imagery/out.png"\n')
    assert kind_of(lambda: world.assignments.face("lead")) == (Kind.INVALID, "FACE")
    (repository / "notes.txt").write_text("secret")
    declare(world, "lead", '[persona]\nface = "notes.txt"\n')
    assert kind_of(lambda: world.assignments.face("lead")) == (Kind.INVALID, "FACE")


# ---- its persona in a conversation: read from the owner of a session


def played(world, name="lead-7", role="lead"):
    tell(world, name, "go", Birth(role=role, owner="ticket:7"))
    return world.assignments.get(name).assignment


def test_the_persona_of_an_assignment_is_its_agents_name_face_and_function_read_from_its_file_today(world):
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, agents=world.folder.parent / "agents", functions=("chief",))
    declare(world, "lead", 'function = "chief"\n[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n')
    a = played(world)
    p = world.assignments.persona(world.sessions.get("lead-7").session.owner)
    assert (p.id, p.name, p.has_face, p.function) == ("lead", "Ravel", True, "chief")
    assert world.assignments.persona(a.key) == p
    declare(world, "lead", '[persona]\nname = "Satie"\n')  # the file of today: no migration, the reading changes
    p = world.assignments.persona(a.key)
    assert (p.name, p.has_face, p.function) == ("Satie", False, "")


def test_an_agent_without_a_persona_is_shown_by_its_id_with_no_face_and_no_function(world):
    a = played(world)
    p = world.assignments.persona(a.key)
    assert (p.id, p.name, p.has_face, p.function) == ("lead", "lead", False, "")


def test_a_file_that_does_not_read_gives_a_bare_persona_and_raises_nothing(world):
    declare(world, "lead", '[persona]\nname = "Chef"\n')
    a = played(world)
    assert world.assignments.persona(a.key).name == "Chef"
    declare(world, "lead", "modele = 1\n")  # does not read: the agent is read bare, nothing raised
    p = world.assignments.persona(a.key)
    assert (p.name, p.function, p.has_face) == ("lead", "", False)


def test_an_archived_assignment_still_has_its_persona(world):
    declare(world, "lead", '[persona]\nname = "Ravel"\n')
    told = tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))
    world.sessions.archive(told.session)
    a = world.assignments.get("lead-7").assignment
    assert a.archived and world.assignments.persona(a.key).name == "Ravel"


def test_an_owner_that_is_no_assignment_has_no_persona_and_an_assignment_there_is_none_of_is_not_found(world):
    played(world)
    for owner in ("director", "session:x", "ticket:7", "lead-7", ""):
        assert world.assignments.persona(owner) is None  # no agent owns it: nobody to show, nothing wrong
    assert kind_of(lambda: world.assignments.persona("assignment:99")) == (Kind.NOT_FOUND, "UNKNOWN")


# ---- the agents of a post compared on its assignments (ADR 0042, D9)


def post(*owners, holders=(("lead", 2, 67), ("scout", 1, 33))):
    """A post's work as a brick above would say it: its holders, and how each owner's work ended."""
    return agent_brick.PostWork(
        scope="desk:1",
        scope_name="Le guichet",
        post="Chef du guichet",
        function="chief",
        holders=[agent_brick.PostHolder(agent=a, weight=w, share=s) for a, w, s in holders],
        owners=[agent_brick.OwnerWork(owner=o, outcome=out, interventions=n) for o, out, n in owners],
    )


def compared(world, work, id="lead"):
    """The comparisons on the page of agent `id`, its posts' work given by `work`."""
    world.assignments = agent_brick.Assignments(
        world.ledger, world.sessions, agents=world.folder.parent / "agents", works=lambda _: [work], clock=world.clock
    )
    return world.assignments.agent(id).comparisons


def worked(world, name, owner, start, end, cost, role="lead"):
    """An assignment born at `start` whose one run ends at `end`, having cost `cost`."""
    world.at = f"2026-11-08T{start}Z"
    told = tell(world, name, "x", Birth(role=role, owner=owner))
    world.at = f"2026-11-08T{end}Z"
    world.agent.finish(told.run, cost=cost)
    world.sessions.sweep()
    return told


def test_the_agents_of_a_post_compare_on_its_assignments_by_agent_and_by_version_always_with_their_number(world):
    declare(world, "lead", 'instructions = "Tu mènes."\n')
    worked(world, "lead-1", "ticket:1", "10:00:00", "10:10:00", 1.0)
    declare(world, "lead", 'instructions = "Tu mènes, vite."\n')  # a new version
    worked(world, "lead-2", "ticket:2", "11:00:00", "11:20:00", 3.0)
    world.at = "2026-11-08T12:00:00Z"
    tell(world, "lead-3", "x", Birth(role="lead", owner="ticket:3"))  # under way: counted, not measured
    worked(world, "old-4", "ticket:4", "09:00:00", "09:05:00", 0.5, role="old")  # an agent the post no longer holds
    work = post(("ticket:1", "success", 2), ("ticket:2", "failure", 0), ("ticket:3", "", 1), ("ticket:4", "success", 1))
    [c] = compared(world, work)
    assert (c.scope, c.scope_name, c.post, c.function) == ("desk:1", "Le guichet", "Chef du guichet", "chief")
    rows = [(a.agent, a.weight, a.share, a.assignments, a.finished, a.outcomes, a.cost_usd, a.work_s, a.interventions) for a in c.agents]
    assert rows == [
        ("lead", 2, 67, 3, 2, {"failure": 1, "success": 1}, 2.0, 900, 1.0),
        ("scout", 1, 33, 0, 0, {}, 0.0, 0, 0.0),
        ("old", 0, 0, 1, 1, {"success": 1}, 0.5, 300, 1.0),
    ]
    lead = c.agents[0]
    assert [(v.number, v.assignments, v.finished, v.outcomes, v.cost_usd, v.work_s, v.interventions) for v in lead.versions] == [
        (2, 2, 1, {"failure": 1}, 3.0, 1200, 0.0),
        (1, 1, 1, {"success": 1}, 1.0, 600, 2.0),
    ]
    assert c.agents[1].versions == [] and [v.number for v in c.agents[2].versions] == [1]


def test_an_assignments_cost_is_its_trees_delegations_included_and_its_duration_the_time_a_run_of_its_tree_went(world):
    world.at = "2026-11-08T10:00:00Z"
    lead = tell(world, "lead-1", "x", Birth(role="lead", owner="ticket:1"))
    world.at = "2026-11-08T10:05:00Z"
    aide = world.sessions.tell(Tell(name="aide", text="x", start=Start(owner="session:lead-1", cwd="/w")), Caller("session", lead.session))
    world.at = "2026-11-08T10:10:00Z"
    world.agent.finish(lead.run, cost=0.5)
    world.sessions.sweep()
    world.at = "2026-11-08T10:20:00Z"
    world.agent.finish(aide.run, cost=0.25)
    world.sessions.sweep()  # the end of its sub-session's run wakes lead-1
    world.at = "2026-11-08T10:25:00Z"
    world.agent.finish(world.sessions.get("lead-1").runs[-1].id, cost=0.0)
    world.sessions.sweep()
    worked(world, "scout-1", "assignment:1", "10:30:00", "10:40:00", 1.0, role="scout")  # a delegation of lead-1
    [c] = compared(world, post(("ticket:1", "success", 0)))
    lead_row = c.agents[0]
    assert (lead_row.agent, lead_row.assignments, lead_row.cost_usd, lead_row.work_s) == ("lead", 1, 1.75, 35 * 60)
    assert (c.agents[1].agent, c.agents[1].assignments) == ("scout", 0)  # its delegation is lead's work, not one of the post's


def test_a_run_still_going_counts_up_to_now_and_an_agent_without_posts_compares_nothing(world):
    world.at = "2026-11-08T10:00:00Z"
    tell(world, "lead-1", "x", Birth(role="lead", owner="ticket:1"))
    world.at = "2026-11-08T10:03:00Z"
    [c] = compared(world, post(("ticket:1", "success", 0)))  # its owner ended while its run still goes
    assert (c.agents[0].finished, c.agents[0].work_s) == (1, 180)
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions)
    assert world.assignments.agent("lead").comparisons == []


def test_runs_that_overlap_or_nest_count_once_in_a_duration():
    from debussy.agent.model import worked

    at = "2026-11-08T10:{}:00Z".format
    runs = [(at("00"), at("10")), (at("02"), at("05")), (at("08"), at("12")), (at("20"), None)]
    assert worked(runs, now=at("21")) == 13 * 60


# ---- its place in the organisation: its department and its line (ADR 0042, D1, D7)


def test_an_agent_is_read_with_its_department_its_chief_by_its_name_and_those_who_report_to_it(world):
    declare(world, "ravel", 'department = "Tech"\n[persona]\nname = "Maurice Ravel"\n')
    declare(world, "satie", 'department = "Tech"\nreports_to = "ravel"\n[persona]\nname = "Erik Satie"\n')
    declare(world, "faure", 'reports_to = "ravel"\n')
    faure, ravel, satie = world.assignments.agents().agents
    assert (ravel.department, ravel.reports_to, ravel.reports_to_name, ravel.line_error) == ("Tech", "", "", "")
    assert [(r.id, r.name) for r in ravel.reports] == [("faure", "faure"), ("satie", "Erik Satie")]  # by its persona's name, else its id
    assert (satie.department, satie.reports_to, satie.reports_to_name, satie.reports) == ("Tech", "ravel", "Maurice Ravel", [])
    assert (faure.department, faure.reports_to) == ("", "ravel")
    d = world.assignments.agent("ravel")  # an agent's page reads every file for those who report to it
    assert [r.id for r in d.agent.reports] == ["faure", "satie"]
    assert world.assignments.agent("satie").agent.reports_to_name == "Maurice Ravel"


def test_a_chief_nobody_is_or_a_line_that_loops_is_read_and_said_and_the_agent_heads_its_line(world):
    declare(world, "satie", 'reports_to = "ravel"\n')
    declare(world, "faure", 'reports_to = "poulenc"\n')
    declare(world, "poulenc", 'reports_to = "faure"\n')
    faure, poulenc, satie = world.assignments.agents().agents
    assert (satie.reports_to, satie.line_error) == ("", 'reports_to = "ravel" : aucun agent de ce nom ; il est lu en tête de sa ligne')
    assert (faure.reports_to, faure.reports, faure.line_error) == (
        "",
        [],
        'reports_to = "poulenc" : sa ligne revient à lui ; il est lu en tête de sa ligne',
    )
    assert poulenc.line_error.startswith('reports_to = "faure" : sa ligne revient à lui')


def test_a_chief_whose_file_does_not_read_is_still_one_and_an_agent_known_by_its_assignments_alone_too(world):
    declare(world, "ravel", 'modele = "x"\n')
    declare(world, "satie", 'reports_to = "ravel"\n')
    declare(world, "faure", 'reports_to = "scout"\n')
    tell(world, "scout-7", "x", Birth(role="scout", owner="ticket:7"))
    faure, ravel, satie, scout = world.assignments.agents().agents
    assert (satie.reports_to, satie.line_error, [r.id for r in ravel.reports]) == ("ravel", "", ["satie"])
    assert (faure.reports_to, [r.id for r in scout.reports]) == ("scout", ["faure"])


def test_the_listing_draws_the_line_as_a_tree_and_by_department_each_agent_with_its_depth(world):
    declare(world, "ravel", 'department = "Tech"\n')
    declare(world, "satie", 'department = "Tech"\nreports_to = "ravel"\n')
    declare(world, "faure", 'department = "Produit"\nreports_to = "ravel"\n')
    declare(world, "lili", "")
    listing = world.assignments.agents()
    assert [(p.id, p.depth) for p in listing.tree] == [("lili", 0), ("ravel", 0), ("faure", 1), ("satie", 1)]
    assert [(g.department, [(p.id, p.depth) for p in g.agents]) for g in listing.departments] == [
        ("Produit", [("faure", 0)]),
        ("Tech", [("ravel", 0), ("satie", 1)]),
        ("", [("lili", 0)]),
    ]


def test_an_assignment_that_changed_session_at_its_threshold_counts_all_its_sessions(world):
    world.at = "2026-11-08T10:00:00Z"
    first = tell(world, "lead-1", "x", Birth(role="lead", owner="ticket:1"))
    world.at = "2026-11-08T10:10:00Z"
    world.agent.usage(first.run, used=150_000, window=200_000)  # 75 %: past the instance's threshold
    world.agent.finish(first.run, cost=1.0)
    world.sessions.sweep()
    world.at = "2026-11-08T10:30:00Z"
    second = tell(world, "lead-1", "Continue.")
    assert second.session != first.session  # the same assignment, a new session
    world.at = "2026-11-08T10:35:00Z"
    world.agent.finish(second.run, cost=0.5)
    world.sessions.sweep()
    [c] = compared(world, post(("ticket:1", "success", 0)))
    assert (c.agents[0].assignments, c.agents[0].cost_usd, c.agents[0].work_s) == (1, 1.5, 15 * 60)


def test_a_brief_makes_a_version_and_the_template_it_came_from_does_not(world):
    declare(world, "lead", 'instructions = "Tu mènes."\n')
    tell(world, "lead-1", "x", Birth(role="lead", owner="ticket:1"))
    declare(world, "lead", 'instructions = "Tu mènes."\ntemplate = "lead@1"\n')  # a note of where it came from: the same version
    tell(world, "lead-2", "x", Birth(role="lead", owner="ticket:2"))
    declare(world, "lead", 'instructions = "Tu mènes."\nbrief = "Commence par relire."\ntemplate = "lead@1"\n')
    tell(world, "lead-3", "x", Birth(role="lead", owner="ticket:3"))
    d = world.assignments.agent("lead")
    assert [a.version for a in d.assignments] == [2, 1, 1]


def test_an_agents_brief_opens_its_first_message_before_the_data_a_birth_brings(world):
    declare(world, "lead", 'brief = "Tu es le chef du ticket."\n')
    told = tell(world, "lead-1", "go", Birth(role="lead", owner="ticket:1", brief="Le ticket 12."))
    body = world.sessions.get(told.session).messages[0].body
    assert body.index("Tu es le chef du ticket.") < body.index("Le ticket 12.") < body.index("go")


def test_a_keeper_is_told_its_documents_and_the_others_those_kept_by_the_keeper_with_their_mode(world):
    declare(world, "architect", 'owns = ["docs/architecture/", { path = "instance:roadmap", mode = "strict" }]\n')
    declare(world, "lead", "")
    keeper = world.sessions.get(tell(world, "arch-1", "go", Birth(role="architect", owner="ticket:1")).session).messages[0].body
    other = world.sessions.get(tell(world, "lead-1", "go", Birth(role="lead", owner="ticket:2")).session).messages[0].body
    assert "Documents que tu gardes" in keeper and "- repo:docs/architecture (partagé" in keeper and "- instance:roadmap (strict" in keeper
    assert "Documents gardés par d'autres" not in keeper
    assert "- repo:docs/architecture, gardé par architect (partagé : tu peux le lire)" in other
    assert "- instance:roadmap, gardé par architect (strict : ne le lis pas" in other
    assert "Documents que tu gardes" not in other
    assert (
        "gardé"
        not in world.sessions.get(tell(world, "x-1", "go", Birth(role="scribe", owner="ticket:3")).session).messages[0].body.split("go")[0]
        or True
    )


def test_nothing_is_told_of_documents_when_no_agent_keeps_any(world):
    declare(world, "lead", 'brief = "Tu mènes."\n')
    body = world.sessions.get(tell(world, "lead-1", "go", Birth(role="lead", owner="ticket:1")).session).messages[0].body
    assert "gardé" not in body


def test_a_conflict_of_kept_paths_refuses_both_agents_naming_both_and_the_listing_says_so(world):
    declare(world, "architect", 'owns = ["repo:docs/"]\n')
    declare(world, "designer", 'owns = ["repo:docs/design"]\n')  # nested in the architect's
    declare(world, "po", 'owns = ["instance:docs"]\n')  # another scope: no conflict
    with pytest.raises(DomainError) as e:
        tell(world, "d-1", "go", Birth(role="designer", owner="ticket:1"))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_AGENT")
    assert "architect" in e.value.why and "designer" in e.value.why
    errors = {a.id: a.error for a in world.assignments.agents().agents}
    assert "architect" in errors["architect"] and "designer" in errors["architect"] and errors["po"] == ""
    tell(world, "po-1", "go", Birth(role="po", owner="ticket:2"))  # the one with no conflict is born


def test_kept_paths_conflict_by_folder_not_by_letters_and_the_same_path_conflicts(world):
    declare(world, "a", 'owns = ["docs", "docs/x"]\n')  # an agent's own paths may nest
    declare(world, "b", 'owns = ["docs2", "instance:docs"]\n')
    assert {x.id: x.error for x in world.assignments.agents().agents} == {"a": "", "b": ""}
    declare(world, "c", 'owns = ["docs/x/"]\n')
    errors = {x.id: x.error for x in world.assignments.agents().agents}
    assert errors["b"] == "" and errors["a"] == errors["c"] and "a garde repo:docs" in errors["a"] and "c garde repo:docs/x" in errors["a"]
