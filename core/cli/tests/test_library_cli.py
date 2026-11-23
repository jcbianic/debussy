"""`debussy library source …` through typer, and `debussy skills source …` as its hidden alias (ADR 0092, D9)."""

from __future__ import annotations

import json

from test_skill_cli import remote as remote

from debussy_cli.instance_agents import commands


def test_a_source_is_plugged_listed_updated_and_unplugged_by_library_source(cli, world, remote):
    r = cli("library", "source", "add", "--source", "acme/skills")
    assert r.exit_code == 0 and "2 skill(s) offered" in r.output
    assert json.loads(cli("library", "source", "list", "--json").output)[0]["available"] == 2
    assert "acme/skills: 2 skill(s)" in cli("library", "source", "update").output
    assert cli("library", "source", "remove", "--source", "acme/skills").exit_code == 0
    assert "no library" in cli("library", "source", "list").output


def test_skills_source_gives_the_same_stdout_and_a_notice_on_stderr(cli, world, remote):
    cli("library", "source", "add", "--source", "acme/skills")
    new, old = cli("library", "source", "list"), cli("skills", "source", "list")
    assert old.stdout == new.stdout
    assert "deprecated" in old.stderr and "library source" in old.stderr and not new.stderr


def test_skills_help_hides_source_and_the_commands_list_has_the_new_one():
    from typer.testing import CliRunner

    from debussy_cli.app import app

    assert "source" not in {line.strip("│ ").split(" ")[0] for line in CliRunner().invoke(app, ["skills", "--help"]).stdout.splitlines()}
    assert "--source" in commands()["library source add"]
