"""`debussy help` (card 541): T0, the proof of how a help template is read, before anything is built on it."""

from __future__ import annotations

import shlex

import pytest
import typer.main
from typer import _click
from typer.core import TyperGroup

from debussy_cli.app import app


def misparsed(run: str, *, resilient: bool = False) -> str:
    """Why a template does not read as a command of this CLI; empty when it does. The path is walked as `instance_agents.commands()` walks
    it, then the rest is parsed by the command itself, strictly: an unknown option, a missing required one or an extra argument refuses."""
    words = shlex.split(run)
    assert words[:1] == ["debussy"], run
    command = typer.main.get_command(app)
    ctx = _click.Context(command, info_name="debussy", resilient_parsing=resilient)
    args = words[1:]
    try:
        while isinstance(command, TyperGroup) and args and not args[0].startswith("-"):
            name, args = args[0], args[1:]
            if (sub := command.get_command(ctx, name)) is None:
                return f"{name}: no such command"
            command = sub
            ctx = _click.Context(command, info_name=name, parent=ctx, resilient_parsing=resilient)
        command.make_context(ctx.info_name, args, parent=ctx.parent, resilient_parsing=resilient)
    except _click.ClickException as e:
        return e.format_message()
    return ""


@pytest.mark.proves("541:T0")
def test_the_strict_parse_reads_a_template_and_refuses_what_the_cli_does_not_have():
    assert misparsed("debussy card show --id 1") == ""
    assert "--idd" in misparsed("debussy card show --idd 1")  # an option the command lacks
    assert "nope" in misparsed("debussy card nope")  # a command the group lacks
    # `card state --to` has a default (a refusal comes later, from the domain), so click requires nothing: the template reads, and it is said here.
    assert misparsed("debussy card state --id 1") == ""


@pytest.mark.proves("541:T0")
def test_a_resilient_parse_swallows_the_unknown_option_which_is_why_the_guard_parses_strictly():
    # typer's parser (`_OptionParser.parse_args`) swallows every UsageError when `resilient_parsing` is set: the guard of the templates
    # must not use it, or a renamed option would go unseen.
    assert misparsed("debussy card show --idd 1", resilient=True) == ""
    assert misparsed("debussy card show --idd 1") != ""
