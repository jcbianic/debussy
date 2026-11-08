"""The kernel: who asks, the errors and their kinds, the ledger's machinery that every brick's store uses."""

import sqlite3

import pytest

from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.errors import DomainError, Kind, invalid, not_found, refused
from debussy.kernel.settings import checkout
from debussy.kernel.sqlite import Ledger


def test_a_caller_is_the_director_unless_declared():
    assert Caller() == DIRECTOR == Caller("director", "")
    assert engine("sweep") == Caller("engine", "sweep")


def test_an_error_carries_its_kind_its_code_and_one_line():
    e = refused("PAUSE", "en pause")
    assert (e.kind, e.code, e.why, str(e)) == (Kind.REFUSED, "PAUSE", "en pause", "PAUSE: en pause")
    assert not_found("X", "x").kind == Kind.NOT_FOUND and invalid("X", "x").kind == Kind.INVALID
    assert isinstance(e, DomainError) and isinstance(e, Exception)


class Notes(Ledger):
    """A brick's store as any brick would write one: its migrations, its rows."""

    V1 = "CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL);"
    V2 = "ALTER TABLE notes ADD COLUMN tag TEXT NOT NULL DEFAULT '';"

    def __init__(self, path, migrations=(V1, V2)):
        super().__init__(path, migrations)

    def add(self, body):
        self.db.execute("INSERT INTO notes (body) VALUES (?)", (body,))

    def bodies(self):
        return [r["body"] for r in self.db.execute("SELECT body FROM notes ORDER BY id")]


def test_a_new_file_gets_every_migration(tmp_path):
    n = Notes(tmp_path / "notes.sqlite")
    assert (n.version, n.migrated_from) == (2, 0)


def test_an_older_file_gets_only_what_it_lacks_and_keeps_its_rows(tmp_path):
    old = Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,))
    old.add("kept")
    n = Notes(tmp_path / "n.sqlite")
    assert (n.version, n.migrated_from, n.bodies()) == (2, 1, ["kept"])


def test_opening_an_up_to_date_file_changes_nothing(tmp_path):
    Notes(tmp_path / "n.sqlite")
    again = Notes(tmp_path / "n.sqlite")
    assert (again.version, again.migrated_from) == (2, 2)


def test_a_failing_migration_leaves_the_file_at_its_version(tmp_path):
    Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,))
    with pytest.raises(sqlite3.OperationalError):
        Notes(tmp_path / "n.sqlite", migrations=(Notes.V1, "THIS IS NOT SQL;"))
    assert Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,)).version == 1


def test_a_file_newer_than_the_code_is_refused(tmp_path):
    Notes(tmp_path / "n.sqlite")
    with pytest.raises(RuntimeError, match="v2"):
        Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,))


def test_a_transaction_keeps_all_or_nothing():
    n = Notes(":memory:")
    with n.transaction():
        n.add("a")
    with pytest.raises(sqlite3.IntegrityError), n.transaction():
        n.add("b")
        n.add(None)
    assert n.bodies() == ["a"]


def test_the_checkout_is_found_from_a_file_inside_it_and_is_none_once_installed(tmp_path):
    home = checkout()
    assert home is not None and (home / "core" / "pyproject.toml").is_file()
    assert checkout(tmp_path / "site-packages" / "debussy" / "settings.py") is None
