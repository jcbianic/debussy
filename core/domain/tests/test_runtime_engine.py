"""The Debussy that serves a ledger (card 77, T1), through `debussy.build`: `init_ledger` inscribes it. (Its CLI is no more compared
with it: ADR 0075, amended.)"""

import sqlite3
import sys
from pathlib import Path

import pytest

from debussy import build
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
