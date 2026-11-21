"""The floor of ADR 0064: a command of this code, run on a ledger one migration behind it, never migrates it (only `debussy start` does,
`build.init_ledger`): it is refused (LEDGER_BEHIND, exit 3), with the way out in its message, and the ledger is as it was. Through
the real wiring (`wiring.debussy`) and the real command, no brick of the `world`."""

import sqlite3

import pytest
from typer.testing import CliRunner

from debussy.kernel.errors import Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS
from debussy_cli import app as debussy
from debussy_cli.common import EXIT


def test_a_command_on_a_ledger_behind_the_code_is_refused_and_leaves_it_as_it_was(tmp_path, monkeypatch: pytest.MonkeyPatch):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    Ledger(runtime / "debussy.sqlite", MIGRATIONS[:-1])  # the ledger of the Debussy the instance pins, one migration behind
    for key in ("DEBUSSY_SESSION_ID", "DEBUSSY_JOB_ID", "DEBUSSY_INSTANCE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("DEBUSSY_HOME", str(tmp_path))
    monkeypatch.setenv("DEBUSSY_RUNTIME", str(runtime))
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(debussy.app, ["card", "list"])

    assert result.exit_code == EXIT[Kind.REFUSED] == 3
    assert "LEDGER_BEHIND" in result.stderr and "mktemp" in result.stderr
    with sqlite3.connect(runtime / "debussy.sqlite") as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS) - 1
