"""The instance kept from the console (`debussy.instance`, upkeep.py): its session, started in its folder with its brief, and its restart, asked
through a file of its state that `debussy start` watches."""

import pytest

from debussy import instance
from debussy.instance.upkeep import MASTER, RESTART, RESTARTED, ROLE, UPDATE, Upkeep, brief, failed, last_restart, settled, taken
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings
from debussy.kernel.text import TITLE_MAX
from debussy.session import Start, Tell

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/app"\n'


@pytest.fixture
def kept(world, tmp_path):
    """The world's sessions and agents, for an instance defined in `tmp_path/demo`, its state in `tmp_path/state`."""
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    return Upkeep(world.sessions, world.agents, read(folder), tmp_path / "state", clock=lambda: "2026-11-08T12:00:00Z")


def prompts(world):
    return [launch.prompt for launch, _ in world.agent.launches]


def test_bare_there_is_nothing_to_keep(world):
    assert world.instance.state().model_dump() == {
        "sessions": [],
        "defined": None,
        "problem": "",
        "changed": False,
        "changes": [],
        "restarting": False,
        "updating": False,
        "last": None,
        "paused": False,
        "product": None,
        "attention": [],  # bare, nothing waits
    }
    for act in (lambda: world.instance.start("x"), world.instance.restart):
        with pytest.raises(DomainError) as e:
            act()
        assert e.value.kind is Kind.NOT_FOUND and e.value.code == "NO_INSTANCE"


def test_a_subject_is_a_sub_agent_of_the_instance_s_master_its_session_in_its_folder_told_the_brief_then_the_text(world, kept, tmp_path):
    told = kept.start("  Le Product a changé de nom.\nVérifie-le.  ")
    assert (told.outcome, told.name) == ("started", "instance-1")
    [s] = kept.state().sessions
    subject = world.agents.get(s.owner).agent
    master = world.agents.get(subject.owner).agent
    assert (s.role, s.cwd, s.title) == (ROLE, str(tmp_path / "demo"), "Le Product a changé de nom.")
    assert (subject.name, subject.role, subject.owner_name) == ("instance-1", ROLE, MASTER)
    assert (master.name, master.role, master.owner, master.session, master.title) == (
        MASTER,
        MASTER,
        "instance:demo",
        "",
        "Master de l'instance Démo",
    )
    [first] = prompts(world)
    assert first.startswith("Tu es la session de l'instance « Démo »") and first.endswith("---\n\nLe Product a changé de nom.\nVérifie-le.")
    assert "acme/app" in first and str(tmp_path / "state") in first and "debussy instance restart" in first


def test_the_instance_s_session_title_is_cut_to_the_title_s_limit_whatever_its_name(world, tmp_path):
    folder = tmp_path / "long"
    folder.mkdir()
    (folder / FILE).write_text(TOML.replace('"Démo"', '"' + "D" * 200 + '"'))
    Upkeep(world.sessions, world.agents, read(folder), tmp_path / "state").start("")
    [s] = world.sessions.list().sessions
    assert s.title.startswith("L'instance DDD") and len(s.title) == TITLE_MAX


def test_each_start_is_a_new_sub_agent_one_per_subject_under_one_master_newest_first(world, kept, tmp_path):
    first = kept.start("")  # the brief alone
    assert prompts(world) == [brief(read(tmp_path / "demo"), tmp_path / "state")]
    second = kept.start("x" * 200)
    assert second.session != first.session and (first.name, second.name) == ("instance-1", "instance-2")  # named by the brick
    assert [a.name for a in world.agents.list(owner="agent:1").agents] == ["instance-2", "instance-1"]  # one master, born once
    sessions = kept.state().sessions
    assert [s.id for s in sessions] == [second.session, first.session]
    assert sessions[1].title == "L'instance Démo" and len(sessions[0].title) == 120 and sessions[0].title.endswith("…")
    world.sessions.archive(first.session)
    assert [s.id for s in kept.state().sessions] == [second.session]  # an archived one is no longer the instance's


def test_a_name_held_by_a_session_of_no_agent_lets_session_name_the_subject_s(world, kept):
    world.sessions.tell(Tell(name="instance-1", text="autre chose", start=Start()))
    told = kept.start("x")
    assert told.outcome == "started" and told.name != "instance-1" and world.sessions.get("instance-1").session.role == ""
    assert world.agents.get("instance-1").agent.session == told.session  # the subject keeps its name; its session another


def test_the_state_says_when_the_file_differs_from_the_running_definition_or_does_not_read(kept, tmp_path):
    st = kept.state()
    assert not st.changed and st.defined is not None and st.defined.name == "Démo"
    (tmp_path / "demo" / FILE).write_text(TOML.replace("Démo", "Démo II"))
    st = kept.state()
    assert st.changed and st.defined is not None and st.defined.name == "Démo II" and not st.problem
    assert [c.model_dump() for c in st.changes] == [{"field": "name", "running": "Démo", "defined": "Démo II"}]
    (tmp_path / "demo" / FILE).write_text(TOML.replace('product = "acme/app"', 'icon = "logo.svg"\ndev = true'))
    assert [(c.field, c.running, c.defined) for c in kept.state().changes] == [
        ("icon", None, "logo.svg"),
        ("product", "acme/app", None),
        ("dev", "false", "true"),
    ]
    (tmp_path / "demo" / FILE).write_text(TOML.replace('"0.1.0"', '"un"'))
    st = kept.state()
    assert st.defined is None and "BAD_INSTANCE" in st.problem and not st.changed


def test_a_restart_is_a_file_in_the_state_until_debussy_start_takes_it(kept, tmp_path):
    assert kept.restart().asked_at == "2026-11-08T12:00:00Z"
    assert (tmp_path / "state" / RESTART).read_text() == "2026-11-08T12:00:00Z" and kept.state().restarting


def test_a_restart_is_refused_to_another_session_and_while_the_definition_does_not_read(world, kept, tmp_path):
    other = world.sessions.tell(Tell(name="other", text="x", start=Start()))
    for who in (Caller("session", other.session), Caller("session", "gone")):
        with pytest.raises(DomainError) as e:
            kept.restart(who)
        assert e.value.kind is Kind.REFUSED
    mine = kept.start("x")
    assert kept.restart(Caller("session", mine.session)).asked_at
    (tmp_path / "state" / RESTART).unlink()
    (tmp_path / "demo" / FILE).write_text("[instance]\n")
    with pytest.raises(DomainError) as e:
        kept.restart()
    assert e.value.kind is Kind.INVALID and not (tmp_path / "state" / RESTART).exists()


def test_wire_takes_the_instance_and_its_state_from_the_settings(world, tmp_path):
    (tmp_path / FILE).write_text(TOML)
    u = instance.wire(
        Settings.from_env({"DEBUSSY_INSTANCE": str(tmp_path), "DEBUSSY_RUNTIME": str(tmp_path / "st")}), world.sessions, world.agents
    )
    assert u.restart().asked_at and (tmp_path / "st" / RESTART).is_file()


# ---- the update, asked of the `debussy start` that runs


def test_an_update_is_a_file_in_the_state_asked_by_the_director_alone(world, kept, tmp_path):
    assert kept.update().asked_at == "2026-11-08T12:00:00Z"
    assert (tmp_path / "state" / UPDATE).read_text() == "2026-11-08T12:00:00Z" and kept.state().updating is True
    s = kept.start("")  # even a session of the instance does not update Debussy: the Director does
    with pytest.raises(DomainError) as e:
        kept.update(Caller("session", s.session))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY")


def test_an_installed_debussy_is_not_updated_this_way_and_a_bare_one_has_nothing_to_update(world, tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    installed = instance.wire(Settings(home=None, runtime=tmp_path / "state", instance=read(folder)), world.sessions, world.agents)
    with pytest.raises(DomainError) as e:
        installed.update()
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "INSTALLED") and not (tmp_path / "state" / UPDATE).exists()
    with pytest.raises(DomainError) as e:
        world.instance.update()
    assert e.value.code == "NO_INSTANCE"


# ---- the pause


def test_the_state_says_when_debussy_is_paused(world, tmp_path):
    (tmp_path / FILE).write_text(TOML)
    settings = Settings.from_env({"DEBUSSY_INSTANCE": str(tmp_path), "DEBUSSY_RUNTIME": str(tmp_path / "st")})
    k = instance.wire(settings, world.sessions, world.agents)
    assert k.state().paused is False
    (tmp_path / "st").mkdir()
    (tmp_path / "st" / "PAUSE").write_text("")
    assert k.state().paused is True and "paused" in [a.kind for a in k.state().attention]


# ---- how the last restart went, as `debussy start` records it


def test_a_restart_taken_then_settled_went_through(kept, tmp_path):
    rt = tmp_path / "state"
    assert last_restart(rt) is None and kept.state().last is None
    kept.restart()
    taken(rt, "restart", clock=lambda: "never")  # asked when its file says
    r = kept.state().last
    assert r is not None and (r.kind, r.asked_at, r.done_at, r.ok) == ("restart", "2026-11-08T12:00:00Z", None, None)
    settled(rt, "0.2.0", clock=lambda: "2026-11-08T12:00:09Z")
    r = kept.state().last
    assert r is not None and (r.done_at, r.ok, r.debussy, r.why) == ("2026-11-08T12:00:09Z", True, "0.2.0", "")
    settled(rt, "9.9.9", clock=lambda: "later")  # a start that comes up again later does not rewrite it
    assert kept.state().last == r


def test_an_update_whose_step_failed_says_why_until_the_next_one(kept, tmp_path):
    rt = tmp_path / "state"
    taken(rt, "update", clock=lambda: "2026-11-08T12:01:00Z")  # no UPDATE file left: asked now
    failed(rt, "git pull --ff-only: not a fast-forward")
    settled(rt, "0.1.0", clock=lambda: "2026-11-08T12:01:30Z")
    r = kept.state().last
    assert r is not None and (r.kind, r.asked_at, r.ok, r.why) == (
        "update",
        "2026-11-08T12:01:00Z",
        False,
        "git pull --ff-only: not a fast-forward",
    )
    failed(rt, "too late")  # once settled, nothing changes it
    assert kept.state().last == r
    (rt / RESTARTED).write_text("{not json")
    assert kept.state().last is None  # a record that does not read is none
