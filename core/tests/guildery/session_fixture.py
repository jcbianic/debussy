"""The fixture of the session module's suites (test_sessions_tell, _read, _stop, test_aftermath): a throwaway home, the ledger in
its SQLite file, a FakeAgent on the machine and one in the cloud, a fake host, GitHub, git and shell, a clock that `sleep` moves.
Everything goes through `Sessions`' interface; `self.core` (the engine pass's entry) only where the pass is the caller."""
import json
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain.policy import Policy  # noqa: E402
from guildery.repository.agent_fake import FakeAgent  # noqa: E402
from guildery.repository.agent_runner import Ref  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.host_fake import FakeHost  # noqa: E402
from guildery.repository.session_store import SqliteSessionStore  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import PARIS, StateStore  # noqa: E402
from guildery.service.agent_ops import Start  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
CONF = '''MODEL_scout="claude-haiku-4-5"
MODEL_default="claude-sonnet-5-5"
MODEL_slow="claude-opus-5-5"
SESSION_BUDGET_USD="5"
BUILD_MODEL="default" BUILD_EFFORT="high" BUILD_ALERT_USD="10" BUILD_HARD_USD="30"
WEEKLY_HARD_PCT="95"
FIVE_HOUR_HOLD_PCT="90"
FIVE_HOUR_FRUGAL_PCT="40"
SPAWN_GAP_S="0"
DRIVE_VERIFY_QUEUE_MAX="4" DRIVE_LOAD_PER_CORE_MAX="3" DRIVE_CPU_WAIT_MAX="50"
POOL_MAX="13" IMPROVE_MAX="3"
CONTEXT_WARN_PCT="50"
PRODUCT_DIR="/inklyne" PRODUCT_REPO="o/inklyne"
'''
POLICY = {"_doc": "x", "grill": {"model": "slow", "effort": "high"}, "improve": {"model": "default", "effort": "high"},
          "compact": {"effort": "high"}}
CLOUD_SESSION = "session_01Fake"


class FakeCloud(FakeAgent):
    """The cloud adapter's double: the Ref's session is the cloud session's id."""

    def __init__(self):
        super().__init__(first_pid=7000)

    def launch(self, l):
        ref = super().launch(l)
        self._runs[l.run]["session"] = CLOUD_SESSION
        return Ref(ref.run, ref.pid, CLOUD_SESSION, None)


class FakeGit:
    """A checkout: its branch, what `follow` answers (`why`), and the worktrees/pushes asked of it."""

    def __init__(self, branch: str = "", why: str = "", log=None):
        self._branch, self.why, self.followed, self.log = branch, why, [], log if log is not None else []

    def read(self, *args: str) -> str:
        assert args == ("branch", "--show-current"), args
        return self._branch

    def follow(self, branch: str) -> str:
        self.followed.append(branch)
        return self.why

    def worktree(self, path, rev, **kw):
        self.log.append(("worktree", str(path), rev, kw))

    def push(self, src, branch, *, expect):
        self.log.append(("push", src, branch, expect))
        return None


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.now = NOW.astimezone(PARIS)
        self.slept = []
        (self.home / "runtime/verify/queue").mkdir(parents=True)
        self.agent, self.cloud = FakeAgent(), FakeCloud()
        self.host = FakeHost()
        self.github = FakeGithub("o/inklyne")
        self.shells, self.shell_answers, self.warned, self.branches = [], {}, [], {}
        self.db_path = self.home / "memory/log/sessions.sqlite"
        self.build()

    def build(self, conf: str = CONF, policy=POLICY, *, caller=None, environ=None, readonly=False, usage=None):
        self.put("guildery.conf", conf)
        self.put("runtime/usage.json", usage or {
            "fetched_at": NOW.timestamp(),
            "five_hour": {"utilization": 10.0, "resets_at": (NOW + timedelta(hours=2)).isoformat()},
            "seven_day": {"utilization": 20.0, "resets_at": (NOW + timedelta(hours=100)).isoformat()}})
        self.settings = settings = Settings.load(self.home, {}, now=NOW.timestamp())
        self.state = StateStore(self.home, clock=lambda: self.now)
        self.db = SqliteSessionStore(self.db_path, readonly=readonly)
        self.svc = Sessions(self.db, self.state, settings, self.agent, cloud=self.cloud,
                            spend=Ledger(self.state, settings, home=self.home, clock=lambda: self.now), home=self.home,
                            policy=Policy.from_docs({"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}, policy),
                            clock=lambda: self.now, sleep=self.sleep, host=self.host, github=self.github, git=self.git,
                            shell=self.shell, environ=environ or {}, warn=self.warned.append, caller=caller, readonly=readonly)
        self.core = self.svc._core   # the engine pass's entry, for the cases where the pass is the caller
        return self.svc

    # ------------------------------------------------------------------ the fakes

    def git(self, cwd):
        return self.branches.setdefault(cwd, FakeGit())

    def shell(self, argv, env=None):
        self.shells.append(list(argv))
        answer = self.shell_answers.get(Path(argv[0]).name, (0, ""))
        if isinstance(answer, Exception):
            raise answer
        return answer

    def sleep(self, s):
        self.slept.append(s)
        self.now += timedelta(seconds=s)

    def put(self, rel, doc):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(doc if isinstance(doc, str) else json.dumps(doc))

    # ------------------------------------------------------------------ gestures and reads

    def start(self, name, text="go", **opts):
        """`tell` with the start options (`role` defaults to the name)."""
        return self.svc.tell(name, text, start=Start(role=opts.pop("role", name), **opts))

    def end(self, told, **kw):
        """The agent finishes the run `told` started, then a reader that waits settles it."""
        self.agent_of(told).finish(told.run, **kw)
        return self.svc.get(told.session, wait_s=0)

    def agent_of(self, told):
        return self.cloud if told.run in self.cloud._runs else self.agent

    def entry(self, name):
        return self.svc.get(name).entry

    def prompt(self, run):
        return (self.home / f"runtime/logs/{run}.prompt.md").read_text()

    def rows(self, sql, *args):
        db = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        try:
            return db.execute(sql, args).fetchall()
        finally:
            db.close()

    def events(self, verb=""):
        return [tuple(r) for r in self.rows("SELECT verb, outcome, detail FROM events" + (" WHERE verb=?" if verb else "") + " ORDER BY id",
                                            *([verb] if verb else []))]

    def mails(self, box="governor", pat="*.md"):
        return sorted((self.home / "runtime/mailboxes" / box).glob(pat))
