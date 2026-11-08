"""The settings every brick shares, the composition root, and the Session brick wired on its real adapters by `wire`."""

import time
from pathlib import Path

from debussy import build, session
from debussy.kernel.settings import Settings
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import Start, Tell


def test_defaults_derive_from_the_home():
    s = Settings.from_env({"DEBUSSY_HOME": "/h"})
    assert (s.home, s.runtime, s.ledger, s.logs) == (
        Path("/h"),
        Path("/h/runtime"),
        Path("/h/runtime/debussy.sqlite"),
        Path("/h/runtime/logs"),
    )
    assert Settings.from_env({"DEBUSSY_HOME": "/h", "DEBUSSY_RUNTIME": "/r"}).runtime == Path("/r")


def test_home_defaults_to_the_repository_root():
    assert (Settings.from_env({}).home / "core" / "pyproject.toml").is_file()


def test_the_settings_carry_the_environment_for_the_bricks_to_read():
    assert Settings.from_env({"DEBUSSY_HOME": "/h", "DEBUSSY_CAP": "9"}).env["DEBUSSY_CAP"] == "9"


def test_pause_is_a_file_in_operating(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path)})
    assert not s.paused()
    (tmp_path / "operating").mkdir()
    (tmp_path / "operating" / "PAUSE").write_text("")
    assert s.paused()


def test_wire_reads_the_brick_variables_and_the_pause_flag(tmp_path):
    env = {"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude", "DEBUSSY_CAP": "2", "DEBUSSY_MODEL": "opus"}
    sessions = session.wire(open_ledger(":memory:"), Settings.from_env(env))
    assert sessions.list().capacity.cap == 2 and not sessions.list().capacity.paused
    sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=str(tmp_path))))
    assert sessions.get("alpha").session.model == "opus"
    (tmp_path / "operating").mkdir()
    (tmp_path / "operating" / "PAUSE").write_text("")
    assert sessions.list().capacity.paused


def test_build_opens_the_one_ledger_and_wires_every_brick(tmp_path):
    d = build.build(Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"}))
    assert (tmp_path / "runtime" / "debussy.sqlite").exists() and d.sweep() == {"sessions": session.Swept()}


def test_a_missing_claude_ends_the_run_as_failed_not_lost(tmp_path):
    sessions = build.build(Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})).sessions
    t = sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=str(tmp_path))))
    for _ in range(100):
        sessions.sweep()
        if sessions.get("alpha").runs[0].status not in ("starting", "running"):
            break
        time.sleep(0.1)
    assert sessions.get("alpha").runs[0].status == "failed" and t.outcome == "started"


def test_init_ledger_creates_then_finds_it_up_to_date_and_keeps_its_sessions(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    first = build.init_ledger(s)
    assert (first.what, first.version, first.path) == ("created", len(MIGRATIONS), s.ledger) and s.ledger.exists()
    build.build(s).sessions.tell(Tell(name="alpha", text="x", start=Start()))
    assert build.init_ledger(s).what == "up to date"
    assert [x.name for x in build.build(s).sessions.list().sessions] == ["alpha"]


def test_ledger_says_what_a_migration_did():
    L = build.LedgerState
    assert (L(Path("l"), 3, 1).what, L(Path("l"), 3, 3).what, L(Path("l"), 3, 0).what) == ("migrated v1 -> v3", "up to date", "created")


def test_every_brick_lives_in_the_one_ledger():
    ledger = open_ledger(":memory:")
    tables = {r[0] for r in ledger.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"sessions", "runs", "events", "messages"} <= tables
