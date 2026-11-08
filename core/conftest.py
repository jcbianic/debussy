import itertools
import sys
import tempfile
from pathlib import Path

import pytest

from debussy.board import BoardFiles, Boards
from debussy.build import Debussy
from debussy.card import Cards
from debussy.schema import open_ledger
from debussy.session import FakeAgent, Sessions
from debussy.update import Updates

# The extensions' packages (extensions/<name>/debussy_<name>/) are importable by their tests, which run with the core's.
for _ext in sorted((Path(__file__).resolve().parents[1] / "extensions").glob("*/debussy_*")):
    sys.path.insert(0, str(_ext.parent))


class World:
    """The bricks on one `:memory:` ledger and a FakeAgent, with a clock and ids a test can read: `world.sessions`, `world.boards` (their
    files in `world.folder`), `world.cards`, and `world.debussy` for the CLI and the gateway. `world.store` is the brick's store, for the
    tests that read the trail."""

    def __init__(self, cap=4, folder=None):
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
        self.folder = folder or Path(tempfile.mkdtemp()) / "boards"
        self.boards = Boards(ledger, self.sessions, BoardFiles(self.folder), cwd=str(self.folder.parent), instance="Test", clock=clock)
        self.cards = Cards(ledger, self.sessions, self.boards, clock=clock)
        self.published: list[str] = []  # the versions of Debussy the fake upstream publishes
        self.updates = Updates("https://example.org/debussy.git", running="0.0.0", tags=lambda url: self.published, clock=clock)
        self.debussy = Debussy(sessions=self.sessions, boards=self.boards, cards=self.cards, updates=self.updates)

    def define(self, id, text):
        """The board `id` defined by `text`, as its author session would: its file written in the instance's folder, then the pass."""
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / f"{id}.toml").write_text(text)
        self.boards.sync()
        return self.boards.get(id).board

    def add_board(self, id, *states, name=""):
        """A board whose states are `states`, in order, free to enter from anywhere: the first is where its cards are born."""
        return self.define(id, f'[board]\nname = "{name or id}"\n' + "".join(f'[[states]]\nid = "{s}"\n' for s in states))

    @property
    def store(self):
        return self.sessions._store


@pytest.fixture
def world(tmp_path):
    return World(folder=tmp_path / "boards")
