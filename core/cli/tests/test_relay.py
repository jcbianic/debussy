"""An instance's commands go to the Debussy it runs on this machine (`debussy_cli.relay`), whichever `debussy` they were started
with: a dev instance's checkout, or, from an installed Debussy, the version the instance pins."""

import shlex
import sqlite3
import sys

import pytest
import typer

from debussy.build import build
from debussy.kernel.errors import Kind
from debussy.kernel.instance import FILE
from debussy.kernel.settings import Settings
from debussy.kernel.work import CONTEXT, Work
from debussy_cli import app, relay, wiring
from debussy_cli.common import EXIT


@pytest.fixture
def site(tmp_path, monkeypatch):
    """An instance `acme` in `tmp_path/acme`, its state in `tmp_path/st`, Debussy's checkout in `tmp_path/src`; the settings as
    `debussy` would read them, and the commands relayed, kept in `site.ran` instead of run."""
    (tmp_path / "acme").mkdir()
    (tmp_path / "acme" / FILE).write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    (tmp_path / "src" / "core").mkdir(parents=True)
    (tmp_path / "src" / "core" / "pyproject.toml").write_text("")
    env = {"DEBUSSY_HOME": str(tmp_path / "src"), "DEBUSSY_INSTANCE": str(tmp_path / "acme"), "DEBUSSY_RUNTIME": str(tmp_path / "st")}
    settings = Settings.from_env(env)
    monkeypatch.setattr(wiring, "settings", lambda: settings)

    return Site(settings, tmp_path / "src", tmp_path / "tagged")


class Site:
    def __init__(self, settings, src, tagged):
        self.s, self.src, self.tagged = settings, src, tagged
        self.ran: list[tuple[str, list[str], dict[str, str]]] = []

    def handover(self, *argv, here=None, installed=False, prefix=None):
        relay.handover(
            list(argv),
            where=lambda: None if installed else (here or self.tagged),
            prefix=prefix or self.tagged / ".venv",
            run=lambda file, args, env: self.ran.append((file, args, env)),
        )


def test_in_production_every_command_runs_the_debussy_it_was_started_with(site):
    site.handover("start")  # no ledger yet
    build(site.s).runtime.set_dev(False)
    site.handover("start")
    assert site.ran == []


def test_a_dev_instance_s_command_runs_debussy_from_its_checkout_for_the_same_instance_and_state(site):
    build(site.s).runtime.set_dev(True)  # from the checkout this Debussy runs from: `src`
    site.handover("start", "--build")  # started with the instance's pin (a tag): `tagged`
    [(file, args, env)] = site.ran
    assert (file, args) == ("uv", ["uv", "run", "--project", str(site.src / "core"), "debussy", "start", "--build"])
    assert (env["DEBUSSY_HOME"], env["DEBUSSY_INSTANCE"], env["DEBUSSY_RUNTIME"]) == (
        str(site.src),
        str(site.s.instance.folder),
        str(site.s.runtime),
    )
    site.handover("session", "list", here=site.src)  # already the checkout's code: it runs here
    assert len(site.ran) == 1


def test_a_checkout_gone_or_uv_missing_is_said_and_the_command_runs_here(site, capsys):
    build(site.s).runtime.set_dev(True)

    def missing(file, args, env):
        raise FileNotFoundError(2, "No such file or directory", "uv")

    relay.handover(["start"], where=lambda: site.tagged, run=missing)
    assert "RELAY: cannot run Debussy from" in capsys.readouterr().err
    (site.src / "core" / "pyproject.toml").unlink()
    site.handover("instance", "dev", "--off")  # so that the mode can still be undone
    assert site.ran == [] and "is no checkout of Debussy any more" in capsys.readouterr().err


def test_nothing_is_relayed_without_an_instance_or_while_its_definition_does_not_read(site, monkeypatch):
    build(site.s).runtime.set_dev(True)
    (site.s.instance.folder / FILE).write_text("[instance]\n")
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({**site.s.env}))
    site.handover("instance", "show")  # it says why the definition does not read
    monkeypatch.setattr(wiring, "settings", lambda: Settings(home=site.src, runtime=site.s.runtime))
    site.handover("session", "list")
    assert site.ran == []


def test_the_debussy_command_hands_over_before_it_parses(monkeypatch):
    seen = []
    monkeypatch.setattr(relay, "handover", lambda argv: seen.append(("relay", argv)))
    monkeypatch.setattr(app, "app", lambda: seen.append(("app", None)))
    monkeypatch.setattr(sys, "argv", ["debussy", "start", "--build"])
    app.main()
    assert seen == [("relay", ["start", "--build"]), ("app", None)]


def test_an_installed_debussy_hands_the_command_to_the_version_the_instance_pins(site):
    folder = site.s.instance.folder
    site.handover("start", installed=True)  # no pin: it runs here
    (folder / "pyproject.toml").write_text('[project]\nname = "acme"\n')
    site.handover("start", "--build", installed=True)
    [(file, args, env)] = site.ran
    assert (file, args) == ("uv", ["uv", "run", "--project", str(folder), "debussy", "start", "--build"])
    assert (env["DEBUSSY_INSTANCE"], env["DEBUSSY_RUNTIME"]) == (str(folder), str(site.s.runtime))
    assert "DEBUSSY_HOME" not in env  # the pinned Debussy is installed: no checkout


def test_the_pinned_debussy_runs_the_command_itself_and_a_checkout_runs_its_own_code(site, monkeypatch):
    folder = site.s.instance.folder
    (folder / "pyproject.toml").write_text('[project]\nname = "acme"\n')
    site.handover("start", installed=True, prefix=folder / ".venv")  # already the instance's environment
    site.handover("start")  # a checkout of Debussy, a production instance: the checkout's code
    elsewhere = site.tagged / "env"
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({**site.s.env, "UV_PROJECT_ENVIRONMENT": str(elsewhere)}))
    site.handover("start", installed=True, prefix=elsewhere)  # the environment uv was told to use
    assert site.ran == []


def test_a_session_whose_cli_is_not_the_ledger_s_debussy_is_refused_before_anything_runs_and_the_director_is_not(
    site, tmp_path, capsys, monkeypatch
):
    build(site.s).runtime.serve()
    with sqlite3.connect(site.s.ledger) as db:
        db.execute("UPDATE debussy_engine SET root = ?", (str(tmp_path / "engine"),))
    branch, session = tmp_path / "branch", Settings.from_env({**site.s.env, "DEBUSSY_SESSION_ID": "s-1"})

    def go(code):
        relay.handover(["session", "list"], where=lambda: branch, code=code, run=lambda *a: site.ran.append(a))

    monkeypatch.setattr(wiring, "settings", lambda: session)
    with pytest.raises(typer.Exit) as e:
        go(branch / "core" / "x.py")  # another root
    assert e.value.exit_code == EXIT[Kind.REFUSED] == 3 and "NOT_ITS_DEBUSSY" in capsys.readouterr().err and site.ran == []
    go(tmp_path / "engine" / "x.py")  # the engine's own code
    monkeypatch.setattr(wiring, "settings", lambda: site.s)
    go(branch / "core" / "x.py")  # the Director: no session declared
    assert site.ran == []


def test_a_session_s_command_handed_to_the_instance_s_debussy_is_not_refused_here(site, tmp_path, monkeypatch):
    build(site.s).runtime.serve()
    with sqlite3.connect(site.s.ledger) as db:
        db.execute("UPDATE debussy_engine SET root = ?", (str(tmp_path / "engine"),))
    (site.s.instance.folder / "pyproject.toml").write_text("")
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({**site.s.env, "DEBUSSY_SESSION_ID": "s-1"}))
    site.handover("session", "list", installed=True)  # an installed `debussy` on the PATH: it lands where it is checked
    assert len(site.ran) == 1


def test_a_session_under_the_work_environment_reaches_the_engine_through_the_launcher_and_a_clone_s_cli_is_refused(
    site, tmp_path, capsys, monkeypatch
):
    """ADR 0075: the work carries no DEBUSSY_RUNTIME or DEBUSSY_HOME; its launcher sets them and runs the engine's own Debussy."""
    build(site.s).runtime.serve()
    engine, branch = tmp_path / "engine", tmp_path / "branch"
    with sqlite3.connect(site.s.ledger) as db:
        db.execute("UPDATE debussy_engine SET root = ?", (str(engine),))
    work = Work.of(site.s, python=engine / ".venv" / "bin" / "python")
    env = work.env({"PATH": "/usr/bin", "DEBUSSY_SESSION_ID": "s-1", "DEBUSSY_RUNTIME": "x", "DEBUSSY_HOME": "y"})
    assert not set(CONTEXT) & set(env)  # the session itself knows no instance: a clone's CLI started bare finds none, and is not refused
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(env, cwd=tmp_path / "elsewhere"))
    relay.handover(["session", "list"], where=lambda: branch, code=branch / "core" / "x.py", run=lambda *a: site.ran.append(a))
    # what the launcher sets, then the CLI it runs: the engine's own passes, a clone's does not
    context = dict(line.removeprefix("export ").split("=", 1) for line in work.launcher().splitlines() if line.startswith("export "))
    launched = {**env, **{k: shlex.split(v)[0] for k, v in context.items()}}
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(launched))
    relay.handover(["session", "list"], where=lambda: None, prefix=engine, code=engine / "core" / "x.py", run=lambda *a: site.ran.append(a))
    with pytest.raises(typer.Exit) as e:
        relay.handover(["session", "list"], where=lambda: branch, code=branch / "core" / "x.py", run=lambda *a: site.ran.append(a))
    assert e.value.exit_code == 3 and "NOT_ITS_DEBUSSY" in capsys.readouterr().err and site.ran == []
