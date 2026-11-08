import time
from pathlib import Path

from debussy.repository.agent_runner import ClaudeLocal
from debussy.repository.settings import Settings
from debussy.service import build
from debussy.service.session_ops import Start, Tell


def test_defaults_derive_from_the_home():
    s = Settings.from_env({"DEBUSSY_HOME": "/h"})
    assert s.home == Path("/h") and s.runtime == Path("/h/runtime")
    assert s.db == Path("/h/runtime/sessions.sqlite") and s.logs == Path("/h/runtime/logs")
    assert (s.claude, s.model, s.cap, s.permission_mode) == ("claude", "sonnet", 4, "bypassPermissions")


def test_the_environment_overrides_everything():
    s = Settings.from_env({"DEBUSSY_HOME": "/h", "DEBUSSY_RUNTIME": "/r", "DEBUSSY_CLAUDE": "/bin/c", "DEBUSSY_MODEL": "opus",
                           "DEBUSSY_CAP": "9", "DEBUSSY_PERMISSION_MODE": "acceptEdits", "CLAUDE_DIR": "/cd"})
    assert (s.runtime, s.claude, s.model, s.cap, s.permission_mode, s.claude_dir) == (
        Path("/r"), "/bin/c", "opus", 9, "acceptEdits", Path("/cd"))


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
    sessions = build.sessions(s)
    assert isinstance(sessions._runner, ClaudeLocal) and sessions.list().capacity.cap == 2
    assert (tmp_path / "runtime" / "sessions.sqlite").exists()
    (tmp_path / "operating").mkdir()
    (tmp_path / "operating" / "PAUSE").write_text("")
    assert sessions.list().capacity.paused


def test_a_missing_claude_ends_the_run_as_failed_not_lost(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_CLAUDE": "/nonexistent/claude"})
    sessions = build.sessions(s)
    t = sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=str(tmp_path))))
    for _ in range(100):
        sessions.sweep()
        if sessions.get("alpha").runs[0].status != "starting" and sessions.get("alpha").runs[0].status != "running":
            break
        time.sleep(0.1)
    assert sessions.get("alpha").runs[0].status == "failed" and t.outcome == "started"
