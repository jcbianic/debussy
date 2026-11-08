"""The seam to Claude Code holds one contract for its two adapters: what `ClaudeLocal` does with a real process, `FakeAgent` plays
for the tests. Each case runs on both, so the fake cannot drift from the real thing."""

import stat
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from debussy.session import FakeAgent
from debussy.session.runner import AgentRunner, ClaudeLocal, Events, Launch, Ref

# A stand-in for `claude -p`: it says one step, then waits until the test lets it end (a file named after the run) and prints its
# result, the text of that file.
STUB = """import json, os, sys, time
sys.stdin.read()
print(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "je travaille"}]}}), flush=True)
gate = os.path.join(os.environ["GATES"], os.environ["DEBUSSY_RUN_ID"])
while not os.path.exists(gate):
    time.sleep(0.02)
print(json.dumps({"type": "result", "result": open(gate).read(), "total_cost_usd": 0.01, "num_turns": 1, "is_error": False}))
"""


@dataclass
class Fake:
    runner: FakeAgent

    def started(self, ref: Ref) -> None:
        self.runner.say(ref.run, "je travaille")

    def end(self, ref: Ref, result: str) -> None:
        self.runner.finish(ref.run, result=result, cost=0.01)

    def until_ended(self, ref: Ref) -> Events:
        return self.runner.observe(ref, steps=5)


@dataclass
class Local:
    runner: ClaudeLocal
    gates: Path

    def started(self, ref: Ref) -> None:
        for _ in range(200):
            if self.runner.observe(ref, steps=1).steps:
                return
            time.sleep(0.02)
        raise AssertionError("the run said nothing")

    def end(self, ref: Ref, result: str) -> None:
        (self.gates / ref.run).write_text(result)

    def until_ended(self, ref: Ref) -> Events:
        for _ in range(200):
            ev = self.runner.observe(ref, steps=5)
            if not ev.alive and ev.exit_code is not None:
                return ev
            time.sleep(0.05)
        raise AssertionError("the run did not end")


@pytest.fixture(params=["fake", "local"])
def adapter(request, tmp_path, monkeypatch):
    if request.param == "fake":
        return Fake(FakeAgent())
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\n{STUB}")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    gates = tmp_path / "gates"
    gates.mkdir()
    monkeypatch.setenv("GATES", str(gates))
    return Local(ClaudeLocal(tmp_path / "logs", claude=str(stub), claude_dir=tmp_path / "cd"), gates)


def launch(run: str, session: str = "s-1") -> Launch:
    return Launch(session=session, run=run, prompt="bonjour", cwd="", model="sonnet")


def test_a_launched_run_is_alive_and_says_its_steps(adapter):
    runner: AgentRunner = adapter.runner
    ref = runner.launch(launch("r-1"))
    adapter.started(ref)
    ev = runner.observe(ref, steps=1)
    assert ev.alive and ev.exit_code is None and [s.text for s in ev.steps] == ["je travaille"]
    assert runner.observe(ref).steps == ()
    adapter.end(ref, "fini")
    adapter.until_ended(ref)


def test_an_ended_run_has_its_exit_code_its_result_and_its_cost(adapter):
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    adapter.end(ref, "fini")
    ev = adapter.until_ended(ref)
    assert (ev.alive, ev.exit_code, ev.summary.result, ev.summary.cost, ev.summary.error) == (False, 0, "fini", 0.01, False)


def test_a_resumed_session_gets_a_run_of_its_own(adapter):
    first = adapter.runner.launch(launch("r-1"))
    adapter.started(first)
    adapter.end(first, "un")
    adapter.until_ended(first)
    again = adapter.runner.send("s-1", launch("r-2"))
    assert again.run == "r-2" and again.pid != first.pid
    adapter.started(again)
    adapter.end(again, "deux")
    assert adapter.until_ended(again).summary.result == "deux"


def test_a_killed_run_is_gone_with_no_exit_code(adapter):
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    adapter.runner.kill(ref)
    for _ in range(100):
        if not adapter.runner.observe(ref).alive:
            break
        time.sleep(0.05)
    ev = adapter.runner.observe(ref)
    assert not ev.alive and ev.exit_code is None
    adapter.runner.kill(ref)  # killing a gone run is not an error


def test_a_run_never_started_reads_as_gone(adapter):
    ev = adapter.runner.observe(Ref("ghost"))
    assert (ev.alive, ev.exit_code, ev.steps) == (False, None, ())
