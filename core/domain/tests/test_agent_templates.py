"""The agent templates the package carries and the instance pulls (ADR 0032, D6 bis), through `Assignments.templates`: listed, pulled
only by the Director and never over a file, diffed against the instance's file, their commands cited, the posts they would fill."""

import json
import shutil
import tomllib
from pathlib import Path

import pytest

from debussy import agent as agent_brick
from debussy.agent import AgentPost, AssignmentTell, Birth, parse_agent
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
    listed = world.assignments.templates.list()
    assert len(listed) == 9 and {"hr", "instance", "instance-master"} <= {t.id for t in listed}
    assert {t.state for t in listed} == {"to_pull"}
    functions = sorted({t.function for t in listed if t.function})
    for t in listed:
        assert t.template.startswith(f"{t.id}@") and t.version >= 1
        world.assignments.templates.pull(t.id, DIRECTOR)
        text = (agents_of(world) / f"{t.id}.toml").read_text()
        agent = parse_agent(t.id, tomllib.loads(text), t.id, functions)
        assert agent.template == t.template and (agent.instructions or agent.brief)
    assert {t.state for t in world.assignments.templates.list()} == {"current"}
    hr = parse_agent("hr", tomllib.loads((agents_of(world) / "hr.toml").read_text()), "hr")
    assert "Bash(debussy agent propose *)" in (hr.allowed_tools or ())


def test_a_pull_copies_the_template_verbatim_and_is_refused_over_a_file_to_a_session_and_for_an_unknown_template(world):
    t = world.assignments.templates
    assert refusal(lambda: t.pull("hr", Caller("session", "s1"))) == (Kind.REFUSED, "DIRECTOR")
    assert not agents_of(world).exists()  # nothing written without the Director's act
    assert t.pull("hr", DIRECTOR).state == "current"
    written = (agents_of(world) / "hr.toml").read_text()
    assert written.startswith('template = "hr@1"')
    assert refusal(lambda: t.pull("hr", DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert (agents_of(world) / "hr.toml").read_text() == written
    assert refusal(lambda: t.pull("ravel", DIRECTOR)) == (Kind.NOT_FOUND, "NO_TEMPLATE")


def test_a_pull_without_an_instance_is_refused(world, tmp_path):
    bare = agent_brick.wire(world.ledger, Settings(home=None, runtime=tmp_path), world.sessions)
    assert refusal(lambda: bare.templates.pull("hr", DIRECTOR)) == (Kind.REFUSED, "NO_INSTANCE")
    assert bare.templates.cited() == [] and bare.unfilled() == []


def test_a_file_the_instance_wrote_is_its_own_and_one_pulled_from_an_older_version_is_behind(world, monkeypatch, tmp_path):
    source = tmp_path / "templates"
    shutil.copytree(Path(agent_brick.__file__).parent / "templates", source)
    monkeypatch.setattr("debussy.agent.templates.PACKAGE", source)  # the package, as a newer Debussy would carry it
    t = agent_brick.Assignments(world.ledger, world.sessions, agents=agents_of(world)).templates
    agents_of(world).mkdir()
    (agents_of(world) / "hr.toml").write_text('instructions = "À moi."\n')
    (agents_of(world) / "instance.toml").write_text('template = "instance@1"\ninstructions = "x"\n')
    (source / "instance.toml").write_text((source / "instance.toml").read_text().replace("instance@1", "instance@2"))
    by = {x.id: (x.state, x.pulled) for x in t.list()}
    assert by["hr"] == ("own", "") and by["instance"] == ("behind", "instance@1") and by["hr"] and by["instance-master"][0] == "to_pull"


def test_the_diff_shows_the_files_gap_with_the_template_line_by_line(world):
    t = world.assignments.templates
    assert refusal(lambda: t.diff("hr")) == (Kind.NOT_FOUND, "NO_FILE")
    t.pull("hr", DIRECTOR)
    assert t.diff("hr") == []
    path = agents_of(world) / "hr.toml"
    path.write_text(path.read_text().replace("Tu es l'agent RH de Debussy.", "Tu es RH."))
    lines = t.diff("hr")
    assert lines[:2] == ["--- agents/hr.toml", "+++ agents/hr.toml (template)"]
    assert any(x.startswith("-Tu es RH. Le Directeur") for x in lines)
    assert any(x.startswith("+Tu es l'agent RH de Debussy. Le Directeur") for x in lines)
    assert refusal(lambda: t.diff("ravel")) == (Kind.NOT_FOUND, "NO_TEMPLATE")


def test_the_commands_the_files_cite_are_read_with_their_words_and_options(world):
    agents_of(world).mkdir()
    (agents_of(world) / "lead.toml").write_text(
        'allowed_tools = ["Bash(debussy session show *)"]\n'
        'instructions = """Lance `debussy session trace --name 3 --file x` puis\ndebussy agent propose --why "…" --file -\nDebussy et debussy.toml ne comptent pas."""\n'
    )
    assert [(c.agent, c.words, c.options) for c in world.assignments.templates.cited()] == [
        ("lead", ["session", "show"], []),
        ("lead", ["session", "trace"], ["--name", "--file"]),
        ("lead", ["agent", "propose"], ["--why", "--file"]),
    ]


def test_an_agent_that_holds_a_post_with_no_file_is_unfilled_with_the_template_to_pull(world, tmp_path):
    def post(agent, post, scope="b:1"):
        return AgentPost(agent=agent, scope=scope, scope_name="B", post=post, function="f", weight=1, share=100)

    posts = [post("hr", "Poste"), post("hr", "Poste", "b:2"), post("ravel", "Poste")]
    a = agent_brick.Assignments(world.ledger, world.sessions, agents=agents_of(world), posts=lambda: posts)
    [u] = a.unfilled()  # ravel has no template: nothing to pull for it
    assert (u.agent, u.template, u.posts) == ("hr", "hr@1", ["Poste (B)", "Poste (B)"])
    a.templates.pull("hr", DIRECTOR)
    assert a.unfilled() == []


def test_what_no_agent_runs_is_added_at_its_birth_and_makes_no_version(world):
    (agents_of(world)).mkdir()
    (agents_of(world) / "lead.toml").write_text('instructions = "Tu mènes."\ndisallowed_tools = ["WebFetch"]\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7")), DIRECTOR)
    before = world.assignments.agent("lead")
    denied = ("Bash(debussy ticket close *)", "WebFetch")  # a made-up verb: the bricks above give theirs, a permission each
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, agents=agents_of(world), denied=denied)
    world.assignments.tell(AssignmentTell(name="lead-8", text="go", birth=Birth(role="lead", owner="ticket:8")), DIRECTOR)
    args = world.agent.launches[-1][0].args
    defined = json.loads(args[args.index("--agents") + 1])["lead"]
    assert defined["disallowedTools"] == ["WebFetch", "Bash(debussy ticket close *)"]  # its own, then what none runs, once each
    after = world.assignments.agent("lead")
    assert [v.fingerprint for v in after.versions] == [v.fingerprint for v in before.versions]  # the same agent, the same version


def test_an_agents_version_does_not_move_when_only_the_package_changes(world, monkeypatch, tmp_path):
    (agents_of(world)).mkdir()
    (agents_of(world) / "lead.toml").write_text('template = "lead@1"\ninstructions = "Tu mènes."\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7")), DIRECTOR)
    before = world.assignments.agent("lead")
    package = tmp_path / "package"
    package.mkdir()
    (package / "lead.toml").write_text('template = "lead@2"\ninstructions = "Autre chose, que le paquet dit maintenant."\n')
    monkeypatch.setattr(templates_module, "PACKAGE", package)
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, agents=agents_of(world))
    after = world.assignments.agent("lead")
    assert [v.fingerprint for v in after.versions] == [v.fingerprint for v in before.versions]
    assert [(v.number, v.declared) for v in after.versions] == [(1, True)]  # the file did not change: the version is still today's
