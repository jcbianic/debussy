"""`debussy instance publish` (card 331, T3): what the CLI says and its exit codes, on a real repository whose remote refuses a direct push
(`drafted_repo`); GitHub is played by a `gh` of the fixtures, what is run is faked (the stack), as in test_instance_align_cli.py."""

import pytest
from typer.testing import CliRunner

from conftest import BOARD
from debussy.kernel import settings as kernel_settings
from debussy_cli import app as debussy
from debussy_cli import stack, wiring


@pytest.fixture
def cli(monkeypatch, drafted_repo, FakeStack):
    r = drafted_repo

    def invoke(*args):
        monkeypatch.setattr(kernel_settings, "checkout", lambda start=None: None)
        monkeypatch.setattr(wiring, "settings", lambda: r.settings)
        monkeypatch.setattr(wiring, "debussy", lambda s=None: r.world.debussy_for(s or r.settings))
        monkeypatch.setattr(wiring, "stack", lambda s: FakeStack())
        monkeypatch.setattr(stack, "running", lambda s: None)
        monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
        return CliRunner().invoke(debussy.app, list(args))

    return invoke


def test_a_board_edited_by_the_cli_is_published_by_instance_publish(cli, drafted_repo, tmp_path):
    r = drafted_repo
    file = tmp_path / "x.toml"
    file.write_text(BOARD.format(name="Deux"))
    assert cli("board", "edit", "--id", "x", "--file", str(file)).exit_code == 0
    shown = cli("instance", "show")
    assert "draft 1 waiting: board edit x" in shown.output
    out = cli("instance", "publish")
    assert out.exit_code == 0, out.output
    assert "board edit x" in out.output and "pull/1" in out.output
    assert r.head() == r.origin() and r.world.boards.get("x").board.name == "Deux"
    assert "draft 0 waiting" in cli("instance", "show").output


@pytest.mark.proves("331:C12")
def test_instance_publish_exits_3_on_a_conflict_and_names_no_git_command(cli, drafted_repo, tmp_path):
    r = drafted_repo
    r.land({"boards/x.toml": BOARD.format(name="Distant")}, "someone else")
    file = tmp_path / "x.toml"
    file.write_text(BOARD.format(name="Deux"))
    cli("board", "edit", "--id", "x", "--file", str(file))
    out = cli("instance", "publish")
    assert out.exit_code == 3 and "CONFLICT" in out.output and "git " not in out.output.lower()
    assert r.drafted() == ["board edit x"]


def test_instance_publish_with_nothing_waiting_exits_3(cli):
    out = cli("instance", "publish")
    assert out.exit_code == 3 and "NOTHING_TO_PUBLISH" in out.output
