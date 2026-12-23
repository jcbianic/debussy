"""The personas an instance pulls from a library (ADR 0096, ADR 0088, ADR 0093), through `Assignments.personas`: a source plugged in (a local
Git repository plays it) that offers `personas/<word>.toml`; one is pulled with its avatar at the same version, a line `[[persona]]` and a
line `[[avatar]]` written in `library.toml`, and `cast.toml` never opened: what a persona plays is the instance's choice."""

import subprocess
import tomllib
from pathlib import Path

import pytest

from debussy import git
from debussy.agent import AgentEdit, NewAgent
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.library import FILE, Upstream

SESSION = Caller("session", "s1")
PNG = b"\x89PNG\r\n\x1a\n" + b"portrait"
FARRENC = 'name = "Farrenc"\nface = "avatars/farrenc.png"\npersonality = "Rigoureuse."\n'


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def commit(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "personas"], check=True)


@pytest.fixture
def remote(tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "avatars").mkdir(parents=True)
    (root / "personas").mkdir()
    (root / "avatars" / "farrenc.png").write_bytes(PNG)
    (root / "personas" / "farrenc.toml").write_text(FARRENC)
    commit(root)
    return root


@pytest.fixture
def instance(world, tmp_path, remote):
    def fetch(url, here):
        git.clone(f"file://{remote}", here)

    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    world.fonds(tmp_path / "rt", fetch)
    world.library.personas = type(world.library.personas)(  # Personas, which the package does not export
        Upstream(root / FILE, tmp_path / "rt" / "library", fetch=fetch),
        names=world.assignments.agent_names,
        files=lambda: {f.stem for f in (root / "agents").glob("*.toml")},
    )
    return world


def root(world):
    return world.folder.parent


def lockfile(world):
    return tomllib.loads((root(world) / "library.toml").read_text())


def pulled(world):
    a = world.assignments
    world.library.skills.add("acme/templates", DIRECTOR)
    world.library.personas.pull(["farrenc"], DIRECTOR)
    return a


def moved(remote, text=""):
    text = text or FARRENC.replace("Farrenc", "Farrenc II")
    (remote / "personas" / "farrenc.toml").write_text(text)
    commit(remote)


def test_a_persona_is_pulled_with_its_avatar_at_the_same_version(instance, remote):
    s = instance.library.skills.add("acme/templates", DIRECTOR)
    assert s.offers["persona"] == 1
    [offered] = instance.library.personas.offered()
    assert (offered.word, offered.state, offered.name, offered.personality) == ("farrenc", "offered", "Farrenc", "Rigoureuse.")
    assert instance.library.personas.pull(["farrenc"], DIRECTOR) == ["farrenc"]
    assert (root(instance) / "personas" / "farrenc.toml").read_text() == FARRENC
    assert (root(instance) / "avatars" / "farrenc.png").read_bytes() == PNG
    table = lockfile(instance)
    [p], [v] = table["persona"], table["avatar"]
    assert (p["name"], p["path"], v["name"], v["path"]) == ("farrenc", "personas/farrenc.toml", "farrenc.png", "avatars/farrenc.png")
    assert p["version"] == v["version"] == git.revision(remote) and p["source"] == v["source"] == "acme/templates"
    assert not (root(instance) / "cast.toml").exists()
    [listed] = instance.library.personas.list()
    assert (listed.state, listed.source, len(listed.version), listed.update) == ("pulled", "acme/templates", 7, "")


def test_a_face_the_source_keeps_in_a_subfolder_is_found_where_the_pull_writes_it_flat(instance, remote):
    (remote / "avatars" / "musiciens").mkdir()
    (remote / "avatars" / "musiciens" / "chopin.png").write_bytes(PNG + b"2")
    (remote / "personas" / "chopin.toml").write_text('name = "Chopin"\nface = "avatars/musiciens/chopin.png"\n')
    commit(remote)
    a = instance.assignments
    instance.library.skills.add("acme/templates", DIRECTOR)
    instance.library.personas.pull(["chopin"], DIRECTOR)
    assert (root(instance) / "avatars" / "chopin.png").read_bytes() == PNG + b"2"
    id = a.create(NewAgent(name="x"), DIRECTOR).id
    a.edit(id, AgentEdit(persona="chopin"), DIRECTOR)
    assert a.face(id).read_bytes() == PNG + b"2"  # the persona file is copied as it is: its face still says the subfolder
    (root(instance) / "avatars" / "musiciens").mkdir()
    (root(instance) / "avatars" / "musiciens" / "chopin.png").write_bytes(b"own")
    assert a.face(id).read_bytes() == b"own"  # the exact path comes first: an instance already migrated sees what it saw


def test_a_persona_whose_face_the_source_lacks_is_refused_and_nothing_is_written(instance, remote):
    (remote / "avatars" / "farrenc.png").unlink()
    commit(remote)
    instance.library.skills.add("acme/templates", DIRECTOR)
    assert refusal(lambda: instance.library.personas.pull(["farrenc"], DIRECTOR)) == (Kind.INVALID, "BAD_PERSONA")
    assert not (root(instance) / "personas").exists() and not (root(instance) / "avatars").exists()
    assert "[[persona]]" not in (root(instance) / "library.toml").read_text()


def test_a_pull_over_an_existing_persona_is_refused(instance):
    (root(instance) / "personas").mkdir()
    (root(instance) / "personas" / "farrenc.toml").write_text('name = "Mine"\n')
    instance.library.skills.add("acme/templates", DIRECTOR)
    assert refusal(lambda: instance.library.personas.pull(["farrenc"], DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert (root(instance) / "personas" / "farrenc.toml").read_text() == 'name = "Mine"\n'
    assert not (root(instance) / "avatars").exists()


def test_an_unknown_word_is_not_found(instance):
    instance.library.skills.add("acme/templates", DIRECTOR)
    assert refusal(lambda: instance.library.personas.pull(["ghost"], DIRECTOR)) == (Kind.NOT_FOUND, "NO_PERSONA")


def test_an_avatar_already_in_the_instance_is_kept(instance):
    (root(instance) / "avatars").mkdir()
    (root(instance) / "avatars" / "farrenc.png").write_bytes(b"mine")
    pulled(instance)
    assert (root(instance) / "avatars" / "farrenc.png").read_bytes() == b"mine"
    assert "avatar" not in lockfile(instance) and len(lockfile(instance)["persona"]) == 1


def test_replace_and_keep_leave_the_cast_alone(instance, remote):
    a = pulled(instance)
    id = a.create(NewAgent(name="x"), DIRECTOR).id
    a.edit(id, AgentEdit(persona="farrenc"), DIRECTOR)
    cast = (root(instance) / "cast.toml").read_bytes()
    moved(remote)
    instance.library.skills.update("", DIRECTOR)
    assert [(v.word, len(v.update)) for v in instance.library.personas.updates()] == [("farrenc", 7)]
    assert [(v.state, len(v.update)) for v in instance.library.personas.offered()] == [("pulled", 7)]
    assert instance.library.personas.replace("farrenc", DIRECTOR) == "farrenc"
    assert (root(instance) / "cast.toml").read_bytes() == cast
    assert a.agent_names([id]) == {id: "Farrenc II"} and instance.library.personas.updates() == []
    assert lockfile(instance)["persona"][0]["version"] == git.revision(remote)
    moved(remote, FARRENC.replace("Farrenc", "Farrenc III"))
    instance.library.skills.update("", DIRECTOR)
    before = (root(instance) / "personas" / "farrenc.toml").read_bytes()
    assert instance.library.personas.keep("farrenc", DIRECTOR) == "farrenc"
    assert (root(instance) / "personas" / "farrenc.toml").read_bytes() == before
    assert (root(instance) / "cast.toml").read_bytes() == cast and instance.library.personas.updates() == []
    assert lockfile(instance)["persona"][0]["version"] == git.revision(remote)


def test_replace_pulls_the_new_face_at_the_same_version(instance, remote):
    pulled(instance)
    (remote / "avatars" / "farrenc2.png").write_bytes(PNG + b"2")
    moved(remote, FARRENC.replace("farrenc.png", "farrenc2.png"))
    instance.library.skills.update("", DIRECTOR)
    instance.library.personas.replace("farrenc", DIRECTOR)
    assert (root(instance) / "avatars" / "farrenc2.png").read_bytes() == PNG + b"2"
    assert {x["name"]: x["version"] for x in lockfile(instance)["avatar"]}["farrenc2.png"] == git.revision(remote)


def test_replace_and_keep_refuse_a_session_and_a_persona_with_no_update(instance, remote):
    pulled(instance)
    assert refusal(lambda: instance.library.personas.replace("farrenc", DIRECTOR)) == (Kind.REFUSED, "CURRENT")
    moved(remote)
    instance.library.skills.update("", DIRECTOR)
    assert refusal(lambda: instance.library.personas.replace("farrenc", SESSION)) == (Kind.REFUSED, "DIRECTOR")
    assert refusal(lambda: instance.library.personas.keep("clara", DIRECTOR)) == (Kind.NOT_FOUND, "NO_PERSONA")


def test_a_moved_source_is_refused(instance, remote):
    instance.library.skills.add("acme/templates", DIRECTOR)
    shown = str(git.revision(remote))[:7]
    moved(remote)
    instance.library.skills.update("", DIRECTOR)
    assert refusal(lambda: instance.library.personas.pull(["farrenc"], DIRECTOR, shown)) == (Kind.REFUSED, "MOVED")
    assert not (root(instance) / "personas").exists() and not (root(instance) / "avatars").exists()
    assert instance.library.personas.pull(["farrenc"], DIRECTOR, str(git.revision(remote))[:7]) == ["farrenc"]


def test_renaming_a_pulled_persona_moves_its_line(instance):
    pulled(instance)
    instance.library.personas.rename("farrenc", "clara", DIRECTOR)
    [p] = lockfile(instance)["persona"]
    assert (p["name"], p["path"]) == ("clara", "personas/farrenc.toml")
    assert [(v.word, v.state) for v in instance.library.personas.list()] == [("clara", "pulled")]


def test_dropping_a_pulled_persona_removes_its_line_and_keeps_the_avatar(instance):
    pulled(instance)
    instance.library.personas.drop("farrenc", DIRECTOR)
    assert "persona" not in lockfile(instance) and len(lockfile(instance)["avatar"]) == 1
    assert (root(instance) / "avatars" / "farrenc.png").is_file()


def test_a_session_cannot_pull(instance):
    instance.library.skills.add("acme/templates", DIRECTOR)
    assert refusal(lambda: instance.library.personas.pull(["farrenc"], SESSION)) == (Kind.REFUSED, "DIRECTOR")
    assert not (root(instance) / "personas").exists()


def test_a_persona_of_the_instance_is_own(instance):
    (root(instance) / "personas").mkdir()
    (root(instance) / "personas" / "clara.toml").write_text('name = "Clara"\n')
    [v] = instance.library.personas.list()
    assert (v.state, v.source, v.version, v.update) == ("own", "", "", "")


def test_a_persona_s_view_gives_its_avatar_as_the_instance_holds_it_whatever_folder_the_source_keeps_it_in(
    world, tmp_path, remote, instance
):
    (remote / "avatars" / "musiciens").mkdir()
    (remote / "avatars" / "musiciens" / "clara.png").write_bytes(PNG)
    (remote / "personas" / "clara.toml").write_text('name = "Clara"\nface = "avatars/musiciens/clara.png"\n')
    (remote / "personas" / "bare.toml").write_text('name = "Bare"\n')
    commit(remote)
    world.library.skills.add("acme/personas", DIRECTOR)
    offered = {p.word: (p.face, p.avatar) for p in world.library.personas.offered()}
    assert offered["clara"] == ("avatars/musiciens/clara.png", "clara.png")
    assert offered["farrenc"][1] == "farrenc.png" and offered["bare"] == ("", "")
