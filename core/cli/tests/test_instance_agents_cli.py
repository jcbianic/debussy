"""`debussy instance agents …` through typer, on the in-memory bricks: the templates Debussy carries, pulled, diffed and checked."""

import json

from typer.testing import CliRunner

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
    assert len(r.output.splitlines()) == 9
    assert agents(world, monkeypatch, "pull", "--template", "hr").exit_code == 0
    assert [x["state"] for x in json.loads(agents(world, monkeypatch, "list", "--json").output) if x["id"] == "hr"] == ["pulled"]


def test_pull_copies_the_template_once_and_the_diff_follows_the_file(world, monkeypatch):
    r = agents(world, monkeypatch, "pull", "--template", "hr")
    assert r.exit_code == 0
    id = r.output.split()[3]
    assert r.output.strip() == f"pulled hr as {id} (agents/{id}.toml, not committed)" and len(id) == 6
    assert [x.split() for x in agents(world, monkeypatch, "list").output.splitlines() if x.startswith("hr ")] == [["hr", "pulled", id]]
    assert agents(world, monkeypatch, "diff", "--template", "hr").output.strip() == "the agent from hr is the template"
    again = agents(world, monkeypatch, "pull", "--template", "hr")
    assert again.exit_code == 3 and "existe déjà" in again.output and id in again.output  # refused, naming the agent
    assert agents(world, monkeypatch, "pull", "--template", "ravel").exit_code == 1
    assert agents(world, monkeypatch, "diff", "--template", "board-steward").exit_code == 1  # no file to compare
    path = world.folder.parent / "agents" / f"{id}.toml"
    path.write_text(path.read_text() + "\n# à moi\n")
    assert "-# à moi" in agents(world, monkeypatch, "diff", "--template", "hr").output.replace("\n\n", "\n")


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
    assert agents(world, monkeypatch, "pull", "--id", "hr").exit_code == 2  # no such option: typer's usage error
    assert agents(world, monkeypatch, "diff", "--id", "hr").exit_code == 2


def test_the_diff_of_a_template_reads_the_file_that_names_it(world, monkeypatch):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    (folder / "beethoven.toml").write_text('template = "board-steward"\ninstructions = "Tu es Beethoven."\n')
    listed = json.loads(agents(world, monkeypatch, "list", "--json").output)
    assert next(x for x in listed if x["id"] == "board-steward")["state"] == "pulled"
    r = agents(world, monkeypatch, "diff", "--template", "board-steward")
    assert r.exit_code == 0 and r.output.startswith("--- agents/beethoven.toml")
