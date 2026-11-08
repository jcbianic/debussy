"""The instance kept from the console (`debussy.instance`, upkeep.py): its session, started in its folder with its brief, and its restart, asked
through a file of its state that `debussy start` watches."""

import pytest

from debussy import instance
from debussy.instance.upkeep import NAME, RESTART, ROLE, UPDATE, Upkeep, brief
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings
from debussy.session import Start, Tell

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/app"\n'


@pytest.fixture
def kept(world, tmp_path):
    """The world's sessions, for an instance defined in `tmp_path/demo`, its state in `tmp_path/state`."""
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    return Upkeep(world.sessions, read(folder), tmp_path / "state", clock=lambda: "2026-11-08T12:00:00Z")


def prompts(world):
    return [launch.prompt for launch, _ in world.agent.launches]


def test_bare_there_is_nothing_to_keep(world):
    assert world.instance.state().model_dump() == {
        "session": None,
        "defined": None,
        "problem": "",
        "changed": False,
        "restarting": False,
        "updating": False,
    }
    for act in (lambda: world.instance.tell("x"), world.instance.restart):
        with pytest.raises(DomainError) as e:
            act()
        assert e.value.kind is Kind.NOT_FOUND and e.value.code == "NO_INSTANCE"


def test_the_first_word_starts_the_instance_s_session_in_its_folder_with_its_brief(world, kept, tmp_path):
    told = kept.tell("  Le Product a changé de nom.  ")
    assert (told.outcome, told.name) == ("started", NAME)
    s = kept.state().session
    assert s is not None and (s.role, s.owner, s.cwd, s.title) == (ROLE, "director", str(tmp_path / "demo"), "L'instance Démo")
    [first] = prompts(world)
    assert first.startswith("Tu es la session de l'instance « Démo »") and first.endswith("---\n\nLe Product a changé de nom.")
    assert "acme/app" in first and str(tmp_path / "state") in first and "debussy instance restart" in first


def test_then_the_director_speaks_to_the_same_session_without_the_brief(world, kept, tmp_path):
    first = kept.tell("")  # the brief alone
    assert prompts(world) == [brief(read(tmp_path / "demo"), tmp_path / "state")]
    assert kept.tell("Écris le README.").outcome == "queued"
    s = kept.state().session
    assert s is not None and s.id == first.session
    with pytest.raises(DomainError) as e:
        kept.tell("   ")
    assert e.value.kind is Kind.INVALID and e.value.code == "EMPTY"


def test_an_archived_session_of_the_instance_is_followed_by_a_new_one(world, kept):
    old = kept.tell("x")
    world.sessions.archive(old.session)
    new = kept.tell("y")
    assert new.outcome == "started" and new.session != old.session and new.name == NAME  # the name was freed by the archiving


def test_a_name_held_by_another_session_lets_the_brick_name_it(world, kept):
    world.sessions.tell(Tell(name=NAME, text="autre chose", start=Start()))
    told = kept.tell("x")
    assert told.outcome == "started" and told.name != NAME and world.sessions.get(NAME).session.role == ""


def test_the_state_says_when_the_file_differs_from_the_running_definition_or_does_not_read(kept, tmp_path):
    st = kept.state()
    assert not st.changed and st.defined is not None and st.defined.name == "Démo"
    (tmp_path / "demo" / FILE).write_text(TOML.replace("Démo", "Démo II"))
    st = kept.state()
    assert st.changed and st.defined is not None and st.defined.name == "Démo II" and not st.problem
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
    mine = kept.tell("x")
    assert kept.restart(Caller("session", mine.session)).asked_at
    (tmp_path / "state" / RESTART).unlink()
    (tmp_path / "demo" / FILE).write_text("[instance]\n")
    with pytest.raises(DomainError) as e:
        kept.restart()
    assert e.value.kind is Kind.INVALID and not (tmp_path / "state" / RESTART).exists()


def test_wire_takes_the_instance_and_its_state_from_the_settings(world, tmp_path):
    (tmp_path / FILE).write_text(TOML)
    u = instance.wire(Settings.from_env({"DEBUSSY_INSTANCE": str(tmp_path), "DEBUSSY_RUNTIME": str(tmp_path / "st")}), world.sessions)
    assert u.restart().asked_at and (tmp_path / "st" / RESTART).is_file()


# ---- the update, asked of the `debussy start` that runs


def test_an_update_is_a_file_in_the_state_asked_by_the_director_alone(world, kept, tmp_path):
    assert kept.update().asked_at == "2026-11-08T12:00:00Z"
    assert (tmp_path / "state" / UPDATE).read_text() == "2026-11-08T12:00:00Z" and kept.state().updating is True
    s = kept.tell("")  # even the instance's own session does not update Debussy: the Director does
    with pytest.raises(DomainError) as e:
        kept.update(Caller("session", s.session))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY")


def test_an_installed_debussy_is_not_updated_this_way_and_a_bare_one_has_nothing_to_update(world, tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    installed = instance.wire(Settings(home=None, runtime=tmp_path / "state", instance=read(folder)), world.sessions)
    with pytest.raises(DomainError) as e:
        installed.update()
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "INSTALLED") and not (tmp_path / "state" / UPDATE).exists()
    with pytest.raises(DomainError) as e:
        world.instance.update()
    assert e.value.code == "NO_INSTANCE"
