"""The CLI's root: what importing its first modules costs."""

import copy
import functools
import importlib
import inspect
import subprocess
import sys

import pytest
import typer
from typer.core import TyperGroup
from typer.testing import CliRunner


def test_relay_loads_neither_the_domain_nor_the_stack_at_import():
    """`common`, `wiring` and `relay` choose a command before any brick is needed: `debussy.build` and `debussy_cli.stack` wait."""
    probe = "import sys, debussy_cli.relay; print(sorted(m for m in ('debussy.build', 'debussy_cli.stack') if m in sys.modules))"
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "[]"


def _table():
    from debussy_cli.app import TABLE

    return TABLE


def test_the_root_loads_no_command_nor_the_domain_at_import():
    """`import debussy_cli.app` imports no module named by the table and not `debussy.build`: a command's module waits for its call."""
    modules = sorted({f"debussy_cli.{e.module}" for e in _table().values()} | {"debussy.build"})
    probe = f"import sys, debussy_cli.app; print(sorted(m for m in {modules!r} if m in sys.modules))"
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "[]"


@pytest.mark.parametrize("name", list(_table()))
def test_every_entry_of_the_table_loads_under_its_name(name):
    """A command that does not import fails here; its table help is the first paragraph of its help, which the root's help draws."""
    from debussy_cli.app import TABLE, load

    command = load(name)
    assert command.name == name
    assert inspect.cleandoc(command.help or "").split("\n\n")[0].strip() == TABLE[name].help


@functools.cache
def _reference() -> typer.Typer:
    """The root as it was built eagerly: every command registered, whoami among the verbs."""
    from debussy_cli import app as root_module

    ref = typer.Typer(
        name="debussy",
        help=root_module.app.info.help,
        no_args_is_help=True,
        add_completion=False,
        context_settings={"help_option_names": ["-h", "--help"]},
    )
    for name, e in root_module.TABLE.items():
        thing = getattr(importlib.import_module(f"debussy_cli.{e.module}"), e.attr)
        if e.noun:
            ref.add_typer(thing, name=name)
        else:
            ref.command(name)(thing)
        if name == "test":
            ref.command("whoami")(root_module.whoami)
    return ref


@pytest.mark.parametrize("name", [*_table(), "whoami"])
def test_a_command_s_help_is_the_same_lazy_as_eager(name):
    from debussy_cli.app import app

    runner = CliRunner()
    lazy = runner.invoke(app, [name, "-h"])
    eager = runner.invoke(_reference(), [name, "-h"])
    assert lazy.exit_code == eager.exit_code == 0
    assert lazy.output == eager.output


def test_the_root_lists_the_commands_of_the_eager_root_in_its_order():
    from debussy_cli.app import app

    lazy = typer.main.get_command(app)
    eager = typer.main.get_command(_reference())
    assert isinstance(lazy, TyperGroup) and isinstance(eager, TyperGroup)
    assert lazy.list_commands(typer.Context(lazy)) == eager.list_commands(typer.Context(eager))


def test_commands_is_what_walking_the_eager_root_gives():
    from debussy_cli.instance_agents import commands

    eager = typer.main.get_command(_reference())
    found: dict[str, list[str]] = {}

    def walk(cmd, path, ctx):
        if path:
            found[" ".join(path)] = sorted({o for p in cmd.params for o in (*p.opts, *p.secondary_opts)})
        if isinstance(cmd, TyperGroup):
            for n in cmd.list_commands(ctx):
                sub = cmd.get_command(ctx, n)
                assert sub is not None
                walk(sub, [*path, n], typer.Context(sub, info_name=n, parent=ctx))

    walk(eager, [], typer.Context(eager))
    assert commands() == found


def test_the_root_help_is_the_eager_root_s_for_any_width():
    """`debussy -h` and `debussy` alone draw the same help, names, order, texts and width, as the eager root does."""
    from debussy_cli.app import app

    runner = CliRunner()
    for args, width in ((["-h"], 80), (["-h"], 120), ([], 80)):
        env = {"COLUMNS": str(width), "TERMINAL_WIDTH": str(width)}
        lazy = runner.invoke(app, args, env=env)
        eager = runner.invoke(_reference(), args, env=env)
        assert lazy.exit_code == eager.exit_code
        assert lazy.output == eager.output
        assert "whoami" in lazy.output


def test_a_root_help_in_a_subprocess_loads_no_command_nor_the_domain():
    """`debussy -h` and `debussy` alone read the table: no module it names and not `debussy.build` is imported."""
    modules = sorted({f"debussy_cli.{e.module}" for e in _table().values()} | {"debussy.build"})
    for argv in (["-h"], []):
        probe = (
            "import sys; from typer.testing import CliRunner; from debussy_cli.app import app; "
            f"CliRunner().invoke(app, {argv!r}); print(sorted(m for m in {modules!r} if m in sys.modules))"
        )
        out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True).stdout
        assert out.strip() == "[]", argv


def test_the_exit_leaves_the_heap_frozen_however_often_main_runs():
    """The exit freezes what the imports built instead of collecting it (`gc.freeze` at exit, a fifth of a command), once per process."""
    probe = (
        "import atexit, gc, sys; from debussy_cli import app; "
        "atexit.register(lambda: print(gc.get_freeze_count() > 0)); "  # registered first, so it runs last
        "app.relay.handover = lambda argv: None; app.app = lambda: None; sys.argv = ['debussy']; "
        "app.main(); n = atexit._ncallbacks(); app.main(); print(atexit._ncallbacks() - n)"
    )
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True).stdout
    assert out.split() == ["0", "True"]  # a second call registers nothing more


def test_a_command_s_tree_is_built_once_however_many_ask_for_it(monkeypatch):
    """The root and the relevé (`timing.resolve`, which names the command run) are handed the same command: its tree is built once."""
    from debussy_cli import app, journal, timing

    built: list[object] = []
    real = typer.main.get_command

    def counted(t):
        built.append(t)
        return real(t)

    monkeypatch.setattr(typer.main, "get_command", counted)
    monkeypatch.setattr(journal, "app", copy.copy(journal.app))  # one no test has asked for
    group = typer.main.get_command(app.app)
    assert isinstance(group, TyperGroup)
    assert group.get_command(typer.Context(group), "journal") is app.load("journal")
    assert timing.resolve(["journal", "--scope", "card:5"]) == "journal"
    assert len(built) == 2  # the root's, and the noun's once


def test_a_command_is_kept_by_what_it_is_built_from(monkeypatch):
    """What replaces a command's function is run, and what it replaced comes back as it was: nothing a test patches stays for the next."""
    from debussy_cli import app, start

    real = app.load("stop")
    with monkeypatch.context() as patch:
        patch.setattr(start, "stop", lambda: typer.echo("replaced"))
        assert CliRunner().invoke(app.app, ["stop"]).output == "replaced\n"
    assert app.load("stop") is real


def test_a_command_is_asked_for_its_help_option_under_the_root_s_names_alone():
    """The names click keeps on it (`cli_harness`): `-h` stays known to every test, whichever reads the command first."""
    from debussy_cli.app import load

    with pytest.raises(AssertionError, match="without the root's settings"):
        load("stop").make_context("stop", [])
