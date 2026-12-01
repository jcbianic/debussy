"""An agent's skills (ADR 0066, ADR 0077), through `Assignments.skills`: libraries plugged in (Git repositories, played by a local one),
skills pulled at a version and pinned in `library.toml`, their updates read and applied, skills of the instance written or made its own in
`skills/`, skills installed and uninstalled in the agent's file, and the session that runs on those alone, the repository's own given back."""

import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest

from debussy import git
from debussy.agent import AgentEdit, Assignments, AssignmentTell, Birth, Library, parse_agent
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Kit

SESSION = Caller("session", "s1")


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


class Remote:
    """A Git repository that plays a library: skills written in it and committed."""

    def __init__(self, root: Path):
        self.root = root
        subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)

    def skill(self, name: str, description: str = "", folder: str | None = None, body: str = "") -> None:
        where = self.root / (folder or name)
        where.mkdir(parents=True, exist_ok=True)
        (where / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {description or name + ' skill'}\n---\n{body or 'Body of ' + name}\n"
        )

    def commit(self, message: str = "skills") -> str:
        ident = ["-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.root), *ident, "commit", "-q", "-m", message], check=True)
        return subprocess.run(["git", "-C", str(self.root), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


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

    return Library(world.folder.parent / "agents", tmp_path / "rt", fetch=fetch)


def agent_file(world, text='instructions = "Tu mènes."\n[persona]\nname = "Ravel"\n', id="lead"):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / f"{id}.toml").write_text(text)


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
    library._install("lead", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 2, 1)}
    library._uninstall("lead", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 2, 0)}


def test_a_skill_installed_on_two_agents_is_adopted_once(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world, id="lead")
    agent_file(world, id="other")
    library._install("lead", ["tdd"], DIRECTOR)
    library._install("other", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 1, 1)}


def test_a_skill_made_own_counts_in_its_library_until_it_is_unplugged(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    library.own("tdd", DIRECTOR)
    agent_file(world)
    library._install("lead", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 1, 1)}
    library._uninstall("lead", ["tdd"], DIRECTOR)
    library.remove("acme/skills", DIRECTOR)
    assert funnel(library) == {}  # its pin stays in skills.toml, its line is gone
    assert toml(world)["skill"][0]["own"] is True


def test_a_library_at_fault_offers_nothing_known_but_keeps_its_pulled_and_adopted(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world)
    library._install("lead", ["tdd"], DIRECTOR)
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
    return {s.source: (s.available, s.pulled, s.adopted, s.used) for s in library.sources(called=set(called))}


def test_used_counts_the_adopted_skills_a_session_called_once_whatever_the_agents(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd", "pr"], DIRECTOR)
    agent_file(world, id="lead")
    agent_file(world, id="other")
    library._install("lead", ["tdd"], DIRECTOR)
    library._install("other", ["tdd"], DIRECTOR)
    assert funnel(library) == {"acme/skills": (2, 2, 1)}
    assert [s.used for s in library.sources()] == [None]  # not read in this answer
    assert used(library, "tdd") == {"acme/skills": (2, 2, 1, 1)}
    assert used(library) == {"acme/skills": (2, 2, 1, 0)}


def test_a_skill_called_then_uninstalled_is_used_no_more(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world)
    library._install("lead", ["tdd"], DIRECTOR)
    assert used(library, "tdd") == {"acme/skills": (2, 1, 1, 1)}
    library._uninstall("lead", ["tdd"], DIRECTOR)
    assert used(library, "tdd") == {"acme/skills": (2, 1, 0, 0)}


def test_a_call_to_a_skill_outside_the_catalogue_counts_nowhere(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world)
    library._install("lead", ["tdd"], DIRECTOR)
    assert used(library, "verify", "tdd") == {"acme/skills": (2, 1, 1, 1)}
    assert used(library, "verify") == {"acme/skills": (2, 1, 1, 0)}


def test_a_library_at_fault_keeps_its_used(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world)
    library._install("lead", ["tdd"], DIRECTOR)
    shutil.rmtree(library._up.copy("acme/skills"))
    assert used(library, "tdd") == {"acme/skills": (None, 1, 1, 1)}


def test_the_libraries_usage_reads_the_names_the_sessions_called(world, library):
    agent_file(world, 'skills = ["tdd"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd", "pr"], DIRECTOR)
    world.assignments.skills = library
    one = world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    world.agent.call(one.run, "Skill", "debussy:tdd", skill="debussy:tdd")
    world.agent.call(one.run, "Skill", "verify", skill="verify")
    (shown,) = world.assignments.library_usage()
    assert (shown.available, shown.pulled, shown.adopted, shown.used) == (2, 2, 1, 1)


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
    bare = Library(world.folder.parent / "agents", tmp_path / "rt2", fetch=lambda url, here: git.clone(f"file://{empty.root}", here))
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


def test_a_hidden_folder_of_a_repository_is_a_library_and_its_skills_are_offered(world, library, remote):
    remote.skill("hid", "Hidden one", folder=".claude/skills/hid")
    remote.commit()
    for source in ("acme/skills", "acme/skills/.claude", "https://github.com/acme/skills/tree/main/.claude"):
        library.add(source, DIRECTOR)
        found = by_name(library)
        assert found["hid"].path == ".claude/skills/hid", source
        assert ("tdd" in found) == (source == "acme/skills"), source
        library.remove(library.sources()[0].source, DIRECTOR)
    library.add("acme/skills/.claude", DIRECTOR)
    assert library.pull(["hid"], DIRECTOR) == ["hid"]
    agent_file(world, 'skills = ["hid"]\n')
    repo = world.folder.parent / "work"
    repo.mkdir()
    _, kit = isolated(world, library, repo)
    assert (Path(kit.folders["hid"]) / "SKILL.md").is_file()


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
    (world.folder.parent / "skills.toml").write_text("[[source")
    with pytest.raises(DomainError) as e:
        library.sources()
    assert "skills.toml" in str(e.value) and "library.toml" not in str(e.value)
    (world.folder.parent / "library.toml").write_text("[[source")
    with pytest.raises(DomainError) as e:
        library.sources()
    assert "library.toml" in str(e.value)


# ---- the old name, skills.toml (ADR 0088)


def test_an_instance_with_only_skills_toml_works_as_before_and_is_migrated_at_the_first_write(world, library, remote):
    folder = world.folder.parent
    (folder / "skills.toml").write_text('[[source]]\nsource = "acme/skills"\n')
    library.update("acme/skills", DIRECTOR)
    assert [s.source for s in library.sources()] == ["acme/skills"] and not (folder / "library.toml").exists()
    library.pull(["tdd"], DIRECTOR)
    assert not (folder / "skills.toml").exists()
    assert toml(world)["source"] == [{"source": "acme/skills"}] and toml(world)["skill"][0]["name"] == "tdd"


def test_library_toml_wins_when_both_files_exist(world, library):
    folder = world.folder.parent
    (folder / "skills.toml").write_text('[[source]]\nsource = "old/one"\n')
    (folder / "library.toml").write_text('[[source]]\nsource = "new/one"\n')
    assert [s.source for s in library.sources()] == ["new/one"]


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
    assert library.show("tdd").text.endswith(
        "Rewritten.\n"
    )  # observed, not fixed: it falls back on what the source holds now (card 285 R3)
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
    library._uninstall("lead", ["tdd"], DIRECTOR)
    library.remove("acme/skills", DIRECTOR)
    assert toml(world) == {} and library.catalogue() == []


# ---- installed


def test_skills_are_installed_in_the_agents_file_a_librarys_pulled_first_an_unknown_refused_before_anything(world, library):
    agent_file(world)
    library.add("acme/skills", DIRECTOR)
    file = world.folder.parent / "agents" / "lead.toml"
    before = file.read_text()
    assert refusal(lambda: library._install("lead", ["tdd", "ghost"], DIRECTOR)) == (Kind.NOT_FOUND, "NO_SKILL")
    assert file.read_text() == before and "skill" not in toml(world)
    assert library._install("lead", ["tdd"], DIRECTOR) == ["tdd"]
    assert by_name(library, "lead")["tdd"].state == "pulled" and by_name(library, "lead")["tdd"].installed
    assert library._install("lead", ["pr", "tdd"], DIRECTOR) == ["tdd", "pr"]
    assert library._installed("lead") == ["tdd", "pr"] and file.read_text() == before.replace(
        "\n[persona]", '\nskills = ["tdd", "pr"]\n[persona]'
    )
    assert library._uninstall("lead", ["tdd"], DIRECTOR) == ["pr"]
    assert refusal(lambda: library._uninstall("lead", ["tdd"], DIRECTOR)) == (Kind.NOT_FOUND, "NOT_INSTALLED")
    assert refusal(lambda: library._install("lead", ["tdd"], SESSION)) == (Kind.REFUSED, "DIRECTOR")
    assert refusal(lambda: library._install("ravel", ["tdd"], DIRECTOR)) == (Kind.NOT_FOUND, "NO_FILE")


def test_an_existing_skills_line_is_replaced_where_it_is(world, library):
    agent_file(world, 'skills = ["tdd"]  # mine\ninstructions = "x"\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    library._install("lead", ["pr"], DIRECTOR)
    assert (world.folder.parent / "agents" / "lead.toml").read_text() == 'skills = ["tdd", "pr"]\ninstructions = "x"\n'


def test_without_an_instance_nothing_is_written(tmp_path):
    bare = Library(None, tmp_path / "rt")
    assert bare.sources() == [] and bare.catalogue() == [] and installable(bare) == set()
    assert refusal(lambda: bare.add("acme/skills", DIRECTOR)) == (Kind.REFUSED, "NO_INSTANCE")
    assert refusal(lambda: bare._installed("lead")) == (Kind.NOT_FOUND, "NO_FILE")
    assert refusal(lambda: bare.show("tdd")) == (Kind.NOT_FOUND, "NO_SKILL")


# ---- a session


def isolated(world, library, repo, name="lead-1"):
    assignments = Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        skills=library,
        clock=world.assignments._clock,
    )
    assignments.birth(name, Birth(role="lead", owner=f"ticket:{name}", cwd=str(repo)), DIRECTOR)
    return assignments, Kit.model_validate_json(assignments._store.assignment(name).entry.kit)  # type: ignore[union-attr]


def test_a_session_of_an_agent_runs_on_its_installed_skills_and_the_repositorys_instructions_given_back(world, library, tmp_path):
    repo = tmp_path / "work"
    (repo / ".claude" / "skills" / "mine").mkdir(parents=True)
    (repo / ".claude" / "skills" / "mine" / "SKILL.md").write_text("---\nname: mine\n---\nthe repository's own")
    (repo / "CLAUDE.md").write_text("@AGENTS.md\nSee `@not/imported.md`.\n")
    (repo / "AGENTS.md").write_text("Rule: tests first.\n")
    agent_file(world, 'skills = ["tdd", "review", "gone"]\ninstructions = "Tu mènes."\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    library.write("review", "Ours", DIRECTOR)
    _, kit = isolated(world, library, repo)
    assert kit.isolated and kit.instructions == "Tu mènes."
    assert kit.skills is None  # its skills are the folders of those installed, not a list of names
    assert sorted(kit.folders) == ["review", "tdd"]  # the repository's skill is not there, nor one gone
    assert (Path(kit.folders["tdd"]) / "notes.md").is_file()
    prompt = kit.context
    assert "Rule: tests first." in prompt and "imported.md" in prompt


def test_a_session_on_a_machine_without_the_pulled_skill_downloads_it_or_starts_without(world, library, remote, tmp_path):
    repo = tmp_path / "work"
    repo.mkdir()
    agent_file(world, 'skills = ["tdd"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    shutil.rmtree(tmp_path / "rt")
    _, kit = isolated(world, library, repo)
    assert list(kit.folders) == ["tdd"] and (Path(kit.folders["tdd"]) / "SKILL.md").is_file()
    shutil.rmtree(tmp_path / "rt")
    shutil.rmtree(remote.root)  # the library is gone: the session starts without the skill
    _, kit = isolated(world, library, repo, "lead-2")
    assert kit.folders == {} and kit.isolated


def test_isolation_says_an_installed_skill_with_no_folder_is_missing(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    role = parse_agent("lead", {"skills": ["tdd", "pr", "gone"]}, "lead")
    got = library._isolation(role, "")
    assert list(got.folders) == ["tdd"]
    assert got.missing == ("pr", "gone")  # `pr` is offered, not pinned; `gone` is offered by none: neither is dropped in silence


def test_the_agent_view_lists_its_missing_skills(world, library):
    agent_file(world, 'skills = ["tdd", "pr", "gone"]\ninstructions = "Tu mènes."\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    world.assignments.skills = library
    assert world.assignments.agent("lead").agent.skills_missing == ["pr", "gone"]


def test_without_a_library_a_session_is_launched_as_before(world):
    agent_file(world, 'skills = ["tdd"]\n')
    world.assignments.birth("lead-1", Birth(role="lead", owner="ticket:1"), DIRECTOR)
    kit = Kit.model_validate_json(world.assignments._store.assignment("lead-1").entry.kit)
    assert not kit.isolated and kit.skills == ("tdd",) and kit.folders == {}


# ---- what an agent did with its skills


def test_the_usage_of_an_agents_skills_adds_up_over_its_sessions_and_says_never_used_for_the_rest(world, library):
    agent_file(world, 'skills = ["tdd", "pr"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd", "pr"], DIRECTOR)
    world.assignments.skills = library  # the world's agents read the library a test plugged
    one = world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    world.agent.call(one.run, "Skill", "debussy:tdd", skill="debussy:tdd")
    world.agent.call(one.run, "Skill", "debussy:tdd", skill="debussy:tdd")
    world.agent.call(one.run, "Skill", "verify", skill="verify")
    world.agent.finish(one.run, result="ok")
    world.sessions.sweep()
    two = world.assignments.tell(AssignmentTell(name="lead-2", text="go", birth=Birth(role="lead", owner="ticket:2")))
    world.agent.call(two.run, "Skill", "tdd", skill="tdd")  # called as the catalogue says it: the same skill
    usage = {u.name: u for u in world.assignments.skill_usage("lead")}
    assert list(usage) == ["tdd", "pr", "verify"]  # installed first, in the file's order, then what was called without
    assert (usage["tdd"].calls, usage["tdd"].installed, usage["tdd"].in_catalogue, usage["tdd"].never_used) == (3, True, True, False)
    assert usage["tdd"].last_used.startswith("2026-")
    assert (usage["pr"].calls, usage["pr"].last_used, usage["pr"].never_used) == (0, "", True)
    assert (usage["verify"].calls, usage["verify"].installed, usage["verify"].in_catalogue) == (1, False, False)


def test_an_agent_with_no_file_and_no_session_has_no_usage(world):
    assert world.assignments.skill_usage("ravel") == []


def test_a_launch_of_an_isolated_agent_writes_nothing_when_what_it_gives_has_not_changed(world, library, tmp_path):
    repo = tmp_path / "work"
    repo.mkdir()
    (repo / "CLAUDE.md").write_text("Rule: tests first.\n")
    agent_file(world, 'skills = ["tdd"]\ninstructions = "Tu mènes."\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    assignments, _ = isolated(world, library, repo)
    first = assignments.terms("assignment:1", "lead")
    assert first is not None and first.kit is not None and first.kit.folders

    folders = [p for p in (tmp_path / "rt").rglob("*") if p.is_dir()]
    for p in (tmp_path / "rt").rglob("*"):  # what a rewrite would need: write permission
        p.chmod(0o555 if p.is_dir() else 0o444)
    try:
        again = assignments.terms("assignment:1", "lead")  # the pass reads it for each session that waits
    finally:
        for p in folders:
            p.chmod(0o755)
        for p in (tmp_path / "rt").rglob("*"):
            p.chmod(0o755 if p.is_dir() else 0o644)
    assert again is not None and again.kit == first.kit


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
    again = Library(world.folder.parent / "agents", tmp_path / "rt", fetch=lambda url, here: world.fetched.append(url))
    assert by_name(again)["tdd"].state == "pulled" and again.show("tdd").text.endswith("Body of tdd\n")
    assert world.fetched == [] and {"pulled", "sources"} <= {p.name for p in (tmp_path / "rt" / "library").iterdir()}
    assert not (tmp_path / "rt" / "skills" / "sources").exists()


# ---- whether an installed skill can be called (ADR 0066 §5, amended)


def uncallable(world, library, text: str) -> dict[str, str]:
    agent_file(world, text)
    if not library.sources():
        library.add("acme/skills", DIRECTOR)
        library.pull(["tdd", "pr"], DIRECTOR)
    world.assignments.skills = library
    return {u.name: u.uncallable for u in world.assignments.skill_usage("lead")}


def test_a_skill_installed_on_an_agent_without_the_skill_tool_says_no_tool(world, library):
    assert uncallable(world, library, 'skills = ["tdd"]\nallowed_tools = ["Read"]\n') == {"tdd": "no_tool"}


def test_a_callable_skill_and_one_called_without_being_installed_say_nothing(world, library):
    assert uncallable(world, library, 'skills = ["tdd"]\nallowed_tools = ["Read", "Skill"]\n') == {"tdd": ""}
    assert uncallable(world, library, 'skills = ["tdd"]\n') == {"tdd": ""}  # no tool written: every tool
    agent_file(world, 'allowed_tools = ["Read"]\n')
    one = world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    world.agent.call(one.run, "Skill", "verify", skill="verify")
    assert {u.name: u.uncallable for u in world.assignments.skill_usage("lead")} == {"verify": ""}


def test_the_reason_reads_the_agent_s_file_of_today_not_what_an_assignment_kept(world, library):
    agent_file(world, 'skills = ["tdd"]\nallowed_tools = ["Read"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    world.assignments.skills = library
    world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    assert world.assignments.skill_usage("lead")[0].uncallable == "no_tool"
    agent_file(world, 'skills = ["tdd"]\nallowed_tools = ["Read", "Skill"]\n')  # the assignment keeps the agent of its birth
    assert world.assignments.skill_usage("lead")[0].uncallable == ""


def test_an_agent_file_that_does_not_read_gives_no_reason(world, library):
    agent_file(world, 'skills = ["tdd"]\nallowed_tools = ["Read"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    world.assignments.skills = library
    assert world.assignments._uncallable("lead") == {"tdd": "no_tool"}
    agent_file(world, "skills = [\n")
    assert world.assignments._uncallable("lead") == {}


# ---- a skill reserved to the human


def lock(remote, name="tdd", head="disable-model-invocation: true"):
    """The skill `name` of the remote rewritten with `head` among its front matter, committed."""
    folder = remote.root / "skills" / name
    (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n{head}\n---\nBody\n")
    return remote.commit("lock")


def pulled(world, library, remote, head="disable-model-invocation: true", skills='skills = ["tdd"]\n'):
    lock(remote, head=head)
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world, skills)
    world.assignments.skills = library
    return world.assignments._uncallable("lead")


@pytest.mark.parametrize("value", ["true", "True", '"true"', "'true'"])
def test_a_skill_whose_head_says_disable_model_invocation_is_human_only(world, library, remote, value):
    assert pulled(world, library, remote, f"disable-model-invocation: {value}") == {"tdd": "human_only"}
    assert world.assignments.skill_usage("lead")[0].uncallable == "human_only"


@pytest.mark.parametrize("head", ["user-invocable: false", "disable-model-invocation: false", "disable-model-invocation: no"])
def test_user_invocable_false_or_disable_false_is_not_a_lock(world, library, remote, head):
    assert pulled(world, library, remote, head) == {}


def test_the_lock_is_read_in_the_instance_s_copy_before_the_pulled_one(world, library, remote):
    assert pulled(world, library, remote) == {"tdd": "human_only"}
    library.own("tdd", DIRECTOR)
    skill = world.folder.parent / "skills" / "tdd" / "SKILL.md"
    skill.write_text(skill.read_text().replace("disable-model-invocation: true\n", ""))  # the Director unlocks it in the instance
    assert world.assignments._uncallable("lead") == {}


def test_a_pulled_skill_is_read_at_its_version_when_the_runtime_has_no_folder(world, library, remote, tmp_path):
    assert pulled(world, library, remote) == {"tdd": "human_only"}
    shutil.rmtree(tmp_path / "rt" / "library" / "pulled")
    lock(remote, head="user-invocable: true")  # the source moved on; the copy of the source is still checked out at the pin
    library.update("acme/skills", DIRECTOR)
    world.fetched.clear()
    assert world.assignments._uncallable("lead") == {"tdd": "human_only"}
    assert world.fetched == [] and not (tmp_path / "rt" / "library" / "pulled").exists()


def test_nothing_readable_gives_no_reason_and_downloads_nothing(world, library, remote, tmp_path):
    assert pulled(world, library, remote) == {"tdd": "human_only"}
    shutil.rmtree(tmp_path / "rt" / "library" / "pulled")
    shutil.rmtree(tmp_path / "rt" / "library" / "sources")
    world.fetched.clear()
    assert world.assignments._uncallable("lead") == {}
    assert world.fetched == []


def test_no_tool_comes_before_the_lock(world, library, remote):
    assert pulled(world, library, remote, skills='skills = ["tdd"]\nallowed_tools = ["Read"]\n') == {"tdd": "no_tool"}


# ---- the warning at install


def installing(world, library, remote, names, skills="", tools='allowed_tools = ["Read"]\n'):
    if not library.sources():
        lock(remote, "tdd")
        library.add("acme/skills", DIRECTOR)
    agent_file(world, skills + tools)
    world.assignments.skills = library
    return world.assignments.edit("lead", AgentEdit(install=names), DIRECTOR)


def test_installing_a_skill_the_agent_cannot_call_installs_it_and_says_why(world, library, remote):
    done = installing(world, library, remote, ["tdd"], tools='allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n')
    assert done.skills == ["tdd"] and done.uncallable == {"tdd": "no_tool"}
    assert world.assignments.skills._installed("lead") == ["tdd"]
    locked = installing(world, library, remote, ["tdd"], tools='allowed_tools = ["Read", "Skill"]\n')
    assert locked.uncallable == {"tdd": "human_only"}


def test_only_the_skills_just_installed_are_announced(world, library, remote):
    done = installing(
        world, library, remote, ["pr"], skills='skills = ["tdd"]\n', tools='allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n'
    )
    assert done.skills == ["tdd", "pr"] and done.uncallable == {"pr": "no_tool"}  # tdd, installed before, is not announced
    assert installing(world, library, remote, ["tdd"], tools="").uncallable == {"tdd": "human_only"}
    assert installing(world, library, remote, ["pr"], tools="").uncallable == {}  # callable: nothing said


def test_installing_reads_no_session(world, library, remote, monkeypatch):
    def fail(*a, **k):
        raise AssertionError("install read a session")

    monkeypatch.setattr(world.assignments._sessions, "skill_calls", fail)
    assert installing(world, library, remote, ["tdd"], tools='allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n').uncallable == {
        "tdd": "no_tool"
    }


# ---- the Skill tool given at install


def tools_of(world):
    return tomllib.loads((world.folder.parent / "agents" / "lead.toml").read_text()).get("allowed_tools")


def test_installing_a_skill_adds_the_skill_tool_to_the_tools_the_file_writes(world, library, remote):
    done = installing(world, library, remote, ["pr"])  # allowed_tools = ["Read"]
    assert tools_of(world) == ["Read", "Skill"] and done.uncallable == {}
    installing(world, library, remote, ["pr"])  # again: not added twice
    assert tools_of(world) == ["Read", "Skill"]


def test_installing_touches_no_tool_when_none_is_written_or_the_file_has_skill_already(world, library, remote):
    installing(world, library, remote, ["pr"], tools="allowed_tools = []\n")
    assert tools_of(world) == []
    installing(world, library, remote, ["pr"], tools="")
    assert tools_of(world) is None
    installing(world, library, remote, ["pr"], tools='allowed_tools = ["Skill(pr)"]\n')
    assert tools_of(world) == ["Skill(pr)"]


def test_installing_adds_no_skill_tool_the_agent_or_the_instance_forbids_and_still_says_no_tool(world, library, remote):
    done = installing(world, library, remote, ["pr"], tools='allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n')
    assert tools_of(world) == ["Read"] and done.uncallable == {"pr": "no_tool"}
    world.assignments._denied = ("Skill",)
    done = installing(world, library, remote, ["pr"])
    assert tools_of(world) == ["Read"] and done.uncallable == {"pr": "no_tool"}


# ---- making a pulled skill callable


def unlockable(world, library, remote, head="disable-model-invocation: true\nuser-invocable: false"):
    pulled(world, library, remote, head)
    return world.folder.parent / "skills" / "tdd" / "SKILL.md"


def test_making_a_pulled_skill_callable_adopts_it_and_removes_the_one_line_of_its_head(world, library, remote):
    skill = unlockable(world, library, remote)
    library.unlock("tdd", DIRECTOR)
    assert skill.read_text() == "---\nname: tdd\ndescription: d\nuser-invocable: false\n---\nBody\n"
    assert (skill.parent / "notes.md").read_text() == "more"
    assert by_name(library)["tdd"].state == "own" and world.assignments._uncallable("lead") == {}


def test_making_callable_leaves_a_body_that_cites_the_line_and_a_skill_already_the_instance_s(world, library, remote):
    skill = unlockable(world, library, remote)
    library.own("tdd", DIRECTOR)
    skill.write_text("---\nname: tdd\ndisable-model-invocation: true\n---\ndisable-model-invocation: true\n")
    library.unlock("tdd", DIRECTOR)
    assert skill.read_text() == "---\nname: tdd\n---\ndisable-model-invocation: true\n"


def test_making_callable_refuses_as_own_does(world, library, remote):
    assert refusal(lambda: library.unlock("tdd", SESSION))[0] == Kind.REFUSED
    assert refusal(lambda: library.unlock("nope", DIRECTOR)) == (Kind.NOT_FOUND, "NO_SKILL")
    library.add("acme/skills", DIRECTOR)
    assert refusal(lambda: library.unlock("tdd", DIRECTOR)) == (Kind.REFUSED, "NOT_PULLED")
