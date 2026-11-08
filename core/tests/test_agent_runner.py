import json
import stat
import sys
import time

from debussy.repository.agent_runner import ClaudeLocal, Launch, Ref, read_stream

STREAM = [
    {"type": "system", "subtype": "init"},
    {"type": "assistant", "message": {"content": [{"type": "text", "text": "salut"}, {"type": "tool_use", "name": "Read", "input": {"p": 1}}]}},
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
        if ev.exit_code is not None:
            break
        time.sleep(0.1)
    assert ev.exit_code == 0 and not ev.alive and ev.summary.result == "fini"
