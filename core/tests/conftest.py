import itertools

import pytest

from debussy.repository.agent_fake import FakeAgent
from debussy.repository.session_store import SqliteSessionStore
from debussy.service.sessions import Sessions


class World:
    """A session module on `:memory:` and a FakeAgent, with a clock and ids a test can read."""

    def __init__(self, cap=4):
        self.agent = FakeAgent()
        self.store = SqliteSessionStore(":memory:")
        self.paused = False
        ids, ticks = itertools.count(1), itertools.count(0)
        self.sessions = Sessions(self.store, self.agent, cap=cap, paused=lambda: self.paused,
                                 clock=lambda: f"2026-11-08T10:00:{next(ticks):02d}Z", new_id=lambda: f"id-{next(ids):04d}")


@pytest.fixture
def world():
    return World()
