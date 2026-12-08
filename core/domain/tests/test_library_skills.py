"""The catalogue of the skills (ADR 0066, ADR 0077, ADR 0116), through `Upstream.skills`: libraries plugged in (Git repositories, played by a local
one), skills pulled at a version and pinned in `library.toml`, their updates read and applied, skills of the instance written or made its own in
`skills/`. The fonds names no agent: which agent installs which skill reaches it by the port `holders`, `build.py`'s."""

import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest

from conftest import LocalLibrary as Remote
from conftest import write_agent
from debussy import git
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.library import FILE, Upstream

SESSION = Caller("session", "s1")


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def remote(tmp_path):
    r = Remote(tmp_path / "remote")
    r.skill("tdd", "Test first", folder="skills/tdd")
    r.skill("pr", "Write a PR body", folder="skills/pr")
    (r.root / "skills" / "tdd" / "notes.md").write_text("more")
    r.commit()
    return r


@pytest.fixture
def library(world, tmp_path, remote):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.fetched = []

    def fetch(url, here):  # every library is the local one: what an address says, a test does not reach
        world.fetched.append(url)
        git.clone(f"file://{remote.root}", here)

    return world.fonds(tmp_path / "rt", fetch)


def agent_file(world, text='instructions = "Tu mènes."\n', id="lead"):
    write_agent(world.folder.parent / "agents", id, text, 'name = "Ravel"\n')


def toml(world) -> dict[str, Any]:
    return tomllib.loads((world.folder.parent / "library.toml").read_text())


def installable(library):
    """The names an agent may install: the catalogue's skills the instance owns or has pulled."""
    return {s.name for s in library.catalogue() if s.state != "library"}


def by_name(library, id=""):
    return {s.name: s for s in library.catalogue(id)}


# ---- libraries


def test_a_library_is_plugged_in_and_offers_its_skills_without_giving_them(world, library):
    s = library.add("acme/skills", DIRECTOR)
    assert (s.source, s.available, len(s.commit), s.problem) == ("acme/skills", 2, 7, "")
    assert world.fetched == ["https://github.com/acme/skills"] and Path(s.path).is_dir()
    found = by_name(library)
    assert [(x.name, x.state, x.path, x.description) for x in found.values()] == [
        ("pr", "library", "skills/pr", "Write a PR body"),
        ("tdd", "library", "skills/tdd", "Test first"),
    ]
    assert installable(library) == set() and toml(world) == {"source": [{"source": "acme/skills"}]}
    detail = library.show("tdd")
    assert "Body of tdd" in detail.text and detail.files == ["notes.md"] and detail.diff == []


def test_a_skill_says_the_folder_that_holds_it_in_its_library_in_skills_and_once_unplugged(world, library, remote, tmp_path):
    remote.skill("root", "At the root", folder=".")  # a skill at the root of the repository
    remote.skill("deep", "Nested", folder="skills/engineering/backend/deep")
    remote.skill("lint", "Lint the code", folder="other/lint")
    remote.commit()
    library.add("acme/skills", DIRECTOR)
    assert {n: s.folder for n, s in by_name(library).items()} == {
        "root": "",
        "pr": "skills",
        "tdd": "skills",
        "deep": "skills/engineering/backend",
        "lint": "other",
    }
    library.remove("acme/skills", DIRECTOR)
    library.add("https://github.com/acme/skills/tree/main/skills", DIRECTOR)  # limited to a folder (ADR 0077, D6): relative to it
    assert {n: s.folder for n, s in by_name(library).items()} == {"pr": "", "tdd": "", "deep": "engineering/backend"}
    library.pull(["tdd", "deep"], DIRECTOR)
    assert {n: s.folder for n, s in by_name(library).items() if s.state == "pulled"} == {"tdd": "", "deep": "engineering/backend"}
    path = world.folder.parent / "library.toml"  # unplugged: the source left, the pins stay, and say where the skills were
    path.write_text(path.read_text().replace('[[source]]\nsource = "acme/skills/skills"\n', ""))
    assert library.sources() == []
    assert {n: (s.state, s.folder) for n, s in by_name(library).items()} == {
        "tdd": ("pulled", ""),
        "deep": ("pulled", "engineering/backend"),
    }
    own = world.folder.parent / "skills"
    (own / "mine").mkdir(parents=True)
    (own / "mine" / "SKILL.md").write_text("---\nname: mine\ndescription: x\n---\n")
    (own / "group" / "nested").mkdir(parents=True)
    (own / "group" / "nested" / "SKILL.md").write_text("---\nname: nested\ndescription: y\n---\n")
    assert {n: s.folder for n, s in by_name(library).items() if s.state == "own"} == {"mine": "", "nested": "group"}


# ---- the funnel of a library: offered, pulled, installed


def funnel(library):
    return {s.source: (s.available, s.pulled, s.adopted) for s in library.sources()}


def test_a_library_counts_what_it_offers_what_was_pulled_from_it_and_what_an_agent_installs(world, library, remote):
    library.add("acme/skills", DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 0, 0)}
    library.pull(["tdd", "pr"], DIRECTOR)
    agent_file(world)
    world.assignments._skills.install("lead", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 2, 1)}
    world.assignments._skills.uninstall("lead", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 2, 0)}


def test_a_skill_installed_on_two_agents_is_adopted_once(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world, id="lead")
    agent_file(world, id="other")
    world.assignments._skills.install("lead", ["tdd"], DIRECTOR)
    world.assignments._skills.install("other", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 1, 1)}


def test_a_skill_made_own_counts_in_its_library_until_it_is_unplugged(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    library.own("tdd", DIRECTOR)
    agent_file(world)
    world.assignments._skills.install("lead", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 1, 1)}
    world.assignments._skills.uninstall("lead", ["tdd"], DIRECTOR)
    library.remove("acme/skills", DIRECTOR)
    assert funnel(library) == {}  # its pin stays in library.toml, its line is gone
    assert toml(world)["skill"][0]["own"] is True


def test_a_library_at_fault_offers_nothing_known_but_keeps_its_pulled_and_adopted(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world)
    world.assignments._skills.install("lead", ["tdd"], DIRECTOR)
    shutil.rmtree(library._up.copy("acme/skills"))  # the copy is not made on this machine
    (shown,) = library.sources()
    assert (shown.available, shown.pulled, shown.adopted) == (None, 1, 1) and "Vérifier" in shown.problem


def test_a_skill_its_library_removed_still_counts_as_pulled(world, library, remote):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    shutil.rmtree(remote.root / "skills" / "tdd")
    remote.commit("drop tdd")
    (shown,) = library.update("", DIRECTOR)
    assert (shown.available, shown.pulled) == (1, 1)


def used(library, *called):
    library._called = lambda: set(called)  # the port `build.py` gives from the sessions: what they called
    return {s.source: (s.available, s.pulled, s.adopted, s.used) for s in library.sources(used=True)}


def test_used_counts_the_adopted_skills_a_session_called_once_whatever_the_agents(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd", "pr"], DIRECTOR)
    agent_file(world, id="lead")
    agent_file(world, id="other")
    world.assignments._skills.install("lead", ["tdd"], DIRECTOR)
    world.assignments._skills.install("other", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 2, 1)}
    assert [s.used for s in library.sources()] == [None]  # not read in this answer
    assert used(library, "tdd") == {"acme/skills": (2, 2, 1, 1)}
    assert used(library) == {"acme/skills": (2, 2, 1, 0)}


def test_a_skill_called_then_uninstalled_is_used_no_more(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world)
    world.assignments._skills.install("lead", ["tdd"], DIRECTOR)
    assert used(library, "tdd") == {"acme/skills": (2, 1, 1, 1)}
    world.assignments._skills.uninstall("lead", ["tdd"], DIRECTOR)
    assert used(library, "tdd") == {"acme/skills": (2, 1, 0, 0)}


def test_a_call_to_a_skill_outside_the_catalogue_counts_nowhere(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world)
    world.assignments._skills.install("lead", ["tdd"], DIRECTOR)
    assert used(library, "verify", "tdd") == {"acme/skills": (2, 1, 1, 1)}
    assert used(library, "verify") == {"acme/skills": (2, 1, 1, 0)}


def test_a_library_at_fault_keeps_its_used(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world)
    world.assignments._skills.install("lead", ["tdd"], DIRECTOR)
    shutil.rmtree(library._up.copy("acme/skills"))
    assert used(library, "tdd") == {"acme/skills": (None, 1, 1, 1)}


def test_a_library_is_refused_when_a_folder_empty_plugged_already_or_asked_by_a_session(world, library, tmp_path):
    assert refusal(lambda: library.add(str(tmp_path), DIRECTOR)) == (Kind.INVALID, "NO_FOLDER")
    assert refusal(lambda: library.add("not a source", DIRECTOR)) == (Kind.INVALID, "BAD_SOURCE")
    assert refusal(lambda: library.add("acme/skills", SESSION)) == (Kind.REFUSED, "DIRECTOR")
    library.add("acme/skills", DIRECTOR)
    assert refusal(lambda: library.add("acme/skills", DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert refusal(lambda: library.remove("elsewhere", DIRECTOR)) == (Kind.NOT_FOUND, "NO_SOURCE")
    assert refusal(lambda: library.update("elsewhere", DIRECTOR)) == (Kind.NOT_FOUND, "NO_SOURCE")
    empty = Remote(tmp_path / "empty")
    (empty.root / "README.md").write_text("nothing")
    empty.commit()
    bare = world.fonds(tmp_path / "rt2", lambda url, here: git.clone(f"file://{empty.root}", here))
    assert refusal(lambda: bare.add("acme/empty", DIRECTOR)) == (Kind.INVALID, "EMPTY_SOURCE")
    assert not (tmp_path / "rt2" / "library" / "sources" / "acme--empty").exists()


def test_a_library_limited_to_a_folder_offers_the_skills_under_it_alone(world, library, remote):
    remote.skill("lint", "Lint the code", folder="other/lint")
    remote.commit()
    s = library.add("https://github.com/acme/skills/tree/main/skills/", DIRECTOR)  # GitHub's address of a folder, as a browser shows it
    assert (s.source, s.available, s.problem) == ("acme/skills/skills", 2, "")
    assert world.fetched == ["https://github.com/acme/skills"] and toml(world)["source"] == [{"source": "acme/skills/skills"}]
    assert {x.name: x.path for x in library.catalogue()} == {"pr": "skills/pr", "tdd": "skills/tdd"}
    assert library.pull(["tdd"], DIRECTOR) == ["tdd"]
    (pin,) = toml(world)["skill"]
    assert (pin["source"], pin["path"]) == ("acme/skills/skills", "skills/tdd")  # a pin's path is the repository's
    assert "Body of tdd" in library.show("tdd").text
    assert refusal(lambda: library.add("acme/skills/skills", DIRECTOR)) == (Kind.REFUSED, "EXISTS")  # the same folder, written short
    assert library.add("https://github.com/acme/skills/tree/main", DIRECTOR).source == "acme/skills"  # the whole repository
    assert by_name(library)["lint"].source == "acme/skills"


def test_a_folder_of_a_library_is_refused_off_its_default_branch_or_outside_its_repository(world, library, remote, tmp_path):
    kept = tmp_path / "rt" / "library" / "sources"
    assert refusal(lambda: library.add("https://github.com/acme/skills/tree/v2/skills", DIRECTOR)) == (Kind.INVALID, "BRANCH")
    assert refusal(lambda: library.add("acme/skills/nowhere", DIRECTOR)) == (Kind.INVALID, "NO_SUCH_FOLDER")
    assert not kept.exists() or list(kept.iterdir()) == []
    for bad in (
        "acme/skills/../x",
        "acme/skills/.",
        "acme/skills/.git",
        "acme/skills/.GIT",
        "acme/skills/a/.Git/b",
        "acme/skills//x",
        "https://github.com/acme/skills/tree/main/a//b",
        "https://github.com/acme/skills/tree/main/.",
        "https://github.com/acme/skills/tree/main/.git",
    ):
        assert refusal(lambda bad=bad: library.add(bad, DIRECTOR)) == (Kind.INVALID, "BAD_SOURCE"), bad
    library.add("acme/skills/skills", DIRECTOR)
    shutil.rmtree(remote.root / "skills")
    (remote.root / "README.md").write_text("moved")
    remote.commit()
    (shown,) = library.update("", DIRECTOR)
    assert shown.available is None and "skills" in shown.problem and library.catalogue() == []


def test_a_skill_in_a_hidden_folder_never_hides_the_one_of_the_same_name_in_a_visible_folder(world, library, remote):
    remote.skill("tdd", "Hidden twin", folder=".claude/skills/tdd")
    remote.commit()
    library.add("acme/skills", DIRECTOR)
    shown = [s for s in library.catalogue() if s.name == "tdd"]
    assert [(s.path, s.description) for s in shown] == [("skills/tdd", "Test first")]


def test_a_symbolic_link_out_of_the_copy_is_no_folder_of_the_library(world, library, remote, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "SKILL.md").write_text("---\nname: out\ndescription: x\n---\n")
    (remote.root / "linked").symlink_to(outside)
    (remote.root / "inner").symlink_to("skills")
    remote.commit()
    assert refusal(lambda: library.add("acme/skills/linked", DIRECTOR)) == (Kind.INVALID, "NO_SUCH_FOLDER")
    assert not (tmp_path / "rt" / "skills" / "sources" / "acme--skills-linked").exists()
    s = library.add("acme/skills/inner", DIRECTOR)  # a link that stays inside the copy
    assert (s.available, s.problem) == (2, "")


def test_a_plugged_folder_that_becomes_a_link_out_of_the_copy_is_said_a_problem(world, library, remote, tmp_path):
    library.add("acme/skills/skills", DIRECTOR)
    outside = tmp_path / "outside"
    outside.mkdir()
    shutil.rmtree(remote.root / "skills")
    (remote.root / "skills").symlink_to(outside)
    remote.commit()
    (shown,) = library.update("", DIRECTOR)
    assert shown.available is None and shown.problem


def test_a_folder_left_in_library_toml_is_said_and_unplugged(world, library, tmp_path):
    (world.folder.parent / "library.toml").write_text(f'[[source]]\nsource = "{tmp_path}"\n')
    (shown,) = library.sources()
    assert shown.available is None and "dossier" in shown.problem and library.catalogue() == []
    library.update("", DIRECTOR)  # a folder is not read again
    library.remove(str(tmp_path), DIRECTOR)
    assert library.sources() == []


def test_a_library_not_copied_on_this_machine_says_so_and_is_copied_when_checked(world, library, tmp_path):
    (world.folder.parent / "library.toml").write_text('[[source]]\nsource = "acme/skills"\n')
    assert "Vérifier" in library.sources()[0].problem
    assert library.update("acme/skills", DIRECTOR)[0].available == 2


def test_a_malformed_library_toml_is_refused_saying_where(world, library):
    (world.folder.parent / "library.toml").write_text('[[skill]]\nname = "tdd"\n')
    assert refusal(library.sources) == (Kind.INVALID, "BAD_SKILLS")
    (world.folder.parent / "library.toml").write_text("[[source]]\nsource = 3\n")
    assert refusal(library.sources) == (Kind.INVALID, "BAD_SKILLS")
    (world.folder.parent / "library.toml").write_text("[[source")
    assert refusal(library.sources) == (Kind.INVALID, "BAD_SKILLS")


def test_a_malformed_lockfile_names_the_file_it_read(world, library):
    (world.folder.parent / "library.toml").write_text("[[source")
    with pytest.raises(DomainError) as e:
        library.sources()
    assert "library.toml" in str(e.value)


# ---- skills.toml is no longer read


def test_an_instance_with_only_skills_toml_has_no_source_and_a_write_leaves_the_file(world, library, remote):
    folder = world.folder.parent
    (folder / "skills.toml").write_text('[[source]]\nsource = "acme/skills"\n')
    assert library.sources() == []
    library.add("acme/templates", DIRECTOR)
    assert (folder / "skills.toml").exists() and [s.source for s in library.sources()] == ["acme/templates"]


# ---- pulled


def test_a_skill_pulled_is_pinned_at_its_version_and_downloaded_where_no_agent_reads(world, library, remote, tmp_path):
    library.add("acme/skills", DIRECTOR)
    assert refusal(lambda: library.pull(["tdd", "ghost"], DIRECTOR)) == (Kind.NOT_FOUND, "NO_SKILL")
    assert "skill" not in toml(world)
    assert refusal(lambda: library.pull(["tdd"], SESSION)) == (Kind.REFUSED, "DIRECTOR")
    assert library.pull(["tdd", "tdd"], DIRECTOR) == ["tdd"]
    (pin,) = toml(world)["skill"]
    head = git.revision(tmp_path / "rt" / "library" / "sources" / "acme--skills") or ""
    assert pin == {"name": "tdd", "source": "acme/skills", "path": "skills/tdd", "version": head}
    kept = tmp_path / "rt" / "library" / "pulled" / f"tdd@{head[:12]}"
    assert sorted(p.name for p in kept.iterdir()) == ["SKILL.md", "notes.md"]
    tdd = by_name(library)["tdd"]
    assert (tdd.state, tdd.version, tdd.update, tdd.source) == ("pulled", head[:7], "", "acme/skills")
    assert library.pull(["tdd"], DIRECTOR) == [] and installable(library) == {"tdd"}
    assert library.show("tdd").text.endswith("Body of tdd\n")


def test_an_update_is_read_from_the_checked_copy_shown_as_a_diff_and_applied_by_the_director(world, library, remote):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd", "pr"], DIRECTOR)
    first = toml(world)["skill"][1]["version"]
    remote.skill("tdd", "Test first", folder="skills/tdd", body="Test first, always.")
    second = remote.commit("tdd moves")
    assert by_name(library)["tdd"].update == ""  # not checked yet: the copy holds the first version
    library.update("", DIRECTOR)
    found = by_name(library)
    assert (found["tdd"].update, found["pr"].update) == (second[:7], "")  # pr's folder did not change
    detail = library.show("tdd")
    assert "-Body of tdd" in detail.diff and "+Test first, always." in detail.diff
    assert detail.text.endswith("Body of tdd\n")  # what agents have stays the version pinned
    assert refusal(lambda: library.upgrade(["ghost"], DIRECTOR)) == (Kind.REFUSED, "NOT_PULLED")
    assert library.upgrade([], DIRECTOR) == ["tdd"]
    pins = {p["name"]: p["version"] for p in toml(world)["skill"]}
    assert pins == {"pr": first, "tdd": second}
    assert by_name(library)["tdd"].update == "" and library.show("tdd").text.endswith("Test first, always.\n")
    assert library.upgrade(["pr"], DIRECTOR) == []


def test_a_pulled_skill_is_downloaded_again_on_a_machine_that_lacks_it(world, library, remote, tmp_path):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    old = toml(world)["skill"][0]["version"]
    remote.skill("tdd", body="Moved on.", folder="skills/tdd")
    remote.commit("later")
    shutil.rmtree(tmp_path / "rt")  # another machine: library.toml alone came with the instance's repository
    assert library.show("tdd").text.endswith("Body of tdd\n")  # the pinned version, fetched by its commit
    assert (tmp_path / "rt" / "library" / "pulled" / f"tdd@{old[:12]}").is_dir()


def test_a_skill_pinned_at_a_commit_its_library_no_longer_holds_is_not_downloaded_and_nothing_raises(world, library, remote, tmp_path):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    old = toml(world)["skill"][0]["version"]
    remote.skill("tdd", body="Rewritten.", folder="skills/tdd")
    subprocess.run(["git", "-C", str(remote.root), "add", "-A"], check=True)
    subprocess.run(
        ["git", "-C", str(remote.root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--amend", "-m", "rewritten"],
        check=True,
    )
    for gc in (("reflog", "expire", "--expire=now", "--all"), ("gc", "--prune=now", "-q")):
        subprocess.run(["git", "-C", str(remote.root), *gc], check=True)  # the old commit is gone from the remote, not just unreachable
    shutil.rmtree(tmp_path / "rt")  # another machine: its copy is cloned again, and never had the old commit
    library.update("acme/skills", DIRECTOR)  # does not raise
    assert not (tmp_path / "rt" / "library" / "pulled" / f"tdd@{old[:12]}").exists()
    library.catalogue()  # does not raise
    assert library.show("tdd").text.endswith("Rewritten.\n")  # observed, not fixed: it falls back on what the source holds now (285 R3)
    assert by_name(library)["tdd"].update == ""


# ---- the instance's own


def test_a_skill_made_the_instances_own_is_copied_into_skills_edited_and_says_what_its_library_did_since(world, library, remote):
    library.add("acme/skills", DIRECTOR)
    assert refusal(lambda: library.own("tdd", DIRECTOR)) == (Kind.REFUSED, "NOT_PULLED")
    library.pull(["tdd"], DIRECTOR)
    assert refusal(lambda: library.edit("tdd", "x", DIRECTOR)) == (Kind.REFUSED, "NOT_OWN")
    library.own("tdd", DIRECTOR)
    own = world.folder.parent / "skills" / "tdd"
    assert sorted(p.name for p in own.iterdir()) == ["SKILL.md", "notes.md"]
    assert toml(world)["skill"][0]["own"] is True
    tdd = by_name(library)["tdd"]
    assert (tdd.state, tdd.source, tdd.origin.split("@")[0], tdd.update) == ("own", "skills/", "acme/skills", "")
    assert installable(library) == {"tdd"}
    library.edit("tdd", "---\nname: tdd\ndescription: Ours now\n---\nOur way.\n", DIRECTOR)
    assert by_name(library)["tdd"].description == "Ours now"
    assert refusal(lambda: library.edit("tdd", "---\nname: other\n---\n", DIRECTOR)) == (Kind.INVALID, "BAD_SKILL")
    remote.skill("tdd", body="Upstream moved.", folder="skills/tdd")
    remote.commit()
    library.update("", DIRECTOR)
    assert by_name(library)["tdd"].update != ""
    assert "+Upstream moved." in library.show("tdd").diff
    assert library.upgrade([], DIRECTOR) == []  # a skill of the instance follows its library no more
    (own / "SKILL.md").unlink()
    shutil.rmtree(own)
    library.pull(["pr"], DIRECTOR)
    (own.parent / "pr").mkdir()
    assert refusal(lambda: library.own("pr", DIRECTOR)) == (Kind.REFUSED, "EXISTS")


def test_a_skill_is_written_from_nothing_in_skills_and_dropped(world, library):
    library.add("acme/skills", DIRECTOR)
    assert refusal(lambda: library.write("Bad Name", "", DIRECTOR)) == (Kind.INVALID, "BAD_SKILL")
    assert refusal(lambda: library.write("tdd", "", DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert refusal(lambda: library.write("review", "", SESSION)) == (Kind.REFUSED, "DIRECTOR")
    library.write("review", "Check a diff\nfor what  matters.", DIRECTOR)
    text = (world.folder.parent / "skills" / "review" / "SKILL.md").read_text()
    assert text.startswith("---\nname: review\ndescription: Check a diff for what matters.\n---\n")
    review = by_name(library)["review"]
    assert (review.state, review.origin, next(iter(by_name(library)))) == ("own", "", "review")
    assert library.show("review").skill.state == "own"
    assert refusal(lambda: library.drop(["pr"], DIRECTOR)) == (Kind.NOT_FOUND, "NO_SKILL")  # offered, not pulled
    assert library.drop(["review"], DIRECTOR) == ["review"]
    assert not (world.folder.parent / "skills" / "review").exists()


def test_a_skill_an_agent_installs_is_neither_dropped_nor_its_library_unplugged(world, library):
    agent_file(world, 'skills = ["tdd"]\n')
    agent_file(world, "oops = [", id="broken")  # a file that does not read holds nothing
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd", "pr"], DIRECTOR)
    assert by_name(library)["tdd"].agents == ["lead"]
    assert refusal(lambda: library.drop(["tdd"], DIRECTOR)) == (Kind.REFUSED, "INSTALLED")
    assert refusal(lambda: library.remove("acme/skills", DIRECTOR)) == (Kind.REFUSED, "IN_USE")
    assert library.drop(["pr"], DIRECTOR) == ["pr"] and [p["name"] for p in toml(world)["skill"]] == ["tdd"]
    world.assignments._skills.uninstall("lead", ["tdd"], DIRECTOR)
    library.remove("acme/skills", DIRECTOR)
    assert toml(world) == {} and library.catalogue() == []


def test_without_an_instance_nothing_is_written(tmp_path):
    bare = Upstream(None, tmp_path / "rt" / "library").skills
    assert bare.sources() == [] and bare.catalogue() == [] and installable(bare) == set()
    assert refusal(lambda: bare.add("acme/skills", DIRECTOR)) == (Kind.REFUSED, "NO_INSTANCE")
    assert refusal(lambda: bare.show("tdd")) == (Kind.NOT_FOUND, "NO_SKILL")


def test_a_description_written_as_a_yaml_block_is_read_whole(library, remote):
    (remote.root / "skills" / "tdd" / "SKILL.md").write_text(
        "---\nname: tdd\ndescription: >\n  Test first,\n  then the code.\n\nlicense: MIT\n---\nBody"
    )
    (remote.root / "skills" / "pr" / "SKILL.md").write_text("---\nname: pr\ndescription: |-\n  One line.\n---\n")
    remote.commit()
    library.add("acme/skills", DIRECTOR)
    assert {s.name: s.description for s in library.catalogue()} == {"pr": "One line.", "tdd": "Test first, then the code."}


def test_a_copy_kept_under_runtime_skills_moves_to_the_library_and_is_read_without_a_fetch(world, library, remote, tmp_path):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    (tmp_path / "rt" / "skills").mkdir()
    for kept in ("sources", "pulled"):  # the layout of before: both folders under runtime/skills
        (tmp_path / "rt" / "library" / kept).rename(tmp_path / "rt" / "skills" / kept)
    world.fetched.clear()
    again = Upstream(world.folder.parent / FILE, tmp_path / "rt" / "library", fetch=lambda url, here: world.fetched.append(url)).skills
    assert by_name(again)["tdd"].state == "pulled" and again.show("tdd").text.endswith("Body of tdd\n")
    assert world.fetched == [] and {"pulled", "sources"} <= {p.name for p in (tmp_path / "rt" / "library").iterdir()}
    assert not (tmp_path / "rt" / "skills" / "sources").exists()


def test_a_skill_an_agent_installs_is_refused_its_drop_through_the_port(world, tmp_path, remote):
    """The fonds names no agent: what installs a skill is a port `holders`, here a fake that says `lead` installs `tdd`."""
    holders = {"tdd": ["lead"]}
    fonds = Upstream(
        world.folder.parent / FILE,
        tmp_path / "rt" / "library",
        fetch=lambda url, here: git.clone(f"file://{remote.root}", here),
        holders=lambda: holders,
    ).skills
    fonds.add("acme/skills", DIRECTOR)
    fonds.pull(["tdd", "pr"], DIRECTOR)
    assert {s.name: s.agents for s in fonds.catalogue()} == {"pr": [], "tdd": ["lead"]}
    assert [s.name for s in fonds.catalogue("lead") if s.installed] == ["tdd"]
    assert refusal(lambda: fonds.drop(["tdd"], DIRECTOR)) == (Kind.REFUSED, "INSTALLED")
    assert refusal(lambda: fonds.remove("acme/skills", DIRECTOR)) == (Kind.REFUSED, "IN_USE")
    holders.clear()  # no agent installs it any more: the drop goes through
    assert fonds.drop(["tdd"], DIRECTOR) == ["tdd"]
