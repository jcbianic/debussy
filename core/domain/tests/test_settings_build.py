import time
from pathlib import Path

from debussy import build
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import Start, Tell
from debussy.session.model import SessionEntry
from debussy.session.runner import ClaudeLocal


def test_defaults_derive_from_the_home():
    s = Settings.from_env({"DEBUSSY_HOME": "/h"})
    assert s.home == Path("/h") and s.runtime == Path("/h/runtime")
    assert s.ledger == Path("/h/runtime/debussy.sqlite") and s.logs == Path("/h/runtime/logs")
    assert (s.claude, s.model, s.cap, s.permission_mode) == ("claude", "sonnet", 4, "bypassPermissions")


def test_the_environment_overrides_everything():
    s = Settings.from_env(
        {
            "DEBUSSY_HOME": "/h",
            "DEBUSSY_RUNTIME": "/r",
            "DEBUSSY_CLAUDE": "/bin/c",
            "DEBUSSY_MODEL": "opus",
            "DEBUSSY_CAP": "9",
            "DEBUSSY_PERMISSION_MODE": "acceptEdits",
            "CLAUDE_DIR": "/cd",
        }
    )
    assert (s.runtime, s.claude, s.model, s.cap, s.permission_mode, s.claude_dir) == (
        Path("/r"),
        "/bin/c",
        "opus",
        9,
        "acceptEdits",
        Path("/cd"),
    )


def test_home_defaults_to_the_repository_root():
    assert (Settings.from_env({}).home / "core" / "pyproject.toml").is_file()


def test_pause_is_a_file_in_operating(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path)})
    assert not s.paused()
    (tmp_path / "operating").mkdir()
    (tmp_path / "operating" / "PAUSE").write_text("")
    assert s.paused()


def test_build_wires_the_real_adapters_and_the_pause_flag(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude", "DEBUSSY_CAP": "2"})
    sessions = build.build(s).sessions
    assert isinstance(sessions._runner, ClaudeLocal) and sessions.list().capacity.cap == 2
    assert (tmp_path / "runtime" / "debussy.sqlite").exists()
    (tmp_path / "operating").mkdir()
    (tmp_path / "operating" / "PAUSE").write_text("")
    assert sessions.list().capacity.paused


def test_a_missing_claude_ends_the_run_as_failed_not_lost(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    sessions = build.build(s).sessions
    t = sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=str(tmp_path))))
    for _ in range(100):
        sessions.sweep()
        if sessions.get("alpha").runs[0].status != "starting" and sessions.get("alpha").runs[0].status != "running":
            break
        time.sleep(0.1)
    assert sessions.get("alpha").runs[0].status == "failed" and t.outcome == "started"


def test_ports_and_urls():
    s = Settings.from_env({"DEBUSSY_HOME": "/h"})
    assert (s.gateway_port, s.console_port) == (3151, 3150)
    assert (
        s.gateway_url == "http://127.0.0.1:3151" and s.console_url == "http://127.0.0.1:3150" and s.console_dir == Path("/h/core/console")
    )
    s = Settings.from_env({"DEBUSSY_HOME": "/h", "DEBUSSY_GATEWAY_PORT": "4000", "DEBUSSY_CONSOLE_PORT": "4001"})
    assert (s.gateway_url, s.console_url) == ("http://127.0.0.1:4000", "http://127.0.0.1:4001")


def test_init_ledger_creates_then_finds_it_up_to_date(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path)})
    first = build.init_ledger(s)
    assert (first.what, first.version, first.path) == ("created", len(MIGRATIONS), s.ledger) and s.ledger.exists()
    assert build.init_ledger(s).what == "up to date"


def test_init_ledger_keeps_the_sessions_it_finds(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    build.build(s).sessions.tell(Tell(name="alpha", text="x", start=Start()))
    build.init_ledger(s)
    assert [x.name for x in build.build(s).sessions.list().sessions] == ["alpha"]


def test_ledger_says_what_a_migration_did():
    from debussy.build import LedgerState as L

    assert (
        L(Path("l"), 3, 1).what == "migrated v1 -> v3" and L(Path("l"), 3, 3).what == "up to date" and L(Path("l"), 3, 0).what == "created"
    )


def test_every_brick_lives_in_the_one_ledger():
    ledger = open_ledger(":memory:")
    tables = {r[0] for r in ledger.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"sessions", "runs", "events", "messages"} <= tables


def test_the_sessions_file_of_an_older_host_becomes_the_ledger_with_its_sessions(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    old = s.runtime / "sessions.sqlite"
    s.runtime.mkdir(parents=True)
    # what the older code wrote: a v1 row, with no `effort` column yet
    v1 = Ledger(old, MIGRATIONS[:1])
    v1.db.execute(
        "INSERT INTO sessions (id, name, status, started_at, owner_kind) VALUES ('00000001-aaaa', 'alpha', 'held', '2026-11-08T10:00:00Z', 'director')"
    )
    assert build.init_ledger(s).what == f"migrated v1 -> v{len(MIGRATIONS)}" and not old.exists()  # adopted, then migrated
    assert [x.name for x in build.build(s).sessions.list().sessions] == ["alpha"]


def _entry(name):
    return SessionEntry(id="00000001-aaaa", name=name, status="held", started_at="2026-11-08T10:00:00Z")
