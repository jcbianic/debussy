"""The agent templates the package carries and the instance pulls (ADR 0032, D6 bis), through `Assignments.create(FromTemplate)`, `.templates()`, `.template_diff()` and `.cited()`: listed, pulled
only by the Director and never over a file, diffed against the instance's file, their commands cited, the posts they would fill."""

import tomllib
from pathlib import Path

import pytest

from debussy import agent as agent_brick
from debussy.agent import AgentPost, AssignmentTell, Birth, FromTemplate, parse_agent
from debussy.agent import templates as templates_module
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def agents_of(world):
    return world.folder.parent / "agents"


def test_the_package_carries_a_template_for_each_role_the_core_declares_and_each_reads_as_an_agent(world):
    listed = world.assignments.templates()
    assert len(listed) == 7 and {"archivist", "instance-steward"} <= {t.id for t in listed}
    assert {t.state for t in listed} == {"to_pull"}
    for t in listed:
        id = world.assignments.create(FromTemplate(word=t.id), DIRECTOR).id
        agent = parse_agent(id, tomllib.loads((agents_of(world) / f"{id}.toml").read_text()), id)
        assert agent.instructions or agent.brief  # the copy reads as an agent: its `template` is only where it comes from
    assert {t.state for t in world.assignments.templates()} == {"pulled"}


def test_the_steward_template_triggers_the_update_notes_at_each_version_change(world):
    id = world.assignments.create(FromTemplate(word="instance-steward"), DIRECTOR).id
    text = (agents_of(world) / f"{id}.toml").read_text()
    assert "debussy update notes --from <" in text and "`fix-instance`" in text


def test_a_pull_copies_the_template_under_an_emitted_id_and_is_refused_over_a_file_to_a_session_and_for_an_unknown_template(world):
    t = world.assignments._templates
    assert refusal(lambda: t.pull("archivist", Caller("session", "s1"))) == (Kind.REFUSED, "DIRECTOR")
    assert not agents_of(world).exists()  # nothing written without the Director's act
    pulled = t.pull("archivist", DIRECTOR)
    assert pulled.state == "pulled"
    written = (agents_of(world) / f"{pulled.agent}.toml").read_text()
    assert written == 'template = "archivist"\n' + (Path(agent_brick.__file__).parent / "templates" / "archivist.toml").read_text()
    assert refusal(lambda: t.pull("archivist", DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert [f.name for f in agents_of(world).glob("*.toml")] == [f"{pulled.agent}.toml"]
    assert refusal(lambda: t.pull("ravel", DIRECTOR)) == (Kind.NOT_FOUND, "NO_TEMPLATE")


def test_a_pull_without_an_instance_is_refused(world, tmp_path):
    bare = agent_brick.wire(world.ledger, Settings(home=None, runtime=tmp_path), world.sessions)
    assert refusal(lambda: bare.create(FromTemplate(word="archivist"), DIRECTOR)) == (Kind.REFUSED, "NO_INSTANCE")
    assert bare.cited() == [] and bare.unfilled() == []


def test_the_diff_shows_the_files_gap_with_the_template_line_by_line(world):
    t = world.assignments._templates
    assert refusal(lambda: t.diff("archivist")) == (Kind.NOT_FOUND, "NO_FILE")
    id = t.pull("archivist", DIRECTOR).agent
    assert t.diff("archivist") == []
    path = agents_of(world) / f"{id}.toml"
    path.write_text(path.read_text().replace("Tu es l'archiviste de l'instance", "Tu es l'archiviste"))
    lines = t.diff("archivist")
    assert lines[:2] == [f"--- agents/{id}.toml", f"+++ agents/{id}.toml (template)"]
    assert any(x.startswith("-Tu es l'archiviste : tu es prévenu") for x in lines)
    assert any(x.startswith("+Tu es l'archiviste de l'instance : tu es prévenu") for x in lines)
    assert refusal(lambda: t.diff("ravel")) == (Kind.NOT_FOUND, "NO_TEMPLATE")


def test_the_commands_the_files_cite_are_read_with_their_words_and_options(world):
    agents_of(world).mkdir()
    (agents_of(world) / "lead.toml").write_text(
        'allowed_tools = ["Bash(debussy session show *)"]\n'
        'instructions = """Lance `debussy session trace --name 3 --file x` puis\ndebussy agent show --name x\nDebussy et debussy.toml ne comptent pas."""\n'
    )
    assert [(c.agent, c.words, c.options) for c in world.assignments.cited()] == [
        ("lead", ["session", "show"], []),
        ("lead", ["session", "trace"], ["--name", "--file"]),
        ("lead", ["agent", "show"], ["--name"]),
    ]


def test_an_agent_that_holds_a_post_with_no_file_is_unfilled_with_the_template_to_pull(world, tmp_path):
    def post(agent, post, scope="b:1"):
        return AgentPost(agent=agent, scope=scope, scope_name="B", post=post, function="f")

    posts = [post("archivist", "Poste"), post("archivist", "Poste", "b:2"), post("ravel", "Poste")]
    a = agent_brick.Assignments(world.ledger, world.sessions, ids=world.registry, agents=agents_of(world), posts=lambda: posts)
    [u] = a.unfilled()  # ravel has no template: nothing to pull for it
    assert (u.agent, u.posts) == ("archivist", ["Poste (B)", "Poste (B)"])
    a.create(FromTemplate(word="archivist"), DIRECTOR)
    assert a.unfilled() == []


def test_what_no_agent_runs_is_added_at_its_birth_and_makes_no_version(world):
    (agents_of(world)).mkdir()
    (agents_of(world) / "lead.toml").write_text('instructions = "Tu mènes."\ndisallowed_tools = ["WebFetch"]\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7")), DIRECTOR)
    before = world.assignments.agent("lead")
    denied = ("Bash(debussy ticket close *)", "WebFetch")  # a made-up verb: the bricks above give theirs, a permission each
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, ids=world.registry, agents=agents_of(world), denied=denied)
    world.assignments.tell(AssignmentTell(name="lead-8", text="go", birth=Birth(role="lead", owner="ticket:8")), DIRECTOR)
    # its own, and what none runs once, each once: a whole tool and a pattern (how each is said is the harness's: `test_claude_argv.py`)
    assert world.agent.launches[-1][0].kit.denied == ("WebFetch", "Bash(debussy ticket close *)")
    after = world.assignments.agent("lead")
    assert [v.fingerprint for v in after.versions] == [v.fingerprint for v in before.versions]  # the same agent, the same version


def test_an_agents_version_does_not_move_when_only_the_package_changes(world, monkeypatch, tmp_path):
    (agents_of(world)).mkdir()
    (agents_of(world) / "lead.toml").write_text('instructions = "Tu mènes."\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7")), DIRECTOR)
    before = world.assignments.agent("lead")
    package = tmp_path / "package"
    package.mkdir()
    (package / "lead.toml").write_text('instructions = "Autre chose, que le paquet dit maintenant."\n')
    monkeypatch.setattr(templates_module, "PACKAGE", package)
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, ids=world.registry, agents=agents_of(world))
    after = world.assignments.agent("lead")
    assert [v.fingerprint for v in after.versions] == [v.fingerprint for v in before.versions]
    assert [(v.number, v.declared) for v in after.versions] == [(1, True)]  # the file did not change: the version is still today's


# ---- a file says the template it comes from (ADR 0076, PR 3): the agent is found by it


def declare(world, id, text='instructions = "Tu es là."\n'):
    agents_of(world).mkdir(exist_ok=True)
    (agents_of(world) / f"{id}.toml").write_text(text)


def role_born(world, ref):
    world.assignments.tell(AssignmentTell(name="n", text="go", birth=Birth(role=ref, owner="ticket:7")), DIRECTOR)
    return world.assignments.list().assignments[0].role


def test_a_file_that_names_its_template_is_the_template_s_pulled_agent_whatever_its_id(world):
    declare(world, "ravel2", 'template = "archivist"\ninstructions = "Tu es Beethoven."\n')
    assert {t.id: t.state for t in world.assignments.templates()}["archivist"] == "pulled"
    assert refusal(lambda: world.assignments.create(FromTemplate(word="archivist"), DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert not (agents_of(world) / "archivist.toml").exists()


def test_the_diff_of_a_template_reads_the_file_that_comes_from_it_without_its_template_line(world):
    t = world.assignments._templates
    path = agents_of(world) / f"{t.pull('archivist', DIRECTOR).agent}.toml"
    path.rename(agents_of(world) / "freud.toml")
    assert t.diff("archivist") == []  # the line `template = "archivist"` is where the file comes from, not a gap
    freud = agents_of(world) / "freud.toml"
    freud.write_text(freud.read_text() + "\n# à moi\n")
    lines = t.diff("archivist")
    assert lines[0] == "--- agents/freud.toml" and "+# à moi" not in lines and any(x.startswith("-# à moi") for x in lines)


def test_two_files_from_the_same_template_make_a_reference_to_it_ambiguous(world):
    declare(world, "ravel2", 'template = "archivist"\n')
    declare(world, "faure", 'template = "archivist"\n')
    with pytest.raises(DomainError) as e:
        role_born(world, "archivist")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_AGENT")
    assert "ravel2" in e.value.why and "faure" in e.value.why and "par son id" in e.value.why
    assert role_born(world, "faure") == "faure"  # an id is never ambiguous


def test_a_reference_is_the_agent_with_that_id_then_the_agent_from_that_template_then_the_generic_one(world):
    assert role_born(world, "archivist") == "archivist"  # no file: the generic agent served under the word
    world.assignments.retire(["ticket:7"], DIRECTOR, "x")
    declare(world, "ravel2", 'template = "archivist"\n')
    assert role_born(world, "archivist") == "ravel2"
    assert role_born(world, "ravel2") == "ravel2"


def test_a_file_with_the_id_of_the_word_wins_over_one_that_names_the_template(world):
    declare(world, "archivist")
    declare(world, "ravel2", 'template = "archivist"\n')
    assert role_born(world, "archivist") == "archivist"


def test_an_agent_from_a_template_is_not_unfilled_for_the_posts_that_name_the_template(world):
    def post(agent):
        return AgentPost(agent=agent, scope="b:1", scope_name="B", post="Poste", function="f")

    a = agent_brick.Assignments(
        world.ledger, world.sessions, ids=world.registry, agents=agents_of(world), posts=lambda: [post("archivist")]
    )
    assert [u.agent for u in a.unfilled()] == ["archivist"]
    declare(world, "ravel2", 'template = "archivist"\n')
    assert a.unfilled() == []


# ---------------------------------------------------------------------------------------------------------------- from a source (ADR 0088)

import subprocess  # noqa: E402

from debussy import git  # noqa: E402
from debussy.agent.templates import Templates  # noqa: E402
from debussy.ids import Ids  # noqa: E402
from debussy.library import Line  # noqa: E402

RAVEL = """instructions = "Tu es Ravel. Lance `debussy agent show --id 3`."
model = "opus"
effort = "high"
skills = ["tdd", "pr"]
allowed_tools = ["Bash(debussy *)", "Read"]
disallowed_tools = ["WebFetch"]
owns = ["repo:docs/"]
"""


KNOWN = {"agent": [], "agent show": ["--id"], "session": [], "session show": ["--id"]}  # command path -> the options it takes


def commit_all(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "templates"], check=True)


@pytest.fixture
def remote(tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "agents").mkdir(parents=True)
    (root / "agents" / "ravel.toml").write_text(RAVEL)
    (root / "personas").mkdir()
    (root / "personas" / "chopin.toml").write_text('name = "Chopin"\nface = "avatars/ravel.png"\n')
    (root / "cast.toml").write_text('ravel = "chopin"\n')  # the source says who plays its template: the preview reads it
    (root / "avatars").mkdir()
    (root / "avatars" / "ravel.png").write_bytes(b"png")
    (root / "skills" / "tdd").mkdir(parents=True)
    (root / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: Test first\n---\nBody\n")
    commit_all(root)
    return root


@pytest.fixture
def instance(world, tmp_path, remote):
    """The instance with a source plugged, played by the local repository; the catalogue knows `tdd` only, no avatar is pulled."""

    def fetch(url, here):
        git.clone(f"file://{remote}", here)

    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.fonds(tmp_path / "rt", fetch)
    world.assignments._templates = Templates(
        world.folder.parent / "agents",
        Ids(world.ledger),
        runtime=tmp_path / "rt",
        fetch=fetch,
        upstream=world.library,
        skills=world.library.skills,
        faces=lambda: {"ravel.png"},
    )
    world.library.skills.add("acme/templates", DIRECTOR)
    world.assignments.cited(KNOWN)  # what `debussy start` writes: the commands the CLI has
    return world


def test_a_source_offers_agents_and_the_preview_shows_what_a_pull_would_write(instance):
    t = instance.assignments._templates
    offered = [v for v in t.list() if v.source]
    assert [(v.id, v.source, v.state) for v in offered] == [("ravel", "acme/templates", "to_pull")]
    p = t.preview("ravel", "acme/templates")
    assert p.text == RAVEL and p.model == "opus" and p.effort == "high" and p.owns == ["repo:docs"]
    assert p.allowed_tools == ["Bash(debussy *)", "Read"] and p.disallowed_tools == ["WebFetch"]
    assert p.skills == ["tdd", "pr"]
    assert [(c.command, c.options) for c in p.commands] == [("debussy agent show", ["--id"])]
    assert (p.face, p.face_missing) == ("avatars/ravel.png", True)
    assert p.face_offer == "ravel.png"
    assert not (agents_of(instance) / "ravel.toml").exists() and not list(agents_of(instance).glob("*.toml"))  # a preview writes nothing


def test_create_without_applying_writes_nothing_and_says_what_pull_says(instance):
    before = instance.assignments._templates.preview("ravel", "acme/templates")  # the screen as it was, before `create` took it over
    made = instance.assignments.create(FromTemplate(word="ravel", source="acme/templates"), DIRECTOR, apply=False)
    assert made.preview == before and made.preview.text == RAVEL
    assert not list(agents_of(instance).glob("*.toml"))  # nothing written, no id emitted


def test_preview_says_a_skill_a_plugged_source_offers_is_to_pin_at_its_version(instance):
    p = instance.assignments.create(FromTemplate(word="ravel", source="acme/templates"), DIRECTOR, apply=False).preview
    tdd, pr = p.skills_needed
    assert (tdd.name, tdd.state, tdd.source) == ("tdd", "to_pin", "acme/templates")
    assert tdd.version == p.version  # the commit of the source's copy, the one the file is shown at
    assert (pr.name, pr.state, pr.source, pr.version) == ("pr", "unknown", "", "")


def lock(instance):
    return tomllib.loads((instance.folder.parent / "library.toml").read_text())


def test_pull_pins_the_skills_shown_and_plugs_no_source(instance):
    t = instance.assignments._templates
    shown = t.preview("ravel", "acme/templates")
    sources = lock(instance)["source"]
    t.pull("ravel", DIRECTOR, source="acme/templates", version=shown.version, pins={"tdd": shown.skills_needed[0].version})
    after = lock(instance)
    assert after["source"] == sources  # no source plugged, none added
    [line] = after["skill"]
    assert (line["name"], line["source"], line["version"][: len(shown.version)]) == ("tdd", "acme/templates", shown.version)
    assert [(n.name, n.state) for n in instance.library.skills.needs(["tdd", "pr"])] == [("tdd", "here"), ("pr", "unknown")]


def test_pull_is_refused_when_a_skill_source_moved_since_the_screen(instance, remote):
    t = instance.assignments._templates
    shown = t.preview("ravel", "acme/templates")
    before = (instance.folder.parent / "library.toml").read_text()
    (remote / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: changed\n---\nBody\n")
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    assert refusal(lambda: t.pull("ravel", DIRECTOR, source="acme/templates", pins={"tdd": shown.skills_needed[0].version})) == (
        Kind.REFUSED,
        "MOVED",
    )
    assert not list(agents_of(instance).glob("*.toml"))  # no agent
    assert (instance.folder.parent / "library.toml").read_text() == before  # no [[agent]] line, no [[skill]] line


def test_a_skill_nobody_offers_is_unknown_and_does_not_block_the_pull(instance):
    t = instance.assignments._templates
    shown = t.preview("ravel", "acme/templates")
    pulled = t.pull("ravel", DIRECTOR, source="acme/templates", version=shown.version)  # `pr`: nobody offers it, `tdd` is not asked for
    assert (agents_of(instance) / f"{pulled.agent}.toml").is_file()
    assert "skill" not in lock(instance)


def test_a_skill_already_pulled_is_here_and_not_pinned_again(instance):
    t = instance.assignments._templates
    instance.library.skills.pull(["tdd"], DIRECTOR)
    shown = t.preview("ravel", "acme/templates")
    assert [(n.name, n.state) for n in shown.skills_needed] == [("tdd", "here"), ("pr", "unknown")]
    t.pull("ravel", DIRECTOR, source="acme/templates", version=shown.version, pins={"tdd": shown.version})
    assert len(lock(instance)["skill"]) == 1


def test_a_pull_from_a_source_writes_the_text_shown_without_a_template_line_and_its_line(instance):
    t = instance.assignments._templates
    pulled = t.pull("ravel", DIRECTOR, source="acme/templates")
    written = (agents_of(instance) / f"{pulled.agent}.toml").read_text()
    assert written == RAVEL and "template" not in tomllib.loads(written)
    line = tomllib.loads((instance.folder.parent / "library.toml").read_text())["agent"][0]
    assert (line["name"], line["source"], line["path"]) == (pulled.agent, "acme/templates", "agents/ravel.toml")
    assert [(v.id, v.state, v.agent) for v in t.list() if v.source] == [("ravel", "pulled", pulled.agent)]
    assert refusal(lambda: t.pull("ravel", DIRECTOR, source="acme/templates")) == (Kind.REFUSED, "EXISTS")


def test_a_file_that_is_no_agent_is_refused_before_anything_is_written(instance, remote):
    t = instance.assignments._templates
    bad = {
        "notoml": "instructions = = no",
        "tests": 'instructions = "x"\n\n[[test]]\nname = "t"\n',
        "routine": 'instructions = "x"\nroutine = "daily"\n',
        "stamped": 'template = "archivist"\ninstructions = "x"\n',
    }
    for word, text in bad.items():
        (remote / "agents" / f"{word}.toml").write_text(text)
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    for word in bad:
        assert refusal(lambda w=word: t.preview(w, "acme/templates")) == (Kind.INVALID, "BAD_AGENT")
        assert refusal(lambda w=word: t.pull(w, DIRECTOR, source="acme/templates")) == (Kind.INVALID, "BAD_AGENT")
    assert not list(agents_of(instance).glob("*.toml")) and not (instance.folder.parent / "library.toml").read_text().count("[[agent]]")


def test_a_pull_from_a_source_is_refused_to_a_session_for_an_unplugged_source_and_an_unknown_template(instance):
    t = instance.assignments._templates
    assert refusal(lambda: t.pull("ravel", Caller("session", "s1"), source="acme/templates")) == (Kind.REFUSED, "DIRECTOR")
    assert refusal(lambda: t.pull("ravel", DIRECTOR, source="acme/other")) == (Kind.NOT_FOUND, "NO_SOURCE")
    assert refusal(lambda: t.pull("debussy", DIRECTOR, source="acme/templates")) == (Kind.NOT_FOUND, "NO_TEMPLATE")
    assert not list(agents_of(instance).glob("*.toml"))


def test_a_face_the_instance_holds_is_not_missing_and_a_face_no_library_offers_names_no_command(instance, remote):
    (instance.folder.parent / "avatars").mkdir()
    (instance.folder.parent / "avatars" / "ravel.png").write_bytes(b"png")
    p = instance.assignments.create(FromTemplate(word="ravel", source="acme/templates"), DIRECTOR, apply=False).preview
    assert (p.face, p.face_missing, p.face_offer) == ("avatars/ravel.png", False, "")
    (remote / "agents" / "faceless.toml").write_text('instructions = "x"\n')
    (remote / "personas" / "nobody.toml").write_text('name = "Nobody"\nface = "avatars/nobody.png"\n')
    (remote / "cast.toml").write_text('ravel = "chopin"\nfaceless = "nobody"\n')
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    q = instance.assignments.create(FromTemplate(word="faceless", source="acme/templates"), DIRECTOR, apply=False).preview
    assert (q.face_missing, q.face_offer) == (True, "")


def test_a_face_the_source_keeps_in_a_subfolder_is_offered_by_its_flat_name_and_held_when_the_instance_has_it_flat(instance, remote):
    (remote / "avatars" / "musiciens").mkdir()
    (remote / "avatars" / "musiciens" / "ravel.png").write_bytes(b"png")
    (remote / "avatars" / "ravel.png").unlink()
    (remote / "personas" / "chopin.toml").write_text('name = "Chopin"\nface = "avatars/musiciens/ravel.png"\n')
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    p = instance.assignments.create(FromTemplate(word="ravel", source="acme/templates"), DIRECTOR, apply=False).preview
    assert (p.face, p.face_missing, p.face_offer) == ("avatars/musiciens/ravel.png", True, "ravel.png")
    (instance.folder.parent / "avatars").mkdir()
    (instance.folder.parent / "avatars" / "ravel.png").write_bytes(b"png")  # where a pull of the avatar writes it
    p = instance.assignments.create(FromTemplate(word="ravel", source="acme/templates"), DIRECTOR, apply=False).preview
    assert (p.face_missing, p.face_offer) == (False, "")


@pytest.mark.parametrize("cast", ["", "ravel = 3\n", 'ravel = "ghost"\n', "ravel = [\n"])
def test_a_source_that_gives_no_readable_link_to_a_persona_gives_the_template_no_face(instance, remote, cast):
    (remote / "cast.toml").write_text(cast)
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    p = instance.assignments.create(FromTemplate(word="ravel", source="acme/templates"), DIRECTOR, apply=False).preview
    assert (p.face, p.face_missing, p.face_offer) == ("", False, "")


def test_a_source_that_offers_only_agents_is_plugged(world, tmp_path):
    root = tmp_path / "only"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "agents").mkdir()
    (root / "agents" / "ravel.toml").write_text(RAVEL)
    commit_all(root)
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    lib = world.fonds(tmp_path / "rt", lambda url, here: git.clone(f"file://{root}", here))
    assert lib.add("acme/only", DIRECTOR).offers["agent"] == 1


def test_a_pull_at_the_version_shown_is_refused_when_the_source_moved_since(instance, remote):
    t = instance.assignments._templates
    shown = t.preview("ravel", "acme/templates")
    (remote / "agents" / "ravel.toml").write_text(RAVEL + "# changed\n")
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    assert refusal(lambda: t.pull("ravel", DIRECTOR, source="acme/templates", version=shown.version)) == (Kind.REFUSED, "MOVED")
    assert not list(agents_of(instance).glob("*.toml"))  # nothing written: what was shown is not what the source holds
    again = t.preview("ravel", "acme/templates")
    id = t.pull("ravel", DIRECTOR, source="acme/templates", version=again.version).agent
    assert (agents_of(instance) / f"{id}.toml").read_text() == again.text


def test_a_command_the_cli_lacks_is_marked_wrong_in_the_preview_and_the_files_cited(instance, remote):
    t = instance.assignments._templates
    (remote / "agents" / "ravel.toml").write_text(RAVEL + "# `debussy agent shw` and `debussy agent show --idd 3`\n")
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    marks = [(c.command, c.wrong) for c in t.preview("ravel", "acme/templates").commands]
    assert marks == [
        ("debussy agent show", ""),
        ("debussy agent shw", "no command `debussy agent shw`"),
        ("debussy agent show", "`debussy agent show` takes no --idd"),
    ]
    (agents_of(instance) / "lead.toml").write_text('instructions = "`debussy session sho` puis `debussy session show --id 3`"\n')
    assert [c.wrong for c in t.cited()] == []  # `lead` is no agent the registry emitted: not read
    id = t.referents.issue()
    (agents_of(instance) / f"{id}.toml").write_text('instructions = "`debussy session sho` puis `debussy session show --id 3`"\n')
    assert [(c.command, c.wrong) for c in t.cited()] == [
        ("debussy session sho", "no command `debussy session sho`"),
        ("debussy session show", ""),
    ]


def test_a_pull_from_a_source_that_cites_a_command_the_cli_lacks_is_refused_before_any_write(instance, remote):
    t = instance.assignments._templates
    (remote / "agents" / "ravel.toml").write_text(RAVEL.replace("agent show", "agent shw"))
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    assert refusal(lambda: t.pull("ravel", DIRECTOR, source="acme/templates")) == (Kind.INVALID, "BAD_COMMAND")
    assert not list(agents_of(instance).glob("*.toml")) and "[[agent]]" not in (instance.folder.parent / "library.toml").read_text()


def test_without_the_list_every_command_cited_is_unverified_and_a_pull_from_a_source_is_refused(instance, tmp_path):
    (tmp_path / "rt" / "cli-commands.json").unlink()
    t = instance.assignments._templates
    [c] = t.preview("ravel", "acme/templates").commands
    assert "relancez debussy start" in c.wrong
    assert refusal(lambda: t.pull("ravel", DIRECTOR, source="acme/templates")) == (Kind.INVALID, "BAD_COMMAND")
    assert not list(agents_of(instance).glob("*.toml"))


def test_an_agent_pulled_from_a_source_says_when_its_file_moved_there_and_is_not_otherwise_touched(instance, remote):
    t = instance.assignments._templates
    id = t.pull("ravel", DIRECTOR, source="acme/templates").agent
    (remote / "avatars" / "ravel.png").write_bytes(b"other")  # another file moved: not this one
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    assert [v.update for v in t.list() if v.source] == [""]
    (remote / "agents" / "ravel.toml").write_text(RAVEL + "# changed\n")
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    [view] = [v for v in t.list() if v.source]
    assert view.update  # the short id of the version the source holds
    assert (agents_of(instance) / f"{id}.toml").read_text() == RAVEL  # information only: nothing is written


def test_an_agent_from_a_template_holds_the_posts_that_name_its_word_on_its_page_and_in_the_organisation(world):
    def post(label):
        return AgentPost(agent="archivist", scope="b:1", scope_name="B", post=label, function="keeper")

    a = agent_brick.Assignments(
        world.ledger, world.sessions, ids=world.registry, agents=agents_of(world), posts=lambda: [post("Poste"), post("Autre")]
    )
    [h] = a.agents().places[0].agents
    assert h.agent == "archivist"  # no file: the generic agent served under the word holds it
    id = a.create(FromTemplate(word="archivist"), DIRECTOR).id
    assert [(p.agent, p.post) for p in a.agent(id).posts] == [(id, "Poste"), (id, "Autre")]  # the post names it by its template's word
    listing = a.agents()
    assert [x.id for x in listing.agents] == [id]  # one agent, none other under the word
    [h] = listing.places[0].agents
    assert (h.agent, [p.post for p in h.posts]) == (id, ["Poste", "Autre"])  # held by the agent the word names, not by the word
    assert a.kinds() == {id: "keeper"}


def test_an_agent_pulled_from_a_source_answers_to_the_word_of_its_template_and_is_declared_under_it(instance):
    t = instance.assignments._templates
    assert instance.assignments.declared() == sorted(x.id for x in t.list() if not x.source)
    assert [a.state for a in instance.assignments.answers(["ravel"]).agents] == ["to_pull"]
    t.pull("ravel", DIRECTOR, source="acme/templates")
    assert [a.state for a in instance.assignments.answers(["ravel"]).agents] == ["here"]
    assert "ravel" in instance.assignments.declared()


def test_answers_tell_each_word_here_generic_to_pull_two_or_unknown_and_write_nothing(instance):
    a, t = instance.assignments, instance.assignments._templates
    told = a.answers(["ravel", "archivist", "ghost"]).agents
    assert [(x.word, x.state, x.source) for x in told] == [
        ("ravel", "to_pull", "acme/templates"),
        ("archivist", "generic", ""),
        ("ghost", "unknown", ""),
    ]
    assert told[0].grants is not None and told[0].version == told[0].grants.version and "aucune source" in told[2].why
    assert not (agents_of(instance)).exists() or not list(agents_of(instance).glob("*.toml"))
    t.pull("archivist", DIRECTOR)
    assert [x.state for x in a.answers(["archivist"]).agents] == ["here"]


def test_a_skill_two_agents_bring_is_answered_once_with_the_sources_each_says_to_plug(instance, remote):
    (remote / "agents" / "ravel.toml").write_text(RAVEL + '\n[[requires]]\nsources = ["c/z"]\n')
    (remote / "agents" / "chopin.toml").write_text(RAVEL.replace("Ravel", "Chopin") + '\n[[requires]]\nsources = ["d/y"]\n')
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    told = instance.assignments.answers(["ravel", "chopin"], skills=["tdd", "planning"])
    assert [(n.name, n.state, n.sources) for n in told.skills] == [
        ("tdd", "to_pin", []),
        ("planning", "unknown", []),
        ("pr", "to_plug", ["c/z", "d/y"]),
    ]


def test_two_agents_pulled_from_two_sources_for_one_word_are_refused_naming_both(instance):
    t = instance.assignments._templates
    first = t.pull("ravel", DIRECTOR, source="acme/templates").agent
    second = Ids(instance.ledger).emit("agent")
    (agents_of(instance) / f"{second}.toml").write_text(RAVEL)
    t._up.edit(lambda refs, lines: (refs, [*lines, Line(second, "other/templates", "agents/ravel.toml", "a" * 40)]))
    [ravel] = instance.assignments.answers(["ravel"]).agents
    assert ravel.state == "two" and first in ravel.why and second in ravel.why


@pytest.mark.parametrize(
    ("requires", "state", "sources"),
    [
        ((("a/x", "b/y"),), "to_plug", ["a/x", "b/y"]),  # OR inside a block, none plugged
        ((("acme/templates", "b/y"), ("c/z",)), "to_plug", ["c/z"]),  # AND between blocks: only the unsatisfied one
        ((("acme/templates",),), "unknown", []),  # every block satisfied, the skill still absent
        ((), "unknown", []),  # nothing said
    ],
)
def test_a_missing_skill_is_to_plug_where_a_block_is_unsatisfied(instance, requires, state, sources):
    [pr] = instance.library.skills.needs(["pr"], requires)
    assert (pr.state, pr.sources) == (state, sources)


def test_a_skill_a_plugged_source_offers_is_to_pin_whatever_requires_says(instance):
    tdd, pr = instance.library.skills.needs(["tdd", "pr"], (("c/z",),))
    assert (tdd.state, tdd.sources) == ("to_pin", [])
    assert (pr.state, pr.sources) == ("to_plug", ["c/z"])


def test_pull_with_skills_to_plug_succeeds_and_plugs_nothing(instance, remote):
    text = (remote / "agents" / "ravel.toml").read_text() + '\n[[requires]]\nsources = ["c/z"]\n'
    (remote / "agents" / "ravel.toml").write_text(text)
    commit_all(remote)
    instance.library.skills.update("", DIRECTOR)
    t = instance.assignments._templates
    shown = t.preview("ravel", "acme/templates")
    assert [(n.name, n.state, n.sources) for n in shown.skills_needed] == [("tdd", "to_pin", []), ("pr", "to_plug", ["c/z"])]
    before = lock(instance)["source"]
    t.pull("ravel", DIRECTOR, source="acme/templates", version=shown.version)
    assert lock(instance)["source"] == before
