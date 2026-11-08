import itertools
import sys
from pathlib import Path

import pytest

from debussy.build import Debussy
from debussy.schema import open_ledger
from debussy.session.fake import FakeAgent
from debussy.session.service import Sessions
from debussy.session.store import SqliteSessionStore

# The extensions' packages (extensions/<name>/src) are importable by their tests, which run with the core's.
for _src in sorted((Path(__file__).resolve().parents[1] / "extensions").glob("*/src")):
    sys.path.insert(0, str(_src))


class World:
    """The bricks on `:memory:` and a FakeAgent, with a clock and ids a test can read: `world.sessions`, and `world.debussy` for
    the CLI and the gateway."""

    def __init__(self, cap=4):
        self.agent = FakeAgent()
        self.store = SqliteSessionStore(open_ledger(":memory:"))
        self.paused = False
        ids, ticks = itertools.count(1), itertools.count(0)
        self.sessions = Sessions(
            self.store,
            self.agent,
            cap=cap,
            paused=lambda: self.paused,
            clock=lambda: f"2026-11-08T10:00:{next(ticks):02d}Z",
            new_id=lambda: f"id-{next(ids):04d}",
        )
        self.debussy = Debussy(sessions=self.sessions)


@pytest.fixture
def world():
    return World()
