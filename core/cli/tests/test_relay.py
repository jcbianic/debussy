"""A dev instance's commands go to the checkout of Debussy it runs from on this machine (`debussy_cli.relay`), whichever Debussy
they were started with: the instance pins a tag for everyone, and here it runs the clone."""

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

    def handover(self, *argv, here=None):
        relay.handover(list(argv), here=here or self.tagged, run=lambda file, args, env: self.ran.append((file, args, env)))


def test_in_production_every_command_runs_the_debussy_it_was_started_with(site):
    site.handover("start")  # no ledger yet
    build(site.s).instance.set_dev(False)
    site.handover("start")
    assert site.ran == []


def test_a_dev_instance_s_command_runs_debussy_from_its_checkout_for_the_same_instance_and_state(site):
    build(site.s).instance.set_dev(True)  # from the checkout this Debussy runs from: `src`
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
    build(site.s).instance.set_dev(True)

    def missing(file, args, env):
        raise FileNotFoundError(2, "No such file or directory", "uv")

    relay.handover(["start"], here=site.tagged, run=missing)
    assert "RELAY: cannot run Debussy from" in capsys.readouterr().err
    (site.src / "core" / "pyproject.toml").unlink()
    site.handover("instance", "dev", "--off")  # so that the mode can still be undone
    assert site.ran == [] and "is no checkout of Debussy any more" in capsys.readouterr().err


def test_nothing_is_relayed_without_an_instance_or_while_its_definition_does_not_read(site, monkeypatch):
    build(site.s).instance.set_dev(True)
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
