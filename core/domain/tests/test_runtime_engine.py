"""The Debussy that serves a ledger (card 77, T1), through `debussy.runtime` and `debussy.build`: `init_ledger` inscribes it, and a
session's CLI that is not under its root is refused, whatever its version; nothing else is."""

import sqlite3
import sys
from pathlib import Path

import pytest

from debussy import build, runtime
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import debussy_build, debussy_version
from debussy.kernel.settings import Settings


@pytest.fixture
def s(tmp_path):
    """Settings with no instance, declared inside a session: the state in `tmp_path/st`."""
    return Settings(home=None, runtime=tmp_path / "st", env={"DEBUSSY_SESSION_ID": "s-1"})


def engine(s):
    with sqlite3.connect(s.ledger) as db:
        return db.execute("SELECT root, version, commit_id, at FROM debussy_engine").fetchall()


def test_the_build_says_its_version_and_leaves_the_commit_empty_when_the_metadata_has_none():
    version, commit = debussy_build()
    assert version == debussy_version() and len(commit) <= 7


def test_init_ledger_inscribes_the_engine_and_a_restart_inscribes_it_again(s):
    build.init_ledger(s)
    [(root, version, commit, _)] = engine(s)
    assert (root, version, commit) == (str(Path(sys.prefix).resolve()), *debussy_build())
    with sqlite3.connect(s.ledger) as db:
        db.execute("UPDATE debussy_engine SET root = '/gone', version = '0.0.0'")
    build.init_ledger(s)  # a restart: the engine that runs is the engine again
    assert [r[:3] for r in engine(s)] == [(root, version, commit)]


def refusal(s, code):
    with pytest.raises(DomainError) as e:
        runtime.own(s, code)
    return e.value


def test_a_session_whose_code_is_not_under_the_engine_s_root_is_refused_even_at_the_same_version(s, tmp_path):
    build.init_ledger(s)
    with sqlite3.connect(s.ledger) as db:
        db.execute("UPDATE debussy_engine SET root = ?", (str(tmp_path / "engine"),))
    runtime.own(s, tmp_path / "engine" / "lib" / "debussy" / "x.py")  # the same root: it passes
    e = refusal(s, tmp_path / "branch" / "core" / "x.py")  # another root, the same version
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_ITS_DEBUSSY")
    assert str(tmp_path / "engine") in e.why and str(tmp_path / "branch") in e.why and debussy_version() in e.why


def test_the_director_is_never_refused(s, tmp_path):
    build.init_ledger(s)
    with sqlite3.connect(s.ledger) as db:
        db.execute("UPDATE debussy_engine SET root = ?", (str(tmp_path / "engine"),))
    runtime.own(Settings(home=None, runtime=s.runtime, env={}), tmp_path / "branch" / "x.py")


def test_a_ledger_with_no_engine_or_no_ledger_compares_nothing(s, tmp_path):
    runtime.own(s, tmp_path / "branch" / "x.py")  # no ledger
    build.init_ledger(s)
    with sqlite3.connect(s.ledger) as db:
        db.execute("DELETE FROM debussy_engine")
    runtime.own(s, tmp_path / "branch" / "x.py")  # a ledger that names no engine
    with sqlite3.connect(s.ledger) as db:
        db.execute("DROP TABLE debussy_engine")
    runtime.own(s, tmp_path / "branch" / "x.py")  # a ledger from before the table: it is not migrated to be read
    assert not list(sqlite3.connect(s.ledger).execute("SELECT name FROM sqlite_master WHERE name = 'debussy_engine'"))
