import dataclasses
import itertools
import sys
from pathlib import Path

import pytest

from debussy import instance
from debussy.build import Debussy
from debussy.card import Cards
from debussy.kernel.errors import not_found
from debussy.kernel.settings import Settings
from debussy.schema import open_ledger
from debussy.session import FakeAgent, Sessions

# The extensions' packages (extensions/<name>/debussy_<name>/) are importable by their tests, which run with the core's.
for _ext in sorted((Path(__file__).resolve().parents[1] / "extensions").glob("*/debussy_*")):
    sys.path.insert(0, str(_ext.parent))

UPSTREAM = "https://example.org/debussy.git"  # the fake Debussy repository of the tests


class World:
    """The bricks on one `:memory:` ledger and a FakeAgent, with a clock and ids a test can read: `world.sessions`, `world.cards`, and
    `world.debussy` for the CLI and the gateway (`world.debussy_for(settings)` for an instance; `published` and `upstream_down` play
    Debussy's repository). `world.store` is the brick's store, for the tests that read the trail."""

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
        self.published: list[str] = []  # the versions of Debussy the fake upstream publishes
        self.upstream_down = False  # the fake upstream does not answer
        self.clock = clock
        self.instance = self.keeper(Settings(home=None, runtime=Path("/nonexistent/runtime")))  # Debussy runs bare: no instance
        self.debussy = Debussy(sessions=self.sessions, cards=self.cards, instance=self.instance)

    def keeper(self, settings):
        """The instance's module on these sessions, for `settings`, Debussy's repository the fake upstream (`published`)."""
        s = dataclasses.replace(settings, env={**settings.env, "DEBUSSY_UPSTREAM": UPSTREAM})
        return instance.wire(s, self.sessions, tags=self._tags, clock=self.clock, running="0.0.0")  # updates counted from 0.0.0

    def _tags(self, url):
        if self.upstream_down:
            raise not_found("UPSTREAM", f"{url}: unreachable")
        return self.published

    def debussy_for(self, settings):
        """`Debussy` on the world's bricks, for the instance `settings` define."""
        return Debussy(sessions=self.sessions, cards=self.cards, instance=self.keeper(settings))

    @property
    def store(self):
        return self.sessions._store


@pytest.fixture
def world():
    return World()
