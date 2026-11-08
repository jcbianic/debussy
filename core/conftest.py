import itertools
import sys
from pathlib import Path

import pytest

from debussy.build import Debussy
from debussy.card import Cards
from debussy.schema import open_ledger
from debussy.session import FakeAgent, Sessions

# The extensions' packages (extensions/<name>/debussy_<name>/) are importable by their tests, which run with the core's.
for _ext in sorted((Path(__file__).resolve().parents[1] / "extensions").glob("*/debussy_*")):
    sys.path.insert(0, str(_ext.parent))


class World:
    """The bricks on one `:memory:` ledger and a FakeAgent, with a clock and ids a test can read: `world.sessions`, `world.cards`, and
    `world.debussy` for the CLI and the gateway. `world.store` is the brick's store, for the tests that read the trail."""

    def __init__(self, cap=4):
        self.agent = FakeAgent()
        self.paused = False
        ids, ticks = itertools.count(1), itertools.count(0)

        def clock():
            t = next(ticks)
            return f"2026-11-08T10:{t // 60:02d}:{t % 60:02d}Z"

        ledger = open_ledger(":memory:")
        self.sessions = Sessions(
            ledger,
            self.agent,
            cap=cap,
            paused=lambda: self.paused,
            clock=clock,
            new_id=lambda: f"id-{next(ids):04d}",
        )
        self.cards = Cards(ledger, self.sessions, clock=clock)
        self.debussy = Debussy(sessions=self.sessions, cards=self.cards)

    @property
    def store(self):
        return self.sessions._store


@pytest.fixture
def world():
    return World()
