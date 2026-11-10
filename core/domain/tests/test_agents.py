"""`Agents` through its interface, on an in-memory ledger shared with `Sessions` (a FakeAgent runs nothing): an agent is born, told
through its current session, read, listed; and the migration that adopts the sessions a brick above owned. The owners are made up
(`ticket:7`): Agent names no brick above it."""

import json

import pytest
from pydantic import ValidationError

from debussy import agent as agent_brick
from debussy.agent import AgentTell, Birth, Role
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import Start, Tell, Told

LEAD = Birth(
    role="lead",
    owner="ticket:7",
    title="Mène le ticket 7",
    cwd="/w",
    brief="Tu mènes le ticket 7.",
    default=Role("lead", model="opus", effort="high"),
)


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def tell(w, name="", text="", birth=None, caller=DIRECTOR):
    return w.agents.tell(AgentTell(name=name, text=text, birth=birth), caller)


# ---- born and told


def test_an_agent_is_born_then_its_first_session_started_owned_by_it_bearing_its_name_told_its_brief_then_the_text(world):
    told = tell(world, "lead-7", "Commence.", LEAD)
    assert (told.outcome, told.name) == ("started", "lead-7")
    s = world.sessions.get("lead-7")
    assert (s.session.owner, s.session.role, s.session.title, s.session.model, s.session.effort, s.session.cwd) == (
        "agent:1",
        "lead",
        "Mène le ticket 7",
        "opus",
        "high",
        "/w",
    )
    assert s.messages[0].body == "Tu mènes le ticket 7.\n\n---\n\nCommence."
    a = world.agents.get("lead-7")
    assert (a.agent.key, a.agent.owner, a.agent.owner_name, a.agent.requester, a.agent.sessions) == (
        "agent:1",
        "ticket:7",
        "ticket:7",
        "director",
        1,
    )
    current = a.agent.current
    assert current is not None and (current.id, current.name, current.status) == (told.session, "lead-7", "starting")


# ---- its declared role (ADR 0032)


def declare(world, id, text):
    folder = world.folder.parent / "roles"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(text)


def launched(world):
    """The launch arguments of the last run, by flag."""
    args = world.agent.launches[-1][0].args
    return {args[i]: args[i + 1] for i in range(0, len(args), 2) if args[i].startswith("--")}


def test_the_cores_role_is_completed_by_the_instances_then_by_the_brick_above_field_by_field(world):
    declare(world, "lead", 'model = "sonnet"\nskills = ["tdd"]\n[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n')
    core = Role("lead", instructions="Tu mènes le ticket.", model="haiku", effort="low", disallowed_tools=("WebFetch",))
    tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7", default=core, over=Role("lead", effort="max")))
    s = world.sessions.get("lead-7").session
    assert (s.model, s.effort) == ("sonnet", "max")  # the instance's model, the brick above's effort
    args = launched(world)
    assert json.loads(args["--agents"])["lead"] == {
        "description": "Le rôle lead de Debussy",
        "prompt": "",
        "disallowedTools": ["WebFetch"],
        "skills": ["tdd"],
        "model": "sonnet",
        "effort": "max",
    }
    assert args["--agent"] == "lead" and args["--append-system-prompt"] == "Tu t'appelles Ravel.\n\nTu mènes le ticket."
    assert world.sessions.get("lead-7").messages[0].body == "go"  # what it is goes in its role, not in its first message


def test_every_declared_role_is_listed_the_cores_completed_by_the_instances_with_its_agents_and_what_they_cost(world):
    world.agents = agent_brick.Agents(
        world.ledger,
        world.sessions,
        roles=world.folder.parent / "roles",
        core=(Role("lead", instructions="Tu mènes.", model="haiku", skills=("tdd",)), Role("keeper")),
    )
    declare(world, "lead", 'model = "sonnet"\n[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n')
    declare(world, "scribe", 'effort = "low"\n')
    tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))
    keeper, lead, scribe = world.agents.roles().roles  # by id
    assert (lead.id, lead.declared_by, lead.model, lead.instructions, lead.skills) == (
        "lead",
        ["core", "instance"],
        "sonnet",
        "Tu mènes.",
        ["tdd"],
    )
    assert (lead.name, lead.face, lead.agents) == ("Ravel", "imagery/ravel.png", 1)
    assert (keeper.id, keeper.declared_by, keeper.agents) == ("keeper", ["core"], 0)
    assert (scribe.id, scribe.declared_by, scribe.effort, scribe.model, scribe.agents) == ("scribe", ["instance"], "low", "", 0)


def test_a_role_file_that_does_not_read_is_listed_with_its_error_and_the_cores_declaration(world):
    world.agents = agent_brick.Agents(
        world.ledger, world.sessions, roles=world.folder.parent / "roles", core=(Role("lead", model="haiku"),)
    )
    declare(world, "lead", 'modele = "opus"\n')
    declare(world, "scribe", "effort = 3\n")
    lead, scribe = world.agents.roles().roles
    assert (lead.id, lead.model, lead.declared_by) == ("lead", "haiku", ["core"]) and "clé inconnue" in lead.error
    assert (scribe.id, scribe.declared_by) == ("scribe", []) and "effort" in scribe.error  # declared by nobody that reads


def test_a_bare_instance_declares_only_the_cores_roles(world):
    bare = agent_brick.Agents(world.ledger, world.sessions, core=(Role("lead"),))
    assert [r.id for r in bare.roles().roles] == ["lead"]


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
    assert e == (Kind.INVALID, "BAD_ROLE") and world.agents.list().total == 0
    declare(world, "lead", "model = \n")
    assert kind_of(lambda: tell(world, "lead-7", "go", Birth(role="lead", owner="ticket:7"))) == (Kind.INVALID, "BAD_ROLE")


def test_a_birth_carries_no_model_of_its_own():
    with pytest.raises(ValidationError):
        Birth.model_validate({"role": "lead", "model": "opus"})


def test_the_next_messages_go_to_its_current_session_by_its_name_or_its_key(world):
    first = tell(world, "lead-7", "un", LEAD)
    assert tell(world, "lead-7", "deux").session == first.session
    assert tell(world, "agent:1", "trois").session == first.session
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
    assert [x.name for x in world.agents.list(owner="ticket:7").agents] == ["lead-2", "lead-1"]


def test_a_request_is_refused_when_it_names_no_agent_or_another_ones(world):
    assert kind_of(lambda: tell(world, "", "x")) == (Kind.INVALID, "NAME")
    assert kind_of(lambda: tell(world, "personne", "x")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: tell(world, "Deux Mots", "x", LEAD)) == (Kind.INVALID, "NAME")
    tell(world, "lead-7", "x", LEAD)
    other = Birth(role="lead", owner="ticket:8")
    assert kind_of(lambda: tell(world, "lead-7", "x", other)) == (Kind.REFUSED, "EXISTS")  # the name is another owner's agent
    assert kind_of(lambda: tell(world, "lead-7", "x", Birth(role="scout", owner="ticket:7"))) == (Kind.REFUSED, "EXISTS")
    assert kind_of(lambda: world.agents.get("agent:9")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.agents.get("agent:x")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_birth_says_its_role_and_owner_in_words_agent_knows(world):
    for owner in ("engine:sweep", "session:abc", "external", "director:x", "Ticket:7", "ticket"):
        assert kind_of(lambda o=owner: Birth(role="lead", owner=o)) == (Kind.INVALID, "OWNER")
    assert kind_of(lambda: Birth(role="Deux mots")) == (Kind.INVALID, "ROLE")
    assert Birth(role="lead").owner == "director"


def test_who_asked_for_an_agent_is_kept_and_shown_by_name(world):
    s = world.sessions.tell(Tell(name="chef", text="x", start=Start()))
    tell(world, "lead-7", "x", LEAD, Caller("session", s.session))
    a = world.agents.get("lead-7").agent
    assert (a.requester, a.requester_name) == (s.session, "chef")


# ---- an agent that owns before it speaks, and its sub-agents


def test_an_agent_born_without_a_session_starts_one_at_its_first_message(world):
    keeper = world.agents.birth("keeper", Birth(role="keeper", owner="ticket:7", brief="Veille."))
    assert (keeper.name, keeper.current, keeper.sessions, keeper.archived) == ("keeper", None, 0, False)
    assert world.agents.birth("keeper", Birth(role="keeper", owner="ticket:7")).id == keeper.id  # there already: the same one
    assert world.sessions.list().total == 0
    told = tell(world, "keeper", "Debout.")
    assert world.sessions.get(told.session).messages[0].body == "Veille.\n\n---\n\nDebout."


def test_a_sub_agent_is_owned_by_an_agent_named_by_its_key_or_its_name_and_shown_by_its_name(world):
    keeper = world.agents.birth("keeper", Birth(role="keeper", owner="ticket:7"))
    a = tell(world, "", "x", Birth(role="subject", owner="agent:keeper"))
    b = tell(world, "", "y", Birth(role="subject", owner=keeper.key))
    sub = world.agents.get(a.name).agent
    assert (sub.owner, sub.owner_name) == (keeper.key, "keeper") and world.agents.get(b.name).agent.owner == keeper.key
    assert world.agents.list(owner="agent:keeper").total == world.agents.list(owner=keeper.key).total == 2
    assert kind_of(lambda: tell(world, "", "x", Birth(role="subject", owner="agent:99"))) == (Kind.NOT_FOUND, "OWNER")


# ---- archived when its sessions are, woken by a message


def test_an_agent_is_archived_when_all_its_sessions_are_and_a_message_wakes_it(world):
    told = tell(world, "lead-7", "x", LEAD)
    world.sessions.archive(told.session)
    a = world.agents.get("lead-7").agent
    assert a.archived and world.agents.list().total == 0 and [x.name for x in world.agents.list(archived=True).agents] == ["lead-7"]
    again = tell(world, "lead-7", "réveille-toi")  # by its name: the newest, archived or not
    assert again.session == told.session and again.outcome in ("queued", "resumed")


def test_an_archived_agent_frees_its_name_for_a_new_birth(world):
    told = tell(world, "lead-7", "x", LEAD)
    world.sessions.archive(told.session)
    reborn = tell(world, "lead-7", "de nouveau", LEAD)
    assert reborn.session != told.session and world.agents.get("lead-7").agent.key == "agent:2"
    assert world.agents.list(archived=None).total == 2


def test_its_current_session_is_the_newest_not_archived_and_its_cost_all_of_theirs(world):
    told = tell(world, "lead-7", "x", LEAD)
    later = world.sessions.tell(Tell(name="lead-7b", text="y", start=Start(owner="agent:1", role="lead")))  # a second, in its role
    world.agent.finish(told.run, cost=0.25)
    world.agent.finish(later.run, cost=0.5)
    world.sessions.sweep()
    a = world.agents.get("lead-7")
    assert a.agent.current is not None and (a.agent.current.name, a.agent.sessions, a.agent.cost_usd) == ("lead-7b", 2, 0.75)
    assert [s.name for s in a.sessions] == ["lead-7b", "lead-7"]
    world.sessions.archive("lead-7b")
    assert world.agents.get("lead-7").agent.current.name == "lead-7"


# ---- a race between two first messages


def test_two_first_messages_at_once_end_as_one_session_told_both(world, monkeypatch):
    keeper = world.agents.birth("keeper", Birth(role="keeper", owner="ticket:7"))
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
    owned = world.agents.owned("ticket:7")
    assert [a.name for a in owned.agents] == ["scout-7", "lead-7"] and [s.name for s in owned.sessions] == ["scout-7", "lead-7"]
    assert owned.current("lead") is not None and owned.current("lead").id == lead.session
    assert owned.agent("nobody") is None and owned.current("nobody") is None
    assert world.agents.owned("ticket:9").agents == []


def test_the_list_is_narrowed_and_paged(world):
    for n in range(3):
        tell(world, f"lead-{n}", "x", Birth(role="lead", owner=f"ticket:{n}"))
    page = world.agents.list(role="lead", limit=2, offset=1)
    assert ([a.name for a in page.agents], page.total) == (["lead-1", "lead-0"], 3)
    assert world.agents.list(role="scout").total == 0
    assert kind_of(lambda: world.agents.list(limit=-1)) == (Kind.INVALID, "PAGE")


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
    assert owners == {"s1": "agent:1", "s2": "agent:2", "s3": "director:", "s4": "session:s1", "s5": "agent:3"}
    agents = ledger.db.execute("SELECT id, name, role, owner_kind, owner_ref, model, born_at FROM agents ORDER BY id").fetchall()
    assert [tuple(a) for a in agents] == [
        (1, "lead-12", "lead", "ticket", "12", "opus", "2026-01-01"),
        (2, "lead-12", "lead", "ticket", "12", "opus", "2026-01-02"),
        (3, "keeper-b", "keeper", "project", "b", "opus", "2026-01-06"),
    ]
    new = ledger.db.execute(
        "INSERT INTO agents (name, born_at, role, owner_kind, requester_kind) VALUES ('x', 't', 'r', 'director', 'director')"
    ).lastrowid
    assert new == 4  # the ids go on after the adopted ones
