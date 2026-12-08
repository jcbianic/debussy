"""The avatars an instance pulls from a library (ADR 0088), through `Upstream.avatars` (`world.library`): a source plugged in (a local Git repository plays
it) that offers images in `avatars/`, each pulled at the same path of the instance, its line `[[avatar]]` written in `library.toml`; nothing
that is no image, nothing too big, and nothing already there is ever written over."""

import subprocess
import tomllib
from pathlib import Path

import pytest

from debussy import git
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

SESSION = Caller("session", "s1")
PNG = b"\x89PNG\r\n\x1a\n" + b"portrait"


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def commit(root: Path) -> str:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "avatars"], check=True)
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def remote(tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "avatars").mkdir(parents=True)
    (root / "avatars" / "bach.png").write_bytes(PNG)
    (root / "avatars" / "liszt.jpg").write_bytes(b"jpeg")
    commit(root)
    return root


@pytest.fixture
def instance(world, tmp_path, remote):
    """The instance's repository, its libraries and its avatars on one runtime, every source played by the local repository."""

    def fetch(url, here):
        git.clone(f"file://{remote}", here)

    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.fonds(tmp_path / "rt", fetch)
    return world


def lockfile(world):
    return tomllib.loads((world.folder.parent / "library.toml").read_text())


def test_an_avatar_is_offered_by_a_source_that_holds_no_skill_and_pulled_at_the_same_path(instance, remote):
    s = instance.library.skills.add("acme/templates", DIRECTOR)  # a source that offers only avatars is accepted
    assert (s.available, {k: n for k, n in s.offers.items() if k in ("skill", "avatar", "agent", "persona")}) == (
        0,
        {"skill": 0, "avatar": 2, "agent": 0, "persona": 0},
    )  # the world's fonds also counts the kinds of the instance module (palette, style)
    assert [(v.name, v.state) for v in instance.library.avatars.list()] == [("bach.png", "offered"), ("liszt.jpg", "offered")]
    assert instance.library.avatars.pull(["bach.png"], DIRECTOR) == ["bach.png"]
    assert (instance.folder.parent / "avatars" / "bach.png").read_bytes() == PNG
    assert not (instance.folder.parent / "avatars" / "liszt.jpg").exists()
    line = lockfile(instance)["avatar"][0]
    assert (line["name"], line["source"], line["path"]) == ("bach.png", "acme/templates", "avatars/bach.png")
    assert len(line["version"]) == 40
    assert [(v.name, v.state, len(v.version)) for v in instance.library.avatars.list()] == [
        ("bach.png", "pulled", 7),
        ("liszt.jpg", "offered", 0),
    ]


def test_a_source_that_offers_a_skill_and_an_avatar_keeps_both_lines_in_the_lockfile(instance, remote):
    (remote / "tdd").mkdir()
    (remote / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: Test first\n---\nBody\n")
    commit(remote)
    assert (instance.library.skills.add("acme/templates", DIRECTOR).available, instance.library.skills.sources()[0].offers["avatar"]) == (
        1,
        2,
    )
    instance.library.avatars.pull(["bach.png"], DIRECTOR)
    instance.library.skills.pull(["tdd"], DIRECTOR)  # the skills' table is written: the avatar's stays
    table = lockfile(instance)
    assert [x["name"] for x in table["avatar"]] == ["bach.png"] and [x["name"] for x in table["skill"]] == ["tdd"]
    instance.library.skills.drop(["tdd"], DIRECTOR)
    assert [x["name"] for x in lockfile(instance)["avatar"]] == ["bach.png"]


def test_an_avatar_that_is_no_raster_image_or_too_big_or_already_there_is_refused_and_nothing_is_written(instance, remote):
    (remote / "avatars" / "logo.svg").write_text("<svg onload='alert(1)'/>")
    (remote / "avatars" / "huge.png").write_bytes(b"x" * (2 * 1024 * 1024 + 1))
    commit(remote)
    instance.library.skills.add("acme/templates", DIRECTOR)
    here = instance.folder.parent / "avatars"
    assert refusal(lambda: instance.library.avatars.pull(["bach.png", "logo.svg"], DIRECTOR)) == (Kind.INVALID, "BAD_AVATAR")
    assert refusal(lambda: instance.library.avatars.pull(["bach.png", "huge.png"], DIRECTOR)) == (Kind.INVALID, "TOO_BIG")
    assert refusal(lambda: instance.library.avatars.pull(["nope.png"], DIRECTOR)) == (Kind.NOT_FOUND, "NO_AVATAR")
    assert not here.exists() and not (instance.folder.parent / "library.toml").read_text().count("[[avatar]]")
    here.mkdir()
    (here / "bach.png").write_bytes(b"mine")
    assert refusal(lambda: instance.library.avatars.pull(["bach.png"], DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert (here / "bach.png").read_bytes() == b"mine"  # never written over


def test_only_the_director_pulls_an_avatar(instance):
    instance.library.skills.add("acme/templates", DIRECTOR)
    assert refusal(lambda: instance.library.avatars.pull(["bach.png"], SESSION)) == (Kind.REFUSED, "DIRECTOR")
    assert not (instance.folder.parent / "avatars").exists()


PNG2 = b"\x89PNG\r\n\x1a\n" + b"new portrait"


def moved_upstream(remote: Path, data: bytes = PNG2, name: str = "bach.png") -> None:
    (remote / "avatars" / name).write_bytes(data)
    commit(remote)


def pulled(instance, *names):
    a = instance.assignments
    instance.library.skills.add("acme/templates", DIRECTOR)
    instance.library.avatars.pull(list(names), DIRECTOR)
    return a


def test_an_avatar_changed_upstream_is_an_update_until_the_director_chooses_and_nothing_changes_before(instance, remote):
    pulled(instance, "bach.png", "liszt.jpg")
    assert instance.library.avatars.updates() == []
    moved_upstream(remote)
    instance.library.skills.update("", DIRECTOR)
    assert [(v.name, len(v.update)) for v in instance.library.avatars.updates()] == [("bach.png", 7)]  # liszt.jpg did not change
    assert [v.update != "" for v in instance.library.avatars.list() if v.state == "pulled"] == [True, False]
    assert (instance.folder.parent / "avatars" / "bach.png").read_bytes() == PNG
    assert instance.library.avatars.image("bach.png") == PNG and instance.library.avatars.upstream("bach.png") == PNG2


def test_replace_writes_the_upstream_image_and_moves_the_version_and_the_signal_returns_at_the_next_change(instance, remote):
    pulled(instance, "bach.png")
    moved_upstream(remote)
    instance.library.skills.update("", DIRECTOR)
    assert instance.library.avatars.replace("bach.png", DIRECTOR) == "bach.png"
    assert (instance.folder.parent / "avatars" / "bach.png").read_bytes() == PNG2
    assert instance.library.avatars.updates() == []
    assert lockfile(instance)["avatar"][0]["version"] == git.revision(remote)
    moved_upstream(remote, b"\x89PNG\r\n\x1a\nthird")
    instance.library.skills.update("", DIRECTOR)
    assert [v.name for v in instance.library.avatars.updates()] == ["bach.png"]


def test_keep_leaves_the_file_and_moves_the_version_so_the_signal_goes_out(instance, remote):
    pulled(instance, "bach.png")
    before = lockfile(instance)["avatar"][0]["version"]
    moved_upstream(remote)
    instance.library.skills.update("", DIRECTOR)
    assert instance.library.avatars.keep("bach.png", DIRECTOR) == "bach.png"
    assert (instance.folder.parent / "avatars" / "bach.png").read_bytes() == PNG
    assert lockfile(instance)["avatar"][0]["version"] != before
    assert instance.library.avatars.updates() == []


def test_replace_and_keep_refuse_a_session_a_name_not_pulled_and_an_avatar_with_no_update(instance, remote):
    pulled(instance, "bach.png")
    assert refusal(lambda: instance.library.avatars.replace("bach.png", DIRECTOR)) == (Kind.REFUSED, "CURRENT")
    assert refusal(lambda: instance.library.avatars.keep("bach.png", DIRECTOR)) == (Kind.REFUSED, "CURRENT")
    moved_upstream(remote)
    instance.library.skills.update("", DIRECTOR)
    assert refusal(lambda: instance.library.avatars.replace("bach.png", SESSION)) == (Kind.REFUSED, "DIRECTOR")
    assert refusal(lambda: instance.library.avatars.keep("bach.png", SESSION)) == (Kind.REFUSED, "DIRECTOR")
    assert refusal(lambda: instance.library.avatars.keep("liszt.jpg", DIRECTOR)) == (Kind.NOT_FOUND, "NO_AVATAR")
    assert (instance.folder.parent / "avatars" / "bach.png").read_bytes() == PNG


def test_replace_checks_the_size_again_and_a_source_unplugged_gives_neither_signal_nor_error(instance, remote):
    pulled(instance, "bach.png")
    moved_upstream(remote, b"x" * (2 * 1024 * 1024 + 1))
    instance.library.skills.update("", DIRECTOR)
    assert refusal(lambda: instance.library.avatars.replace("bach.png", DIRECTOR)) == (Kind.INVALID, "TOO_BIG")
    assert (instance.folder.parent / "avatars" / "bach.png").read_bytes() == PNG
    instance.library.skills.remove("acme/templates", DIRECTOR)
    assert instance.library.avatars.updates() == []


def test_the_upstream_image_of_an_offered_avatar_is_read_before_it_is_pulled(instance, remote):
    instance.library.skills.add("acme/templates", DIRECTOR)
    assert instance.library.avatars.upstream("bach.png") == PNG and not (instance.folder.parent / "avatars").exists()
    assert refusal(lambda: instance.library.avatars.upstream("ghost.png")) == (Kind.NOT_FOUND, "NO_AVATAR")


def ranged(remote: Path, **collections: dict[str, bytes]) -> None:
    """Put avatars in sub-folders of the source's `avatars/`: `ranged(remote, musiciens={"bach.png": PNG})`."""
    for collection, files in collections.items():
        (remote / "avatars" / collection).mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (remote / "avatars" / collection / name).write_bytes(data)
    commit(remote)


def test_a_source_offers_its_avatars_grouped_by_collection_one_level_deep(instance, remote):
    (remote / "avatars" / "bach.png").unlink()
    ranged(remote, musiciens={"bach.png": PNG, "chopin.png": PNG}, peintres={"monet.png": PNG})
    (remote / "avatars" / "peintres" / "deep").mkdir()
    (remote / "avatars" / "peintres" / "deep" / "too-far.png").write_bytes(PNG)
    commit(remote)
    assert instance.library.skills.add("acme/templates", DIRECTOR).offers["avatar"] == 4
    assert [(v.collection, v.name) for v in instance.library.avatars.list()] == [
        ("", "liszt.jpg"),
        ("musiciens", "bach.png"),
        ("musiciens", "chopin.png"),
        ("peintres", "monet.png"),
    ]
    assert [v.name for v in instance.library.avatars.list("musiciens")] == ["bach.png", "chopin.png"]
    assert [v.name for v in instance.library.avatars.list("")] == ["liszt.jpg"]


def test_pulling_a_collection_writes_what_the_instance_lacks_flat_and_skips_what_it_has(instance, remote):
    (remote / "avatars" / "bach.png").unlink()
    ranged(remote, musiciens={"bach.png": PNG, "chopin.png": PNG, "ravel.png": PNG})
    instance.library.skills.add("acme/templates", DIRECTOR)
    here = instance.folder.parent / "avatars"
    here.mkdir()
    (here / "chopin.png").write_bytes(b"mine")
    assert instance.library.avatars.pull([], DIRECTOR, collection="musiciens") == ["bach.png", "ravel.png"]
    assert sorted(p.name for p in here.iterdir()) == ["bach.png", "chopin.png", "ravel.png"]  # flat
    assert (here / "chopin.png").read_bytes() == b"mine"  # never written over
    assert [(x["name"], x["path"]) for x in lockfile(instance)["avatar"]] == [
        ("bach.png", "avatars/musiciens/bach.png"),
        ("ravel.png", "avatars/musiciens/ravel.png"),
    ]
    assert [(v.name, v.collection, v.state) for v in instance.library.avatars.list("musiciens")] == [
        ("bach.png", "musiciens", "pulled"),
        ("chopin.png", "musiciens", "offered"),
        ("ravel.png", "musiciens", "pulled"),
    ]
    assert (here / "chopin.png").read_bytes() == b"mine"


def test_pulling_a_collection_already_there_writes_nothing_and_an_unknown_one_is_refused(instance, remote):
    (remote / "avatars" / "bach.png").unlink()
    ranged(remote, musiciens={"bach.png": PNG})
    instance.library.skills.add("acme/templates", DIRECTOR)
    here = instance.folder.parent / "avatars"
    here.mkdir()
    (here / "bach.png").write_bytes(b"mine")
    assert instance.library.avatars.pull([], DIRECTOR, collection="musiciens") == []
    assert not (instance.folder.parent / "library.toml").read_text().count("[[avatar]]")
    assert refusal(lambda: instance.library.avatars.pull([], DIRECTOR, collection="robots")) == (Kind.NOT_FOUND, "NO_COLLECTION")
    assert refusal(lambda: instance.library.avatars.pull([], SESSION, collection="musiciens")) == (Kind.REFUSED, "DIRECTOR")


def test_a_word_offered_at_two_paths_is_ambiguous_and_nothing_is_written(instance, remote):
    ranged(remote, musiciens={"bach.png": PNG, "ravel.png": PNG}, peintres={"bach.png": PNG2})
    instance.library.skills.add("acme/templates", DIRECTOR)
    with pytest.raises(DomainError) as e:
        instance.library.avatars.pull([], DIRECTOR, collection="musiciens")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "AMBIGUOUS")
    assert "avatars/musiciens/bach.png" in e.value.why and "avatars/peintres/bach.png" in e.value.why
    assert refusal(lambda: instance.library.avatars.pull(["bach.png"], DIRECTOR)) == (Kind.REFUSED, "AMBIGUOUS")
    assert not (instance.folder.parent / "avatars").exists()
    assert not (instance.folder.parent / "library.toml").read_text().count("[[avatar]]")


def test_an_avatar_of_a_collection_is_pulled_by_its_name_and_updated_at_its_own_path(instance, remote):
    (remote / "avatars" / "bach.png").unlink()
    ranged(remote, musiciens={"bach.png": PNG})
    instance.library.skills.add("acme/templates", DIRECTOR)
    assert instance.library.avatars.upstream("bach.png") == PNG  # read before it is pulled
    assert instance.library.avatars.pull(["bach.png"], DIRECTOR) == ["bach.png"]
    assert (instance.folder.parent / "avatars" / "bach.png").read_bytes() == PNG
    ranged(remote, musiciens={"bach.png": PNG2})
    instance.library.skills.update("", DIRECTOR)
    assert [v.update != "" for v in instance.library.avatars.list() if v.state == "pulled"] == [True]
    instance.library.avatars.replace("bach.png", DIRECTOR)
    assert (instance.folder.parent / "avatars" / "bach.png").read_bytes() == PNG2


def test_an_avatar_pulled_before_it_was_ranged_keeps_its_image_and_loses_its_signal(instance, remote):
    instance.library.skills.add("acme/templates", DIRECTOR)
    instance.library.avatars.pull(["bach.png"], DIRECTOR)  # the line cites avatars/bach.png
    (remote / "avatars" / "bach.png").rename(remote / "avatars" / "moved.png")
    ranged(remote, musiciens={"bach.png": PNG2})
    instance.library.skills.update("", DIRECTOR)
    assert (instance.folder.parent / "avatars" / "bach.png").read_bytes() == PNG
    assert [(v.name, v.collection, v.update) for v in instance.library.avatars.list("")] == [
        ("bach.png", "", ""),
        ("liszt.jpg", "", ""),
        ("moved.png", "", ""),
    ]
