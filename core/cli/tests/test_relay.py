"""An instance's commands go to the Debussy it runs on this machine (`debussy_cli.relay`), whichever `debussy` they were started
with: a dev instance's checkout, or, from an installed Debussy, the version the instance pins."""

import sys

import pytest

from debussy.build import build
from debussy.kernel.instance import FILE
from debussy.kernel.settings import Settings
from debussy_cli import app, relay, wiring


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


def test_a_checkout_hands_a_command_for_the_ledger_an_installed_debussy_serves_to_that_one(site, tmp_path, monkeypatch):
    folder = site.s.instance.folder
    (folder / "pyproject.toml").write_text('[project]\nname = "acme"\n')
    own = {**site.s.env, "XDG_STATE_HOME": str(tmp_path / "state")}
    own.pop("DEBUSSY_RUNTIME")
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(own))
    site.handover("card", "list")  # its Debussy is not installed yet: the checkout's code runs
    (folder / ".venv").mkdir()
    site.handover("card", "list")  # a branch's code on the instance's own ledger: the pinned one runs it
    [(file, args, env)] = site.ran
    assert (file, args) == ("uv", ["uv", "run", "--project", str(folder), "debussy", "card", "list"])
    assert env["DEBUSSY_RUNTIME"] == str(tmp_path / "state" / "debussy" / "acme") and "DEBUSSY_HOME" not in env
    elsewhere = {**own, "DEBUSSY_RUNTIME": str(tmp_path / "mine")}
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(elsewhere))
    site.handover("start")  # a runtime of its own: the checkout runs its own code there
    assert len(site.ran) == 1
