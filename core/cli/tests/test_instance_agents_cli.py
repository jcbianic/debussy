"""`debussy instance agents …` through typer, on the in-memory bricks: the templates Debussy carries, pulled, diffed and checked."""

import json
import tomllib

import typer
import typer.main
from typer.core import TyperGroup
from typer.testing import CliRunner

from debussy.kernel.caller import DIRECTOR
from debussy_cli import app as debussy
from debussy_cli import wiring

run = CliRunner()


def agents(world, monkeypatch, *args):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)  # run from a session, it would declare one the world does not know
    return run.invoke(debussy.app, ["instance", "agents", *args])


def test_list_says_whether_the_instance_has_pulled_each_template(world, monkeypatch):
    r = agents(world, monkeypatch, "list")
    assert r.exit_code == 0
    assert r.output.splitlines()[0].split() == ["archivist", "to_pull"]
    assert len(r.output.splitlines()) == 7
    assert agents(world, monkeypatch, "pull", "--template", "archivist").exit_code == 0
    assert [x["state"] for x in json.loads(agents(world, monkeypatch, "list", "--json").output) if x["id"] == "archivist"] == ["pulled"]


def test_pull_copies_the_template_once_and_the_diff_follows_the_file(world, monkeypatch):
    r = agents(world, monkeypatch, "pull", "--template", "archivist")
    assert r.exit_code == 0
    id = r.output.split()[3]
    assert r.output.strip() == f"pulled archivist as {id} (agents/{id}.toml, not committed)" and len(id) == 6
    assert [x.split() for x in agents(world, monkeypatch, "list").output.splitlines() if x.startswith("archivist ")] == [
        ["archivist", "pulled", id]
    ]
    assert agents(world, monkeypatch, "diff", "--template", "archivist").output.strip() == "the agent from archivist is the template"
    again = agents(world, monkeypatch, "pull", "--template", "archivist")
    assert again.exit_code == 3 and "existe déjà" in again.output and id in again.output  # refused, naming the agent
    assert agents(world, monkeypatch, "pull", "--template", "ravel").exit_code == 1
    assert agents(world, monkeypatch, "diff", "--template", "board-steward").exit_code == 1  # no file to compare
    path = world.folder.parent / "agents" / f"{id}.toml"
    path.write_text(path.read_text() + "\n# à moi\n")
    assert "-# à moi" in agents(world, monkeypatch, "diff", "--template", "archivist").output.replace("\n\n", "\n")


def test_every_template_cites_commands_this_cli_has(world, monkeypatch):
    for t in json.loads(agents(world, monkeypatch, "list", "--json").output):
        assert agents(world, monkeypatch, "pull", "--template", t["id"]).exit_code == 0
    r = agents(world, monkeypatch, "check")
    assert r.exit_code == 0, r.output
    assert r.output.startswith("ok: ") and "command(s) cited, all exist" in r.output


def test_check_names_the_command_that_no_longer_exists_and_the_option_it_no_longer_takes(world, monkeypatch):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    (folder / "lead.toml").write_text(
        'instructions = "Lance `debussy card sho --id 3`, puis `debussy card show --idd 3`, `debussy card show --id 3`."\n'
    )
    r = agents(world, monkeypatch, "check")
    assert r.exit_code == 2
    assert "agents/lead.toml: debussy card sho: no command `debussy card sho`" in r.output
    assert "agents/lead.toml: debussy card show: `debussy card show` takes no --idd" in r.output
    assert "2 commande(s) citée(s) ne se lisent plus" in r.output


def test_pull_and_diff_take_a_template_not_an_id(world, monkeypatch):
    assert agents(world, monkeypatch, "pull", "--id", "archivist").exit_code == 2  # no such option: typer's usage error
    assert agents(world, monkeypatch, "diff", "--id", "archivist").exit_code == 2


def test_the_diff_of_a_template_reads_the_file_that_names_it(world, monkeypatch):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    (folder / "beethoven.toml").write_text('template = "board-steward"\ninstructions = "Tu es Beethoven."\n')
    listed = json.loads(agents(world, monkeypatch, "list", "--json").output)
    assert next(x for x in listed if x["id"] == "board-steward")["state"] == "pulled"
    r = agents(world, monkeypatch, "diff", "--template", "board-steward")
    assert r.exit_code == 0 and r.output.startswith("--- agents/beethoven.toml")


# ---------------------------------------------------------------------------------------------------------------- from a source (ADR 0088)

import subprocess  # noqa: E402

import pytest  # noqa: E402

from debussy import git  # noqa: E402
from debussy.agent import Library  # noqa: E402
from debussy.agent.templates import Templates  # noqa: E402
from debussy.ids import Ids  # noqa: E402

RAVEL = """instructions = "Tu es Ravel. Lance `debussy card show --id 3`."
model = "opus"
skills = ["tdd"]
allowed_tools = ["Read"]
disallowed_tools = ["WebFetch"]
"""


def commit_all(root):
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "templates"], check=True)


@pytest.fixture
def remote(world, tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "agents").mkdir(parents=True)
    (root / "agents" / "ravel.toml").write_text(RAVEL)
    (root / "personas").mkdir()
    (root / "personas" / "chopin.toml").write_text('name = "Chopin"\nface = "avatars/ravel.png"\n')
    (root / "cast.toml").write_text('ravel = "chopin"\n')  # the source says who plays its template
    (root / "avatars").mkdir()
    (root / "avatars" / "ravel.png").write_bytes(b"png")
    (root / "skills" / "tdd").mkdir(parents=True)
    (root / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: Test first\n---\nBody\n")
    commit_all(root)

    def fetch(url, here):
        git.clone(f"file://{root}", here)

    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    world.assignments.skills = Library(folder, tmp_path / "rt", fetch=fetch)
    world.assignments.templates = Templates(
        folder, Ids(world.ledger), runtime=tmp_path / "rt", fetch=fetch, library=world.assignments.skills, faces=lambda: {"ravel.png"}
    )
    world.assignments.skills.add("acme/templates", DIRECTOR)
    return root


def test_a_pull_from_a_source_shows_the_screen_then_writes_the_text_shown_with_yes(world, monkeypatch, remote):
    r = agents(world, monkeypatch, "pull", "--template", "ravel", "--source", "acme/templates")
    assert r.exit_code == 2 and "--yes" in r.output  # no terminal to ask: the screen is shown, nothing is written
    for shown in ("model: opus", "refused tools: webfetch", "skills: tdd", "debussy card show", "avatars/ravel.png", "tu es ravel"):
        assert shown in r.output.lower()
    assert "instance avatars pull --avatar ravel.png" in r.output
    assert "skills: tdd (to pin @" in r.output  # the skill a plugged source offers: its state and the version a pull pins
    assert not list((world.folder.parent / "agents").glob("*.toml"))
    done = agents(world, monkeypatch, "pull", "--template", "ravel", "--source", "acme/templates", "--yes")
    assert done.exit_code == 0 and "pulled ravel as " in done.output
    id = done.output.splitlines()[-1].split()[3]
    assert (world.folder.parent / "agents" / f"{id}.toml").read_text() == RAVEL
    lock = tomllib.loads((world.folder.parent / "library.toml").read_text())
    assert [s["name"] for s in lock["skill"]] == ["tdd"]  # pinned at the version shown
    assert len(lock["source"]) == 1  # and no source added
    assert agents(world, monkeypatch, "pull", "--template", "ravel", "--source", "acme/templates", "--yes").exit_code == 3
    assert [x.split() for x in agents(world, monkeypatch, "list").output.splitlines() if x.startswith("ravel ")] == [
        ["ravel", "pulled", id, "[acme/templates]"]
    ]


def test_the_screen_says_where_to_plug_a_skill_nobody_offers_and_a_pull_plugs_nothing(world, monkeypatch, remote):
    (remote / "agents" / "ravel.toml").write_text(RAVEL.replace('["tdd"]', '["tdd", "pr"]') + '\n[[requires]]\nsources = ["c/z", "d/w"]\n')
    commit_all(remote)
    world.assignments.skills.update("", DIRECTOR)
    r = agents(world, monkeypatch, "pull", "--template", "ravel", "--source", "acme/templates")
    assert "pr (to plug: c/z or d/w (debussy library source add c/z))" in r.output
    assert agents(world, monkeypatch, "pull", "--template", "ravel", "--source", "acme/templates", "--yes").exit_code == 0
    assert len(tomllib.loads((world.folder.parent / "library.toml").read_text())["source"]) == 1


def test_a_pull_from_a_source_cites_a_command_the_cli_lacks_is_refused_before_any_write(world, monkeypatch, remote, tmp_path):
    (remote / "agents" / "ravel.toml").write_text(RAVEL.replace("card show", "card shw"))
    commit_all(remote)
    world.assignments.skills.update("", DIRECTOR)
    r = agents(world, monkeypatch, "pull", "--template", "ravel", "--source", "acme/templates", "--yes")
    assert r.exit_code == 2 and "no command `debussy card shw`" in r.output
    assert not list((world.folder.parent / "agents").glob("*.toml"))


def test_a_session_may_not_pull_from_a_source(world, monkeypatch, remote, spawn):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    monkeypatch.setenv("DEBUSSY_SESSION_ID", spawn("alpha").session)
    r = run.invoke(debussy.app, ["instance", "agents", "pull", "--template", "ravel", "--source", "acme/templates", "--yes"])
    assert r.exit_code == 3
    assert not list((world.folder.parent / "agents").glob("*.toml"))


def test_commands_walks_a_group_that_serves_its_commands_by_get_command(monkeypatch):
    from debussy_cli import app as root_module
    from debussy_cli.instance_agents import commands

    one = typer.Typer(add_completion=False)

    @one.command("show")
    def show(id: str = typer.Option("", "--id")): ...

    leaf = typer.main.get_command(one)  # a command alone: typer builds it as itself

    class Serving(TyperGroup):
        def list_commands(self, ctx):
            return ["show"]

        def get_command(self, ctx, name):
            return leaf

    toy = Serving(name="toy")
    assert not toy.commands  # nothing in `.commands`
    root = TyperGroup(name="root")
    root.add_command(toy)
    monkeypatch.setattr(root_module, "app", object())
    monkeypatch.setattr("debussy_cli.instance_agents.get_command", lambda _app: root)
    assert commands() == {"toy": [], "toy show": ["--id"]}
