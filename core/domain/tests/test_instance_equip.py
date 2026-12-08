"""`Keeper.equip`: what the default library gives a new instance, step by step (ADR 0117 D2): its copy, the steward's agent, its persona and the
cast's line. The Director's act, idempotent, and never an exception when the source does not answer: it says what is left."""

import subprocess
import tomllib
from pathlib import Path

import pytest

from debussy import git
from debussy.agent.templates import Templates
from debussy.ids import Ids
from debussy.instance.scaffold import init
from debussy.kernel.caller import DIRECTOR, engine
from debussy.kernel.errors import DomainError, Kind, not_found
from debussy.kernel.instance import read
from debussy.kernel.settings import Settings

STEWARD = 'instructions = "Tu es l\'intendant."\nskills = []\n'


@pytest.fixture
def remote(tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "agents").mkdir(parents=True)
    (root / "agents" / "instance-steward.toml").write_text(STEWARD)
    (root / "personas").mkdir()
    (root / "personas" / "satie.toml").write_text('name = "Satie"\nface = "avatars/satie.png"\n')
    (root / "avatars").mkdir()
    (root / "avatars" / "satie.png").write_bytes(b"png")
    (root / "cast.toml").write_text('instance-steward = "satie"\n')
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "templates"], check=True)
    return root


@pytest.fixture
def keeper(world, tmp_path, remote):
    """A new instance, its library declared as `init` does and not copied, the source played by the local repository."""
    here = tmp_path  # where the agents of the world live (`world.folder.parent`)
    made = init(here, "Acme", "acme/app", debussy="0.1.0", upstream="x/y")
    state = {"up": True}

    def fetch(url, to):
        if not state["up"]:
            raise not_found("OFFLINE", "hors ligne")
        git.clone(f"file://{remote}", to)

    world.library.file = here / "library.toml"
    world.fonds(tmp_path / "rt", fetch)
    world.assignments._templates = Templates(
        here / "agents",
        Ids(world.ledger),
        runtime=tmp_path / "rt",
        fetch=fetch,
        upstream=world.library,
        skills=world.library.skills,
        faces=lambda: {"satie.png"},
    )
    k = world.keeper(Settings(home=None, runtime=tmp_path / "st", instance=read(here)))
    k.offline = lambda: state.__setitem__("up", False)
    k.online = lambda: state.__setitem__("up", True)
    k.here = here
    k.copy = lambda: Path(next(s for s in world.library.skills.sources() if s.commit).path)  # the library's copy
    assert made.files
    return k


def test_equip_copies_the_source_pulls_the_steward_and_its_persona_and_casts_it(keeper):
    got = keeper.equip(DIRECTOR)
    assert (got.done, got.left, got.why) == (["source", "agent", "persona", "cast"], "", "")
    assert (keeper.here / "personas" / "satie.toml").exists()
    steward = next(x for x in keeper.setup().steps if x.id == "steward")
    assert steward.done and steward.detail == "satie"


def test_a_second_equip_changes_nothing(keeper):
    keeper.equip(DIRECTOR)
    files = sorted(p.relative_to(keeper.here).as_posix() for p in keeper.here.rglob("*") if p.is_file() and ".git" not in p.parts)
    again = keeper.equip(DIRECTOR)
    assert again.left == "" and again.done == ["source", "agent", "persona", "cast"]
    assert files == sorted(p.relative_to(keeper.here).as_posix() for p in keeper.here.rglob("*") if p.is_file() and ".git" not in p.parts)
    assert len(tomllib.loads((keeper.here / "cast.toml").read_text())) == 1  # one line, not two


def test_a_source_that_does_not_answer_leaves_the_instance_as_it_was_and_says_why(keeper):
    keeper.offline()
    got = keeper.equip(DIRECTOR)
    assert (got.done, got.left) == ([], "source") and "hors ligne" in got.why
    assert not (keeper.here / "agents").exists() or not list((keeper.here / "agents").glob("*.toml"))
    keeper.online()
    assert keeper.equip(DIRECTOR).left == ""  # `setup --equip` again, once the network is back


def test_a_subject_opened_after_equip_is_played_by_the_pulled_agent_not_the_core_template(keeper):
    keeper.equip(DIRECTOR)
    keeper.start("Bonjour")
    assert next(x for x in keeper.setup().steps if x.id == "steward").done  # `plays` is "own", not "core" (ADR 0093 D4)


def test_only_the_director_equips(keeper):
    with pytest.raises(DomainError) as e:
        keeper.equip(engine("handler"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR")


def _cast_of(keeper, text):
    (keeper.copy() / "cast.toml").write_text(text)


def test_a_malformed_cast_stops_at_the_persona_and_says_so_without_raising(keeper):
    keeper.equip(DIRECTOR)  # the copy is made
    _cast_of(keeper, "instance-steward = = nope")
    got = keeper.equip(DIRECTOR)
    assert (got.done, got.left) == (["source", "agent"], "persona") and "cast.toml" in got.why


def test_a_source_that_gives_no_persona_leaves_the_persona_and_the_cast_undone(keeper):
    keeper.equip(DIRECTOR)
    _cast_of(keeper, 'other = "satie"\n')
    got = keeper.equip(DIRECTOR)
    assert (got.done, got.left) == (["source", "agent"], "persona") and "persona" in got.why
