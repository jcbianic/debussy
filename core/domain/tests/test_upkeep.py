"""The instance kept from the console (`debussy.instance`, upkeep.py): its session, started in its folder with its brief, and its restart, asked
through a file of its state that `debussy start` watches."""

import subprocess
from pathlib import Path

import pytest

from conftest import BOARD, git, statted, write_agent
from debussy import instance
from debussy.agent import AssignmentTell, Birth, NewAgent
from debussy.instance.upkeep import STEWARD, VERIFY_TOPIC, Upkeep, brief
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, ID, INSTANCE_KEYS, read
from debussy.kernel.settings import Settings
from debussy.kernel.text import TITLE_MAX
from debussy.runtime import Cycle
from debussy.schema import MIGRATIONS
from debussy.session import Start, Tell

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/app"\n'


@pytest.fixture
def kept(world, tmp_path):
    """The world's sessions, for an instance defined in `tmp_path/demo`, its state in `tmp_path/state`."""
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    (folder / "pyproject.toml").write_text('debussy-cli = { git = "https://x/d.git", tag = "v0.0.0" }\n')
    return upkept(world, folder, tmp_path, clock=lambda: "2026-11-08T12:00:00Z")


def upkept(world, folder, tmp_path, clock=None, **kw):
    """The instance's upkeep for the instance defined in `folder`, on a runtime of an installed Debussy, its folder
    `tmp_path/state`."""
    s = Settings(home=None, runtime=tmp_path / "state", instance=read(folder))
    if clock:
        world.clock = clock
    here = world.runtime_for(s)
    return Upkeep(world.sessions, world.assignments, s.instance, here, s.runtime, boards=world.boards, **kw)


HELP = "\n\nSi tu hésites sur la commande à lancer : `debussy help`."  # what the core ends every brief on


def prompts(world):
    return [launch.prompt.replace(HELP, "") for launch, _ in world.agent.launches]


def test_bare_there_is_nothing_to_keep(world):
    assert world.instance.state().model_dump() == {
        "steward": None,
        "speaker": None,
        "sessions": [],
        "defined": None,
        "problem": "",
        "changed": False,
        "changes": [],
        "phase": {
            "state": "nothing",
            "kind": None,
            "asked_at": "",
            "done_at": None,
            "why": "",
            "debussy": "",
            "target": "",
            "stage": "",
            "pin": "",
        },
        "update": None,
        "paused": False,
        "budget_held": False,
        "budget_recomputed": False,
        "pace_held": "",
        "closed": None,
        "queue_held": "",
        "quota_queued": 0,
        "ledger": len(MIGRATIONS),
        "reads": len(MIGRATIONS),
        "attention": [],
    }
    for act in (lambda: world.instance.start("x"), world.instance.restart):
        with pytest.raises(DomainError) as e:
            act()
        assert e.value.kind is Kind.NOT_FOUND and e.value.code == "NO_INSTANCE"


def test_who_speaks_in_the_newest_session_is_said_with_it_be_it_the_steward_or_another_before_it(world, kept):
    assert kept.state().speaker is None, "no session yet"
    old_subject(world, kept)
    assert (speaks := kept.state().speaker) is not None and speaks.id == "instance"
    kept.start("Un autre.")
    assert (speaks := kept.state().speaker) is not None and speaks.id == STEWARD


def test_a_subject_is_a_conversation_of_the_instance_s_steward_played_by_its_agent(world, kept, tmp_path):
    told = kept.start("  Le Product a changé de nom.\nVérifie-le.  ")
    assert (told.outcome, told.name) == ("started", "steward-1")
    [s] = kept.state().sessions
    subject = world.assignments.get(s.owner).assignment
    steward = world.assignments.get(subject.owner).assignment
    assert (s.role, s.cwd, s.title) == (STEWARD, str(tmp_path / "demo"), "Le Product a changé de nom.")
    assert (subject.name, subject.role, subject.owner_name, subject.thread) == ("steward-1", STEWARD, STEWARD, "steward")
    assert (steward.name, steward.role, steward.owner, steward.current, steward.title) == (
        STEWARD,
        STEWARD,
        "instance:demo",
        None,
        "Steward de l'instance Démo",
    )
    [first] = prompts(world)
    assert first.startswith("L'instance « Démo », c'est son dépôt") and first.endswith("---\n\nLe Product a changé de nom.\nVérifie-le.")
    args = world.agent.launches[-1][0].args
    assert "--append-system-prompt" not in args  # no file, no template pulled: a generic agent, the brief alone (ADR 0032, D7 bis)
    assert "acme/app" in first and str(tmp_path / "state") in first
    assert "manage-instance" in first and "debussy instance show" in first
    assert all(f"`{k}`" in first for k in INSTANCE_KEYS) and "{ ravel = 2, satie = 1 }" in first
    assert ID.pattern in first and "`fr` ou `en`" in first and "registre" in first
    assert "debussy instance restart" not in first and "N'y touche" not in first and "1. Lis" not in first


def test_the_instance_s_session_title_is_cut_to_the_title_s_limit_whatever_its_name(world, tmp_path):
    folder = tmp_path / "long"
    folder.mkdir()
    (folder / FILE).write_text(TOML.replace('"Démo"', '"' + "D" * 200 + '"'))
    upkept(world, folder, tmp_path).start("")
    [s] = world.sessions.list().sessions
    assert s.title.startswith("L'instance DDD") and len(s.title) == TITLE_MAX


def test_each_start_opens_a_new_conversation_of_the_steward(world, kept, tmp_path):
    first = kept.start("")
    assert prompts(world) == [brief(read(tmp_path / "demo"), tmp_path / "state")]
    second = kept.start("x" * 200)
    assert second.session != first.session and (first.name, second.name) == ("steward-1", "steward-1.2")
    assert [a.name for a in world.assignments.list(owner="assignment:1").assignments] == [
        "steward-1.2",
        "steward-1",
    ]
    sessions = kept.state().sessions
    assert [s.id for s in sessions] == [second.session, first.session]
    assert sessions[1].title == "L'instance Démo" and len(sessions[0].title) == 120 and sessions[0].title.endswith("…")
    world.sessions.archive(first.session)
    assert [s.id for s in kept.state().sessions] == [second.session]


def old_subject(world, kept, name="instance-1", thread="", role="instance"):
    """A subject as the instance kept it before: a sub-agent of role `instance` owned by its steward, under a name of its own."""
    steward = kept._steward(kept._need(), DIRECTOR)
    birth = Birth(role=role, owner=steward.key, title="Ancien sujet", cwd=str(kept._need().folder), thread=thread)
    return world.assignments.tell(AssignmentTell(name=name, text="Ancien.", birth=birth))


def test_a_subject_born_before_is_still_listed_resumed_and_may_restart(world, kept):
    old = old_subject(world, kept)
    assert [s.id for s in kept.state().sessions] == [old.session]
    assert kept.restart(Caller("session", old.session)).asked_at
    told = kept.start("Un autre.")
    assert told.name == "steward-1"
    assert {s.id for s in kept.state().sessions} == {old.session, told.session}
    world.sessions.tell(Tell(name="instance-1", text="Suite."))
    assert world.assignments.get("instance-1").assignment.current.id == old.session


def test_a_discussion_born_before_is_found_by_its_thread_and_resumed_by_its_name(world, lead):
    old_subject(world, lead, name="agent-lead", thread="about:lead")
    told = lead.discuss("lead", "Suite.", DIRECTOR)
    assert told.name == "agent-lead" and told.outcome != "started"
    assert lead.discuss("lead", "Encore.", DIRECTOR, conversation="agent-lead").name == "agent-lead"
    assert lead.discuss("lead", "Autre.", DIRECTOR, new=True).name == "agent-lead.2"


def test_a_board_steward_s_session_may_not_restart_the_instance(world, kept):
    board = world.assignments.tell(
        AssignmentTell(name="steward-b", text="x", birth=Birth(role="board-steward", owner="post:b", thread="steward"))
    )
    with pytest.raises(DomainError) as e:
        kept.restart(Caller("session", board.session))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NOT_YOURS")


def test_the_catalogue_has_no_instance_template_and_a_file_pulled_from_it_still_reads(world):
    t = world.assignments._templates
    assert "instance" not in {x.id for x in t.list()} and "instance-steward" in {x.id for x in t.list()}
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "old.toml").write_text('template = "instance"\ninstructions = "Tu es une session de l\'instance."\n')
    old = world.assignments.agent("old").agent
    assert old.declared_by == ["instance"] and not old.error and old.instructions == "Tu es une session de l'instance."


def test_a_name_held_by_a_session_of_no_agent_lets_session_name_the_subject_s(world, kept):
    world.sessions.tell(Tell(name="steward-1", text="autre chose", start=Start()))
    told = kept.start("x")
    assert told.outcome == "started" and told.name != "steward-1" and world.sessions.get("steward-1").session.role == ""
    assert world.assignments.get("steward-1").assignment.current.id == told.session


def test_the_state_says_when_the_file_differs_from_the_running_definition_or_does_not_read(kept, tmp_path):
    st = kept.state()
    assert not st.changed and st.defined is not None and st.defined.name == "Démo"
    (tmp_path / "demo" / FILE).write_text(TOML.replace("Démo", "Démo II"))
    st = kept.state()
    assert st.changed and st.defined is not None and st.defined.name == "Démo II" and not st.problem
    assert [(c.field, c.running, c.defined, c.reconfigured) for c in st.changes] == [("name", "Démo", "Démo II", False)]
    (tmp_path / "demo" / FILE).write_text(TOML.replace('product = "acme/app"', 'icon = "logo.svg"'))
    assert [(c.field, c.running, c.defined) for c in kept.state().changes] == [
        ("icon", None, "logo.svg"),
        ("product", "acme/app", None),
    ]  # `dev` is no field of the definition any more: the mode is this machine's, in its ledger
    (tmp_path / "demo" / FILE).write_text(TOML.replace('"0.1.0"', '"un"'))
    st = kept.state()
    assert st.defined is None and "BAD_INSTANCE" in st.problem and not st.changed


def test_the_language_applies_at_once_on_a_reload_without_a_restart(kept, tmp_path):
    (tmp_path / "demo" / FILE).write_text(TOML.replace('product = "acme/app"', 'product = "acme/app"\nlanguage = "en"'))
    r = kept.reload()
    assert [(c.field, c.running, c.defined) for c in r.applied] == [("language", "fr", "en")] and not r.restart
    assert not kept.state().changed


def test_a_restart_stays_asked_until_debussy_start_takes_it(kept, tmp_path):
    assert kept.restart().asked_at == "2026-11-08T12:00:00Z"
    p = kept.state().phase
    assert (p.state, p.kind, p.asked_at) == ("asked", "restart", "2026-11-08T12:00:00Z")


def test_a_restart_is_refused_to_another_session_and_while_the_definition_does_not_read(world, kept, tmp_path):
    other = world.sessions.tell(Tell(name="other", text="x", start=Start()))
    for who in (Caller("session", other.session), Caller("session", "gone")):
        with pytest.raises(DomainError) as e:
            kept.restart(who)
        assert e.value.kind is Kind.REFUSED
    mine = kept.start("x")
    assert kept.restart(Caller("session", mine.session)).asked_at
    Cycle(tmp_path / "state").take()
    (tmp_path / "demo" / FILE).write_text("[instance]\n")
    with pytest.raises(DomainError) as e:
        kept.restart()
    assert e.value.kind is Kind.INVALID and kept.state().phase.state == "going"


def test_wire_takes_the_instance_and_its_state_from_the_settings(world, tmp_path):
    (tmp_path / FILE).write_text(TOML)
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(tmp_path), "DEBUSSY_RUNTIME": str(tmp_path / "st")})
    u = instance.wire(s, world.sessions, world.assignments, world.runtime_for(s), mark=world.ledger.mark)
    assert u.restart().asked_at and Cycle(tmp_path / "st").phase().state == "asked"


def test_an_update_is_asked_by_the_director_alone(world, kept, tmp_path):
    kept.may_update(DIRECTOR)
    s = kept.start("")  # even a session of the instance does not update Debussy: the Director does
    with pytest.raises(DomainError) as e:
        kept.may_update(Caller("session", s.session))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY")


def test_an_installed_debussy_is_updated_by_its_pin_to_a_version_of_its_channel_and_a_bare_one_has_nothing_to_update(world, tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    world.published = ["0.1.0", "0.2.0"]
    s = Settings(home=None, runtime=tmp_path / "state", instance=read(folder))
    installed = instance.wire(s, world.sessions, world.assignments, world.runtime_for(s), mark=world.ledger.mark)
    (folder / "pyproject.toml").write_text('debussy-cli = { git = "https://x/d.git", tag = "v0.0.0" }\n')
    assert installed.about().updatable
    installed.update(version="0.1.0")
    assert installed.state().phase.target == "0.1.0"
    (folder / "pyproject.toml").write_text("[project]\n")
    with pytest.raises(DomainError) as e:
        installed.update()
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NO_PIN")
    with pytest.raises(DomainError) as e:
        world.instance.update()
    assert e.value.code == "NO_INSTANCE"


def test_the_state_says_when_debussy_is_paused(world, tmp_path):
    (tmp_path / FILE).write_text(TOML)
    settings = Settings.from_env({"DEBUSSY_INSTANCE": str(tmp_path), "DEBUSSY_RUNTIME": str(tmp_path / "st")})
    k = instance.wire(settings, world.sessions, world.assignments, world.runtime_for(settings), mark=world.ledger.mark)
    assert k.state().paused is False
    (tmp_path / "st").mkdir()
    (tmp_path / "st" / "PAUSE").write_text("")
    assert k.state().paused is True and "paused" in [a.kind for a in k.state().attention]


@pytest.mark.proves("456:C2")
def test_verify_is_a_subject_of_the_steward_told_the_version_and_the_skill_that_checks(world, kept):
    told = kept.verify()
    assert told.outcome == "started" and world.sessions.get(told.session).session.title == VERIFY_TOPIC[:TITLE_MAX]
    (prompt,) = prompts(world)
    subject = prompt.split("\n\n---\n\n")[-1]
    assert prompt.startswith(brief(kept._instance, kept._folder))
    assert f"redémarré en version {kept._runtime.about().debussy}" in subject and "`fix-instance`" in subject
    assert "n'est pas gardée" in subject  # only the running version is known: the one before an update is stored nowhere
    assert "debussy " not in subject and "\n1." not in subject


def defined(world, tmp_path, steward):
    """An instance whose `[instance] steward` is `steward` (a TOML value), ravel and satie declared, faure too."""
    folder = tmp_path / "posted"
    folder.mkdir()
    (folder / FILE).write_text(TOML + f"steward = {steward}\n")
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    for id in ("ravel", "satie"):
        (agents / f"{id}.toml").write_text("")
    (agents / "faure.toml").write_text('model = "opus"\n')
    return upkept(world, folder, tmp_path)


def test_the_steward_is_the_agent_of_the_instance_s_post_and_keeps_it(world, tmp_path):
    kept = defined(world, tmp_path, '"ravel"')
    kept.start("Un sujet.")
    kept.start("Un autre.")
    steward = world.assignments.get(STEWARD).assignment
    assert (steward.name, steward.role, steward.owner) == (STEWARD, "ravel", "instance:demo")
    assert [(a.name, a.role) for a in world.assignments.list(owner="assignment:1", archived=None).assignments] == [
        ("steward-1.2", "ravel"),
        ("steward-1", "ravel"),
    ]
    assert [(p.agent, p.scope, p.scope_name, p.post, p.function, p.on_duty) for p in kept.posts()] == [
        ("ravel", "instance:demo", "Démo", "", "instance-steward", True),
    ]


def test_without_a_post_the_steward_is_the_cores_agent_and_holds_it_whole(world, kept):
    assert [p.on_duty for p in kept.posts()] == [False]
    kept.start("x")
    assert world.assignments.get(STEWARD).assignment.role == STEWARD
    assert [(p.agent, p.function) for p in kept.posts()] == [(STEWARD, "instance-steward")]


def test_a_post_that_takes_an_agent_nobody_declares_does_not_read_and_says_why(world, tmp_path):
    kept = defined(world, tmp_path, '"nadia"')
    why = kept.state().problem
    assert "instance.steward : l'agent 'nadia' n'est déclaré ni par l'instance (agents/nadia.toml)" in why
    for act in (lambda: kept.start("x"), kept.restart):
        with pytest.raises(DomainError) as e:
            act()
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_INSTANCE") and "instance.steward" in e.value.why
    assert kept.posts() == []


@pytest.mark.parametrize(
    ("steward", "why"),
    [
        ('"debussy"', "instance.steward : l'agent 'debussy' n'est déclaré ni par l'instance (agents/debussy.toml)"),
        ("{ ravel = 2, satie = 1 }", "instance.steward : un poste n'a qu'un agent"),
        ('["ravel"]', "instance.steward : un poste n'a qu'un agent"),
        ("3", "instance.steward : un poste prend un agent"),
    ],
)
def test_a_post_is_read_in_the_grammar_of_a_board_s(world, tmp_path, steward, why):
    assert why in defined(world, tmp_path, steward).state().problem


def test_the_post_of_the_instance_steward_is_read_from_steward_and_names_itself_when_it_does_not_read(world, tmp_path):
    ok, bad = tmp_path / "ok", tmp_path / "bad"
    ok.mkdir(), bad.mkdir()
    named = defined(world, ok, '"ravel"').state()
    assert named.problem == "" and named.steward is not None and named.steward.id == "ravel"  # known before it is born
    unread = defined(world, bad, '"nadia"').state()
    assert "instance.steward : l'agent 'nadia' n'est déclaré ni" in unread.problem and unread.steward is None


def archived(world, tmp_path, agent):
    """An instance whose `[archive]` names `agent`; nadia is declared by the instance, in its `agents/`."""
    folder = tmp_path / "archiving"
    folder.mkdir()
    (folder / FILE).write_text(TOML + f'[archive]\nagent = "{agent}"\n')
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "nadia.toml").write_text('model = "opus"\n')
    return upkept(world, folder, tmp_path)


def test_an_archivist_the_instance_does_not_declare_does_not_read_for_it_would_never_be_told(world, tmp_path):
    kept = archived(world, tmp_path, "debussy")
    assert "archive.agent : l'agent 'debussy' n'est déclaré ni par l'instance (agents/debussy.toml)" in kept.state().problem
    with pytest.raises(DomainError) as e:
        kept.restart()
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_INSTANCE") and "archive.agent" in e.value.why


TWO = '[board]\nname = "Deux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'


def test_a_reload_syncs_the_boards_says_which_do_not_read_and_never_replaces_the_active_definition(world, kept):
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "deux.toml").write_text(TWO)
    (world.folder / "casse.toml").write_text("[board]\n")
    first = kept.reload()
    assert "deux" in first.synced.registered and [(b.id, b.state) for b in first.boards] == [("casse", "unloaded")]
    (world.folder / "deux.toml").write_text("[board]\nname = 'cassé'\n")
    again = kept.reload()
    assert again.synced.adopted == [] and world.boards.get("deux").board.name == "Deux"
    assert {(b.id, b.state) for b in again.boards} == {("casse", "unloaded"), ("deux", "invalid")}
    (world.folder / "deux.toml").write_text(TWO.replace("Deux", "Deux bis"))
    assert kept.reload().synced.adopted == ["deux"] and world.boards.get("deux").board.name == "Deux bis"


def test_a_reload_reads_the_agents_files_again_and_says_new_changed_valid_or_invalid(world, kept):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "lead.toml").write_text('instructions = "one"\n')
    (agents / "broken.toml").write_text("instructions = [\n")
    states = {a.id: a for a in kept.reload().agents}
    assert (states["lead"].state, states["broken"].state) == ("new", "invalid") and states["broken"].why
    world.assignments.tell(AssignmentTell(name="a-1", text="x", birth=Birth(role="lead", owner="ticket:1")), DIRECTOR)
    assert {a.id: a.state for a in kept.reload().agents}["lead"] == "valid"
    (agents / "lead.toml").write_text('instructions = "two"\n')
    assert {a.id: a.state for a in kept.reload().agents}["lead"] == "changed"


def test_a_reload_says_what_only_a_restart_applies_and_when_the_definition_does_not_read(kept, tmp_path):
    assert kept.reload().restart == [] and kept.reload().problem == ""
    (tmp_path / "demo" / FILE).write_text(TOML.replace("Démo", "Démo II"))
    r = kept.reload()
    assert [(c.field, c.defined) for c in r.applied] == [("name", "Démo II")] and r.restart == []
    assert kept.state().changed is False and kept.reload().applied == []
    (tmp_path / "demo" / FILE).write_text(TOML.replace("Démo", "Démo II").replace('"0.1.0"', '"0.2.0"'))
    assert [c.field for c in kept.reload().applied] == ["version"]
    (tmp_path / "demo" / FILE).write_text(TOML.replace("Démo", "Démo II").replace('"0.1.0"', '"0.2.0"').replace("acme/app", "acme/autre"))
    r = kept.reload()  # `product` is captured by the boards when wired: only a restart applies it
    assert r.applied == [] and [c.field for c in r.restart] == ["product"]
    (tmp_path / "demo" / FILE).write_text(TOML.replace('"0.1.0"', '"un"'))
    r = kept.reload()
    assert "BAD_INSTANCE" in r.problem and r.restart == []


@pytest.fixture
def lead(world, kept, tmp_path):
    """`kept`, an agent `lead` declared in the instance's `agents/`, played once."""
    for folder in (tmp_path / "demo" / "agents", world.folder.parent / "agents"):
        folder.mkdir(exist_ok=True)
        write_agent(folder, "lead", 'instructions = "Tu mènes."\n', persona='name = "Léa"\n')
    world.assignments.tell(AssignmentTell(name="lead-1", text="x", birth=Birth(role="lead", owner="ticket:1")))
    return kept


def heard(world, name):
    return [m.body for m in world.sessions.get(name).messages]


def test_a_discussion_is_a_subject_named_for_the_agent_told_the_brief_the_fiche_then_the_text(world, lead, tmp_path):
    told = lead.discuss("lead", "Que penses-tu de ses consignes ?", DIRECTOR)
    assert (told.outcome, told.name) == ("started", "agent-lead")
    [s] = lead.state().sessions
    subject = world.assignments.get(s.owner).assignment
    assert (subject.name, subject.role, subject.owner_name, s.cwd) == ("agent-lead", STEWARD, STEWARD, str(tmp_path / "demo"))
    first = prompts(world)[-1]
    assert first.startswith("L'instance « Démo », c'est son dépôt")
    assert "« Léa » (lead)" in first and "Tu mènes." in first and "debussy agent show --id lead" in first
    assert first.endswith("Que penses-tu de ses consignes ?")


def test_the_next_message_goes_to_the_same_thread_new_opens_another_and_one_is_named_even_archived(world, lead):
    lead.discuss("lead", "un", DIRECTOR)
    again = lead.discuss("lead", "deux", DIRECTOR)
    assert again.name == "agent-lead" and again.outcome != "started"
    other = lead.discuss("lead", "trois", DIRECTOR, new=True)
    assert other.name == "agent-lead.2"
    world.sessions.archive(world.assignments.get("agent-lead").assignment.current.id)
    assert lead.discuss("lead", "quatre", DIRECTOR).name == "agent-lead.2"
    assert lead.discuss("lead", "cinq", DIRECTOR, conversation="agent-lead").name == "agent-lead"
    assert [a.name for a in world.assignments.list(role=STEWARD, archived=None).assignments].count("agent-lead") == 1
    assert heard(world, "agent-lead.2")[-1].endswith("quatre")


def test_a_thread_of_another_agent_or_of_a_plain_subject_is_not_one_of_this_agents(world, lead):
    lead.start("autre chose")
    assert lead.discuss("lead", "x", DIRECTOR).name == "agent-lead"


def test_a_discussion_is_refused_to_a_session_while_paused_for_an_unknown_agent_and_an_unknown_thread(world, lead, tmp_path):
    for call, code in (
        (lambda: lead.discuss("lead", "x", Caller("session", "s")), "DIRECTOR"),
        (lambda: lead.discuss("ghost", "x", DIRECTOR), "UNKNOWN"),
        (lambda: lead.discuss("lead", "x", DIRECTOR, conversation="agent-lead.9"), "CONVERSATION"),
        (lambda: lead.discuss("lead", "  ", DIRECTOR), "TEXT"),
    ):
        with pytest.raises(DomainError) as e:
            call()
        assert e.value.code == code
    assert not world.sessions.find(role=STEWARD)
    world.paused = True
    with pytest.raises(DomainError) as e:
        lead.discuss("lead", "x", DIRECTOR)
    assert (e.value.kind, e.value.code, e.value.why) == (
        Kind.REFUSED,
        "PAUSED",
        "Debussy est en pause : la conversation reprendra avec lui",
    )


def test_a_discussion_needs_an_instance(world):
    with pytest.raises(DomainError) as e:
        world.instance.discuss("lead", "x", DIRECTOR)
    assert e.value.code == "NO_INSTANCE"


@pytest.mark.proves("456:C2")
def test_the_discussion_is_told_the_agent_the_own_board_and_the_skill(world, lead):
    lead.discuss("lead", "Que changer ?", DIRECTOR)
    first = prompts(world)[-1]
    told = first[first.index("Le Directeur discute avec toi") :].split("\n\n---\n\n")[0]
    assert "« lead »" in told and "`manage-agent`" in told
    assert "Tu ne modifies rien" not in told and "diff voulu" not in told
    assert "debussy " not in told  # the core names no command to an agent: it says what, not how
    assert first.index(told) < first.index("« Léa » (lead)")


def test_a_discussion_is_found_by_its_thread_about_the_agent_not_by_its_name(world, lead):
    lead.discuss("lead", "un", DIRECTOR)
    [a] = [a for a in world.assignments.list(role=STEWARD, archived=None).assignments if a.name == "agent-lead"]
    assert a.thread == "about:lead"
    world.ledger.db.execute("UPDATE assignments SET name = 'other' WHERE name = 'agent-lead'")
    assert lead.discuss("lead", "deux", DIRECTOR).outcome != "started"
    assert [d.name for d in world.assignments.agent("lead").discussions] == ["other"]


@pytest.mark.proves("344:C4")
def test_the_discussion_names_the_instance_s_own_board(world, lead):
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "deux.toml").write_text(TWO.replace('name = "Deux"', 'name = "Deux"\nself = true'))
    lead.reload()
    lead.discuss("lead", "Que changer ?", DIRECTOR)
    first = prompts(world)[-1]
    assert "`deux` (« Deux »)" in first and "conservatorium" not in first


@pytest.mark.proves("456:C2")
def test_the_discussion_gives_the_origin_of_a_request_as_data_not_as_a_command(world, lead):
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "deux.toml").write_text(TWO.replace('name = "Deux"', 'name = "Deux"\nself = true'))
    lead.reload()
    lead.discuss("lead", "Que changer ?", DIRECTOR)
    first = prompts(world)[-1]
    told = first[first.index("Le Directeur discute avec toi") :].split("\n\n---\n\n")[0]
    assert "`agent:lead`" in told and "card request" not in first
    assert "l'origine `instance`" not in first


def test_the_instance_steward_is_told_the_own_board_and_where_to_ask_from_when_there_is_one(world, lead):
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "deux.toml").write_text(TWO.replace('name = "Deux"', 'name = "Deux"\nself = true'))
    lead.reload()
    lead.start("Bonjour")
    told = prompts(world)[-1]
    assert "Le board de l'instance : `deux`" in told and "l'origine `instance`" in told and "card request" not in told


def test_the_instance_steward_is_told_no_own_board_when_there_is_none(world, lead):
    lead.discuss("lead", "Que changer ?", DIRECTOR)
    assert "Le board de l'instance :" not in prompts(world)[-1]


def test_without_an_own_board_the_discussion_says_there_is_none(world, lead):
    lead.discuss("lead", "Que changer ?", DIRECTOR)
    first = prompts(world)[-1]
    assert "L'instance n'a pas de board self" in first and "ne peut pas encore devenir une carte" not in first
    assert "conservatorium" not in first


def test_the_instance_steward_s_requests_are_the_own_board_s_cards_when_there_is_one(world, lead):
    assert [p.requests for p in lead.posts()] != ["deux"]
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "deux.toml").write_text(TWO.replace('name = "Deux"', 'name = "Deux"\nself = true'))
    lead.reload()
    assert [p.requests for p in lead.posts()] == ["deux"]


def test_the_state_stats_the_agents_files_once_whatever_the_number_of_boards(world):
    def statted_by(n):
        w = type(world)()
        for i in range(3):
            w.assignments.create(NewAgent(name=f"agent {i}"), DIRECTOR)
        for b in range(n):
            w.define(
                f"b{b}",
                f'[board]\nname = "B{b}"\nsteward = "messiaen"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n',
            )
        w.instance.state()
        with statted(w.folder.parent / "agents") as stats:
            w.instance.state()
        return len(stats)

    assert statted_by(1) == statted_by(5)


def no_git(monkeypatch):
    """Every process started fails: what the upkeep answers, it answers without one."""

    def refuse(*a, **kw):
        raise AssertionError(f"the upkeep started a process: {a[0]}")

    monkeypatch.setattr(subprocess, "run", refuse)


@pytest.mark.proves("577:T1.3")
def test_the_upkeep_runs_no_git(drafted_repo, monkeypatch):
    r = drafted_repo
    keeper = r.world.keeper(r.settings)
    no_git(monkeypatch)
    keeper.state()
    monkeypatch.undo()
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    assert r.drafted() == ["board edit x"]
    no_git(monkeypatch)
    keeper.state()


@pytest.mark.proves("577:T1.3")
def test_the_upkeep_makes_no_draft(drafted_repo):
    r = drafted_repo
    r.world.keeper(r.settings).state()
    assert not r.draft.exists()
    assert git(r.root, "branch", "--list", "debussy/draft") == ""


@pytest.mark.proves("577:T1.3")
def test_the_upkeep_answers_while_the_draft_is_resolved(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    git_dir = git(r.draft, "rev-parse", "--absolute-git-dir").strip()
    (Path(git_dir) / "MERGE_HEAD").write_text(git(r.draft, "rev-parse", "HEAD"))  # an agent is resolving the draft
    r.world.keeper(r.settings).state()


@pytest.mark.proves("577:T1.3")
def test_the_upkeep_counts_the_agent_file_the_draft_holds(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    (r.draft / "agents").mkdir(exist_ok=True)
    (r.draft / "agents" / "ravel.toml").write_text('title = "Ravel"\n')
    assert "ravel" in r.world.assignments.installs()
    assert not (r.root / "agents" / "ravel.toml").exists()


@pytest.mark.proves("577:T1.3")
def test_the_upkeep_does_not_put_a_lagging_draft_back_on_origin_and_still_counts_what_the_instance_gained(drafted_repo):
    """The price of `Gestures.seen` (ADR 0095, a read writes nothing): a draft where nothing waits lags behind `origin` until the next gesture."""
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    git(r.draft, "reset", "-q", "--hard", "origin/main")
    r.land({"agents/ravel.toml": 'title = "Ravel"\n'}, "an agent upstream")
    git(r.root, "pull", "-q", "--ff-only", "origin", "main")
    lagging = git(r.draft, "rev-parse", "HEAD")
    r.world.keeper(r.settings).state()
    assert git(r.draft, "rev-parse", "HEAD") == lagging and not (r.draft / "agents" / "ravel.toml").exists()
    assert "ravel" in r.world.assignments.installs()
    r.world.boards.edit("x", BOARD.format(name="Trois"), DIRECTOR)
    assert (r.draft / "agents" / "ravel.toml").exists()


PR = "https://github.com/acme/app/pull/214"


def conflicts(world):
    return [a for a in world.assignments.list(role=STEWARD, archived=None).assignments if a.thread == "conflict"]


def test_a_conflict_is_a_subject_of_the_steward_signed_debussy_with_the_pull_request_the_draft_and_the_skill(world, kept, tmp_path):
    told = kept.resolve(PR, tmp_path / "draft")
    assert told is not None and (told.outcome, told.name) == ("started", "conflict-214")
    [subject] = conflicts(world)
    session = world.sessions.get("conflict-214")
    assert (subject.name, session.session.title) == ("conflict-214", "Conflit du brouillon : PR #214")
    [message] = session.messages
    assert message.sender == "engine:instance"  # the console shows an engine's message as Debussy's
    assert message.text.startswith("Conflit du brouillon : PR #214\n")
    assert PR in message.text and str(tmp_path / "draft") in message.text and "`fix-instance`" in message.text


def test_a_conflict_already_being_resolved_is_not_told_again_and_one_at_rest_or_failed_is(world, kept, tmp_path):
    first = kept.resolve(PR, tmp_path / "draft")
    assert kept.resolve(PR, tmp_path / "draft") is None
    assert len(world.sessions.get("conflict-214").messages) == 1
    world.agent.finish(first.run)
    world.sessions.sweep()
    again = kept.resolve(PR, tmp_path / "draft")
    assert again is not None and again.session == first.session
    assert len(world.sessions.get("conflict-214").messages) == 2
    world.agent.finish(again.run, rc=1, error=True)
    world.sessions.sweep()
    assert kept.resolve(PR, tmp_path / "draft") is not None
    assert len(world.sessions.get("conflict-214").messages) == 3


def test_a_conflict_is_not_told_to_the_setup_s_conversation(world, kept, tmp_path):
    setup = kept.start("x", thread="setup")
    assert kept.resolve(PR, tmp_path / "draft").name == "conflict-214"
    assert len(world.sessions.get(setup.session).messages) == 1
