import dataclasses
import itertools
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import pytest

from debussy import account, instance
from debussy.agent import Agents
from debussy.board import BoardFiles, Boards, Issue, IssueGroup, Pull
from debussy.build import Debussy
from debussy.card import Cards, commands_on_board
from debussy.host import Host, Reading
from debussy.kernel.errors import not_found, refused
from debussy.kernel.settings import Settings
from debussy.schema import open_ledger
from debussy.session import FakeAgent, Sessions

# The extensions' packages (extensions/<name>/debussy_<name>/) are importable by their tests, which run with the core's.
for _ext in sorted((Path(__file__).resolve().parents[1] / "extensions").glob("*/debussy_*")):
    sys.path.insert(0, str(_ext.parent))

# The edges' harnesses (fixtures; modules of their own, no new `conftest`: mypy would take them for one module).
for _tests in ("cli", "gateway"):
    sys.path.insert(0, str(Path(__file__).resolve().parent / _tests / "tests"))
pytest_plugins = ["cli_harness", "gateway_harness"]

UPSTREAM = "https://example.org/debussy.git"  # the fake Debussy repository of the tests
FAKE_CLAUDE = Path(__file__).resolve().parent / "domain" / "tests" / "fake-claude-auth.py"  # Claude Code's `auth`, played
LOGGED_IN = {
    "loggedIn": True,
    "authMethod": "claude.ai",
    "apiProvider": "firstParty",
    "email": "jean.dupont@example.org",
    "orgId": "0000-secret",
    "orgName": "Atelier Dupont",
    "subscriptionType": "max",
    "configDirectory": "/home/jean/.claude",
}


class World:
    """The bricks on one `:memory:` ledger and a FakeAgent, with a clock and ids a test can read: `world.sessions`, `world.agents`, `world.boards` (their
    files in `world.folder`, the instance's `boards/`), `world.cards`, `world.host` (the machine it reads is `world.machine`), and `world.debussy` for the CLI and the gateway (`world.debussy_for(settings)` for an instance; `published` and `upstream_down` play
    Debussy's repository, `product_down` the instance's Product; the instance's Product is acme/produit, and a board's clone is made from `world.remotes`; `world.accounts` asks a played Claude Code, whose account
    `world.claude(...)` sets; GitHub is played too: `world.on_github[repo]` the issues it gives for any group of `repo`, `world.github_asked`
    what it was asked, `world.github_down` why it refuses; `world.on_pulls[url]` the state of the pull request at `url`, none for the others). `world.store` is the brick's store, only for what `Sessions.trail` cannot show
    (a line on no session) or a raw read of the ledger; `world.ledger` the one ledger."""

    def __init__(self, cap=4, folder=None):
        self.agent = FakeAgent()
        self.paused = False
        ids, ticks = itertools.count(1), itertools.count(0)

        def clock():
            t = next(ticks)
            return f"2026-11-08T10:{t // 60:02d}:{t % 60:02d}Z"

        self.ledger = ledger = open_ledger(":memory:")
        self.sessions = Sessions(
            ledger,
            self.agent,
            cap=cap,
            paused=lambda: self.paused,
            clock=clock,
            new_id=lambda: f"id-{next(ids):04d}",
        )
        self.folder = folder or Path(tempfile.mkdtemp()) / "boards"
        self.agents = Agents(ledger, self.sessions, roles=self.folder.parent / "roles", clock=clock)
        self.remotes = self.folder.parent / "remotes"  # the repositories a board's clone is made from: <remotes>/<owner>/<name>
        self.on_github: dict[str, list[Issue]] = {}  # the issues GitHub gives for a repository, whatever the group asks
        self.github_asked: list[tuple[str, IssueGroup]] = []
        self.github_down = ""  # why GitHub refuses ("": it answers)
        self.on_pulls: dict[str, Pull] = {}  # the pull requests GitHub knows, by their address
        self.boards = Boards(
            ledger,
            self.sessions,
            self.agents,
            BoardFiles(self.folder),
            cwd=str(self.folder.parent),
            instance="Test",
            product="acme/produit",
            clones_at=self.folder.parent / "runtime" / "clones",
            remote=lambda repo: str(self.remotes / repo),
            cards=commands_on_board,
            github=self._github,
            pulls=self._pull,
            clock=clock,
        )
        self.media = self.folder.parent / "runtime" / "media" / "cards"  # where the cards' artifacts are kept
        self.cards = Cards(ledger, self.sessions, self.agents, self.boards, media=self.media, clock=clock)
        self.machine = Reading(at="", cores=4, load=1.0)  # what the fake machine says, at whatever instant it is read
        self.host = Host(ledger, lambda at: dataclasses.replace(self.machine, at=at), clock=clock)
        self.published: list[str] = []  # the versions of Debussy the fake upstream publishes
        self.upstream_down = False  # the fake upstream does not answer
        self.product_down = ""  # why the instance's Product does not answer ("" : it does)
        self.clock = clock
        self.instance = self.keeper(Settings(home=None, runtime=Path("/nonexistent/runtime")))  # Debussy runs bare: no instance
        self.ledger = ledger
        self.accounts = self._accounts(self.folder.parent / "claude")
        self.debussy = Debussy(
            sessions=self.sessions,
            agents=self.agents,
            boards=self.boards,
            cards=self.cards,
            host=self.host,
            instance=self.instance,
            account=self.accounts,
        )

    def _accounts(self, at, clock=None):
        """The account module on a played Claude Code (FAKE_CLAUDE), its state in `at/state.json`, logged in as LOGGED_IN."""
        at.mkdir(parents=True, exist_ok=True)
        self._claude_state = at / "state.json"
        self._claude_state.write_text(json.dumps({"account": LOGGED_IN, "next": LOGGED_IN}))
        claude = at / "claude"
        claude.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE_CLAUDE}" "{self._claude_state}" "$@"\n')
        claude.chmod(0o755)
        settings = Settings(home=None, runtime=at, env={"DEBUSSY_CLAUDE": str(claude)})
        return account.wire(self.ledger, settings, self.sessions, clock=clock or self.clock)

    def claude(self, **state):
        """The played Claude Code's state, changed: `account` (what `auth status` says), `next` (who `auth login` logs in), and the
        keys that break it (`broken`, `no_url`, `by_itself`, `logout_fails`), and what the probe reports (`quota`, `probe_fails`; see
        fake-claude-auth.py)."""
        self._claude_state.write_text(json.dumps({**json.loads(self._claude_state.read_text()), **state}))

    def claude_said(self):
        return json.loads(self._claude_state.read_text())

    def _github(self, repository, group):
        if self.github_down:
            raise refused("GITHUB", self.github_down)
        self.github_asked.append((repository, group))
        return tuple(self.on_github.get(repository, []))

    def _pull(self, url):
        if self.github_down:
            raise refused("GITHUB", self.github_down)
        return self.on_pulls.get(url)

    def keeper(self, settings):
        """The instance's module on these sessions, for `settings`, Debussy's repository the fake upstream (`published`)."""
        s = dataclasses.replace(settings, env={**settings.env, "DEBUSSY_UPSTREAM": UPSTREAM})
        return instance.wire(
            self.ledger, s, self.sessions, self.agents, tags=self._tags, ls=lambda url: self.product_down, clock=self.clock, running="0.0.0"
        )

    def _tags(self, url):
        if self.upstream_down:
            raise not_found("UPSTREAM", f"{url}: unreachable")
        return self.published

    def debussy_for(self, settings):
        """`Debussy` on the world's bricks, for the instance `settings` define."""
        return Debussy(
            sessions=self.sessions,
            agents=self.agents,
            boards=self.boards,
            cards=self.cards,
            host=self.host,
            instance=self.keeper(settings),
            account=self.accounts,
        )

    def remote(self, repo):
        """A repository `repo` (owner/name) the boards' clones are made from: a git repository with one commit, in `world.remotes`."""
        path = self.remotes / repo
        path.mkdir(parents=True)
        git = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@example.org"]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "un"], check=True)
        return path

    def define(self, id, text):
        """The board `id` defined by `text`, as its author session would: its file written in the instance's folder, then the pass."""
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / f"{id}.toml").write_text(text)
        self.boards.sync()
        return self.boards.get(id).board

    def outdate(self, id, text):
        """The board `id` left on `text`, its file and its active definition, as one adopted under a grammar Debussy no longer reads
        (the pass adopts only what reads: the ledger is written by hand)."""
        (self.folder / f"{id}.toml").write_text(text)
        self.ledger.db.execute("UPDATE boards SET definition=? WHERE id=?", (text, id))

    def add_board(self, id, *states, name=""):
        """A board whose states are `states`, in order, free to enter from anywhere, and one card type (`card`) through them all: the
        first is where its cards are born."""
        text = f'[board]\nname = "{name or id}"\n' + "".join(f'[[states]]\nid = "{s}"\n' for s in states)
        return self.define(id, text + '[[types]]\nid = "card"\nlabel = "Carte"\n')

    @property
    def store(self):
        return self.sessions._store

    def lock_free(self):
        """Whether another thread may take the ledger's lock now: False while the calling thread holds it."""
        lock, got = self.store._ledger.lock, []

        def probe():
            if ok := lock.acquire(blocking=False):
                lock.release()
            got.append(ok)

        other = threading.Thread(target=probe)
        other.start()
        other.join()
        return got[0]


@pytest.fixture
def world(tmp_path):
    return World(folder=tmp_path / "boards")
