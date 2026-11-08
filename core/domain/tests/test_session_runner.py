import json
import stat
import sys
import time

import pytest

from debussy.session._supervise import supervise
from debussy.session.runner import ClaudeLocal, Launch, Ref, read_stream

STREAM = [
    {"type": "system", "subtype": "init"},
    {
        "type": "assistant",
        "message": {"content": [{"type": "text", "text": "salut"}, {"type": "tool_use", "name": "Read", "input": {"p": 1}}]},
    },
    {"type": "result", "total_cost_usd": 0.12, "num_turns": 2, "is_error": False, "result": "fini"},
]


def test_read_stream(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text("\n".join(json.dumps(e) for e in STREAM) + "\nnot json\n")
    summary, steps = read_stream(p)
    assert (summary.cost, summary.turns, summary.result, summary.error) == (0.12, 2, "fini", False)
    assert [s.kind for s in steps] == ["say", "tool"]


def test_claude_local_runs_a_stub_claude_to_its_exit_code(tmp_path):
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\nimport json,sys\nprint(sys.stdin.read() and json.dumps({STREAM[2]!r}))\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    runner = ClaudeLocal(tmp_path / "logs", claude=str(stub), claude_dir=tmp_path / "cd")
    ref = runner.launch(Launch(session="s-1", run="r-1", prompt="hi", cwd=str(tmp_path), model="sonnet"))
    for _ in range(100):
        ev = runner.observe(Ref(ref.run, ref.pid, "s-1"))
        if ev.exit_code is not None and not ev.alive:  # the supervisor writes the code, then exits
            break
        time.sleep(0.1)
    assert ev.exit_code == 0 and not ev.alive and ev.summary.result == "fini"


def test_read_stream_of_a_missing_file_is_empty(tmp_path):
    summary, steps = read_stream(tmp_path / "none.jsonl")
    assert (summary.cost, summary.result, steps) == (None, "", [])


def test_read_stream_reports_an_error_result(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text(json.dumps({"type": "result", "is_error": True, "result": "boom", "num_turns": 1}) + "\n")
    assert read_stream(p)[0].error is True


def test_long_text_steps_are_cut(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "x" * 5000}]}}) + "\n")
    assert len(read_stream(p)[1][0].text) == 2000


def _stub(tmp_path, body):
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\n{body}\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    return ClaudeLocal(tmp_path / "logs", claude=str(stub), claude_dir=tmp_path / "cd")


def _wait(runner, ref):
    for _ in range(100):
        ev = runner.observe(ref)
        if ev.exit_code is not None:
            return ev
        time.sleep(0.1)
    raise AssertionError("the run did not end")


def test_the_effort_reaches_claude_only_when_given(tmp_path):
    runner = _stub(tmp_path, "import sys,json\nprint(json.dumps({'type':'result','result':' '.join(sys.argv[1:])}))")
    with_effort = runner.launch(Launch(session="s-1", run="r-1", prompt="hi", cwd=str(tmp_path), model="opus", effort="max"))
    assert "--effort max" in _wait(runner, Ref("r-1", with_effort.pid, "s-1")).summary.result
    without = runner.launch(Launch(session="s-2", run="r-2", prompt="hi", cwd=str(tmp_path), model="opus"))
    assert "--effort" not in _wait(runner, Ref("r-2", without.pid, "s-2")).summary.result


def test_the_prompt_and_the_session_flags_reach_claude(tmp_path):
    runner = _stub(tmp_path, "import sys,json\nprint(json.dumps({'type':'result','result':sys.stdin.read()+'|'+' '.join(sys.argv[1:])}))")
    new = runner.launch(Launch(session="s-1", run="r-1", prompt="hi", cwd=str(tmp_path), model="opus"))
    res = _wait(runner, Ref("r-1", new.pid, "s-1")).summary.result
    assert res.startswith("hi|") and "--session-id s-1" in res and "--model opus" in res and "--permission-mode bypassPermissions" in res
    again = runner.send("s-1", Launch(session="s-1", run="r-2", prompt="encore", cwd=str(tmp_path), model="opus"))
    assert "--resume s-1" in _wait(runner, again).summary.result


def test_a_failing_claude_has_its_exit_code(tmp_path):
    runner = _stub(tmp_path, "import sys\nsys.exit(3)")
    ref = runner.launch(Launch(session="s", run="r", prompt="x", cwd=str(tmp_path), model="m"))
    assert _wait(runner, ref).exit_code == 3


def test_a_missing_claude_is_exit_127(tmp_path):
    runner = ClaudeLocal(tmp_path / "logs", claude="/nonexistent/claude")
    ref = runner.launch(Launch(session="s", run="r", prompt="x", cwd=str(tmp_path), model="m"))
    assert _wait(runner, ref).exit_code == 127


def test_steps_are_the_last_n(tmp_path):
    runner = _stub(
        tmp_path,
        "import json\nfor i in range(5): print(json.dumps({'type':'assistant','message':{'content':[{'type':'text','text':str(i)}]}}))",
    )
    ref = runner.launch(Launch(session="s", run="r", prompt="x", cwd=str(tmp_path), model="m"))
    ev = _wait(runner, ref)
    assert [s.text for s in runner.observe(ref, steps=2).steps] == ["3", "4"] and ev.steps == ()


def test_kill_stops_the_process_group(tmp_path):
    runner = _stub(tmp_path, "import time\ntime.sleep(60)")
    ref = runner.launch(Launch(session="s", run="r", prompt="x", cwd=str(tmp_path), model="m"))
    assert runner.observe(ref).alive
    runner.kill(ref)
    for _ in range(50):
        if not runner.observe(ref).alive:
            break
        time.sleep(0.1)
    ev = runner.observe(ref)
    assert not ev.alive and ev.exit_code is None  # killed before it wrote its exit code: a lost run if nobody stopped it
    runner.kill(ref)  # killing a gone run is not an error
    runner.kill(Ref("none"))


def test_launch_error_when_the_supervisor_cannot_start(tmp_path, monkeypatch):
    import subprocess

    from debussy.session.runner import LaunchError

    def boom(*a, **k):
        raise OSError("no fork")

    monkeypatch.setattr(subprocess, "Popen", boom)
    with pytest.raises(LaunchError, match="no fork"):
        ClaudeLocal(tmp_path / "logs").launch(Launch(session="s", run="r", prompt="x", cwd="/", model="m"))


def test_the_transcript_is_found_by_session_id(tmp_path):
    proj = tmp_path / "cd" / "projects" / "p"
    proj.mkdir(parents=True)
    (proj / "s-9.jsonl").write_text("{}")
    runner = ClaudeLocal(tmp_path / "logs", claude_dir=tmp_path / "cd")
    assert runner.observe(Ref("none", None, "s-9")).transcript == str(proj / "s-9.jsonl")
    assert runner.observe(Ref("none", None, "other")).transcript is None


def test_the_supervisor_writes_claude_s_exit_code_once_it_ends(tmp_path):
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\nimport sys\nprint(sys.stdin.read().upper())\nsys.exit(4)\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    (tmp_path / "p").write_text("salut")
    files = {k: str(tmp_path / k) for k in ("prompt", "out", "err", "rc")} | {"prompt": str(tmp_path / "p")}
    assert supervise({"claude": str(stub), "args": [], "cwd": "", **files}) == 4
    assert (tmp_path / "out").read_text().strip() == "SALUT" and (tmp_path / "rc").read_text() == "4"


def test_the_supervisor_of_a_missing_claude_writes_127_and_why(tmp_path):
    (tmp_path / "p").write_text("x")
    files = {k: str(tmp_path / k) for k in ("out", "err", "rc")} | {"prompt": str(tmp_path / "p")}
    assert supervise({"claude": str(tmp_path / "none"), "args": [], "cwd": str(tmp_path), **files}) == 127
    assert (tmp_path / "rc").read_text() == "127" and "none" in (tmp_path / "err").read_text()


def test_a_run_started_by_an_earlier_process_is_read_by_its_pid(tmp_path):
    before = _stub(tmp_path, "import time\ntime.sleep(60)")
    ref = before.launch(Launch(session="s", run="r", prompt="x", cwd=str(tmp_path), model="m"))
    after = ClaudeLocal(tmp_path / "logs", claude_dir=tmp_path / "cd")  # the gateway restarted: it knows the run by its pid only
    assert after.observe(ref).alive
    after.kill(ref)
    for _ in range(50):
        before.observe(ref)  # the parent reaps its child (in production the parent is gone, and init reaps it)
        if not after.observe(ref).alive:
            break
        time.sleep(0.1)
    assert not after.observe(ref).alive and not after.observe(Ref("r", None, "s")).alive
